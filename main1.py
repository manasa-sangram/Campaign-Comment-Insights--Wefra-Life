import sqlite3
import sys
from pathlib import Path
import html
import pandas as pd
import requests
from analysis import analyse_comments, export_csv

DB_FILE = "insights.db"


def save(conn, table, df):
    """Write a DataFrame into a table. If the ID already exists, the row is
    replaced instead of duplicated, so running the pipeline again is safe."""
    df = df.astype(object).where(df.notna(), None)   # NaN -> None (NULL in SQLite)
    columns = ", ".join(df.columns)
    placeholders = ", ".join("?" for _ in df.columns)
    conn.executemany(
        f"INSERT OR REPLACE INTO {table} ({columns}) VALUES ({placeholders})",
        df.values.tolist(),
    )
    print(f"  {table}: {len(df)} rows saved")


def clean_products(folder):
    path = folder / "products.csv"
    if not path.exists():          # delivery_2 has no products.csv
        return None
    products = pd.read_csv(path, dtype=str)

    products["ingredient_name"] = products["active_ingredient"].str.lower()
    products["ingredient_name"] = products["ingredient_name"].str.replace(r"\d.*", "", regex=True)
    products["ingredient_name"] = products["ingredient_name"].str.replace("hcl", "", regex=True)

    return products

def clean_campaigns(folder):
    path = folder / "campaigns.csv"
    if not path.exists():
        return None
    campaigns = pd.read_csv(path, dtype=str)
    campaigns = campaigns.drop_duplicates(subset="campaign_id", keep="last").copy()

    d1 = pd.to_datetime(campaigns['start_date'], format='%Y-%m-%d' , errors='coerce')
    #print(d1)
    d2 = pd.to_datetime(campaigns["start_date"], format="%d.%m.%Y", errors="coerce")
    #print(d2)
    d3 = pd.to_datetime(campaigns['end_date'], format='%Y-%m-%d')
    #print(d3)

    campaigns["start_date"] = d1.fillna(d2).dt.strftime("%Y-%m-%d")
    campaigns["product_id"] = campaigns["product_id"].replace("P1" , "P01")

    campaigns['budget_eur'] = campaigns['budget_eur'].str.replace("." , "" , regex=False)
    campaigns['budget_eur'] = pd.to_numeric(campaigns['budget_eur'])

    return campaigns


def clean_posts(folder):
    path = folder / "posts.csv"
    if not path.exists():
        return None
    posts = pd.read_csv(path, dtype=str)
    posts = posts.drop_duplicates(subset="post_id", keep="last").copy()

    
    platform_map = {"facebook": "Facebook", "FB": "Facebook", "Insta": "Instagram", "IG" : "Instagram", "YT": "YouTube", "youtube": "YouTube", "Youtube": "YouTube", "tiktok": "TikTok" , "Tiktok": "TikTok"}
    posts["platform"] = posts["platform"].replace(platform_map)
    posts['impressions'] = posts['impressions'].str.replace("." , "" , regex=False)
    posts['impressions'] = pd.to_numeric(posts['impressions'])

    
    return posts

def clean_text(text):
    # 1. Missing (NaN) stays missing
    if pd.isna(text):
        return None

    # 2. Repair broken umlauts and emojis ("fÃ¼r" -> "für")
    try:
        text = text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass  # text was already fine, keep it as it is

    # 3. Turn HTML codes back into characters ("&amp;" -> "&", "&lt;3" -> "<3")
    text = html.unescape(text)

    # 4. Remove spaces and line breaks at both ends
    text = text.strip()

    # Empty after stripping? Then there is no comment text
    return text if text else None

def clean_comments(folder):
    path = folder / "comments.csv"
    if not path.exists():
        return None
    comments = pd.read_csv(path, dtype=str)
    comments = comments.drop_duplicates(subset="comment_id", keep="last").copy()

    col = comments["created_at"]
    f1 = pd.to_datetime(col , format ="%Y-%m-%d %H:%M:%S", errors="coerce")
    f2 = pd.to_datetime(col , format ="%d.%m.%Y %H:%M", errors="coerce")
    f3 =  pd.to_datetime(col , format ="%Y-%m-%dT%H:%M:%SZ", errors="coerce")
    f4= pd.to_datetime(col , format ="%m/%d/%Y %H:%M %p", errors="coerce")
    f5 = pd.to_datetime(pd.to_numeric(col, errors="coerce"), unit="s")
    combined = f1.fillna(f2).fillna(f3).fillna(f4).fillna(f5)
    comments["created_at"] = combined.dt.strftime("%Y-%m-%d %H:%M:%S")
    comments[comments["comment_text"].str.contains("Ã|&amp;|&lt;", regex=True, na=False)]["comment_text"].head()
    comments["comment_text"] = comments["comment_text"].map(clean_text)

    return comments

def fetch_fda(conn):
    products = conn.execute("SELECT product_id, ingredient_name FROM products").fetchall()
    for product_id, ingredient in products:
        params = {
            "search": ingredient,   
            "count": "patient.reaction.reactionmeddrapt.exact",
            "limit": 10,
        }
        response = requests.get("https://api.fda.gov/drug/event.json", params=params, timeout=30)
        results = response.json()["results"]
        for result in results:
            conn.execute(
                "INSERT OR REPLACE INTO fda_side_effects (product_id, reaction, report_count) VALUES (?, ?, ?)",
                (product_id, result["term"], result["count"]),
            )
       
    conn.commit()
    print("  openFDA side effects saved")

    

def main():
    folder = Path(sys.argv[1])        # e.g. data/delivery_1
    print(f"Processing {folder}")

    conn = sqlite3.connect(DB_FILE)
    conn.executescript(Path("schema.sql").read_text(encoding="utf-8"))

    products = clean_products(folder)
    if products is not None:
        save(conn, "products", products)

    campaigns = clean_campaigns(folder)
    if campaigns is not None:
        save(conn, "campaigns", campaigns)

    posts =clean_posts(folder)
    if posts is not None:
        save(conn , "posts" , posts)

    comments = clean_comments(folder)
    if comments is not None:
        save(conn , "comments" , comments)

    fetch_fda(conn)
    analyse_comments(conn)
    export_csv(conn)

    conn.commit()     
    conn.close()





if __name__ == "__main__":
    main()