"""SQLite storage: one file in the data volume, one connection per thread."""
import json
import os
import sqlite3
import threading

DATA_DIR = os.environ.get('DATA_DIR', '/data')
DB_PATH = os.path.join(DATA_DIR, 'jobs.db')
_local = threading.local()

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resumes (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  filename TEXT NOT NULL DEFAULT '',
  text TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '',
  created TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY,
  uid TEXT NOT NULL UNIQUE,              -- source:external id
  fingerprint TEXT NOT NULL,             -- company|title, to drop the same job seen on two boards
  source TEXT NOT NULL,
  title TEXT NOT NULL,
  company TEXT NOT NULL DEFAULT '',
  location TEXT NOT NULL DEFAULT '',
  remote INTEGER,                        -- 1 / 0 / NULL when the board does not say
  url TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  salary TEXT NOT NULL DEFAULT '',
  salary_min REAL,
  salary_max REAL,
  posted TEXT,                           -- ISO date when known
  tags TEXT NOT NULL DEFAULT '[]',
  fetched TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
  stage TEXT NOT NULL DEFAULT 'new',     -- new | filtered | scored | error
  filter_reason TEXT NOT NULL DEFAULT '',
  score INTEGER,
  reason TEXT NOT NULL DEFAULT '',
  checks TEXT NOT NULL DEFAULT '[]',     -- must-haves: [{"req": ..., "status": met|partial|missing}]
  resume_id INTEGER,
  contact_email TEXT NOT NULL DEFAULT '',
  draft_subject TEXT NOT NULL DEFAULT '',
  draft_email TEXT NOT NULL DEFAULT '',
  draft_letter TEXT NOT NULL DEFAULT '',
  drafted TEXT,
  user_status TEXT NOT NULL DEFAULT '',  -- '' | saved | applied | dismissed
  notified INTEGER NOT NULL DEFAULT 0,
  error TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS jobs_stage ON jobs(stage);
CREATE INDEX IF NOT EXISTS jobs_fp ON jobs(fingerprint);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY,
  started TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
  finished TEXT,
  trigger TEXT NOT NULL DEFAULT 'schedule',
  status TEXT NOT NULL DEFAULT 'running', -- running | ok | error
  counts TEXT NOT NULL DEFAULT '{}',
  log TEXT NOT NULL DEFAULT ''
);
"""


def conn() -> sqlite3.Connection:
    c = getattr(_local, 'c', None)
    if c is None:
        os.makedirs(DATA_DIR, exist_ok=True)
        c = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA journal_mode=WAL')
        _local.c = c
    return c


# columns added after the first release: (table, column, definition)
MIGRATIONS = [
    ('jobs', 'tailored_text', "TEXT NOT NULL DEFAULT ''"),     # the resume tailored to this job (light markup, see app/export.py)
    ('jobs', 'tailor_notes', "TEXT NOT NULL DEFAULT '{}'"),    # {"changes": [...], "gaps": [...]}
    ('jobs', 'tailored', 'TEXT'),                              # when it was written
]


def init():
    conn().executescript(SCHEMA)
    for table, col, definition in MIGRATIONS:
        if col not in {r['name'] for r in rows(f'PRAGMA table_info({table})')}:
            run(f'ALTER TABLE {table} ADD COLUMN {col} {definition}')
    # runs left "running" by a crash or restart
    run("UPDATE runs SET status='error', finished=datetime('now', 'localtime'), log=log || '\nstopped: the app restarted' WHERE status='running'")


def rows(sql, args=()):
    return conn().execute(sql, args).fetchall()


def one(sql, args=()):
    return conn().execute(sql, args).fetchone()


def run(sql, args=()):
    c = conn()
    cur = c.execute(sql, args)
    c.commit()
    return cur


def kv_get(key, default=None):
    r = one('SELECT value FROM kv WHERE key=?', (key,))
    return json.loads(r['value']) if r else default


def kv_set(key, value):
    run('INSERT INTO kv(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (key, json.dumps(value)))
