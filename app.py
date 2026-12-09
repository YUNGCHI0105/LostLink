"""LostLink MVP — run with: streamlit run app.py"""
from datetime import date
import hmac
import os
import re
import folium
import streamlit as st
from streamlit_folium import st_folium
from services.database import (
    init_db, add_item, search_items, get_item, update_status,
    list_pending_items, is_pending, set_auction, remove_auction, list_auction_items,
    add_order, list_orders, delete_order, confirm_sale, list_sales, utc_to_taipei,
    add_post, add_reply, list_posts, list_replies, search_forum_by_author,
    delete_post, delete_reply, FORUM_MAX_PHOTOS, ITEM_MAX_PHOTOS,
)
from services.storage import save_photo, get_photo_path, remove_photo, ALLOWED_EXTENSIONS

# 預設管理員密碼。部署到雲端時建議在 Streamlit secrets 或環境變數
# LOSTLINK_ADMIN_PASSWORD 設定其他密碼來覆蓋它。
DEFAULT_ADMIN_PASSWORD = 'NTHUwinsNYCU'


def get_admin_password():
    """依序讀取 Streamlit secrets、環境變數，最後才使用預設密碼。"""
    try:
        secret = st.secrets.get('LOSTLINK_ADMIN_PASSWORD')
    except Exception:  # 沒有 secrets.toml 時 st.secrets 會拋出例外
        secret = None
    return secret or os.environ.get('LOSTLINK_ADMIN_PASSWORD') or DEFAULT_ADMIN_PASSWORD



def save_photos(files, max_photos):
    """儲存多張上傳圖片；任何一張失敗就把已存的刪掉並拋出 ValueError。"""
    files = list(files or [])
    if len(files) > max_photos:
        raise ValueError(f'最多只能附 {max_photos} 張圖片')
    saved = []
    try:
        for f in files:
            saved.append(save_photo(f))
    except ValueError as exc:
        for name in saved:
            remove_photo(name)
        raise ValueError(f'{f.name}：{exc}') from exc
    return saved


def show_item_photos(item):
    """物品卡片左欄：第一張大圖，其餘以縮圖排在下方。"""
    paths = [p for p in (get_photo_path(name) for name in item.get('photos') or []) if p]
    if not paths:
        st.caption('沒有可顯示的照片')
        return
    st.image(str(paths[0]), use_container_width=True)
    if len(paths) > 1:
        cols = st.columns(max(len(paths) - 1, 3))
        for col, path in zip(cols, paths[1:]):
            col.image(str(path), use_container_width=True)


def md_escape(text):
    """讓使用者輸入的文字照原樣顯示（不被當成 Markdown 語法），並保留換行。"""
    escaped = re.sub(r'([\\`*_{}\[\]()#+\-.!|>~<:$])', r'\\\1', text)
    return escaped.replace('\n', '  \n')


def show_forum_entry(author, created_at, content, photos, extra=''):
    """顯示一則貼文或回覆：作者、時間、內容、圖片。"""
    st.markdown(f'**{md_escape(author)}** · :gray[{created_at}{extra}]')
    if content:
        st.markdown(md_escape(content))
    show_forum_photos(photos)


def show_forum_photos(filenames):
    if not filenames:
        return
    # 至少切 3 欄，避免只有一張圖時被放大到整個版面寬
    cols = st.columns(max(len(filenames), 3))
    for col, name in zip(cols, filenames):
        path = get_photo_path(name)
        if path:
            col.image(str(path), use_container_width=True)


def submit_forum(author, content, files, post_id=None):
    """發文或回覆（post_id 有值時為回覆）。成功回傳 True。"""
    if not author.strip():
        st.error('請填寫姓名。')
        return False
    if not content.strip() and not files:
        st.error('請輸入內容或附上圖片。')
        return False
    try:
        filenames = save_photos(files, FORUM_MAX_PHOTOS)
    except ValueError as exc:
        st.error(f'圖片上傳失敗：{exc}')
        return False
    try:
        if post_id is None:
            add_post(author, content, filenames)
        else:
            add_reply(post_id, author, content, filenames)
    except ValueError as exc:
        for name in filenames:
            remove_photo(name)
        st.error(str(exc))
        return False
    # 記住姓名，下次發文／回覆自動帶入
    st.session_state.forum_name = author.strip()
    return True


st.set_page_config(page_title='LostLink | 校園失物招領', page_icon='🔎', layout='wide')
init_db()

