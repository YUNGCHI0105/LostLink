"""管理後台：登入、案件管理、二手拍、成交紀錄、討論區留言管理。"""
import hmac

import streamlit as st

from services.database import (
    confirm_sale, delete_order, delete_post, delete_reply, get_item, is_pending, list_auction_items,
    list_orders, list_pending_items, list_sales, remove_auction, search_forum_by_author, search_items,
    set_auction, update_status, utc_to_taipei,
)
from services.storage import remove_photo
from ui.common import (
    esc, get_admin_password, md_escape, page_header, raw, section_title, show_forum_entry, show_item_photos,
    status_badge,
)


def login():
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid, st.container(border=True):
        section_title('管理員登入', 'ADMIN ONLY')
        st.caption('管理功能僅供管理員使用。')
        with st.form('admin_login', border=False):
            password = st.text_input('管理員密碼', type='password')
            submitted = st.form_submit_button('登入', type='primary', width='stretch')
        if submitted:
            stored = get_admin_password()
            if password and hmac.compare_digest(password.encode('utf-8'), stored.encode('utf-8')):
                st.session_state.is_admin = True
                st.rerun()
            st.error('密碼錯誤')


def open_case(case_id):
    """列表中的「管理」按鈕：把案件編號填進上方搜尋框。"""
    st.session_state.admin_case_query = str(case_id)
    st.session_state.pop('confirm_order', None)


def flash(message):
    st.session_state.admin_flash = message
    st.rerun()


def status_section(item):
    item_id = item['id']
    st.markdown('**認領狀態**')
    c1, c2 = st.columns([3, 1])
    new_status = c1.selectbox('更新狀態', ['待認領', '已認領'], index=['待認領', '已認領'].index(item['status']),
                              key=f'status_{item_id}', label_visibility='collapsed')
    if c2.button('儲存狀態', type='primary', key=f'save_status_{item_id}', width='stretch'):
        was_listed = item['auction_price'] is not None
        update_status(item_id, new_status)
        flash('狀態更新成功' + ('，已自動從二手拍下架。' if was_listed and new_status == '已認領' else ''))


def auction_section(item):
    item_id = item['id']
    st.markdown('**二手拍**')
    if item['status'] != '待認領':
        st.caption('已認領的物品不能上架拍賣。')
        return
    if item['auction_price'] is None:
        c1, c2 = st.columns([3, 1], vertical_alignment='bottom')
        price = c1.number_input('定價（新台幣）', min_value=0, step=10, value=100, key=f'price_new_{item_id}')
        if c2.button('上架二手拍', type='primary', key=f'list_{item_id}', width='stretch'):
            set_auction(item_id, int(price))
            flash(f'已上架二手拍，定價 NT$ {int(price)}')
        return

    st.write(f"拍賣中，目前定價 **NT$ {item['auction_price']}**（上架時間：{item['auction_listed_at']}）")
    c1, c2, c3 = st.columns([2, 1, 1], vertical_alignment='bottom')
    price = c1.number_input('修改定價（新台幣）', min_value=0, step=10, value=int(item['auction_price']),
                            key=f'price_edit_{item_id}')
    if c2.button('更新價格', key=f'reprice_{item_id}', width='stretch'):
        set_auction(item_id, int(price))
        flash(f'價格已更新為 NT$ {int(price)}')
    if c3.button('下架', key=f'delist_{item_id}', width='stretch'):
        remove_auction(item_id)
        flash('已下架（此商品的下單紀錄也一併清除）')
    orders_section(item)


def orders_section(item):
    item_id = item['id']
    orders = list_orders(item_id)
    st.markdown(f'**買家清單（{len(orders)} 筆，依下單時間排序）**')
    if not orders:
        st.caption('目前還沒有人下單。')
    for n, order in enumerate(orders, start=1):
        with st.container(border=True):
            oc1, oc2, oc3, oc4 = st.columns([0.4, 3, 2.5, 2], vertical_alignment='center')
            oc1.write(f'**{n}**')
            oc2.write(f"{order['buyer_name']} {order['buyer_phone']}")
            oc3.caption(f"下單 {order['ordered_at']}")
            b1, b2 = oc4.columns(2)
            if b1.button('成交', key=f"sell_{order['id']}", type='primary', width='stretch'):
                st.session_state.confirm_order = order['id']
            if b2.button('刪除', key=f"del_order_{order['id']}", width='stretch'):
                delete_order(order['id'])
                st.rerun()
            if st.session_state.get('confirm_order') == order['id']:
                st.warning(f"確定賣給 {order['buyer_name']}（{order['buyer_phone']}），"
                           f"NT$ {order['price']}？成交後此物品會從失物招領刪除，無法復原。")
                y, n_, _ = st.columns([1, 1, 4])
                if y.button('確定成交', key=f"yes_{order['id']}", type='primary'):
                    for photo_filename in confirm_sale(order['id']):
                        remove_photo(photo_filename)
                    st.session_state.pop('confirm_order', None)
                    flash(f"#{item_id} 已成交，買家：{order['buyer_name']}")
                if n_.button('取消', key=f"no_{order['id']}"):
                    st.session_state.pop('confirm_order', None)
                    st.rerun()


