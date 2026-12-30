"""SQLite repository with integer-money ledger, referential integrity and atomic writes."""
from __future__ import annotations
import sqlite3
from pathlib import Path
from contextlib import contextmanager
import os

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    holder TEXT NOT NULL,
    currency TEXT NOT NULL CHECK(currency IN ('USD','LBP')),
    opening_minor INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS cards (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    frozen INTEGER NOT NULL CHECK(frozen IN (0,1))
);
CREATE TABLE IF NOT EXISTS transactions (
    id TEXT PRIMARY KEY,
    request_id TEXT UNIQUE NOT NULL,
    request_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('card','transfer','income')),
    merchant TEXT NOT NULL,
    currency TEXT NOT NULL CHECK(currency IN ('USD','LBP')),
    amount_minor INTEGER NOT NULL CHECK(amount_minor>0),
    source_id TEXT NOT NULL REFERENCES accounts(id),
    destination_id TEXT NOT NULL REFERENCES accounts(id),
    category TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Completed','Pending','Rejected')),
    probability REAL NOT NULL CHECK(probability>=0 AND probability<=1),
    risk INTEGER NOT NULL CHECK(risk>=0 AND risk<=100),
    flagged INTEGER NOT NULL CHECK(flagged IN (0,1)),
    model_version TEXT NOT NULL,
    explanation TEXT NOT NULL,
    input_json TEXT NOT NULL,
    reviewed_at TEXT
);
CREATE TABLE IF NOT EXISTS ledger_entries (
    id INTEGER PRIMARY KEY,
    transaction_id TEXT NOT NULL REFERENCES transactions(id),
    account_id TEXT NOT NULL REFERENCES accounts(id),
    change_minor INTEGER NOT NULL CHECK(change_minor<>0),
    UNIQUE(transaction_id,account_id)
);
CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT NOT NULL,
    details TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY, value INTEGER NOT NULL
);
INSERT OR IGNORE INTO metadata(key,value) VALUES ('revision',0);
CREATE INDEX IF NOT EXISTS idx_transactions_status_date ON transactions(status,created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ledger_account ON ledger_entries(account_id);
CREATE TRIGGER IF NOT EXISTS enforce_ledger_currency
BEFORE INSERT ON ledger_entries
WHEN (SELECT currency FROM accounts WHERE id=NEW.account_id)
     != (SELECT currency FROM transactions WHERE id=NEW.transaction_id)
BEGIN SELECT RAISE(ABORT,'Currency mismatch'); END;
"""

class Database:
    def __init__(self,path: str|Path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connection() as con:
            con.executescript(SCHEMA)

    @contextmanager
    def connection(self):
        con=sqlite3.connect(self.path,isolation_level=None,timeout=15)
        con.row_factory=sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA busy_timeout=15000")
        try: yield con
        finally: con.close()

    @contextmanager
    def transaction(self,write=False):
        with self.connection() as con:
            con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield con
                con.commit()
            except Exception:
                con.rollback()
                raise

def balance(con,account_id):
    row=con.execute("""SELECT a.opening_minor+COALESCE(SUM(l.change_minor),0) AS balance
        FROM accounts a LEFT JOIN ledger_entries l ON l.account_id=a.id
        WHERE a.id=? GROUP BY a.id""",(account_id,)).fetchone()
    if row is None:raise ValueError("Account not found")
    return row["balance"]

def bump_revision(con):
    con.execute("UPDATE metadata SET value=value+1 WHERE key='revision'")

def default_db_path():
    return Path(os.getenv("CEDRA_DB",Path(__file__).resolve().parents[1]/"data"/"cedra.sqlite3"))