CATEGORIES = ['電子產品', '文具書籍', '衣物配件', '水壺餐具', '錢包證件', '其他']

# 清大校本部中心與常見建築地標座標
NTHU_CENTER = (24.7947, 120.9932)
NTHU_LANDMARKS = {
    '自訂位置（直接點擊下方地圖標記）': None,
    '總圖書館（旺宏館）': (24.7958, 120.9927),
    '台達館': (24.7959, 120.9912),
    '資電館': (24.7952, 120.9915),
    '綜合二館': (24.7939, 120.9935),
    '綜合三館': (24.7932, 120.9942),
    '綜合四館': (24.7958125, 120.9966875),
    '水木生活中心': (24.7933, 120.9923),
    '風雲樓': (24.7921, 120.9925),
    '小吃部': (24.7929, 120.9914),
    '生輔組（行政大樓）': (24.7962, 120.9946),
    '體育館 / 校友體育館': (24.7946, 120.9896),
    '人社院': (24.7891, 120.9912),
    '工程一館': (24.7946, 120.9953),
    '物理館': (24.7953, 120.9941),
    '化學館': (24.7946, 120.9942),
}

st.title('🔎 LostLink')
st.caption('校園失物招領 MVP · 讓失物更容易回家')
st.info('這是本機課程示範版。請勿上傳含敏感個資的證件影像；正式公開前需要更完整的使用者驗證與管理制度。')
page = st.sidebar.radio('功能選單', ['🔍 尋找失物', '📷 通報拾獲', '💬 討論區', '🛒 二手拍賣', '🔒 管理狀態'])

if page == '📷 通報拾獲':
    st.header('通報拾獲物品')

    # --- 1. 地圖定位區塊（放在 form 外面，讓點擊地圖與選單能即時更新大頭針） ---
    st.subheader('📍 標記物品位置（拾獲地點或目前保管處）')
    if 'selected_coords' not in st.session_state:
        st.session_state.selected_coords = NTHU_CENTER
    if 'last_landmark' not in st.session_state:
        st.session_state.last_landmark = '自訂位置（直接點擊下方地圖標記）'

    landmark_choice = st.selectbox('快速選擇清大地標（選取後地圖會自動移動，也可再微調點擊）', list(NTHU_LANDMARKS.keys()))
    if landmark_choice != st.session_state.last_landmark:
        st.session_state.last_landmark = landmark_choice
        if NTHU_LANDMARKS[landmark_choice] is not None:
            st.session_state.selected_coords = NTHU_LANDMARKS[landmark_choice]

    lat, lng = st.session_state.selected_coords
    m = folium.Map(location=[lat, lng], zoom_start=17)
    folium.Marker(
        [lat, lng],
        popup='目前標記位置',
        tooltip='物品位置',
        icon=folium.Icon(color='red', icon='info-sign')
    ).add_to(m)

    st.caption('💡 提示：直接用滑鼠在下方清大地圖上「點一下」，即可將紅色大頭針移動到精確位置。')
    map_data = st_folium(m, height=350, width='100%', key='report_map')

    if map_data and map_data.get('last_clicked'):
        clicked_lat = map_data['last_clicked']['lat']
        clicked_lng = map_data['last_clicked']['lng']
        if (clicked_lat, clicked_lng) != st.session_state.selected_coords:
            st.session_state.selected_coords = (clicked_lat, clicked_lng)
            st.rerun()

    st.success(f'目前鎖定座標：緯度 `{st.session_state.selected_coords[0]:.5f}`，經度 `{st.session_state.selected_coords[1]:.5f}`')

    # --- 2. 物品詳細資訊表單 ---
    with st.form('report', clear_on_submit=True):
        name = st.text_input('物品名稱 *', placeholder='例如：黑色藍牙耳機', max_chars=100)
        description = st.text_area('物品描述', placeholder='顏色、品牌、外觀特徵（請勿公開私密資訊）', max_chars=1000)
        category = st.selectbox('物品類別 *', CATEGORIES)
        default_loc = '' if landmark_choice.startswith('自訂') else landmark_choice
        found_location = st.text_input('拾獲地點 *', value=default_loc, placeholder='例如：圖書館 2 樓', max_chars=200)
        found_date = st.date_input('拾獲日期 *', value=date.today(), max_value=date.today())
        storage_location = st.text_input('最後保管地點 *', placeholder='例如：圖書館 1 樓服務台（或同拾獲地點）', max_chars=200)
        photos = st.file_uploader(
            f'物品照片 *（可一次選多張，最多 {ITEM_MAX_PHOTOS} 張；JPG/JPEG、PNG、WebP，每張 5MB 內；第一張為封面）',
            type=ALLOWED_EXTENSIONS, accept_multiple_files=True)
        submitted = st.form_submit_button('提交通報', type='primary')

    if submitted:
        if not name.strip() or not found_location.strip() or not storage_location.strip() or not photos:
            st.error('請完成所有 * 必填欄位。')
        else:
            filenames = []
            try:
                filenames = save_photos(photos, ITEM_MAX_PHOTOS)
                final_lat, final_lng = st.session_state.selected_coords
                item_id = add_item(
                    name.strip(), description.strip(), category,
                    found_location.strip(), found_date.isoformat(),
                    storage_location.strip(), filenames,
                    lat=final_lat, lng=final_lng
                )
                st.success(f'通報成功！案件編號 #{item_id}')
            except Exception as exc:
                for filename in filenames:
                    remove_photo(filename)
                st.error(f'儲存失敗：{exc}')