def all_items_expander():
    """預設收合的所有物品編號對照清單，點開後可依拾獲日期查看並一鍵帶入案件編號。"""
    with st.expander('查看所有物品與編號（點此展開）', expanded=False):
        all_items = search_items(keyword='', category='全部', status='全部', found_location='')
        if not all_items:
            st.caption('目前沒有任何物品紀錄。')
            return
        sorted_items = sorted(all_items, key=lambda x: (x.get('found_date') or '', x['id']))
        st.caption(f'共 {len(sorted_items)} 筆物品（依拾獲日期由舊到新排序），點擊「帶入編號」即可開啟管理。')
        for row in sorted_items:
            c1, c2, c3, c4 = st.columns([1.1, 2.8, 2.5, 1.4], vertical_alignment='center')
            c1.write(f"**#{row['id']}**")
            c2.write(row['name'])
            c3.caption(f"拾獲：{row['found_date']} · {row['status']} · {row['found_location']}")
            c4.button('帶入編號', key=f"pick_case_{row['id']}", on_click=open_case,
                      args=(row['id'],), width='stretch')


def case_management():
    section_title('案件管理', 'CASES')
    query = st.text_input('輸入案件編號', key='admin_case_query', placeholder='例如：12 或 #12')
    all_items_expander()
    query = query.strip().lstrip('#').strip()
    if not query:
        st.caption('輸入案件編號，或從下方清單點「管理」開啟案件。')
        return
    if not query.isdigit():
        st.error('案件編號只能是數字。')
        return
    item = get_item(int(query))
    if not item:
        st.info(f'找不到案件 #{query}（可能不存在，或已在二手拍成交而刪除）。')
        return
    with st.container(border=True):
        left, right = st.columns([1, 2.5], gap='medium')
        with left:
            show_item_photos(item)
        with right:
            st.markdown(f"#### #{item['id']} {md_escape(item['name'])}")
            status_badge(item['status'])
            raw(f"<div class='ll-meta'>類別：{esc(item['category'])}<br>"
                    f"登記時間：{esc(utc_to_taipei(item['created_at']))}<br>"
                    f"拾獲地點：{esc(item['found_location'])}（{esc(item['found_date'])}）<br>"
                    f"保管地點：{esc(item['storage_location'])}</div>")
            if is_pending(item):
                st.warning('待處理案件：此物品登記已超過一年仍未認領，可考慮上架二手拍。')
        st.divider()
        status_section(item)
        auction_section(item)


def case_list(rows, empty_text, describe, prefix):
    if not rows:
        st.caption(empty_text)
    for row in rows:
        c1, c2 = st.columns([5, 1], vertical_alignment='center')
        c1.write(describe(row))
        c2.button('管理', key=f"open_{prefix}_{row['id']}", on_click=open_case, args=(row['id'],), width='stretch')


