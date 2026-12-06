# AI Log

<!-- Edit this so it is in your own words and only says what really happened. -->

## AI tools I used

- **Claude** (Anthropic), as a tutor and pair programmer. I explored and cleaned the data myself in `explore.ipynb`, with Claude giving small steps, hints and reviews. For the time-critical parts at the end (`analysis.py`, `dashboard.py`), Claude gave me commented code, which I read, ran and adjusted.
- **Google Gemini** (`gemini-2.5-flash`): the LLM inside the pipeline that classifies the comments.

## Things that the AI got wrong and how I noticed

### 1. The LLM invented an ingredient for a fictional product

In my first test call, I asked Gemini whether a dry mouth from Calmeryn is a side effect. It said yes, and added that Calmeryn is "commonly known as doxepin or similar". Calmeryn is fictional, and its ingredient in `products.csv` is diphenhydramine.
**How I noticed:** I compared the answer with my own product data.
**What I changed:** the prompt now describes each product, so the model doesn't have to guess. I also don't let the LLM provide facts. The ingredient data comes from the database and openFDA.

### 2. A suggested schema would have deleted my data

Claude first suggested putting `DROP TABLE IF EXISTS` at the top of `schema.sql`, so I could re-run it easily. But the pipeline runs `schema.sql` on every run, so loading delivery 2 would have deleted delivery 1.
**How I noticed:** this came up when we planned how delivery 2 gets loaded into the same database.
**What I changed:** I used `CREATE TABLE IF NOT EXISTS` instead.

### 3. The keyword safety net flagged heartburn as a side effect

The first version of the symptom word list matched "brenn" (burning) anywhere in a word. So "Sodbrennen weg" ("heartburn gone"), which is the _effect_ Gastrelle should have, was flagged as a side effect.
**How I noticed:** by reading the comments the safety net had flagged.
**What I changed:** the words now only match at the start of a word, so "brennt" still counts, but "Sodbrennen" doesn't. Since false alarms are acceptable, I kept the list broad otherwise.

<!-- Optional extra examples from your own work:
- `str.strip("hcl")` removed the letters h, c and l from both ends ("alcium carbonate") instead of the word "hcl". I noticed by printing the result with .tolist().
- The notebook worked on screen but failed with "Restart & Run All", because cells had been run out of order.
-->

### Keyword safety net flagged "no stomach problems"

While checking `output/classified_comments.csv`, I found a comment the LLM had correctly labelled
"no stomach problems; no side effect", but the keyword safety net still flagged it, because it
contained the word "stomach".

<img width="1207" height="377" alt="image" src="https://github.com/user-attachments/assets/aae85d36-2f22-465e-8e5f-b9424e7a24e6" />

**How I noticed:** I read through the flagged rows and saw a positive comment with
`side_effect_flag = TRUE` where the LLM's own reason said there was no side effect.

**What I changed:** I replaced the broad word "stomach" with specific phrases
("stomach ache", "stomach pain", "upset stomach"). Gastrelle comments often mention
the stomach without describing a problem.

**What I kept:** a keyword list can't understand negation ("no headache"), so a few false alarms remain.
That's acceptable here, because the brief says a false alarm is fine but a missed side effect is not.