elif page == '🔍 尋找失物':
    st.header('尋找失物')
    keyword = st.text_input('搜尋名稱、描述或地點', placeholder='例如：耳機、黑色、圖書館')
    col1, col2, col3 = st.columns(3)
    with col1:
        category_filter = st.selectbox('類別', ['全部'] + CATEGORIES)
    with col2:
        status_filter = st.selectbox('認領狀態', ['待認領', '已認領', '全部'])
    with col3:
        location_filter = st.text_input('拾獲地點篩選')

    items = search_items(keyword, category_filter, status_filter, location_filter)

    # --- 校園失物總覽地圖 ---
    items_with_coords = [i for i in items if i.get('lat') is not None and i.get('lng') is not None]
    if items_with_coords:
        with st.expander('🗺️ 展開清大校園失物分布總覽地圖', expanded=True):
            overview_map = folium.Map(location=NTHU_CENTER, zoom_start=16)
            for item in items_with_coords:
                pin_color = 'blue' if item['status'] == '待認領' else 'green'
                popup_html = (
                    f"<b>#{item['id']} {item['name']}</b><br>"
                    f"狀態：{item['status']}<br>"
                    f"拾獲：{item['found_location']}<br>"
                    f"保管：{item['storage_location']}"
                )
                folium.Marker(
                    [item['lat'], item['lng']],
                    popup=folium.Popup(popup_html, max_width=250),
                    tooltip=f"#{item['id']} {item['name']}（{item['status']}）",
                    icon=folium.Icon(color=pin_color, icon='search')
                ).add_to(overview_map)
            st_folium(overview_map, height=350, width='100%', key='overview_map')

    st.write(f'找到 {len(items)} 筆紀錄')
    for item in items:
        with st.container(border=True):
            left, right = st.columns([1, 3])
            with left:
                show_item_photos(item)
            with right:
                st.subheader(f"#{item['id']} {item['name']}")
                st.write(f"**類別：** {item['category']} ｜ **狀態：** {item['status']}")
                st.write(f"**拾獲地點：** {item['found_location']} ｜ **日期：** {item['found_date']}")
                st.write(f"**保管地點：** {item['storage_location']}")
                if item['description']:
                    st.write(f"**描述：** {item['description']}")
                if item.get('auction_price') is not None and item['status'] == '待認領':
                    st.info(f"🏷️ 此物品目前也在二手拍賣區出售（NT$ {item['auction_price']}），失主仍可依規定領回。")

                # 若有座標，提供 Google Maps 一鍵導航連結
                if item.get('lat') is not None and item.get('lng') is not None:
                    gmaps_url = f"https://www.google.com/maps/search/?api=1&query={item['lat']},{item['lng']}"
                    st.link_button('🧭 開啟 Google Maps 導航前往位置', gmaps_url)

                st.caption('請前往保管地點，依現場人員規定確認所有權後領取。')


