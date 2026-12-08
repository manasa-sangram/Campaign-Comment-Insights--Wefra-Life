##  Case Study :Campaign Comment Insights

A small, re-runnable pipeline that turns messy social-media comment exports for Halvoria Pharma (Calmeryn Night, Gastrelle, Dermolyx) (fictional )into a clean SQLite database, uses an LLM to analyse every comment, flags possible side effects for human review, and shows the results on a simple web page.

## Table of contents
1. Setup
2. How to run
3. Project structure
4. Database design
5. Data cleaning decisions
6. openFDA enrichment
7. LLM analysis
8. Report
9. New deliveries
10. What I would do next
11. AI usage

## Setup
```
git clone <your-repo-url>
cd <your-repo-folder>
pip install -r requirements.txt
```

The LLM is Google Gemini (free tier). Create a free key at aistudio.google.com and set it in the terminal. Never put the key in code or commit it.

```
$env:GEMINI_API_KEY="your-key"      # PowerShell (Windows)
export GEMINI_API_KEY="your-key"    # macOS / Linux
```

## How to run
Process one delivery folder:
```
python main1.py data/delivery_1
python main1.py data/delivery_2
```
Each run cleans the delivery, saves it to insights.db, fetches openFDA data, analyses new or changed comments with the LLM, and writes output/classified_comments.csv. It works for any future delivery folder with the same file format. Files that are missing from a delivery (delivery 2 has no products.csv) are skipped.

Start the report page:
```
streamlit run dashboard.py
```


## Project structure

```text
├── data/                  # raw exports (never edited)
├── prompts/               # LLM prompt file
├── output/                # classified_comments.csv
├── schema.sql             # database tables
├── main1.py               # the pipeline
├── insights.db            # SQLite database
├── explore.ipynb          # data exploration
├── README.md
└── AI_LOG.md
```

## Database Design

```mermaid
erDiagram
    products ||--o{ campaigns : "has"
    campaigns ||--o{ posts : "has"
    posts |o--o{ comments : "has (may be missing)"
    products ||--o{ fda_side_effects : "openFDA reactions"
    comments ||--|| comment_analysis : "LLM result"

    products {
        TEXT product_id PK
        TEXT product_name
        TEXT category
        TEXT form
        TEXT active_ingredient
        TEXT ingredient_name
        TEXT launch_date
    }
    campaigns {
        TEXT campaign_id PK
        TEXT product_id FK
        TEXT campaign_name
        TEXT start_date
        TEXT end_date
        REAL budget_eur
        TEXT target_age
    }
    posts {
        TEXT post_id PK
        TEXT campaign_id FK
        TEXT platform
        TEXT published_at
        INTEGER impressions
        INTEGER likes
    }
    comments {
        TEXT comment_id PK
        TEXT post_id
        TEXT author_handle
        TEXT comment_text
        TEXT created_at
        TEXT edited_at
        INTEGER likes
    }
fda_side_effects {
        TEXT product_id PK
        TEXT reaction PK
        INTEGER report_count
    }
    comment_analysis {
        TEXT comment_id PK
        TEXT topic
        TEXT sentiment
        INTEGER side_effect_flag
        TEXT reason
        TEXT analysed_text
        TEXT model
    }
```


The data is linked comment → post → campaign → product. Every table has a primary key, which also prevents duplicates when the pipeline runs again. comments.post_id deliberately has no foreign key. 

## Data cleaning decisions

I created the tables in SQLite first, then explored every CSV in a notebook (explore.ipynb) to find the problems before writing any cleaning code. The raw export files are never changed. All cleaning happens in code, so every new delivery gets cleaned the same way.

### Table 1: `products`

| Found | What I did | Why |
| :--- | :--- | :--- |
| `active_ingredient` mixes the name with a dose, a salt form, and different capitals (`Diphenhydramine HCl 50 mg`, `Calcium Carbonate 680mg`, `hydrocortisone 1%`) | Kept the original column and added `ingredient_name` with only the clean, lowercase name (`diphenhydramine`, `calcium carbonate`, `hydrocortisone`) | openFDA searches by ingredient name, so a dose or "HCl" would break the search. I keep the original because I never throw away source data. |


### Table 2: `campaigns`

| Found | What I did | Why |
| :--- | :--- | :--- |
| Campaign `C05` appears twice (exact copy) | Dropped the duplicate | `campaign_id` is the primary key and must be unique |
| `C07` has product ID `P1` instead of `P01` | Changed it to `P01` | Otherwise the campaign would not link to any product |
| `C02` start date is in German format (`01.12.2025`) | Converted all dates to `YYYY-MM-DD` | One format means dates sort and compare correctly |
| `C04` budget is `25.000`, a German thousands separator | Removed the dot before converting to a number, so it becomes `25000` | Read as-is, it would become 25 euros. This is safe here because budgets in this data have no cents. |

### Table 3: `posts`

| Found | What I did | Why |
| :--- | :--- | :--- |
| Platform written in many ways (`Facebook`, `facebook`, `FB`, `Insta`, `IG`, `youtube`, `YT`, `tiktok`) | Lowercased everything and mapped it to 4 names: `Facebook`, `Instagram`, `TikTok`, `YouTube`. An unknown platform keeps its original name and prints a warning. | Grouping by platform needs one spelling. Lowercasing first also catches new variants in future exports. |
| Post `PO0011` appears twice | Dropped the duplicate | Primary key |
| Impressions with a German thousands separator (`86.073`, `209.190`) | Removed the dot, so it becomes `86073` | Impressions are whole numbers, so a dot can never be a real decimal here |
| 2 posts have no impressions (`PO0023`, `PO0058`) | Kept them as empty (`NULL`), not `0` | Missing is not the same as zero. `PO0023` has 5,515 likes, so 0 impressions would be a false fact. |


