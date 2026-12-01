PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS comments;
DROP TABLE IF EXISTS posts;
DROP TABLE IF EXISTS campaigns;
DROP TABLE IF EXISTS products;

CREATE TABLE products (
    product_id        TEXT PRIMARY KEY,
    product_name      TEXT NOT NULL,
    category          TEXT,
    form              TEXT,
    active_ingredient TEXT,
    launch_date       TEXT
);

CREATE TABLE campaigns (
    campaign_id   TEXT PRIMARY KEY,
    product_id    TEXT NOT NULL REFERENCES products(product_id),
    campaign_name TEXT,
    start_date    TEXT,
    end_date      TEXT,
    budget_eur    REAL,
    target_age    TEXT
);

CREATE TABLE posts (
    post_id      TEXT PRIMARY KEY,
    campaign_id  TEXT NOT NULL REFERENCES campaigns(campaign_id),
    platform     TEXT,
    published_at TEXT,
    impressions  INTEGER,
    likes        INTEGER
);

CREATE TABLE comments (
    comment_id    TEXT PRIMARY KEY,
    post_id       TEXT,
    author_handle TEXT,
    comment_text  TEXT,
    created_at    TEXT,
    edited_at     TEXT,
    likes         INTEGER
);