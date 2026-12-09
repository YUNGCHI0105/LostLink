"""SQLite persistence layer. SQL values always use bound parameters."""
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get('LOSTLINK_DB_PATH', str(BASE_DIR / 'data' / 'lostlink.db')))
STATUSES = ('待認領', '已認領')
# 台灣沒有日光節約時間，用固定 UTC+8 即可（Windows 不一定有 tz 資料庫）
TAIPEI_TZ = timezone(timedelta(hours=8))
# 物品登記超過這個天數仍未認領，就列為管理員的「待處理案件」
PENDING_DAYS = 365


def now_taipei():
    return datetime.now(TAIPEI_TZ).strftime('%Y-%m-%d %H:%M:%S')


def utc_to_taipei(text):
    """把 SQLite CURRENT_TIMESTAMP（UTC）字串轉成台灣時間字串。"""
    try:
        dt = datetime.strptime(text, '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return text
    return dt.astimezone(TAIPEI_TZ).strftime('%Y-%m-%d %H:%M:%S')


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
            lat REAL,
            lng REAL,
            status TEXT NOT NULL DEFAULT '待認領'
                CHECK(status IN ('待認領','已認領')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )''')
        # 自動檢查舊資料庫是否缺少 lat 與 lng 欄位，若缺少則自動補上
        columns = [row['name'] for row in conn.execute('PRAGMA table_info(items)').fetchall()]
        if 'lat' not in columns:
            conn.execute('ALTER TABLE items ADD COLUMN lat REAL')
        if 'lng' not in columns:
            conn.execute('ALTER TABLE items ADD COLUMN lng REAL')
        # 二手拍欄位：auction_price 為 NULL 代表沒有上架拍賣
        if 'auction_price' not in columns:
            conn.execute('ALTER TABLE items ADD COLUMN auction_price INTEGER')
        if 'auction_listed_at' not in columns:
            conn.execute('ALTER TABLE items ADD COLUMN auction_listed_at TEXT')

        # 買家下單紀錄（同一件商品可有多筆，由管理員決定賣給誰）
        conn.execute('''CREATE TABLE IF NOT EXISTS auction_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL REFERENCES items(id),
            buyer_name TEXT NOT NULL,
            buyer_phone TEXT NOT NULL,
            price INTEGER NOT NULL,
            ordered_at TEXT NOT NULL
        )''')
        # 成交紀錄：物品成交後會從失物招領刪除，這裡保留一份快照供管理員查帳
        conn.execute('''CREATE TABLE IF NOT EXISTS auction_sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL,
            buyer_name TEXT NOT NULL,
            buyer_phone TEXT NOT NULL,
            ordered_at TEXT NOT NULL,
            sold_at TEXT NOT NULL
        )''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_orders_item ON auction_orders(item_id)')

        # 物品照片（一件物品可有多張）；items.photo_filename 保留為第一張（封面）
        conn.execute('''CREATE TABLE IF NOT EXISTS item_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL REFERENCES items(id),
            filename TEXT NOT NULL
        )''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_item_photos_item ON item_photos(item_id)')

        # 討論區：貼文、回覆，以及兩者的附件圖片
        conn.execute('''CREATE TABLE IF NOT EXISTS forum_posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author_name TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS forum_replies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL REFERENCES forum_posts(id),
            author_name TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )''')
        # 每張圖片屬於一篇貼文（post_id）或一則回覆（reply_id），兩者只會有一個有值
        conn.execute('''CREATE TABLE IF NOT EXISTS forum_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER REFERENCES forum_posts(id),
            reply_id INTEGER REFERENCES forum_replies(id),
            filename TEXT NOT NULL
        )''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_replies_post ON forum_replies(post_id)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_photos_post ON forum_photos(post_id)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_photos_reply ON forum_photos(reply_id)')

        conn.execute('CREATE INDEX IF NOT EXISTS idx_items_status ON items(status)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_items_category ON items(category)')


ITEM_MAX_PHOTOS = 5


