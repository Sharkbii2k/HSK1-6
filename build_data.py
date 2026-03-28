import json, re
from pathlib import Path

HSK_FILES = [Path(f'/mnt/data/hsk-level-{i}.json') for i in range(1,7)]
CVDICT_FILE = Path('/mnt/data/CVDICT.u8')
OUT = Path('/mnt/data/hsk_web/hsk-data.json')

BAD_PATTERNS = [
    r'^LT:', r'^họ\b', r'^biến thể', r'^dùng trong ', r'^tên riêng',
    r'^cách nói cũ', r'^phiên bản cũ', r'^viết tắt', r'^cách viết cũ',
    r'^cùng nghĩa với', r'^xem ', r'^âm đọc', r'^trợ từ ngữ khí',
]
BAD_RE = re.compile('|'.join(BAD_PATTERNS), re.I)
HAN_RE = re.compile(r'[\u3400-\u9fff]')

MANUAL = {
    '百':'trăm', '白':'trắng', '个':'lượng từ phổ biến', '里':'bên trong', '吗':'trợ từ nghi vấn',
    '那':'kia; đó', '和':'và; cùng với', '本':'quyển; vốn; gốc', '哪':'nào; cái nào', '回':'trở về; lần',
    '会':'biết; có thể; cuộc họp', '点':'điểm; giờ; một chút', '都':'đều; tất cả', '读':'đọc', '多':'nhiều',
    '二':'hai', '两':'hai; đôi', '零':'số không', '一':'một', '五':'năm', '七':'bảy', '三':'ba', '四':'bốn',
    '六':'sáu', '九':'chín', '十':'mười', '八':'tám', '呢':'trợ từ ngữ khí', '喂':'a lô; này', '得':'được; phải',
    '着':'đang; chạm; mặc', '过':'qua; từng', '把':'cầm; nắm; lượng từ', '被':'bị; được', '比':'so với',
    '从':'từ; theo', '别':'đừng; khác', '长':'dài; trưởng', '给':'cho; đưa cho', '还':'vẫn; còn; trả lại',
    '向':'hướng về', '跟':'với; theo', '最':'nhất', '真':'thật; thật sự', '才':'mới', '为':'vì; làm',
    '就':'liền; thì', '离':'cách; rời khỏi', '让':'để; nhường; khiến', '往':'đi về', '吧':'nhé; nhé?',
    '了':'rồi; trợ từ hoàn thành', '在':'ở; đang', '要':'muốn; cần', '有':'có', '是':'là', '不':'không',
    '没':'không; chưa', '很':'rất', '又':'lại; vừa', '再':'lại; thêm lần nữa', '像':'giống; như',
    '当':'làm; đang', '对':'đúng; đối với', '到':'đến', '等':'đợi; v.v.', '发':'phát; gửi', '菜':'rau; món ăn'
}


def parse_cvdict(path: Path):
    out = {}
    rx = re.compile(r'^(\S+)\s+(\S+)\s+\[(.*?)\]\s+/(.*)/\s*$')
    with path.open(encoding='utf-8') as f:
        for line in f:
            if not line.strip() or line.startswith('#'):
                continue
            m = rx.match(line.rstrip('\n'))
            if not m:
                continue
            trad, simp, pinyin, defs = m.groups()
            defs = [d.strip() for d in defs.split('/') if d.strip()]
            out.setdefault(simp, defs)
    return out


def clean_def(d: str) -> str:
    d = re.sub(r'\bLT:.*$', '', d).strip()
    d = re.sub(r'\[[^\]]*\]', '', d).strip()
    d = d.replace('|', '').replace('（', '(').replace('）', ')')
    d = d.replace('(;', ';').replace('(; ', '; ').replace(')(', '; ')
    d = re.sub(r'\s+', ' ', d).strip(' ,;')
    d = re.sub(r'\s*;\s*', '; ', d)
    return d


def maybe_use_english(vn: str, en: str) -> bool:
    if not en:
        return False
    if HAN_RE.search(vn):
        return True
    if '(;' in vn or ' ;' in vn or len(vn) > 95:
        return True
    if vn.lower().startswith(('quận ', 'thành phố ', 'huyện ')) and len(en) < 40:
        return True
    return False


def choose_meaning(hanzi: str, defs, en_translations):
    en = ', '.join(en_translations[:2]).strip()
    if hanzi in MANUAL:
        return MANUAL[hanzi], 'vn'
    cleaned = [clean_def(d) for d in defs if clean_def(d)]
    preferred = [d for d in cleaned if not BAD_RE.search(d)]
    final = []
    seen = set()
    for d in preferred:
        key = d.lower()
        if len(d) < 2 or key in seen or d.startswith('CL:'):
            continue
        final.append(d)
        seen.add(key)
        if len(final) >= 2:
            break
    if final:
        vn = '; '.join(final)
        if maybe_use_english(vn, en):
            return en, 'en'
        return vn, 'vn'
    return en, 'en'


def main():
    cv = parse_cvdict(CVDICT_FILE)
    data = {}
    summary = {}
    for level, file in enumerate(HSK_FILES, start=1):
        arr = json.loads(file.read_text(encoding='utf-8'))
        out = []
        vn_count = 0
        en_count = 0
        for i, item in enumerate(arr, start=1):
            defs = cv.get(item['hanzi'], [])
            meaning, source = choose_meaning(item['hanzi'], defs, item.get('translations', []))
            if source == 'vn':
                vn_count += 1
            else:
                en_count += 1
            out.append({
                'stt': i,
                'hanzi': item['hanzi'],
                'pinyin': item['pinyin'],
                'meaning': meaning,
                'english': ', '.join(item.get('translations', [])[:3]),
            })
        data[f'HSK{level}'] = out
        summary[f'HSK{level}'] = {'count': len(out), 'vn_meanings': vn_count, 'english_fallbacks': en_count}
    OUT.write_text(json.dumps({'levels': data, 'summary': summary}, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
