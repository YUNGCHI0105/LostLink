import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services import database


class AuctionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patcher = patch.object(database, 'DB_PATH', Path(self.tmp.name) / 'test.db')
        self.patcher.start()
        database.init_db()
        self.item_id = database.add_item('水壺', '藍色', '水壺餐具', '圖書館', '2025-01-01', '服務台', 'a.jpg')

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def age_item(self, days):
        with database.connect() as conn:
            conn.execute("UPDATE items SET created_at = datetime('now', ?) WHERE id = ?",
                         (f'-{days} days', self.item_id))

    def test_pending_after_one_year(self):
        self.assertEqual(database.list_pending_items(), [])
        self.assertFalse(database.is_pending(database.get_item(self.item_id)))
        self.age_item(366)
        self.assertEqual([i['id'] for i in database.list_pending_items()], [self.item_id])
        self.assertTrue(database.is_pending(database.get_item(self.item_id)))
        # 上架後就不再算待處理
        database.set_auction(self.item_id, 50)
        self.assertEqual(database.list_pending_items(), [])

    def test_list_anytime_and_reprice(self):
        database.set_auction(self.item_id, 100)
        self.assertEqual(database.list_auction_items()[0]['auction_price'], 100)
        database.set_auction(self.item_id, 80)
        self.assertEqual(database.get_item(self.item_id)['auction_price'], 80)
        # 仍然可以在失物招領被找到
        self.assertEqual(len(database.search_items('水壺')), 1)
        with self.assertRaises(ValueError):
            database.set_auction(self.item_id, -1)

    def test_orders_record_buyer_and_time(self):
        database.set_auction(self.item_id, 100)
        database.add_order(self.item_id, '王小明', '0912345678')
        database.add_order(self.item_id, '李小華', '0987654321')
        orders = database.list_orders(self.item_id)
        self.assertEqual([o['buyer_name'] for o in orders], ['王小明', '李小華'])
        self.assertTrue(all(o['ordered_at'] and o['price'] == 100 for o in orders))
        self.assertEqual(database.list_auction_items()[0]['order_count'], 2)

    def test_cannot_order_unlisted(self):
        with self.assertRaises(ValueError):
            database.add_order(self.item_id, '王小明', '0912345678')

    def test_claim_delists(self):
        database.set_auction(self.item_id, 100)
        database.add_order(self.item_id, '王小明', '0912345678')
        database.update_status(self.item_id, '已認領')
        self.assertIsNone(database.get_item(self.item_id)['auction_price'])
        self.assertEqual(database.list_auction_items(), [])
        self.assertEqual(database.list_orders(self.item_id), [])
        with self.assertRaises(ValueError):
            database.set_auction(self.item_id, 100)

    def test_manual_delist(self):
        database.set_auction(self.item_id, 100)
        database.remove_auction(self.item_id)
        self.assertEqual(database.list_auction_items(), [])
        self.assertIsNotNone(database.get_item(self.item_id))

    def test_confirm_sale_deletes_item(self):
        database.set_auction(self.item_id, 100)
        database.add_order(self.item_id, '王小明', '0912345678')
        second = database.add_order(self.item_id, '李小華', '0987654321')
        photos = database.confirm_sale(second)
        self.assertEqual(photos, ['a.jpg'])
        self.assertIsNone(database.get_item(self.item_id))
        self.assertEqual(database.search_items('水壺', status='全部'), [])
        self.assertEqual(database.list_orders(self.item_id), [])
        sales = database.list_sales()
        self.assertEqual(sales[0]['buyer_name'], '李小華')
        self.assertEqual(sales[0]['price'], 100)

    def test_item_multiple_photos(self):
        item_id = database.add_item('外套', '', '衣物配件', '台達館', '2025-01-01', '服務台',
                                    ['p1.jpg', 'p2.jpg', 'p3.jpg'])
        item = database.get_item(item_id)
        self.assertEqual(item['photos'], ['p1.jpg', 'p2.jpg', 'p3.jpg'])
        self.assertEqual(item['photo_filename'], 'p1.jpg')
        with self.assertRaises(ValueError):
            database.add_item('外套', '', '衣物配件', '台達館', '2025-01-01', '服務台',
                              ['x.jpg'] * (database.ITEM_MAX_PHOTOS + 1))
        database.set_auction(item_id, 100)
        order = database.add_order(item_id, '王小明', '0912345678')
        self.assertEqual(database.confirm_sale(order), ['p1.jpg', 'p2.jpg', 'p3.jpg'])
        with database.connect() as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM item_photos WHERE item_id = ?',
                                          (item_id,)).fetchone()[0], 0)

    def test_legacy_item_without_photo_rows(self):
        with database.connect() as conn:
            conn.execute('DELETE FROM item_photos WHERE item_id = ?', (self.item_id,))
        self.assertEqual(database.get_item(self.item_id)['photos'], ['a.jpg'])


if __name__ == '__main__':
    unittest.main()
