import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services import database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patcher = patch.object(database, 'DB_PATH', Path(self.tmp.name) / 'test.db')
        self.patcher.start()
        database.init_db()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_report_search_and_status(self):
        item_id = database.add_item('黑色耳機', '藍牙', '電子產品', '圖書館', '2026-10-26', '服務台', 'example.jpg')
        self.assertEqual(len(database.search_items('耳機')), 1)
        self.assertEqual(len(database.search_items('錢包')), 0)
        self.assertEqual(database.get_item(item_id)['status'], '待認領')
        self.assertTrue(database.update_status(item_id, '已認領'))
        self.assertEqual(len(database.search_items('耳機')), 0)
        self.assertEqual(len(database.search_items('耳機', status='已認領')), 1)

    def test_invalid_status(self):
        with self.assertRaises(ValueError):
            database.update_status(1, '不存在')


if __name__ == '__main__':
    unittest.main()
