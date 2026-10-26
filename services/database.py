"""SQLite persistence layer. SQL values always use bound parameters."""
import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get('LOSTLINK_DB_PATH', str(BASE_DIR / 'data' / 'lostlink.db')))
STATUSES = ('待認領', '已認領')


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with connect() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL,
            found_location TEXT NOT NULL,
            found_date TEXT NOT NULL,
            storage_location TEXT NOT NULL,
            photo_filename TEXT,
            status TEXT NOT NULL DEFAULT '待認領'
                CHECK(status IN ('待認領','已認領')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_items_status ON items(status)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_items_category ON items(category)')


def add_item(name, description, category, found_location, found_date, storage_location, photo_filename):
    with connect() as conn:
        cur = conn.execute('''INSERT INTO items
            (name, description, category, found_location, found_date, storage_location, photo_filename)
            VALUES (?, ?, ?, ?, ?, ?, ?)''',
            (name, description, category, found_location, found_date, storage_location, photo_filename))
        return cur.lastrowid


def search_items(keyword='', category='全部', status='待認領', found_location=''):
    sql = 'SELECT * FROM items WHERE 1=1'
    params = []
    if keyword.strip():
        sql += ' AND (name LIKE ? OR description LIKE ? OR found_location LIKE ? OR storage_location LIKE ?)'
        term = f'%{keyword.strip()}%'
        params.extend([term] * 4)
    if category != '全部':
        sql += ' AND category = ?'
        params.append(category)
    if status != '全部':
        sql += ' AND status = ?'
        params.append(status)
    if found_location.strip():
        sql += ' AND found_location LIKE ?'
        params.append(f'%{found_location.strip()}%')
    sql += ' ORDER BY created_at DESC, id DESC'
    with connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def get_item(item_id):
    with connect() as conn:
        row = conn.execute('SELECT * FROM items WHERE id = ?', (item_id,)).fetchone()
        return dict(row) if row else None


def update_status(item_id, status):
    if status not in STATUSES:
        raise ValueError('Invalid item status')
    with connect() as conn:
        cur = conn.execute('UPDATE items SET status = ? WHERE id = ?', (status, item_id))
        return cur.rowcount > 0
