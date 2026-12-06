import sqlite3

import pandas as pd
import streamlit as st

DB_FILE = "insights.db"

def query(sql):
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql(sql, conn)
    conn.close()
    return df


st.set_page_config(page_title="Campaign Comment Insights", layout="wide")
st.title("Campaign Comment Insights")
st.caption("Halvoria Pharma: Calmeryn Night, Gastrelle, Dermolyx")

# 1. Sentiment per campaign 
st.header("Sentiment per campaign")
sentiment = query("""
    SELECT ca.campaign_name AS campaign, p.product_name AS product,
           SUM(a.sentiment = 'positive') AS positive,
           SUM(a.sentiment = 'neutral')  AS neutral,
           SUM(a.sentiment = 'negative') AS negative
    FROM comment_analysis a
    JOIN comments c   ON c.comment_id = a.comment_id
    JOIN posts po     ON po.post_id = c.post_id
    JOIN campaigns ca ON ca.campaign_id = po.campaign_id
    JOIN products p   ON p.product_id = ca.product_id
    WHERE a.topic != 'spam'
    GROUP BY ca.campaign_id ORDER BY ca.campaign_id
""")
st.bar_chart(sentiment, x="campaign", y=["positive", "neutral", "negative"])
st.dataframe(sentiment, hide_index=True)


# 2. Side-effect comments per product next to openFDA
st.header("Side-effect comments per product vs. openFDA")
side_effects = query("""
    SELECT p.product_name AS product, p.ingredient_name AS ingredient,
           (SELECT COUNT(*) FROM comment_analysis a
              JOIN comments c   ON c.comment_id = a.comment_id
              JOIN posts po     ON po.post_id = c.post_id
              JOIN campaigns ca ON ca.campaign_id = po.campaign_id
             WHERE ca.product_id = p.product_id AND a.side_effect_flag = 1) AS flagged_comments,
           (SELECT GROUP_CONCAT(reaction || ' (' || report_count || ')', ', ')
              FROM (SELECT * FROM fda_side_effects f
                     WHERE f.product_id = p.product_id
                     ORDER BY report_count DESC LIMIT 5)) AS top_openfda_reactions
    FROM products p ORDER BY p.product_id
""")
st.dataframe(side_effects, hide_index=True)

# 3. Needs human review. LEFT JOIN keeps comments whose post is missing.
review = query("""
    SELECT c.comment_id, c.comment_text, a.reason, c.post_id,
           COALESCE(ca.campaign_name, 'unknown') AS campaign,
           COALESCE(p.product_name, 'unknown')   AS product
    FROM comment_analysis a
    JOIN comments c        ON c.comment_id = a.comment_id
    LEFT JOIN posts po     ON po.post_id = c.post_id
    LEFT JOIN campaigns ca ON ca.campaign_id = po.campaign_id
    LEFT JOIN products p   ON p.product_id = ca.product_id
    WHERE a.side_effect_flag = 1
    ORDER BY product, campaign, c.created_at
""")
st.header(f"Needs human review ({len(review)})")
product = st.selectbox("Filter by product", ["All"] + sorted(review["product"].unique()))
if product != "All":
    review = review[review["product"] == product]
st.dataframe(review, hide_index=True, width="stretch")