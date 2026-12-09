"""討論區：貼文動態牆、發文、回覆。"""
import streamlit as st

from services.database import FORUM_MAX_PHOTOS, add_post, add_reply, list_posts, list_replies
from services.storage import remove_photo, ALLOWED_EXTENSIONS
from ui.common import page_header, save_photos, section_title, show_forum_entry

PAGE_SIZE = 10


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


def compose_box():
    with st.container(border=True):
        section_title('發表新貼文', 'NEW POST')
        with st.form('new_post', clear_on_submit=True, border=False):
            author = st.text_input('你的名字 *', value=st.session_state.get('forum_name', ''), max_chars=50)
            content = st.text_area('內容', placeholder='例如：昨天下午在台達館 1 樓遺失一把藍色雨傘，有人看到嗎？',
                                   max_chars=2000, height=130)
            files = st.file_uploader(f'附加圖片（選填，最多 {FORUM_MAX_PHOTOS} 張）',
                                     type=ALLOWED_EXTENSIONS, accept_multiple_files=True)
            submitted = st.form_submit_button('發佈', type='primary', width='stretch')
        if submitted and submit_forum(author, content, files):
            st.session_state.forum_flash = '發佈成功！'
            st.session_state.forum_limit = PAGE_SIZE
            st.rerun()


def rules_box():
    with st.container(border=True):
        section_title('發文須知', 'RULES')
        st.markdown(
            '- 描述**時間、地點、外觀特徵**，更容易被認出來。\n'
            '- 請勿張貼電話、學號、證件照片等個人資料。\n'
            '- 撿到東西請優先到「通報拾獲」登記。\n'
            '- 不當留言會由管理員刪除。'
        )


def post_card(post):
    with st.container(border=True):
        show_forum_entry(post['author_name'], post['created_at'], post['content'], post['photos'])
        label = f"查看 {post['reply_count']} 則回覆" if post['reply_count'] else '回覆'
        with st.expander(label):
            for reply in list_replies(post['id']):
                with st.container(border=True):
                    show_forum_entry(reply['author_name'], reply['created_at'], reply['content'], reply['photos'])
            with st.form(f"reply_{post['id']}", clear_on_submit=True):
                author = st.text_input('你的名字 *', value=st.session_state.get('forum_name', ''),
                                       max_chars=50, key=f"reply_author_{post['id']}")
                content = st.text_area('回覆內容', max_chars=2000, key=f"reply_content_{post['id']}",
                                       placeholder='寫下你的回覆…', height=90)
                files = st.file_uploader(f'附加圖片（選填，最多 {FORUM_MAX_PHOTOS} 張）',
                                         type=ALLOWED_EXTENSIONS, accept_multiple_files=True,
                                         key=f"reply_files_{post['id']}")
                submitted = st.form_submit_button('送出回覆')
            if submitted and submit_forum(author, content, files, post_id=post['id']):
                st.session_state.forum_flash = '回覆成功！'
                st.rerun()


def render():
    page_header('chat', '討論區', '遺失了東西、撿到東西不知道交給誰，或想確認某件物品是不是你的？都可以在這裡發問。', 'COMMUNITY')

    flash = st.session_state.pop('forum_flash', None)
    if flash:
        st.toast(flash)

    feed, side = st.columns([2, 1], gap='large')
    with side:
        compose_box()
        rules_box()

    with feed:
        keyword = st.text_input('搜尋貼文', placeholder='搜尋貼文：輸入關鍵字或發文者名字',
                                label_visibility='collapsed')
        posts = list_posts(keyword)
        st.caption(f'共 {len(posts)} 篇貼文')
        if not posts:
            st.info('還沒有貼文，成為第一個發文的人吧！' if not keyword.strip() else '找不到符合的貼文。')
        limit = st.session_state.setdefault('forum_limit', PAGE_SIZE)
        for post in posts[:limit]:
            post_card(post)
        if len(posts) > limit:
            if st.button(f'載入更多（還有 {len(posts) - limit} 篇）', width='stretch'):
                st.session_state.forum_limit = limit + PAGE_SIZE
                st.rerun()
