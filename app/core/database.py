import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from .config import settings

SCHEMA = '''
CREATE TABLE IF NOT EXISTS batches (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued',
 created_at TEXT NOT NULL, completed_at TEXT, output_directory TEXT
);
CREATE TABLE IF NOT EXISTS items (
 id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
 position INTEGER NOT NULL, query TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued',
 progress REAL NOT NULL DEFAULT 0, source TEXT, output_path TEXT, error TEXT,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_batch ON items(batch_id, position);
CREATE TABLE IF NOT EXISTS activity_logs (
 id TEXT PRIMARY KEY, created_at TEXT NOT NULL, level TEXT NOT NULL,
 category TEXT NOT NULL, message TEXT NOT NULL, detail TEXT,
 batch_id TEXT, item_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_logs_created ON activity_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_logs_level ON activity_logs(level, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_logs_batch ON activity_logs(batch_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_logs_item ON activity_logs(item_id, created_at DESC);
'''

def now() -> str: return datetime.now(timezone.utc).isoformat()
def new_id() -> str: return uuid.uuid4().hex

@contextmanager
def connect():
    connection = sqlite3.connect(settings.database_path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys=ON')
    connection.execute('PRAGMA journal_mode=WAL')
    try:
        yield connection; connection.commit()
    except Exception:
        connection.rollback(); raise
    finally: connection.close()

def init_db() -> None:
    with connect() as db:
        db.executescript(SCHEMA)
        item_columns = {row['name'] for row in db.execute('PRAGMA table_info(items)')}
        if 'created_at' not in item_columns:
            db.execute('ALTER TABLE items ADD COLUMN created_at TEXT')
            db.execute('UPDATE items SET created_at=updated_at WHERE created_at IS NULL')
        batch_columns = {row['name'] for row in db.execute('PRAGMA table_info(batches)')}
        if 'output_directory' not in batch_columns:
            db.execute('ALTER TABLE batches ADD COLUMN output_directory TEXT')
        db.execute("UPDATE items SET status='queued', progress=0, error=NULL WHERE status='downloading'")
        db.execute("UPDATE batches SET status='queued' WHERE status='downloading'")
        db.execute("""
            UPDATE batches 
            SET status = 'completed', completed_at = ? 
            WHERE status != 'completed' 
              AND id NOT IN (
                  SELECT DISTINCT batch_id 
                  FROM items 
                  WHERE status IN ('queued', 'downloading')
              )
        """, (now(),))
