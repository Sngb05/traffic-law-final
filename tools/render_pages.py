"""원본 페이지 이미지(손필기 포함)와 표 이미지를 만든다.
사용법: python3 tools/render_pages.py <PDF 폴더> <notes.json> <출력 폴더>"""
import fitz, json, os, sys
SRC, NOTES, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, os.path.dirname(__file__))
from extract import UNITS
os.makedirs(OUT, exist_ok=True)
data = json.load(open(NOTES, encoding='utf-8'))
files = {u['id']: u for u in UNITS}
n = 0
for unit in data['units']:
    u = files[unit['id']]
    doc = fitz.open(os.path.join(SRC, u['file']))
    for pno in unit['pages']:
        page = doc[pno - 1]
        clip = None
        if pno == u['start_page'] and u['start_y']:
            clip = fitz.Rect(0, u['start_y'], page.rect.width, page.rect.height)  # 중간고사 범위는 잘라낸다
        pix = page.get_pixmap(matrix=fitz.Matrix(1.7, 1.7), clip=clip, annots=True)
        pix.save(os.path.join(OUT, f"{unit['id']}-p{pno}.jpg"), jpg_quality=72)
        n += 1
    ti = 0
    for s in unit['sections']:
        for b in s['blocks']:
            if b['k'] == 'table':
                r = fitz.Rect(b['bbox']) + (-3, -3, 3, 3)
                pix = doc[b['page'] - 1].get_pixmap(matrix=fitz.Matrix(2.4, 2.4), clip=r, annots=True)
                name = f"{unit['id']}-t{ti}.jpg"
                pix.save(os.path.join(OUT, name), jpg_quality=80)
                b['img'] = name
                ti += 1
                n += 1
json.dump(data, open(NOTES, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('images', n)
