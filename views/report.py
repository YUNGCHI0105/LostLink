"""通報拾獲：左側標記地圖位置，右側填寫物品資訊。"""
from datetime import date

import folium
import streamlit as st
from streamlit_folium import st_folium

from services.database import add_item, ITEM_MAX_PHOTOS
from services.storage import remove_photo, ALLOWED_EXTENSIONS
from ui.common import CATEGORIES, CUSTOM_LOCATION, NTHU_CENTER, NTHU_LANDMARKS, page_header, save_photos, section_title


def location_picker():
    """回傳目前選擇的地標名稱；座標存在 st.session_state.selected_coords。"""
    st.session_state.setdefault('selected_coords', NTHU_CENTER)
    st.session_state.setdefault('last_landmark', CUSTOM_LOCATION)

    landmark = st.selectbox('快速選擇清大地標', list(NTHU_LANDMARKS.keys()), key='report_landmark',
                            help='選取後地圖會移到該地標，也可以再點地圖微調。')
    if landmark != st.session_state.last_landmark:
        st.session_state.last_landmark = landmark
        if NTHU_LANDMARKS[landmark] is not None:
            st.session_state.selected_coords = NTHU_LANDMARKS[landmark]

    lat, lng = st.session_state.selected_coords
    fmap = folium.Map(location=[lat, lng], zoom_start=17)
    folium.Marker([lat, lng], tooltip='物品位置', icon=folium.Icon(color='red', icon='info-sign')).add_to(fmap)
    map_data = st_folium(fmap, height=380, width='100%', key='report_map', returned_objects=['last_clicked'])

    clicked = (map_data or {}).get('last_clicked')
    if clicked and (clicked['lat'], clicked['lng']) != st.session_state.selected_coords:
        st.session_state.selected_coords = (clicked['lat'], clicked['lng'])
        st.rerun()

    lat, lng = st.session_state.selected_coords
    st.caption(f'在地圖上點一下即可移動紅色大頭針。目前座標：{lat:.5f}, {lng:.5f}')
    return landmark


def report_form(landmark):
    with st.form('report', clear_on_submit=True, border=False):
        name = st.text_input('物品名稱 *', placeholder='例如：黑色藍牙耳機', max_chars=100)
        c1, c2 = st.columns(2)
        category = c1.selectbox('物品類別 *', CATEGORIES)
        found_date = c2.date_input('拾獲日期 *', value=date.today(), max_value=date.today())
        default_loc = '' if landmark == CUSTOM_LOCATION else landmark
        found_location = st.text_input('拾獲地點 *', value=default_loc, placeholder='例如：圖書館 2 樓',
                                       max_chars=200)
        storage_location = st.text_input('目前保管地點 *', value=default_loc,
                                         placeholder='例如：圖書館 1 樓服務台（或同拾獲地點）',
                                         max_chars=200)
        description = st.text_area('物品描述', placeholder='顏色、品牌、外觀特徵（請勿公開私密資訊）',
                                   max_chars=1000, height=100)
        photos = st.file_uploader(
            f'物品照片 *（最多 {ITEM_MAX_PHOTOS} 張，第一張為封面；JPG、PNG、WebP，每張 5MB 內）',
            type=ALLOWED_EXTENSIONS, accept_multiple_files=True)
        submitted = st.form_submit_button('提交通報', type='primary', width='stretch')

    if not submitted:
        return
    missing = [label for label, value in [
        ('物品名稱', name.strip()), ('拾獲地點', found_location.strip()),
        ('保管地點', storage_location.strip()), ('物品照片', photos),
    ] if not value]
    if missing:
        st.error('請填寫：' + '、'.join(missing))
        return
    filenames = []
    try:
        filenames = save_photos(photos, ITEM_MAX_PHOTOS)
        lat, lng = st.session_state.selected_coords
        item_id = add_item(name.strip(), description.strip(), category, found_location.strip(),
                           found_date.isoformat(), storage_location.strip(), filenames, lat=lat, lng=lng)
    except Exception as exc:
        for filename in filenames:
            remove_photo(filename)
        st.error(f'儲存失敗：{exc}')
        return
    st.session_state.report_done = {'id': item_id, 'name': name.strip()}
    st.rerun()


def success_panel():
    from ui import nav

    done = st.session_state.get('report_done')
    if not done:
        return False
    with st.container(border=True):
        st.success(f"通報成功！案件編號 **No.{done['id']}** 感謝你幫「{done['name']}」找主人。")
        c1, c2, _ = st.columns([1, 1, 2])
        if c1.button('再通報一件', type='primary', width='stretch'):
            del st.session_state.report_done
            st.rerun()
        if c2.button('查看此物品', width='stretch'):
            del st.session_state.report_done
            nav.go_search(keyword=done['name'])
    return True


def render():
    page_header('camera', '通報拾獲', '撿到東西了嗎？標記位置、拍張照，讓失主更快找到它。', 'REPORT')
    if success_panel():
        return

    with st.expander('通報須知', expanded=False):
        st.markdown(
            '- 建議先將物品交到附近服務台或生輔組，並把該處填為「保管地點」。\n'
            '- 照片請拍清楚外觀；**證件、卡片請遮住姓名與號碼**，避免個資外洩。\n'
            '- 送出後會得到案件編號，管理員可用它更新認領狀態。'
        )

    left, right = st.columns([1.1, 1], gap='large')
    with left, st.container(border=True):
        section_title('標記物品位置', 'STEP 1')
        landmark = location_picker()
    with right, st.container(border=True):
        section_title('填寫物品資訊', 'STEP 2')
        report_form(landmark)