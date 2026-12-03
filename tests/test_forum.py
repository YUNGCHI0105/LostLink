import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services import database


class ForumTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patcher = patch.object(database, 'DB_PATH', Path(self.tmp.name) / 'test.db')
        self.patcher.start()
        database.init_db()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_post_and_reply_with_photos(self):
        post_id = database.add_post(' 王小明 ', '有人撿到藍色雨傘嗎？', ['a.jpg', 'b.jpg'])
        reply_id = database.add_reply(post_id, '李大華', '服務台有一把', ['c.jpg'])
        post = database.get_post(post_id)
        self.assertEqual(post['author_name'], '王小明')
        self.assertEqual(post['photos'], ['a.jpg', 'b.jpg'])
        replies = database.list_replies(post_id)
        self.assertEqual([r['id'] for r in replies], [reply_id])
        self.assertEqual(replies[0]['photos'], ['c.jpg'])
        self.assertEqual(database.list_posts()[0]['reply_count'], 1)

    def test_validation(self):
        with self.assertRaises(ValueError):
            database.add_post('', '內容')
        with self.assertRaises(ValueError):
            database.add_post('王小明', '   ')
        with self.assertRaises(ValueError):
            database.add_post('王小明', '太多圖', ['1.jpg'] * (database.FORUM_MAX_PHOTOS + 1))
        with self.assertRaises(ValueError):
            database.add_reply(999, '王小明', '貼文不存在')
        # 只有圖片、沒有文字也可以
        self.assertTrue(database.add_post('王小明', '', ['only.jpg']))

    def test_keyword_search(self):
        database.add_post('王小明', '遺失耳機')
        database.add_post('李大華', '撿到水壺')
        self.assertEqual(len(database.list_posts('耳機')), 1)
        self.assertEqual(len(database.list_posts('李大')), 1)
        self.assertEqual(len(database.list_posts()), 2)

    def test_search_by_author(self):
        p1 = database.add_post('王小明', '遺失耳機')
        p2 = database.add_post('李大華', '撿到水壺')
        database.add_reply(p2, '王小明', '是我的！')
        database.add_reply(p1, '李大華', '沒看到')
        posts, replies = database.search_forum_by_author('小明')
        self.assertEqual([p['id'] for p in posts], [p1])
        self.assertEqual(len(replies), 1)
        self.assertEqual(replies[0]['post_author'], '李大華')
        self.assertEqual(replies[0]['post_content'], '撿到水壺')

    def test_delete_reply_returns_photos(self):
        post_id = database.add_post('王小明', '遺失耳機')
        reply_id = database.add_reply(post_id, '李大華', '看這張', ['r.jpg'])
        self.assertEqual(database.delete_reply(reply_id), ['r.jpg'])
        self.assertEqual(database.list_replies(post_id), [])
        self.assertIsNone(database.delete_reply(reply_id))

    def test_delete_post_removes_replies_and_photos(self):
        post_id = database.add_post('王小明', '遺失耳機', ['p.jpg'])
        database.add_reply(post_id, '李大華', '看這張', ['r1.jpg', 'r2.jpg'])
        other = database.add_post('李大華', '別的貼文', ['keep.jpg'])
        self.assertEqual(sorted(database.delete_post(post_id)), ['p.jpg', 'r1.jpg', 'r2.jpg'])
        self.assertIsNone(database.get_post(post_id))
        self.assertEqual(database.list_replies(post_id), [])
        self.assertEqual(database.get_post(other)['photos'], ['keep.jpg'])
        with database.connect() as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM forum_photos').fetchone()[0], 1)
        self.assertIsNone(database.delete_post(post_id))


if __name__ == '__main__':
    unittest.main()
