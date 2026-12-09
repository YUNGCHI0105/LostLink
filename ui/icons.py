"""像素風圖示：以 16×16 字元格繪製，輸出 SVG（縮放不失真）。

每個字元代表一格像素的顏色，'.' 為透明。
'K' 是外框，使用 currentColor，會跟著文字顏色在淺色／深色模式間切換。
"""
from functools import lru_cache

from PIL import Image

PALETTE = {
    'K': 'currentColor',
    'B': '#0095F6',  # 主色：淺藍
    'D': '#0062B8',  # 深藍
    'L': '#8FD3FF',  # 亮藍
    'P': '#D9F0FF',  # 粉藍
    'W': '#FFFFFF',
    'Y': '#FFC83D',  # 點綴黃
    'R': '#FF6B6B',  # 點綴紅
    'G': '#A3B1C2',  # 灰
}

ICONS = {
    'search': [
        '................',
        '....KKKKK.......',
        '...KLLLLLK......',
        '..KLWWLLLLK.....',
        '..KLWLLLLLK.....',
        '..KLLLLLLLK.....',
        '..KLLLLLLLK.....',
        '..KLLLLLLLK.....',
        '...KLLLLLK......',
        '....KKKKKBB.....',
        '.........BBB....',
        '..........BBB...',
        '...........BBB..',
        '............BB..',
        '................',
        '................',
    ],
    'camera': [
        '................',
        '................',
        '.....KKKK.......',
        '....KBBBBK......',
        '.KKKKKKKKKKKKKK.',
        '.KBBBBBBBBBBYYK.',
        '.KBBBBKKKKBBBBK.',
        '.KBBBKLLLLKBBBK.',
        '.KBBKLWLLLLKBBK.',
        '.KBBKLLLLLLKBBK.',
        '.KBBKLLLLLLKBBK.',
        '.KBBBKLLLLKBBBK.',
        '.KBBBBKKKKBBBBK.',
        '.KKKKKKKKKKKKKK.',
        '................',
        '................',
    ],
    'chat': [
        '................',
        '................',
        '..KKKKKKKKKKKK..',
        '.KLLLLLLLLLLLLK.',
        '.KLLLLLLLLLLLLK.',
        '.KLLLLLLLLLLLLK.',
        '.KLBBLLBBLLBBLK.',
        '.KLBBLLBBLLBBLK.',
        '.KLLLLLLLLLLLLK.',
        '.KLLLLLLLLLLLLK.',
        '..KKKLLKKKKKKK..',
        '....KLK.........',
        '...KK...........',
        '................',
        '................',
        '................',
    ],
    'bag': [
        '................',
        '......KKKK......',
        '.....K....K.....',
        '.....K....K.....',
        '..KKKKKKKKKKKK..',
        '..KLBBBBBBBBBK..',
        '..KLBKBBBBKBBK..',
        '..KLBBBBBBBBBK..',
        '..KLBBBBBBBBBK..',
        '..KLBBBYYBBBBK..',
        '..KLBBBYYBBBBK..',
        '..KLBBBBBBBBBK..',
        '..KLBBBBBBBBBK..',
        '..KKKKKKKKKKKK..',
        '................',
        '................',
    ],
    'shield': [
        '................',
        '.......KK.......',
        '.....KKBBKK.....',
        '...KKBBBBBBKK...',
        '..KBBBBBBBBBBK..',
        '..KBBBBBBBBBBK..',
        '..KBBBBBBBWBBK..',
        '..KBBBBBBWWBBK..',
        '..KBBWBBWWBBBK..',
        '..KBBWWWWBBBBK..',
        '...KBBWWBBBBK...',
        '...KBBBBBBBBK...',
        '....KBBBBBBK....',
        '.....KBBBBK.....',
        '......KKKK......',
        '................',
    ],
    'pin': [
        '................',
        '.....KKKKKK.....',
        '....KRRRRRRK....',
        '...KRRRRRRRRK...',
        '...KRRRKKRRRK...',
        '...KRRKWWKRRK...',
        '...KRRKWWKRRK...',
        '...KRRRKKRRRK...',
        '...KRRRRRRRRK...',
        '....KRRRRRRK....',
        '.....KRRRRK.....',
        '......KRRK......',
        '.......KK.......',
        '................',
        '................',
        '................',
    ],
    'calendar': [
        '................',
        '....KK....KK....',
        '..KKKKKKKKKKKK..',
        '..KBBBBBBBBBBK..',
        '..KBBBBBBBBBBK..',
        '..KKKKKKKKKKKK..',
        '..KWWWWWWWWWWK..',
        '..KWLLWLLWLLWK..',
        '..KWLLWLLWLLWK..',
        '..KWWWWWWWWWWK..',
        '..KWLLWLLWRRWK..',
        '..KWLLWLLWRRWK..',
        '..KWWWWWWWWWWK..',
        '..KKKKKKKKKKKK..',
        '................',
        '................',
    ],
    'house': [
        '................',
        '.......KK.......',
        '......KBBK......',
        '.....KBBBBK.....',
        '....KBBBBBBK....',
        '...KBBBBBBBBK...',
        '..KKKKKKKKKKKK..',
        '...KWWWWWWWWK...',
        '...KWLLWWYYWK...',
        '...KWLLWWYYWK...',
        '...KWWWWWYYWK...',
        '...KWWWWWYYWK...',
        '...KKKKKKKKKK...',
        '................',
        '................',
        '................',
    ],
    'headphones': [
        '................',
        '................',
        '.....KKKKKK.....',
        '...KKBBBBBBKK...',
        '..KBBK....KBBK..',
        '..KBK......KBK..',
        '.KBK........KBK.',
        '.KBK........KBK.',
        'KKKKK......KKKKK',
        'KLLBK......KBLLK',
        'KLLBK......KBLLK',
        'KLLBK......KBLLK',
        'KLLBK......KBLLK',
        'KKKKK......KKKKK',
        '................',
        '................',
    ],
    'book': [
        '................',
        '................',
        '..KKKKKKKKKKK...',
        '..KDBBBBBBBBBK..',
        '..KDWWWWWWWBBK..',
        '..KDBBBBBBBBBK..',
        '..KDWWWWWBBBBK..',
        '..KDBBBBBBBBBK..',
        '..KDBBBBBBBBBK..',
        '..KDBBBBBBBBBK..',
        '..KDBBBBBBBBBK..',
        '..KKKKKKKKKKKK..',
        '..KWWWWWWWWWWK..',
        '...KKKKKKKKKKK..',
        '................',
        '................',
    ],
    'shirt': [
        '................',
        '................',
        '....KKK..KKK....',
        '..KKLLLKKLLLKK..',
        '.KLLLLLLLLLLLLK.',
        'KLLLLLLLLLLLLLLK',
        'KLLLKLLLLLLKLLLK',
        '.KKKKLLLLLLKKKK.',
        '....KLLLLLLK....',
        '....KLLLLLLK....',
        '....KLLLLLLK....',
        '....KLLLLLLK....',
        '....KLLLLLLK....',
        '....KKKKKKKK....',
        '................',
        '................',
    ],
    'bottle': [
        '......KKKK......',
        '......KGGK......',
        '.....KKKKKK.....',
        '.....KLLLLK.....',
        '....KLLLLLLK....',
        '....KWLLLLLK....',
        '....KWLLLLLK....',
        '....KBBBBBBK....',
        '....KBBBBBBK....',
        '....KWBBBBBK....',
        '....KWBBBBBK....',
        '....KBBBBBBK....',
        '....KBBBBBBK....',
        '....KBBBBBBK....',
        '.....KKKKKK.....',
        '................',
    ],
    'wallet': [
        '................',
        '................',
        '................',
        '..KKKKKKKKKKK...',
        '.KYYYYYYYYYYYK..',
        '.KKKKKKKKKKKKKK.',
        '.KBBBBBBBBBBBBK.',
        '.KBBBBBBBBKKKKK.',
        '.KBBBBBBBKWWYWK.',
        '.KBBBBBBBKWWWWK.',
        '.KBBBBBBBBKKKKK.',
        '.KBBBBBBBBBBBBK.',
        '.KKKKKKKKKKKKKK.',
        '................',
        '................',
        '................',
    ],
    'box': [
        '................',
        '................',
        '..KKKKKKKKKKKK..',
        '..KYYYYBBYYYYK..',
        '..KYYYYBBYYYYK..',
        '..KKKKKKKKKKKK..',
        '..KYYYYBBYYYYK..',
        '..KYYYYBBYYYYK..',
        '..KYYYYBBYYYYK..',
        '..KYYYYBBYYYYK..',
        '..KYYYYBBYYYYK..',
        '..KYYYYBBYYYYK..',
        '..KYYYYBBYYYYK..',
        '..KKKKKKKKKKKK..',
        '................',
        '................',
    ],
    'tag': [
        '................',
        '................',
        '................',
        '................',
        '....KKKKKKKKKKK.',
        '...KYYYYYYYYYYK.',
        '..KYYYYYYYYYYYK.',
        '.KYYKKYYDDDDYYK.',
        '.KYYKKYYYYYYYYK.',
        '..KYYYYYYDDDYYK.',
        '...KYYYYYYYYYYK.',
        '....KKKKKKKKKKK.',
        '................',
        '................',
        '................',
        '................',
    ],
}

