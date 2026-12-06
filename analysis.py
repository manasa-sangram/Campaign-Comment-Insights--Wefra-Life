import json
import os
import re
import time
from pathlib import Path
import sqlite3

import pandas as pd
from google import genai
from google.genai import errors, types


PROMPT_FILE = Path("prompts/classify_comments.md")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")  # free tier model
BATCH_SIZE = 200      # comments per LLM call: 
SECONDS_BETWEEN_CALLS = 7 

TOPICS = ["effect", "side_effect", "price_availability", "usage_question", "other", "spam"]
SENTIMENTS = ["positive", "neutral", "negative"]

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "labels": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "comment_id": {"type": "string"},
                    "topic": {"type": "string", "enum": TOPICS},
                    "sentiment": {"type": "string", "enum": SENTIMENTS},
                    "side_effect_flag": {"type": "boolean"},
                    "reason": {"type": "string"},
                },
                "required": ["comment_id", "topic", "sentiment", "side_effect_flag", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["labels"],
    "additionalProperties": False,
}

## 1. Keyword safety net

SYMPTOM_WORDS = [
    # English
    "side effect", "headache", "dizzy", "dizziness", "nause", "vomit", "rash", "hives",
    "burn", "sting", "redness", "swell", "swollen", "diarrh", "constipat", "stomach pain", "stomach ache" , "upset stomach",
    "cramp", "groggy", "drowsy", "hangover", "nightmare", "weird dream", "palpitation",
    "heart racing", "allerg", "reaction", "blister", "dry mouth", "mouth is", "blurr",
    "confus", "faint", "tingl", "numb", "worse", "thinner", "breath",
    # German
    "nebenwirkung", "kopfschmerz", "kopfweh", "schwindel", "übel", "erbrech", "ausschlag",
    "brenn", "brannt", "rötung", "gerötet", "geschwoll", "schwellung", "durchfall",
    "verstopf", "bauchschmerz", "magenschmerz", "krampf", "benommen", "matschig",
    "albtr", "alptr", "herzrasen", "herzklopfen", "allergi", "reaktion", "bläschen",
    "trockenen mund", "trockener mund", "verschwommen", "verwirrt", "kribbel", "taub",
    "schlimmer", "dünner", "atemnot",
]

SYMPTOM_PATTERN = re.compile(r"\b(" + "|".join(re.escape(w) for w in SYMPTOM_WORDS) + ")", re.IGNORECASE)

def apply_safety_net(text, label):
    """Turn the side-effect flag on if the text contains a symptom word."""
    found = sorted({m.group(0).lower() for m in SYMPTOM_PATTERN.finditer(text)})
    if found and not label["side_effect_flag"]:
        label["side_effect_flag"] = True
        label["reason"] = f"Keyword safety net found: {', '.join(found)}. LLM said: {label['reason']}"
    
    if label["side_effect_flag"]:
        label["topic"] = "side_effect"
    return label

# ---------------------------------------------------------------------------
# 2. Ask the LLM about one batch of comments
# ---------------------------------------------------------------------------
def classify_batch(client, system_prompt, batch):
    """batch: list of rows (comment_id, comment_text, product_name). Returns {comment_id: label}."""
    lines = [
        f'<comment id="{cid}" product="{product or "unknown"}">{text}</comment>'
        for cid, text, product in batch
    ]
    response = client.models.generate_content(
        model=MODEL,
        contents="\n".join(lines),
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",  # answer must be JSON...
            response_json_schema=ANSWER_SCHEMA,      # ...in exactly this shape
        ),
    )
    answer = json.loads(response.text)  # JSON text -> Python dict
    return {label["comment_id"]: label for label in answer["labels"]}

def classify_with_retry(client, system_prompt, batch, attempts=4):
    """Google sometimes answers 503 "high demand". Wait and try again a few times."""
    for attempt in range(1, attempts + 1):
        try:
            return classify_batch(client, system_prompt, batch)
        except errors.ServerError:
            if attempt == attempts:
                raise                      # still failing after 4 tries: give up
            wait = 30 * attempt            # 30s, 60s, 90s: wait longer each time
            print(f"  Server busy, retrying in {wait} seconds...")
            time.sleep(wait)

