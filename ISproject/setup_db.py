"""
Algorithmic Trade-Sentinel — Database Setup
Creates crypto_portal.db with trader_accounts and activity_logs tables, and seeds mock users.
"""

import sqlite3
import hashlib
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "crypto_portal.db")

#                  (username,      password,      security_key)
SEED_USERS = [
    ("Mehran",      "alpha123",    "glasses"),
    ("Satoshi",     "bitcoin2009", "bike"),
    ("Vitalik",     "ether456",    "tube"),
    ("CZ_Whale",    "binance789",  "falcon"),
    ("Elon",        "doge2moon",   "rocket"),
    ("TestTrader",  "password123", "sunflower"),
    ("mehran",      "admin123",    "cat"),
]

def sha256_hash(text: str) -> str:
    """Return the SHA-256 hex digest of the given text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def setup_database():
    """Create the database, tables, and seed mock users."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Create Accounts Table
    cur.execute("DROP TABLE IF EXISTS trader_accounts")
    cur.execute("""
        CREATE TABLE trader_accounts (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            username        TEXT    NOT NULL UNIQUE,
            password_hash   TEXT    NOT NULL,
            security_key    TEXT,
            failed_attempts INTEGER DEFAULT 0,
            locked_until    TIMESTAMP,
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Create Activity Logs Table for IDPS Monitoring
    cur.execute("DROP TABLE IF EXISTS activity_logs")
    cur.execute("""
        CREATE TABLE activity_logs (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            username        TEXT,
            activity_type   TEXT,
            status          TEXT,
            ip_address      TEXT,
            timestamp       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    for username, password, sec_key in SEED_USERS:
        cur.execute(
            "INSERT INTO trader_accounts (username, password_hash, security_key) VALUES (?, ?, ?)",
            (username, sha256_hash(password), sha256_hash(sec_key)),
        )

    conn.commit()
    conn.close()
    print(f"[OK] Database created at {DB_PATH}")
    print(f"[OK] Seeded {len(SEED_USERS)} mock trader accounts.")
    print(f"[OK] Activity logging table initialized.")

if __name__ == "__main__":
    setup_database()