def add_item(name, description, category, found_location, found_date, storage_location, photo_filenames,
             lat=None, lng=None):
    """photo_filenames 可傳單一檔名或檔名清單，第一張作為封面。"""
    if isinstance(photo_filenames, str):
        photo_filenames = [photo_filenames]
    photo_filenames = list(photo_filenames or [])
    if len(photo_filenames) > ITEM_MAX_PHOTOS:
        raise ValueError(f'最多只能上傳 {ITEM_MAX_PHOTOS} 張照片')
    cover = photo_filenames[0] if photo_filenames else None
    with connect() as conn:
        cur = conn.execute('''INSERT INTO items
            (name, description, category, found_location, found_date, storage_location, photo_filename, lat, lng)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (name, description, category, found_location, found_date, storage_location, cover, lat, lng))
        item_id = cur.lastrowid
        conn.executemany('INSERT INTO item_photos (item_id, filename) VALUES (?, ?)',
                         [(item_id, f) for f in photo_filenames])
        return item_id


def _attach_item_photos(conn, rows):
    """把 sqlite Row 轉成 dict，並在 item['photos'] 放入所有照片檔名。"""
    rows = [dict(r) for r in rows]
    if not rows:
        return rows
    ids = [r['id'] for r in rows]
    marks = ','.join('?' * len(ids))
    photos = {}
    for p in conn.execute(f'SELECT item_id, filename FROM item_photos WHERE item_id IN ({marks}) ORDER BY id', ids):
        photos.setdefault(p['item_id'], []).append(p['filename'])
    for r in rows:
        # 舊資料只有 photo_filename，沒有 item_photos 紀錄
        r['photos'] = photos.get(r['id']) or ([r['photo_filename']] if r.get('photo_filename') else [])
    return rows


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
        return _attach_item_photos(conn, conn.execute(sql, params).fetchall())


def get_item(item_id):
    with connect() as conn:
        row = conn.execute('SELECT * FROM items WHERE id = ?', (item_id,)).fetchone()
        return _attach_item_photos(conn, [row])[0] if row else None


def get_stats():
    """首頁用的統計數字。"""
    with connect() as conn:
        def count(sql, *params):
            return conn.execute(sql, params).fetchone()[0]
        return {
            'unclaimed': count("SELECT COUNT(*) FROM items WHERE status = '待認領'"),
            'claimed': count("SELECT COUNT(*) FROM items WHERE status = '已認領'"),
            'new_this_week': count("SELECT COUNT(*) FROM items WHERE created_at >= datetime('now', '-7 days')"),
            'on_auction': count("SELECT COUNT(*) FROM items WHERE auction_price IS NOT NULL AND status = '待認領'"),
            'sold': count('SELECT COUNT(*) FROM auction_sales'),
            'posts': count('SELECT COUNT(*) FROM forum_posts'),
        }


def update_status(item_id, status):
    if status not in STATUSES:
        raise ValueError('Invalid item status')
    with connect() as conn:
        cur = conn.execute('UPDATE items SET status = ? WHERE id = ?', (status, item_id))
        if status == '已認領':
            # 失主已領回 → 自動從二手拍下架
            _delist(conn, item_id)
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# 二手拍
# ---------------------------------------------------------------------------

def _validate_price(price):
    if isinstance(price, bool) or not isinstance(price, int) or price < 0:
        raise ValueError('價格必須是 0 以上的整數')


def _delist(conn, item_id):
    conn.execute('UPDATE items SET auction_price = NULL, auction_listed_at = NULL WHERE id = ?', (item_id,))
    conn.execute('DELETE FROM auction_orders WHERE item_id = ?', (item_id,))


def list_pending_items():
    """登記超過一年、仍待認領且尚未上架二手拍的物品。"""
    with connect() as conn:
        rows = conn.execute('''SELECT * FROM items
            WHERE status = '待認領' AND auction_price IS NULL
              AND created_at <= datetime('now', ?)
            ORDER BY created_at, id''', (f'-{PENDING_DAYS} days',)).fetchall()
        return _attach_item_photos(conn, rows)


def is_pending(item):
    """單筆物品是否屬於待處理案件（與 list_pending_items 同一套規則）。"""
    if item['status'] != '待認領' or item.get('auction_price') is not None:
        return False
    try:
        created = datetime.strptime(item['created_at'], '%Y-%m-%d %H:%M:%S')
    except (TypeError, ValueError):
        return False
    return datetime.now(timezone.utc).replace(tzinfo=None) - created >= timedelta(days=PENDING_DAYS)


def set_auction(item_id, price):
    """上架二手拍或修改價格。只有待認領的物品可以上架。"""
    _validate_price(price)
    with connect() as conn:
        row = conn.execute('SELECT status, auction_price FROM items WHERE id = ?', (item_id,)).fetchone()
        if not row:
            raise ValueError('找不到這筆案件')
        if row['status'] != '待認領':
            raise ValueError('已認領的物品不能上架拍賣')
        if row['auction_price'] is None:
            conn.execute('UPDATE items SET auction_price = ?, auction_listed_at = ? WHERE id = ?',
                         (price, now_taipei(), item_id))
        else:
            conn.execute('UPDATE items SET auction_price = ? WHERE id = ?', (price, item_id))
        return True


def remove_auction(item_id):
    """管理員手動下架（同時清除這件商品的下單紀錄）。"""
    with connect() as conn:
        _delist(conn, item_id)


def list_auction_items(keyword='', category='全部'):
    sql = ("SELECT i.*, (SELECT COUNT(*) FROM auction_orders o WHERE o.item_id = i.id) AS order_count "
           "FROM items i WHERE i.auction_price IS NOT NULL AND i.status = '待認領'")
    params = []
    if keyword.strip():
        sql += ' AND (i.name LIKE ? OR i.description LIKE ?)'
        term = f'%{keyword.strip()}%'
        params.extend([term] * 2)
    if category != '全部':
        sql += ' AND i.category = ?'
        params.append(category)
    sql += ' ORDER BY i.auction_listed_at DESC, i.id DESC'
    with connect() as conn:
        return _attach_item_photos(conn, conn.execute(sql, params).fetchall())


def add_order(item_id, buyer_name, buyer_phone):
    buyer_name = buyer_name.strip()
    buyer_phone = buyer_phone.strip()
    if not buyer_name or not buyer_phone:
        raise ValueError('請填寫姓名與電話')
    with connect() as conn:
        row = conn.execute('SELECT status, auction_price FROM items WHERE id = ?', (item_id,)).fetchone()
        if not row or row['auction_price'] is None or row['status'] != '待認領':
            raise ValueError('這件商品目前沒有在拍賣中')
        cur = conn.execute('''INSERT INTO auction_orders (item_id, buyer_name, buyer_phone, price, ordered_at)
            VALUES (?, ?, ?, ?, ?)''', (item_id, buyer_name, buyer_phone, row['auction_price'], now_taipei()))
        return cur.lastrowid


def list_orders(item_id):
    with connect() as conn:
        rows = conn.execute('SELECT * FROM auction_orders WHERE item_id = ? ORDER BY ordered_at, id',
                            (item_id,)).fetchall()
        return [dict(row) for row in rows]


def delete_order(order_id):
    with connect() as conn:
        return conn.execute('DELETE FROM auction_orders WHERE id = ?', (order_id,)).rowcount > 0


def confirm_sale(order_id):
    """管理員選定買家成交：寫入成交紀錄，並把物品從失物招領刪除。

    回傳物品所有照片檔名的清單，讓呼叫端刪除照片檔。
    """
    with connect() as conn:
        order = conn.execute('SELECT * FROM auction_orders WHERE id = ?', (order_id,)).fetchone()
        if not order:
            raise ValueError('找不到這筆訂單')
        item = conn.execute('SELECT * FROM items WHERE id = ?', (order['item_id'],)).fetchone()
        if not item or item['auction_price'] is None:
            raise ValueError('這件商品已不在拍賣中')
        conn.execute('''INSERT INTO auction_sales
            (item_id, item_name, category, price, buyer_name, buyer_phone, ordered_at, sold_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (item['id'], item['name'], item['category'], order['price'],
             order['buyer_name'], order['buyer_phone'], order['ordered_at'], now_taipei()))
        photos = _attach_item_photos(conn, [item])[0]['photos']
        conn.execute('DELETE FROM auction_orders WHERE item_id = ?', (item['id'],))
        conn.execute('DELETE FROM item_photos WHERE item_id = ?', (item['id'],))
        conn.execute('DELETE FROM items WHERE id = ?', (item['id'],))
        return photos


def list_sales():
    with connect() as conn:
        return [dict(row) for row in conn.execute('SELECT * FROM auction_sales ORDER BY sold_at DESC, id DESC')]

# ---------------------------------------------------------------------------
# 討論區
# ---------------------------------------------------------------------------

FORUM_MAX_PHOTOS = 4


def _clean_forum_input(author_name, content, photo_filenames):
    author_name = (author_name or '').strip()
    content = (content or '').strip()
    photo_filenames = list(photo_filenames or [])
    if not author_name:
        raise ValueError('請填寫姓名')
    if not content and not photo_filenames:
        raise ValueError('請輸入內容或附上圖片')
    if len(photo_filenames) > FORUM_MAX_PHOTOS:
        raise ValueError(f'最多只能附 {FORUM_MAX_PHOTOS} 張圖片')
    return author_name, content, photo_filenames


def _attach_photos(conn, rows, key):
    """把每筆貼文／回覆的圖片檔名放進 row['photos']。key 為 'post_id' 或 'reply_id'。"""
    result = [dict(row) for row in rows]
    if not result:
        return result
    ids = [r['id'] for r in result]
    marks = ','.join('?' * len(ids))
    photos = {}
    for p in conn.execute(f'SELECT {key}, filename FROM forum_photos WHERE {key} IN ({marks}) ORDER BY id', ids):
        photos.setdefault(p[key], []).append(p['filename'])
    for r in result:
        r['photos'] = photos.get(r['id'], [])
    return result


def add_post(author_name, content, photo_filenames=()):
    author_name, content, photo_filenames = _clean_forum_input(author_name, content, photo_filenames)
    with connect() as conn:
        cur = conn.execute('INSERT INTO forum_posts (author_name, content, created_at) VALUES (?, ?, ?)',
                           (author_name, content, now_taipei()))
        post_id = cur.lastrowid
        conn.executemany('INSERT INTO forum_photos (post_id, filename) VALUES (?, ?)',
                         [(post_id, f) for f in photo_filenames])
        return post_id


def add_reply(post_id, author_name, content, photo_filenames=()):
    author_name, content, photo_filenames = _clean_forum_input(author_name, content, photo_filenames)
    with connect() as conn:
        if not conn.execute('SELECT 1 FROM forum_posts WHERE id = ?', (post_id,)).fetchone():
            raise ValueError('這篇貼文已不存在')
        cur = conn.execute('INSERT INTO forum_replies (post_id, author_name, content, created_at) VALUES (?, ?, ?, ?)',
                           (post_id, author_name, content, now_taipei()))
        reply_id = cur.lastrowid
        conn.executemany('INSERT INTO forum_photos (reply_id, filename) VALUES (?, ?)',
                         [(reply_id, f) for f in photo_filenames])
        return reply_id


def list_posts(keyword=''):
    """貼文列表（新到舊），關鍵字會比對內容與發文者姓名。"""
    sql = ('SELECT p.*, (SELECT COUNT(*) FROM forum_replies r WHERE r.post_id = p.id) AS reply_count '
           'FROM forum_posts p')
    params = []
    if keyword.strip():
        sql += ' WHERE p.content LIKE ? OR p.author_name LIKE ?'
        term = f'%{keyword.strip()}%'
        params.extend([term] * 2)
    sql += ' ORDER BY p.created_at DESC, p.id DESC'
    with connect() as conn:
        return _attach_photos(conn, conn.execute(sql, params).fetchall(), 'post_id')


def get_post(post_id):
    with connect() as conn:
        rows = conn.execute('SELECT * FROM forum_posts WHERE id = ?', (post_id,)).fetchall()
        rows = _attach_photos(conn, rows, 'post_id')
        return rows[0] if rows else None


def list_replies(post_id):
    with connect() as conn:
        rows = conn.execute('SELECT * FROM forum_replies WHERE post_id = ? ORDER BY created_at, id',
                            (post_id,)).fetchall()
        return _attach_photos(conn, rows, 'reply_id')


def search_forum_by_author(name):
    """管理員用：依發文者姓名（部分比對）找出貼文與回覆。

    回傳 (posts, replies)；每則回覆會附上所屬貼文的內容與作者，方便辨識。
    """
    term = f'%{name.strip()}%'
    with connect() as conn:
        posts = conn.execute(
            'SELECT p.*, (SELECT COUNT(*) FROM forum_replies r WHERE r.post_id = p.id) AS reply_count '
            'FROM forum_posts p WHERE p.author_name LIKE ? ORDER BY p.created_at DESC, p.id DESC',
            (term,)).fetchall()
        replies = conn.execute(
            'SELECT r.*, p.content AS post_content, p.author_name AS post_author '
            'FROM forum_replies r JOIN forum_posts p ON p.id = r.post_id '
            'WHERE r.author_name LIKE ? ORDER BY r.created_at DESC, r.id DESC',
            (term,)).fetchall()
        return _attach_photos(conn, posts, 'post_id'), _attach_photos(conn, replies, 'reply_id')


def delete_reply(reply_id):
    """刪除一則回覆，回傳它的圖片檔名讓呼叫端刪檔。找不到時回傳 None。"""
    with connect() as conn:
        if not conn.execute('SELECT 1 FROM forum_replies WHERE id = ?', (reply_id,)).fetchone():
            return None
        photos = [r['filename'] for r in
                  conn.execute('SELECT filename FROM forum_photos WHERE reply_id = ?', (reply_id,))]
        conn.execute('DELETE FROM forum_photos WHERE reply_id = ?', (reply_id,))
        conn.execute('DELETE FROM forum_replies WHERE id = ?', (reply_id,))
        return photos


def delete_post(post_id):
    """刪除貼文及底下所有回覆，回傳全部圖片檔名讓呼叫端刪檔。找不到時回傳 None。"""
    with connect() as conn:
        if not conn.execute('SELECT 1 FROM forum_posts WHERE id = ?', (post_id,)).fetchone():
            return None
        photos = [r['filename'] for r in conn.execute(
            'SELECT filename FROM forum_photos WHERE post_id = ? '
            'OR reply_id IN (SELECT id FROM forum_replies WHERE post_id = ?)', (post_id, post_id))]
        conn.execute('DELETE FROM forum_photos WHERE post_id = ? '
                     'OR reply_id IN (SELECT id FROM forum_replies WHERE post_id = ?)', (post_id, post_id))
        conn.execute('DELETE FROM forum_replies WHERE post_id = ?', (post_id,))
        conn.execute('DELETE FROM forum_posts WHERE id = ?', (post_id,))
        return photos
