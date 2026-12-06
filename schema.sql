PRAGMA foreign_keys = ON;



CREATE TABLE IF NOT EXISTS products (
    product_id        TEXT PRIMARY KEY,
    product_name      TEXT NOT NULL,
    category          TEXT,
    form              TEXT,
    active_ingredient TEXT,
    launch_date       TEXT , 
    ingredient_name TEXT
);

CREATE TABLE IF NOT EXISTS campaigns (
    campaign_id   TEXT PRIMARY KEY,
    product_id    TEXT NOT NULL REFERENCES products(product_id),
    campaign_name TEXT,
    start_date    TEXT,
    end_date      TEXT,
    budget_eur    REAL,
    target_age    TEXT
);

CREATE TABLE IF NOT EXISTS posts (
    post_id      TEXT PRIMARY KEY,
    campaign_id  TEXT NOT NULL REFERENCES campaigns(campaign_id),
    platform     TEXT,
    published_at TEXT,
    impressions  INTEGER,
    likes        INTEGER
);

CREATE TABLE IF NOT EXISTS comments (
    comment_id    TEXT PRIMARY KEY,
    post_id       TEXT,
    author_handle TEXT,
    comment_text  TEXT,
    created_at    TEXT,
    edited_at     TEXT,
    likes         INTEGER
);

CREATE TABLE IF NOT EXISTS fda_side_effects (
    product_id   TEXT REFERENCES products(product_id),
    reaction     TEXT,
    report_count INTEGER,
    PRIMARY KEY (product_id, reaction)
);