### Table 4: `comments`

| Found | What I did | Why |
| :--- | :--- | :--- |
| 3,105 rows but only 3,030 unique IDs: 75 exact duplicate rows | Kept one row per `comment_id` | No double counting, and the primary key must be unique |
| `created_at` uses 5 date formats: `2026-05-25 20:33:00`, ISO `2026-01-04T18:49:00Z`, German `17.08.2026 08:44`, US `12/31/2025 02:16 PM`, and Unix seconds `1772068860` | Tried each format with `pd.to_datetime(..., errors="coerce")`, combined the results with `fillna`, checked that no value was left unparsed, and saved everything as `YYYY-MM-DD HH:MM:SS` | One format for sorting and filtering. I treat the slash format as US (month first) because it uses AM/PM and values like `12/31` can only be month/day. |
| Broken umlauts and emojis (`fÃ¼r` instead of `für`) | Repaired them by reversing the wrong encoding (`encode("latin-1").decode("utf-8")`). Text that was already correct is left unchanged. | The LLM and the keyword check must read real words |
| HTML codes in the text (`&amp;`, `&lt;3`) | Turned them back into characters with `html.unescape` | Same reason |
| Extra spaces and line breaks around the text | Stripped them | Clean display and comparison |
| 42 comments with no text (empty, only spaces, or `NULL`) | Kept the row, set the text to empty (`NULL`), and the LLM skips them | The comment exists, but there is nothing to analyse |
| Spam (for example `"check my profile for cheap meds without prescription"`, 45 times) | Kept it. The LLM labels it `spam`. | `spam` is one of the topics in the brief. Deleting it would also hide it from the client. |




#### Comments that point to posts that don't exist

25 comments in delivery 1 point to posts that are not in the export (IDs like `PO9xxx`, probably deleted or missing posts). I kept them, because several of them describe possible side effects (for example `CM000276`) and the brief says no side effect may be missed. Deleting them would hide exactly the comments a safety reviewer needs to see. That is why `comments.post_id` has no foreign key. These comments are still analysed by the LLM and appear in the review list with campaign and product shown as `"unknown"`. With more time, I would ask the client for the missing posts.


## Connection to the OpenFDA API
  1. Understood the search and the count queries in the API
  2. Understood the different API endpoints that are present
  3. Created a new table in schema.sql called as fda_side_effects which fetched the product , reaction and report count

## Analysing with an LLM 
1. Created a gemini API key
2. Used the model - gemini 3.5 flash-lite
3. Prompt: in its own file, prompts/classify_comments.md. It describes the three (fictional) products, the six topics, and the side-effect rule, with English and German examples.
4. Collected a list of SYMPTOM_WORDS in both English and German and created a function called as apply_safety_net() which turned the side effect flag if it contained any symptom words
5. Made sure the comments were being processed in a batch size of 200
6. Added a function create_analysis_table() in order to analyze the data/delivery_2 ( new and changed comments) and skip the duplicates
7. Added a function called as analyze_comments() to analyze the batch of comments
8. Created a function to export all the results to a output/classified_comments.csv so that it becomes easier to read the comment analysis
9. Errors: a 503 "high demand" error is retried with increasing waits (30, 60, 90 seconds). If the daily limit is reached, the run stops, and the next run continues where it left off. Results are saved after every batch.


### How I make sure no side effect is missed
The brief says a false alarm is fine, but a missed side effect is not. So there are several layers:

1. The prompt tells the model to flag anything that might be a side effect, even if it's vague, a question, about someone else, or in a mostly positive comment. When in doubt, flag it.

2. Keyword safety net: after the LLM answers, the code checks every comment for symptom words in German and English (for example schwindel, kopfschmerz, brennt, rash, dizzy). A match switches the flag on. The net can only add flags, never remove them. It matches the start of a word, so "Sodbrennen" (heartburn, the condition Gastrelle treats) does not count as "brennt".
3.  Safe defaults: if the LLM skips a comment or returns broken JSON, the comment is flagged for human review.
Topic rule: every flagged comment gets topic side_effect, as the brief requires.


## Report
streamlit run dashboard.py shows:

1. Sentiment per campaign as a bar chart and table (spam left out),
2. Side-effect comments per product next to the top openFDA reactions for its ingredient,
3. Needs human review: every flagged comment with its text, the reason, and its post, campaign and product, with a product filter. Comments whose post is missing are included and shown as "unknown".


## New deliveries
Running python main.py data/delivery_2 uses the same pipeline:

1. No duplicates: every table has a primary key, and rows are saved with INSERT OR REPLACE. A record that already exists is updated, not added again. Delivery 2 had 70 comments we already had. After both runs there are 3,464 unique comments.
2. Only new or changed comments go to the LLM: comment_analysis stores the exact text the LLM saw (analysed_text). A comment is sent again only if it has no analysis yet or its text is different now (an edited comment). For delivery 2, that was 464 of 3,464 comments. Example: CM002433 was edited to add "Dermolyx hat auf der Haut höllisch gebrannt", a new side effect, so it was re-analysed.


## What I would do next
1. Ask the client for the posts that are missing from the export.
2. Compare the LLM's labels with labelled_sample.csv to measure how often it agrees (bonus A).
3. Put the cleaning rules (platform map, date formats) in a config file, so new spellings can be added without changing code.
4. Log every run (date, delivery, rows added and updated, LLM calls) in a table.
5. Add automated tests for the cleaning functions.
6. Run the pipeline automatically when a new delivery folder appears (bonus B).
7. Let reviewers mark a flagged comment as "reviewed" in the report.

  AI usage
See AI_LOG.md.

