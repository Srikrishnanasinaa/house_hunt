import sqlite3

from flask import current_app, g

# Version 1 tables (as ported from the Java project). New columns are added by migrate().
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, email TEXT, password TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS properties (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT, price REAL NOT NULL,
    location TEXT NOT NULL, image_url TEXT, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS favorites (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, property_id));
CREATE TABLE IF NOT EXISTS inquiries (
    id INTEGER PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_properties_user ON properties(user_id);
CREATE INDEX IF NOT EXISTS idx_properties_price ON properties(price);
CREATE INDEX IF NOT EXISTS idx_inquiries_property ON inquiries(property_id);
"""

NEW_COLUMNS = {  # added to existing databases so older installs keep working
    "bedrooms": "INTEGER",
    "bathrooms": "INTEGER",
    "area_sqft": "INTEGER",
    "property_type": "TEXT NOT NULL DEFAULT 'apartment'",
    "listing_type": "TEXT NOT NULL DEFAULT 'sale'",
    "views": "INTEGER NOT NULL DEFAULT 0",
    "created_at": "TEXT",
    "status": "TEXT NOT NULL DEFAULT 'available'",
}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def migrate(db):
    have = {row["name"] for row in db.execute("PRAGMA table_info(properties)")}
    for column, ddl in NEW_COLUMNS.items():
        if column not in have:
            db.execute(f"ALTER TABLE properties ADD COLUMN {column} {ddl}")
    db.execute("CREATE INDEX IF NOT EXISTS idx_properties_filters ON properties(listing_type, property_type)")
    db.commit()


def init_app(app):
    @app.teardown_appcontext
    def close(_=None):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    with app.app_context():
        db = get_db()
        db.executescript(SCHEMA)
        migrate(db)