CATEGORY_ICON_NAMES = {
    '電子產品': 'headphones', '文具書籍': 'book', '衣物配件': 'shirt',
    '水壺餐具': 'bottle', '錢包證件': 'wallet', '其他': 'box',
}

for _name, _rows in ICONS.items():
    assert len(_rows) == 16 and all(len(r) == 16 for r in _rows), _name


@lru_cache(maxsize=None)
def _rects(name):
    """把每一列相同顏色的連續像素合併成一個 <rect>，減少 SVG 大小。"""
    parts = []
    for y, row in enumerate(ICONS[name]):
        x = 0
        while x < 16:
            ch = row[x]
            run = 1
            while x + run < 16 and row[x + run] == ch:
                run += 1
            if ch != '.':
                parts.append(f'<rect x="{x}" y="{y}" width="{run}" height="1" fill="{PALETTE[ch]}"/>')
            x += run
    return ''.join(parts)


def icon(name, size=20, css_class='ll-icon'):
    """回傳 SVG 字串，用 ui.common.raw() 輸出（st.html 會濾掉 SVG）。"""
    return (f'<svg class="{css_class}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" '
            f'width="{size}" height="{size}" shape-rendering="crispEdges" aria-hidden="true">'
            f'{_rects(name)}</svg>')


def category_icon(category, size=20):
    return icon(CATEGORY_ICON_NAMES.get(category, 'box'), size)


def favicon(name='search', scale=4, outline='#0B2540'):
    """產生分頁小圖示（PIL Image），外框改用固定深色。"""
    img = Image.new('RGBA', (16 * scale, 16 * scale), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(ICONS[name]):
        for x, ch in enumerate(row):
            if ch == '.':
                continue
            color = outline if ch == 'K' else PALETTE[ch]
            rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
            for dy in range(scale):
                for dx in range(scale):
                    px[x * scale + dx, y * scale + dy] = rgb
    return img
