"""LostLink MVP — run with: streamlit run app.py"""
from datetime import date
import hmac
import os
import streamlit as st
from services.database import init_db, add_item, search_items, get_item, update_status
from services.storage import save_photo, get_photo_path, remove_photo

st.set_page_config(page_title='LostLink | 校園失物招領', page_icon='🔎', layout='wide')
init_db()
CATEGORIES = ['電子產品', '文具書籍', '衣物配件', '水壺餐具', '錢包證件', '其他']

st.title('🔎 LostLink')
st.caption('校園失物招領 MVP · 讓失物更容易回家')
st.info('這是本機課程示範版。請勿上傳含敏感個資的證件影像；正式公開前需要更完整的使用者驗證與管理制度。')
page = st.sidebar.radio('功能選單', ['🔍 尋找失物', '📷 通報拾獲', '🔒 管理狀態'])

if page == '📷 通報拾獲':
    st.header('通報拾獲物品')
    with st.form('report', clear_on_submit=True):
        name = st.text_input('物品名稱 *', placeholder='例如：黑色藍牙耳機', max_chars=100)
        description = st.text_area('物品描述', placeholder='顏色、品牌、外觀特徵（請勿公開私密資訊）', max_chars=1000)
        category = st.selectbox('物品類別 *', CATEGORIES)
        found_location = st.text_input('拾獲地點 *', placeholder='例如：圖書館 2 樓', max_chars=200)
        found_date = st.date_input('拾獲日期 *', value=date.today(), max_value=date.today())
        storage_location = st.text_input('最後保管地點 *', placeholder='例如：圖書館 1 樓服務台', max_chars=200)
        photo = st.file_uploader('物品照片 *（JPG/PNG/WebP，最多 5MB）', type=['jpg', 'jpeg', 'png', 'webp'])
        submitted = st.form_submit_button('提交通報', type='primary')
    if submitted:
        if not name.strip() or not found_location.strip() or not storage_location.strip() or photo is None:
            st.error('請完成所有 * 必填欄位。')
        else:
            filename = None
            try:
                filename = save_photo(photo)
                item_id = add_item(name.strip(), description.strip(), category,
                                   found_location.strip(), found_date.isoformat(),
                                   storage_location.strip(), filename)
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
                st.write(f"**類別：** {item['category']}　｜　**狀態：** {item['status']}")
                st.write(f"**拾獲地點：** {item['found_location']}　｜　**日期：** {item['found_date']}")
                st.write(f"**保管地點：** {item['storage_location']}")
                if item['description']:
                    st.write(f"**描述：** {item['description']}")
                st.caption('請前往保管地點，依現場人員規定確認所有權後領取。')

else:
    st.header('管理認領狀態')
    st.warning('管理功能僅供管理員使用。請先設定 LOSTLINK_ADMIN_PASSWORD 環境變數。')
    stored_password = os.environ.get('LOSTLINK_ADMIN_PASSWORD', '')
    password = st.text_input('管理員密碼', type='password')
    if not stored_password:
        st.error('尚未設定管理密碼，因此管理功能已停用。')
    elif password and hmac.compare_digest(password, stored_password):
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