def forum_moderation():
    forum_admin_flash = st.session_state.pop('forum_admin_flash', None)
    if forum_admin_flash:
        st.success(forum_admin_flash)
    author_query = st.text_input('輸入使用者名字（發文時填寫的名字，可輸入部分文字）',
                                 key='admin_forum_query', placeholder='例如：王小明')
    if not author_query.strip():
        st.caption('輸入名字後，會列出這位使用者的所有貼文與回覆。')
        return
    found_posts, found_replies = search_forum_by_author(author_query)
    st.write(f'找到 {len(found_posts)} 篇貼文、{len(found_replies)} 則回覆')
    pending_delete = st.session_state.get('confirm_forum_delete')

    def delete_row(kind, row_id, warning):
        """刪除按鈕＋二次確認。kind 為 'post' 或 'reply'。"""
        if pending_delete != (kind, row_id):
            if st.button('刪除', key=f'del_{kind}_{row_id}'):
                st.session_state.confirm_forum_delete = (kind, row_id)
                st.rerun()
            return
        st.warning(warning)
        y, n_, _ = st.columns([1, 1, 4])
        if y.button('確定刪除', key=f'yes_{kind}_{row_id}', type='primary'):
            photos = delete_post(row_id) if kind == 'post' else delete_reply(row_id)
            for name in photos or []:
                remove_photo(name)
            st.session_state.pop('confirm_forum_delete', None)
            st.session_state.forum_admin_flash = '已刪除貼文及其所有回覆。' if kind == 'post' else '已刪除回覆。'
            st.rerun()
        if n_.button('取消', key=f'no_{kind}_{row_id}'):
            st.session_state.pop('confirm_forum_delete', None)
            st.rerun()

    st.markdown('**貼文**')
    if not found_posts:
        st.caption('沒有符合的貼文。')
    for fp in found_posts:
        with st.container(border=True):
            show_forum_entry(fp['author_name'], fp['created_at'], fp['content'], fp['photos'],
                             extra=f" · 回覆 {fp['reply_count']} 則")
            delete_row('post', fp['id'], f"確定刪除這篇貼文？底下 {fp['reply_count']} 則回覆也會一起刪除，無法復原。")

    st.markdown('**回覆**')
    if not found_replies:
        st.caption('沒有符合的回覆。')
    for fr in found_replies:
        with st.container(border=True):
            preview = fr['post_content'][:40] + ('…' if len(fr['post_content']) > 40 else '')
            st.caption(md_escape(f"回覆 {fr['post_author']} 的貼文：{preview or '（圖片貼文）'}"))
            show_forum_entry(fr['author_name'], fr['created_at'], fr['content'], fr['photos'])
            delete_row('reply', fr['id'], '確定刪除這則回覆？無法復原。')


def render():
    head, out = st.columns([5, 1], vertical_alignment='center')
    with head:
        page_header('shield', '管理後台', '更新認領狀態、管理二手拍與討論區。', 'ADMIN')
    if not st.session_state.get('is_admin'):
        login()
        return
    if out.button('登出', width='stretch'):
        st.session_state.is_admin = False
        st.rerun()

    pending_items = list_pending_items()
    auction_items = list_auction_items()
    sales = list_sales()

    m1, m2, m3, m4 = st.columns(4)
    m1.metric('待處理案件', len(pending_items), border=True, help='登記超過一年仍未認領、尚未上架二手拍')
    m2.metric('拍賣中', len(auction_items), border=True)
    m3.metric('成交筆數', len(sales), border=True)
    m4.metric('成交總額', f"NT$ {sum(s['price'] for s in sales):,}", border=True)

    message = st.session_state.pop('admin_flash', None)
    if message:
        st.success(message)

    with st.container(border=True):
        case_management()

    st.write('')
    tab_pending, tab_auction, tab_sales, tab_forum = st.tabs([
        f'待處理案件（{len(pending_items)}）',
        f'拍賣中（{len(auction_items)}）',
        f'成交紀錄（{len(sales)}）',
        '討論區留言管理',
    ])
    with tab_pending:
        case_list(pending_items, '目前沒有待處理案件。',
                  lambda p: f"#{p['id']} {p['name']}（{p['category']}）· 登記於 {utc_to_taipei(p['created_at'])[:10]}",
                  'p')
    with tab_auction:
        case_list(auction_items, '目前沒有拍賣中的商品。',
                  lambda a: f"#{a['id']} {a['name']} · NT$ {a['auction_price']} · 下單 {a['order_count']} 筆", 'a')
    with tab_sales:
        if not sales:
            st.caption('目前沒有成交紀錄。')
        else:
            st.dataframe(
                [{
                    '案件編號': s['item_id'], '物品': s['item_name'], '價格': s['price'],
                    '買家姓名': s['buyer_name'], '電話': s['buyer_phone'],
                    '下單時間': s['ordered_at'], '成交時間': s['sold_at'],
                } for s in sales],
                hide_index=True,
                column_config={'價格': st.column_config.NumberColumn(format='NT$ %d')},
            )
    with tab_forum:
        forum_moderation()