elif page == '💬 討論區':
    st.header('討論區')
    st.caption('遺失了東西、撿到東西不知道交給誰，或想確認某件物品是不是你的？都可以在這裡發問。'
               '請勿張貼電話、學號、證件照片等個人資料，管理員會刪除不當留言。')

    forum_flash = st.session_state.pop('forum_flash', None)
    if forum_flash:
        st.success(forum_flash)

    with st.expander('✏️ 發表新貼文', expanded=False):
        with st.form('new_post', clear_on_submit=True):
            post_author = st.text_input('你的名字 *', value=st.session_state.get('forum_name', ''), max_chars=50)
            post_content = st.text_area('內容', placeholder='例如：昨天下午在台達館 1 樓遺失一把藍色雨傘，有人看到嗎？',
                                        max_chars=2000, height=120)
            post_files = st.file_uploader(f'附加圖片（選填，最多 {FORUM_MAX_PHOTOS} 張，每張 5MB 內）',
                                          type=ALLOWED_EXTENSIONS, accept_multiple_files=True)
            post_submitted = st.form_submit_button('發佈', type='primary')
        if post_submitted and submit_forum(post_author, post_content, post_files):
            st.session_state.forum_flash = '發佈成功！'
            st.rerun()

    forum_keyword = st.text_input('搜尋貼文', placeholder='輸入關鍵字或發文者名字')
    posts = list_posts(forum_keyword)
    st.write(f'共 {len(posts)} 篇貼文')
    for post in posts:
        with st.container(border=True):
            show_forum_entry(post['author_name'], post['created_at'], post['content'], post['photos'])

            with st.expander(f"💬 回覆（{post['reply_count']}）"):
                for reply in list_replies(post['id']):
                    with st.container(border=True):
                        show_forum_entry(reply['author_name'], reply['created_at'], reply['content'],
                                         reply['photos'])
                with st.form(f"reply_{post['id']}", clear_on_submit=True):
                    reply_author = st.text_input('你的名字 *', value=st.session_state.get('forum_name', ''),
                                                 max_chars=50, key=f"reply_author_{post['id']}")
                    reply_content = st.text_area('回覆內容', max_chars=2000, key=f"reply_content_{post['id']}")
                    reply_files = st.file_uploader(f'附加圖片（選填，最多 {FORUM_MAX_PHOTOS} 張）',
                                                   type=ALLOWED_EXTENSIONS, accept_multiple_files=True,
                                                   key=f"reply_files_{post['id']}")
                    reply_submitted = st.form_submit_button('送出回覆')
                if reply_submitted and submit_forum(reply_author, reply_content, reply_files, post_id=post['id']):
                    st.session_state.forum_flash = '回覆成功！'
                    st.rerun()


elif page == '🛒 二手拍賣':
    st.header('二手拍賣')
    st.caption('長期無人認領的物品由管理員定價上架。送出購買意願後，管理員會參考下單時間決定成交對象並與您聯繫；'
               '若失主在成交前領回物品，商品會自動下架。')
    col1, col2 = st.columns([2, 1])
    with col1:
        auction_keyword = st.text_input('搜尋商品', placeholder='例如：水壺、外套')
    with col2:
        auction_category = st.selectbox('類別', ['全部'] + CATEGORIES, key='auction_category')

    auction_items = list_auction_items(auction_keyword, auction_category)
    st.write(f'目前有 {len(auction_items)} 件商品')
    for item in auction_items:
        with st.container(border=True):
            left, right = st.columns([1, 3])
            with left:
                show_item_photos(item)
            with right:
                st.subheader(f"#{item['id']} {item['name']}")
                st.markdown(f"### NT$ {item['auction_price']}")
                st.write(f"**類別：** {item['category']} ｜ **取貨地點：** {item['storage_location']}")
                if item['description']:
                    st.write(f"**描述：** {item['description']}")
                with st.expander('🛒 我想購買'):
                    with st.form(f"order_{item['id']}", clear_on_submit=True):
                        buyer_name = st.text_input('姓名 *', max_chars=50)
                        buyer_phone = st.text_input('電話號碼 *', placeholder='例如：0912345678', max_chars=20)
                        order_submitted = st.form_submit_button('送出購買意願', type='primary')
                    if order_submitted:
                        digits = re.sub(r'\D', '', buyer_phone)
                        if not buyer_name.strip() or not buyer_phone.strip():
                            st.error('請填寫姓名與電話號碼。')
                        elif not re.fullmatch(r'[0-9+\-\s()]+', buyer_phone.strip()) or not 8 <= len(digits) <= 15:
                            st.error('電話號碼格式不正確，請輸入 8 到 15 位數字。')
                        else:
                            try:
                                add_order(item['id'], buyer_name, buyer_phone)
                                st.success('已送出！管理員確認後會用電話與您聯繫。')
                            except ValueError as exc:
                                st.error(str(exc))