# ---------------------------------------------------------------------------
# 3. Analyse only comments that are new or changed
# ---------------------------------------------------------------------------
def create_analysis_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS comment_analysis (
            comment_id       TEXT PRIMARY KEY REFERENCES comments(comment_id),
            topic            TEXT,
            sentiment        TEXT,
            side_effect_flag INTEGER,   -- 1 = true, 0 = false
            reason           TEXT,
            analysed_text    TEXT,      -- the text the LLM saw, to detect edits later
            model            TEXT
        )
            """)


def save_label(conn, comment_id, label, text):
    conn.execute(
        "INSERT OR REPLACE INTO comment_analysis VALUES (?, ?, ?, ?, ?, ?, ?)",
        (comment_id, label["topic"], label["sentiment"], int(label["side_effect_flag"]),
         label["reason"], text, MODEL),
    )




def analyse_comments(conn):
    create_analysis_table(conn)

    # New comment  -> no row in comment_analysis yet.
    # Changed one  -> its text is different from the text the LLM saw last time.
    todo = conn.execute("""
        SELECT c.comment_id, c.comment_text, p.product_name
        FROM comments c
        LEFT JOIN comment_analysis a ON a.comment_id = c.comment_id
        LEFT JOIN posts po ON po.post_id = c.post_id
        LEFT JOIN campaigns ca ON ca.campaign_id = po.campaign_id
        LEFT JOIN products p ON p.product_id = ca.product_id
        WHERE a.comment_id IS NULL
           OR a.analysed_text IS NOT c.comment_text
    """).fetchall()
    print(f"  Comments to analyse (new or changed): {len(todo)}")

    # Comments without text: nothing to analyse, so no LLM call.
    for cid, text, _ in [row for row in todo if row[1] is None]:
        save_label(conn, cid, {"topic": "other", "sentiment": "neutral",
                               "side_effect_flag": False, "reason": "Comment has no text."}, None)
    todo = [row for row in todo if row[1] is not None]
    if not todo:
        conn.commit()
        return

    client = genai.Client()  # reads GEMINI_API_KEY from the environment
    system_prompt = PROMPT_FILE.read_text(encoding="utf-8")

    for start in range(0, len(todo), BATCH_SIZE):
        batch = todo[start:start + BATCH_SIZE]
        try:
            labels = classify_with_retry(client, system_prompt, batch)
        except errors.ClientError as e:
            if e.code == 429:  # free-tier limit reached
                print("  LLM limit reached. Finished work is saved; run the pipeline again later to continue.")
                break
            raise
        except json.JSONDecodeError:
            labels = {}  # broken answer: every comment in this batch gets flagged below
        for cid, text, _ in batch:
            # If the LLM skipped a comment, flag it so a human looks at it (safe default).
            label = labels.get(cid) or {"topic": "side_effect", "sentiment": "neutral",
                                        "side_effect_flag": True,
                                        "reason": "No LLM answer; flagged for review to be safe."}
            save_label(conn, cid, apply_safety_net(text, label), text)
        conn.commit()  # save after every batch, so a crash doesn't lose finished work
        print(f"  analysed {min(start + BATCH_SIZE, len(todo))}/{len(todo)}")
        time.sleep(SECONDS_BETWEEN_CALLS)


#Export the results to CSV for easy review in Excel or Google Sheets
def export_csv(conn, path="output/classified_comments.csv"):
    df = pd.read_sql("""
        SELECT comment_id, topic, sentiment, side_effect_flag, reason
        FROM comment_analysis ORDER BY comment_id
    """, conn)
    df["side_effect_flag"] = df["side_effect_flag"].map({1: "true", 0: "false"})
    Path(path).parent.mkdir(exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8")
    print(f"  Exported {len(df)} rows to {path}")