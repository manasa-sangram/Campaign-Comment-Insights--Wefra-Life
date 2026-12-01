PRAGMA foreign_keys = ON;

CREATE TABLE products (
    product_id        TEXT PRIMARY KEY,
    name              TEXT NOT NULL,
    category          TEXT,
    active_ingredient TEXT
);

CREATE TABLE campaigns (
    campaign_id TEXT PRIMARY KEY,
    product_id  TEXT NOT NULL REFERENCES products(product_id),
    name        TEXT,
    platform    TEXT,
    start_date  TEXT,
    end_date    TEXT
);

CREATE TABLE posts (
    post_id     TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL REFERENCES campaigns(campaign_id),
    platform    TEXT,
    posted_at   TEXT,
    text        TEXT
);

CREATE TABLE comments (
    comment_id TEXT PRIMARY KEY,
    post_id    TEXT,
    author     TEXT,
    text       TEXT,
    created_at TEXT,
    edited_at  TEXT
);