"""LostLink MVP — run with: streamlit run app.py"""
from datetime import date
import hmac
import os
import folium
import streamlit as st
from streamlit_folium import st_folium
from services.database import init_db, add_item, search_items, get_item, update_status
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
    '綜合四館': (24.7925, 120.9950),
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
page = st.sidebar.radio('功能選單', ['🔍 尋找失物', '📷 通報拾獲', '🔒 管理狀態'])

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
        photo = st.file_uploader('物品照片 *（JPG/JPEG、PNG、WebP，最多 5MB）', type=ALLOWED_EXTENSIONS)
        submitted = st.form_submit_button('提交通報', type='primary')

    if submitted:
        if not name.strip() or not found_location.strip() or not storage_location.strip() or photo is None:
            st.error('請完成所有 * 必填欄位。')
        else:
            filename = None
            try:
                filename = save_photo(photo)
                final_lat, final_lng = st.session_state.selected_coords
                item_id = add_item(
                    name.strip(), description.strip(), category,
                    found_location.strip(), found_date.isoformat(),
                    storage_location.strip(), filename,
                    lat=final_lat, lng=final_lng
                )
                st.success(f'通報成功！案件編號 #{item_id}')
            except (ValueError, OSError, Exception) as exc:
                if filename:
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
                path = get_photo_path(item['photo_filename'])
                if path:
                    st.image(str(path), use_container_width=True)
                else:
                    st.caption('沒有可顯示的照片')
            with right:
                st.subheader(f"#{item['id']} {item['name']}")
                st.write(f"**類別：** {item['category']} ｜ **狀態：** {item['status']}")
                st.write(f"**拾獲地點：** {item['found_location']} ｜ **日期：** {item['found_date']}")
                st.write(f"**保管地點：** {item['storage_location']}")
                if item['description']:
                    st.write(f"**描述：** {item['description']}")

                # 若有座標，提供 Google Maps 一鍵導航連結
                if item.get('lat') is not None and item.get('lng') is not None:
                    gmaps_url = f"https://www.google.com/maps/search/?api=1&query={item['lat']},{item['lng']}"
                    st.link_button('🧭 開啟 Google Maps 導航前往位置', gmaps_url)

                st.caption('請前往保管地點，依現場人員規定確認所有權後領取。')

else:
    st.header('管理認領狀態')
    st.warning('管理功能僅供管理員使用。')
    stored_password = get_admin_password()
    password = st.text_input('管理員密碼', type='password')
    if password and hmac.compare_digest(password.encode('utf-8'), stored_password.encode('utf-8')):
        item_id = st.number_input('案件編號', min_value=1, step=1)
        item = get_item(int(item_id))
        if not item:
            st.info('找不到這筆案件。')
        else:
            st.write(f"{item['name']}：目前狀態為 {item['status']}")
            new_status = st.selectbox('更新狀態', ['待認領', '已認領'],
                                      index=['待認領', '已認領'].index(item['status']))
            if st.button('儲存狀態', type='primary'):
                update_status(int(item_id), new_status)
                st.success('狀態更新成功')
    elif password:
        st.error('密碼錯誤')