else:
    st.header('管理員')
    st.warning('管理功能僅供管理員使用。')
    stored_password = get_admin_password()
    password = st.text_input('管理員密碼', type='password')
    if password and hmac.compare_digest(password.encode('utf-8'), stored_password.encode('utf-8')):

        def open_case(case_id):
            """列表中的「管理」按鈕：把案件編號填進上方搜尋框。"""
            st.session_state.admin_case_query = str(case_id)
            st.session_state.pop('confirm_order', None)

        pending_items = list_pending_items()
        if pending_items:
            st.error(f'⏰ 有 {len(pending_items)} 件待處理案件（登記超過一年仍未認領），請至下方「待處理案件」查看。')

        # --- 1. 以案件編號直接搜尋 ---
        st.subheader('📋 案件管理')
        query = st.text_input('輸入案件編號', key='admin_case_query', placeholder='例如：12 或 #12')
        query = query.strip().lstrip('#').strip()
        item = None
        if query:
            if not query.isdigit():
                st.error('案件編號只能是數字。')
            else:
                item = get_item(int(query))
                if not item:
                    st.info(f'找不到案件 #{query}（可能不存在，或已在二手拍成交而刪除）。')

        if item:
            item_id = item['id']
            with st.container(border=True):
                left, right = st.columns([1, 3])
                with left:
                    show_item_photos(item)
                with right:
                    st.markdown(f"#### #{item_id} {item['name']}")
                    st.write(f"**狀態：** {item['status']} ｜ **類別：** {item['category']}")
                    st.write(f"**登記時間：** {utc_to_taipei(item['created_at'])} ｜ **保管地點：** {item['storage_location']}")
                    if is_pending(item):
                        st.warning('⏰ 待處理案件：此物品登記已超過一年仍未認領，可考慮上架二手拍。')

                # 認領狀態
                st.markdown('**認領狀態**')
                c1, c2 = st.columns([3, 1])
                with c1:
                    new_status = st.selectbox('更新狀態', ['待認領', '已認領'],
                                              index=['待認領', '已認領'].index(item['status']),
                                              key=f'status_{item_id}', label_visibility='collapsed')
                with c2:
                    if st.button('儲存狀態', type='primary', key=f'save_status_{item_id}'):
                        was_listed = item['auction_price'] is not None
                        update_status(item_id, new_status)
                        st.session_state.admin_flash = '狀態更新成功' + (
                            '，已自動從二手拍下架。' if was_listed and new_status == '已認領' else '')
                        st.rerun()

                # 二手拍設定
                st.markdown('**二手拍**')
                if item['status'] != '待認領':
                    st.caption('已認領的物品不能上架拍賣。')
                elif item['auction_price'] is None:
                    c1, c2 = st.columns([3, 1])
                    with c1:
                        price = st.number_input('定價（新台幣）', min_value=0, step=10, value=100,
                                                key=f'price_new_{item_id}')
                    with c2:
                        st.write('')
                        if st.button('上架二手拍', type='primary', key=f'list_{item_id}'):
                            set_auction(item_id, int(price))
                            st.session_state.admin_flash = f'已上架二手拍，定價 NT$ {int(price)}'
                            st.rerun()
                else:
                    st.write(f"拍賣中，目前定價 **NT$ {item['auction_price']}**（上架時間：{item['auction_listed_at']}）")
                    c1, c2, c3 = st.columns([2, 1, 1])
                    with c1:
                        price = st.number_input('修改定價（新台幣）', min_value=0, step=10,
                                                value=int(item['auction_price']), key=f'price_edit_{item_id}')
                    with c2:
                        st.write('')
                        if st.button('更新價格', key=f'reprice_{item_id}'):
                            set_auction(item_id, int(price))
                            st.session_state.admin_flash = f'價格已更新為 NT$ {int(price)}'
                            st.rerun()
                    with c3:
                        st.write('')
                        if st.button('下架', key=f'delist_{item_id}'):
                            remove_auction(item_id)
                            st.session_state.admin_flash = '已下架（此商品的下單紀錄也一併清除）'
                            st.rerun()

                    # 買家清單
                    orders = list_orders(item_id)
                    st.markdown(f'**買家清單（{len(orders)} 筆，依下單時間排序）**')
                    if not orders:
                        st.caption('目前還沒有人下單。')
                    for n, order in enumerate(orders, start=1):
                        oc1, oc2, oc3, oc4, oc5 = st.columns([0.5, 2, 2, 2.5, 2])
                        oc1.write(f'{n}.')
                        oc2.write(order['buyer_name'])
                        oc3.write(order['buyer_phone'])
                        oc4.write(f"🕒 {order['ordered_at']}")
                        with oc5:
                            b1, b2 = st.columns(2)
                            if b1.button('成交', key=f"sell_{order['id']}", type='primary'):
                                st.session_state.confirm_order = order['id']
                            if b2.button('刪除', key=f"del_order_{order['id']}"):
                                delete_order(order['id'])
                                st.rerun()
                        if st.session_state.get('confirm_order') == order['id']:
                            st.warning(f"確定賣給 {order['buyer_name']}（{order['buyer_phone']}），"
                                       f"NT$ {order['price']}？成交後此物品會從失物招領刪除，無法復原。")
                            y, n_ = st.columns([1, 5])
                            if y.button('確定成交', key=f"yes_{order['id']}", type='primary'):
                                for photo_filename in confirm_sale(order['id']):
                                    remove_photo(photo_filename)
                                st.session_state.pop('confirm_order', None)
                                st.session_state.admin_flash = f"#{item_id} 已成交，買家：{order['buyer_name']}"
                                st.rerun()
                            if n_.button('取消', key=f"no_{order['id']}"):
                                st.session_state.pop('confirm_order', None)
                                st.rerun()

        flash = st.session_state.pop('admin_flash', None)
        if flash:
            st.success(flash)

        # --- 2. 各種清單 ---
        auction_items = list_auction_items()
        sales = list_sales()
        tab_pending, tab_auction, tab_sales, tab_forum = st.tabs([
            f'⏰ 待處理案件（{len(pending_items)}）',
            f'🏷️ 拍賣中（{len(auction_items)}）',
            f'🧾 成交紀錄（{len(sales)}）',
            '💬 討論區留言管理',
        ])
        with tab_pending:
            if not pending_items:
                st.caption('目前沒有待處理案件。')
            for p in pending_items:
                c1, c2 = st.columns([5, 1])
                c1.write(f"#{p['id']} {p['name']}（{p['category']}）· 登記於 {utc_to_taipei(p['created_at'])[:10]}")
                c2.button('管理', key=f"open_p_{p['id']}", on_click=open_case, args=(p['id'],))
        with tab_auction:
            if not auction_items:
                st.caption('目前沒有拍賣中的商品。')
            for a in auction_items:
                c1, c2 = st.columns([5, 1])
                c1.write(f"#{a['id']} {a['name']} · NT$ {a['auction_price']} · 下單 {a['order_count']} 筆")
                c2.button('管理', key=f"open_a_{a['id']}", on_click=open_case, args=(a['id'],))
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
                    use_container_width=True, hide_index=True,
                )
        with tab_forum:
            forum_admin_flash = st.session_state.pop('forum_admin_flash', None)
            if forum_admin_flash:
                st.success(forum_admin_flash)
            author_query = st.text_input('輸入使用者名字（發文時填寫的名字，可輸入部分文字）',
                                         key='admin_forum_query', placeholder='例如：王小明')
            if not author_query.strip():
                st.caption('輸入名字後，會列出這位使用者的所有貼文與回覆。')
            else:
                found_posts, found_replies = search_forum_by_author(author_query)
                st.write(f'找到 {len(found_posts)} 篇貼文、{len(found_replies)} 則回覆')
                pending_delete = st.session_state.get('confirm_forum_delete')

                def forum_delete_row(kind, row_id, warning):
                    """刪除按鈕＋二次確認。kind 為 'post' 或 'reply'。"""
                    if pending_delete != (kind, row_id):
                        if st.button('🗑️ 刪除', key=f'del_{kind}_{row_id}'):
                            st.session_state.confirm_forum_delete = (kind, row_id)
                            st.rerun()
                        return
                    st.warning(warning)
                    y, n_ = st.columns([1, 5])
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
                        forum_delete_row('post', fp['id'],
                                         f"確定刪除這篇貼文？底下 {fp['reply_count']} 則回覆也會一起刪除，無法復原。")

                st.markdown('**回覆**')
                if not found_replies:
                    st.caption('沒有符合的回覆。')
                for fr in found_replies:
                    with st.container(border=True):
                        preview = fr['post_content'][:40] + ('…' if len(fr['post_content']) > 40 else '')
                        st.caption(md_escape(f"回覆 {fr['post_author']} 的貼文：{preview or '（圖片貼文）'}"))
                        show_forum_entry(fr['author_name'], fr['created_at'], fr['content'], fr['photos'])
                        forum_delete_row('reply', fr['id'], '確定刪除這則回覆？無法復原。')
    elif password:
        st.error('密碼錯誤')
