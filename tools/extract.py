"""기말 범위 PDF에서 조문별 노트 데이터를 뽑는다.

사용법: python3 tools/extract.py <PDF 폴더> <출력 json>

- 굵은 글씨: 한컴 PDF는 같은 글자를 채우기(fill) + 외곽선(stroke)으로 두 번 그려 볼드를 표현한다.
  texttrace에서 stroke로 그려진 글자 위치를 모아 볼드로 판정한다.
- 밑줄: 글자 기준선 바로 아래의 가는 가로선(drawings)으로 판정한다.
- 작은 글씨: 8.2pt 미만.
- 파란 개정일자(<개정 …>, [전문개정 …])는 강조가 아니므로 숨긴다.
- 손필기: FreeText 주석은 메모로, 가는 Ink 선은 그 아래 글자에 '손 밑줄'(h) 표시로 붙인다.
"""
import fitz, re, json, sys, os, unicodedata

SRC, OUT = sys.argv[1], sys.argv[2]

UNITS = [
    dict(id='def', name='제2조 정의 (21의3 ~ 35)', short='정의',
         file='제1장 도로교통법 - 제2조 정의까지- 2026-00921외부 유출금지.pdf', start_page=19, start_y=90),
    dict(id='a3', name='제3조 ~ 제42조', short='3~42조',
         file='제1장 도로교통법 - 제3조 to 42조까지- 2026-0803외부 유출금지 (1).pdf', start_page=1, start_y=0),
    dict(id='a43', name='제43조 ~ 벌칙', short='43조~벌칙',
         file='제1장 도로교통법 - 제43조 to벌칙끝까지- 2026-1109외부 유출금지.pdf', start_page=1, start_y=0),
    dict(id='tc', name='교통사고처리특례법', short='교특법',
         file='제2장 교통사고처리특례법 2026 외부 유출금지-1110.pdf', start_page=1, start_y=0),
]

SMALL = 8.2
# 앞지르기 그림 필기(제2조 PDF 23쪽)는 29호 앞지르기에 속한다 (원본 이미지 확인)
NOTE_MOVES = [
    ('def', 23, '(손으로 그린 그림 필기', '29호'),
    ('def', 23, '1번은 그냥 차로변경', '29호'),
    ('def', 23, '2번처럼', '29호'),
]
AMEND_RE = re.compile(r'(개정|신설|시행일|삭제|전문개정|본조신설|제목개정|타법개정|일부개정)')
MARKER_RE = re.compile(r'^\s*([①-⑳]|\d+\)|\d+(의\d+)?\.(?=\s*[^\s\d>\]])|[가-하]\.(?=\s+\S)|\(\d+\)|\([가-하]\)|제\d+조|※|-|–|·|○|●|■|□|▶|◆|◇|▪|•|<|\[|【|\*)')
HEAD_RE = re.compile(r'^\s*(제\d+조(의\d+)?)\s*\(([^)]{1,60})\)')
DEF_RE = re.compile(r'^\s*(\d+(의\d+)?)\.\s*[“"]([^”"]{1,30})[”"]')


def norm(ch):
    if ch in ('ᆞ', 'ㆍ', '·', '‧', '・', '∙'):
        return '·'
    return unicodedata.normalize('NFC', ch)


def color_cat(c):
    if isinstance(c, int):
        r, g, b = (c >> 16) & 255, (c >> 8) & 255, c & 255
    else:
        r, g, b = [int(round(x * 255)) for x in c]
    if r < 60 and g < 60 and b < 60:
        return ''
    if b > 180 and r < 80 and g < 80:
        return 'blue'
    if r > 140 and g < 90 and b < 90:
        return 'red'
    if g > 100 and r < 90 and b < 90:
        return 'green'
    return 'color'


def page_strokes(page):
    """stroke로 그려진 글자 원점 집합 (가짜 볼드 판정용)"""
    s = set()
    for t in page.get_texttrace():
        if t['type'] in (1, 2):
            for ch in t['chars']:
                o = ch[2]
                s.add((round(o[0] * 2) / 2, round(o[1] * 2) / 2))
    return s


def page_hlines(page):
    segs = []
    for d in page.get_drawings():
        for it in d['items']:
            if it[0] == 'l':
                p1, p2 = it[1], it[2]
                if abs(p1.y - p2.y) < 0.8 and abs(p1.x - p2.x) > 4:
                    segs.append((min(p1.x, p2.x), max(p1.x, p2.x), (p1.y + p2.y) / 2))
            elif it[0] == 're':
                r = it[1]
                if r.height < 1.3 and r.width > 4:
                    segs.append((r.x0, r.x1, (r.y0 + r.y1) / 2))
    return segs


def underlined(cx, base, segs):
    for x0, x1, y in segs:
        if x0 - 0.5 <= cx <= x1 + 0.5 and 0.4 <= y - base <= 3.6:
            return True
    return False


def runs_from_chars(chars):
    """chars: list of dict(c, f) -> [[text, flags], ...]"""
    runs = []
    for ch in chars:
        if runs and runs[-1][1] == ch['f']:
            runs[-1][0] += ch['c']
        else:
            runs.append([ch['c'], ch['f']])
    return runs


def flags_for(ch, span, strokes, segs, inks):
    f = ''
    o = ch['origin']
    key = (round(o[0] * 2) / 2, round(o[1] * 2) / 2)
    if key in strokes or span['flags'] & 16 or 'Bold' in span['font']:
        f += 'b'
    cx = (ch['bbox'][0] + ch['bbox'][2]) / 2
    if underlined(cx, o[1], segs):
        f += 'u'
    if span['size'] < SMALL:
        f += 's'
    cc = color_cat(span['color'])
    if cc == 'red':
        f += 'r'
    elif cc == 'green':
        f += 'g'
    elif cc == 'blue':
        f += 'l'
    elif cc == 'color':
        f += 'c'
    # 손필기 밑줄/괄호
    cy = (ch['bbox'][1] + ch['bbox'][3]) / 2
    for ink in inks:
        x0, y0, x1, y1 = ink
        if (y1 - y0) < 9 and (x1 - x0) > 15:  # 가로 밑줄
            if x0 - 1 <= cx <= x1 + 1 and -5 <= y0 - ch['bbox'][3] <= 9:
                f += 'h'
                break
        elif (x1 - x0) < 14 and (y1 - y0) > 30:  # 세로 괄호선 -> 옆 줄들 묶음
            if y0 - 2 <= cy <= y1 + 2:
                f += 'h'
                break
    return f


def extract_unit(u):
    doc = fitz.open(os.path.join(SRC, u['file']))
    items = []  # page-ordered items
    for pi in range(u['start_page'] - 1, doc.page_count):
        page = doc[pi]
        pno = pi + 1
        miny = u['start_y'] if pno == u['start_page'] else 0
        strokes = page_strokes(page)
        segs = page_hlines(page)
        inks, notes, free_rects = [], [], []
        for a in page.annots() or []:
            r = a.rect
            if r.y1 <= miny:
                continue
            if a.type[1] == 'Ink':
                if r.x0 > 480:  # 오른쪽 여백 손글씨(예: 중간고사 '시험 범위' 표시)는 제외
                    continue
                inks.append((r.x0, r.y0, r.x1, r.y1))
            elif a.type[1] == 'FreeText':
                txt = (a.info.get('content') or '').strip()
                if txt:
                    notes.append(dict(k='note', text=txt, page=pno, y=r.y0, x=r.x0))
                free_rects.append(fitz.Rect(r))
        # 그림처럼 큰 Ink(밑줄·괄호가 아닌 것)는 '그림 필기'로 표시
        big_inks = [i for i in inks if (i[2] - i[0]) > 25 and (i[3] - i[1]) > 25]
        if big_inks:
            y = min(i[1] for i in big_inks)
            notes.append(dict(k='note', text='(손으로 그린 그림 필기 — 원본 페이지 참고)', page=pno, y=y, x=0, drawing=True))
        tables = []
        try:
            for t in page.find_tables().tables:
                if t.bbox[3] <= miny:
                    continue
                # 진짜 표만: 2행 2열 이상 + 글자 30자 이상 (테두리 상자·개정일자 오검출 제외)
                cells = [c for r in t.extract() for c in r if c]
                if t.row_count < 2 or t.col_count < 2 or sum(len(c) for c in cells) < 30:
                    continue
                tables.append(t)
        except Exception:
            pass
        tboxes = [fitz.Rect(t.bbox) for t in tables]
        # 표 안 글자는 셀 단위로
        cell_chars = {}
        lines = []
        raw = page.get_text('rawdict')
        for b in raw['blocks']:
            for l in b.get('lines', []):
                if l['dir'][0] < 0.9:
                    continue
                lb = fitz.Rect(l['bbox'])
                if lb.y0 < miny:
                    continue
                # FreeText 메모가 본문 텍스트로도 잡히는 경우 제거
                if any(abs(lb & fr) > 0.5 * abs(lb) for fr in free_rects):
                    continue
                chars = []
                sizes = []
                for sp in l['spans']:
                    for ch in sp['chars']:
                        c = norm(ch['c'])
                        f = flags_for(ch, sp, strokes, segs, inks)
                        cb = fitz.Rect(ch['bbox'])
                        cpt = fitz.Point((cb.x0 + cb.x1) / 2, (cb.y0 + cb.y1) / 2)
                        tin = None
                        for ti, tb in enumerate(tboxes):
                            if cpt in tb:
                                tin = ti
                                break
                        small = sp['size'] < SMALL
                        rec = dict(c=c, f=f, small=small, size=sp['size'], x=cb.x0, y=cb.y0, y1=cb.y1)
                        if tin is not None:
                            cell_chars.setdefault(tin, []).append(rec)
                        else:
                            chars.append(rec)
                            if c.strip():
                                sizes.append(sp['size'])
                txt = ''.join(c['c'] for c in chars)
                if not txt.strip():
                    continue
                if re.fullmatch(r'\s*-\s*\d+\s*-\s*', txt) and lb.y0 > 760:
                    continue  # 쪽 번호
                nonsp = [c for c in chars if c['c'].strip()]
                small_ratio = sum(1 for c in nonsp if c['small']) / max(1, len(nonsp))
                lines.append(dict(k='line', page=pno, y=lb.y0, x=lb.x0, y1=lb.y1, chars=chars,
                                  small=small_ratio > 0.6, size=max(sizes) if sizes else 9))
        # 표 셀 구성
        for ti, t in enumerate(tables):
            rows = []
            chs = cell_chars.get(ti, [])
            for row in t.rows:
                rr = []
                for cell in row.cells:
                    if cell is None:
                        rr.append(None)
                        continue
                    cr = fitz.Rect(cell)
                    inside = [c for c in chs if fitz.Point(c['x'] + 1, (c['y'] + c['y1']) / 2) in cr]
                    # 글자 세로 중심으로 줄을 묶고, 줄 안에서는 x 순서
                    inside.sort(key=lambda c: (c['y'] + c['y1']) / 2)
                    rows_ = []
                    for c in inside:
                        yc = (c['y'] + c['y1']) / 2
                        h = max(4, c['y1'] - c['y'])
                        if rows_ and abs(yc - rows_[-1]['yc']) < h * 0.55:
                            rows_[-1]['cs'].append(c)
                        else:
                            rows_.append(dict(yc=yc, cs=[c]))
                    out = []
                    for ri, rw in enumerate(rows_):
                        rw['cs'].sort(key=lambda c: c['x'])
                        if out and not out[-1]['c'].endswith(' '):
                            out.append(dict(c=' ', f='', small=False))
                        out.extend(rw['cs'])
                    rr.append(clean_runs(runs_from_chars(out)))
                rows.append(rr)
            nonsp = [c for c in chs if c['c'].strip()]
            items.append(dict(k='table', page=pno, y=t.bbox[1], x=t.bbox[0], rows=rows,
                              bbox=[round(v, 1) for v in t.bbox],
                              small=(sum(1 for c in nonsp if c['small']) / max(1, len(nonsp))) > 0.6))
        items.extend(lines)
        items.extend(notes)
    return doc, items


def clean_runs(runs):
    """파란 개정일자 제거, 공백 정리"""
    out = []
    for t, f in runs:
        if 'l' in f and AMEND_RE.search(t or ''):
            continue
        out.append([t, f])
    # 개정 꺾쇠가 여러 run으로 쪼개진 경우: 파란 run 중 날짜·꺾쇠만 있는 것도 제거
    out2 = []
    for t, f in out:
        if 'l' in f and re.fullmatch(r'[\s\d\.,<>\[\]:~]*', t):
            continue
        out2.append([t, f])
    # 이웃 run 병합
    merged = []
    for t, f in out2:
        if merged and merged[-1][1] == f:
            merged[-1][0] += t
        else:
            merged.append([t, f])
    return merged


def size_counts(runs):
    """(전체 글자 수, 작은 글씨 글자 수) — 교수님이 단 '(※…)' 코멘트와 '※' 이후는 빼고 센다"""
    text = ''.join(t for t, _ in runs)
    flags = []
    for t, f in runs:
        flags.extend([f] * len(t))
    skip = [False] * len(text)
    for m in re.finditer(r'\(\s*※[^)]*\)?|※.*$', text):
        for i in range(m.start(), m.end()):
            skip[i] = True
    tot = sm = 0
    for i, ch in enumerate(text):
        if skip[i] or not ch.strip():
            continue
        tot += 1
        if 's' in flags[i]:
            sm += 1
    return tot, sm


def slice_runs_simple(runs, a, b):
    out, pos = [], 0
    for t, f in runs:
        s0, e0 = pos, pos + len(t)
        lo, hi = max(a, s0), min(b, e0)
        if lo < hi:
            out.append([t[lo - s0:hi - s0], f])
        pos = e0
    return out


def text_of(runs):
    return ''.join(t for t, _ in runs)


def build_paragraphs(items):
    """페이지별 항목을 읽는 순서로 정렬하고 줄을 문단으로 묶는다."""
    items.sort(key=lambda it: (it['page'], round(it['y'] / 4), it['x']))
    out = []
    cur = None
    for it in items:
        if it['k'] != 'line':
            if cur:
                out.append(cur)
                cur = None
            out.append(it)
            continue
        txt = ''.join(c['c'] for c in it['chars'])
        starts_new = (
            cur is None
            or it['page'] != cur['page_end']
            or MARKER_RE.match(txt) is not None
            or (it['small'] != cur['small'] and re.search(r'(다\.|\)|>|\])\s*$', cur['last_text']))
            or it['y'] - cur['y_end'] > max(8, it['size'] * 1.25) + (it['y1'] - it['y'])
            or re.search(r'(다\.|\)|>|\])\s*$', cur['last_text'])
        )
        # 페이지가 넘어가도 문장이 안 끝났으면 이어 붙인다
        if cur is not None and it['page'] == cur['page_end'] + 1 and not MARKER_RE.match(txt) \
                and it['small'] == cur['small'] and not re.search(r'(다\.|\)|>|\])\s*$', cur['last_text']):
            starts_new = False
        if starts_new:
            if cur:
                out.append(cur)
            cur = dict(k='p', page=it['page'], page_end=it['page'], y=it['y'], y_end=it['y'],
                       chars=list(it['chars']), small=it['small'], last_text=txt)
        else:
            # 줄끝 공백이 없으면 단어가 줄바꿈으로 끊긴 것 -> 붙여 쓴다
            if cur['chars'] and not cur['chars'][-1]['c'].endswith(' ') and txt[:1] != ' ':
                pass
            cur['chars'].extend(it['chars'])
            cur['y_end'] = it['y']
            cur['page_end'] = it['page']
            cur['last_text'] = txt
    if cur:
        out.append(cur)
    res = []
    for it in out:
        if it['k'] == 'p':
            runs = clean_runs(runs_from_chars(it['chars']))
            t = re.sub(r'\s+', ' ', text_of(runs)).strip()
            if not t:
                continue
            # 문단 전체가 개정일자 표기면 제거
            if re.fullmatch(r'[\[<(]?\s*(전문개정|본조신설|제목개정|시행일|개정|신설|삭제|타법개정)[^\]>)]*[\]>)]?.*', t) and len(t) < 60:
                continue
            sq = squash(runs)
            tot, sm = size_counts(sq)
            res.append(dict(k='p', page=it['page'], y=it['y'], small=tot > 0 and sm / tot > 0.6, runs=sq))
        else:
            res.append(it)
    return res


def squash(runs):
    """연속 공백 정리 + 앞뒤 공백 제거"""
    out = []
    for t, f in runs:
        t = re.sub(r'\s+', ' ', t)
        if out and out[-1][0].endswith(' ') and t.startswith(' '):
            t = t[1:]
        if not t:
            continue
        if out and out[-1][1] == f:
            out[-1][0] += t
        else:
            out.append([t, f])
    if out:
        out[0][0] = out[0][0].lstrip()
        out[-1][0] = out[-1][0].rstrip()
    return [r for r in out if r[0]]


def art_num(s):
    m = re.search(r'(\d+)(?:조)?(?:의(\d+))?', s)
    return (int(m.group(1)), int(m.group(2) or 0)) if m else (0, 0)


def head_candidate(unit, bl):
    """조문 제목 후보면 (번호문자열, 제목, bu여부) 반환"""
    if bl['k'] != 'p' or not bl['runs']:
        return None
    t = text_of(bl['runs'])
    f0 = bl['runs'][0][1]
    bu = 'b' in f0 and 'u' in f0
    if unit['id'] == 'def':
        m = DEF_RE.match(t)
        return (m.group(1) + '호', m.group(3), bu) if m else None
    m = HEAD_RE.match(t)
    if not m:
        return None
    body_after = HEAD_RE.sub('', t, count=1).lstrip()
    if re.match(r'^①?\s*법\s*제\d+조', body_after):
        return (m.group(1), m.group(3), None)  # 시행령·시행규칙 -> 항상 인용
    return (m.group(1), m.group(3), bu)


def sectionize(unit, blocks):
    # 1차: 굵게+밑줄 제목 = 확실한 조문(앵커). 2차: 앵커 사이에서 번호가 순서대로 이어지는 제목도 조문으로 인정
    cands = [head_candidate(unit, b) for b in blocks]
    anchors = [i for i, c in enumerate(cands) if c and c[2]]
    real_idx = set(anchors)
    last = (0, 0)
    for i, c in enumerate(cands):
        if not c:
            continue
        if i in real_idx:
            last = art_num(c[0])
            continue
        if c[2] is None:
            continue
        nxt = next((art_num(cands[j][0]) for j in anchors if j > i), (10 ** 6, 0))
        n = art_num(c[0])
        if last < n < nxt:
            real_idx.add(i)
            last = n
    sections = []
    cur = dict(id=f"{unit['id']}-intro", no='', title='들어가며', page=blocks[0]['page'] if blocks else 1, blocks=[])
    for i, bl in enumerate(blocks):
        head = None
        if cands[i]:
            if i in real_idx:
                head = (cands[i][0], cands[i][1], '')
            else:
                bl['quote'] = True  # 인용된 조문 제목(시행령·다른 법 등) -> 소제목으로 표시
        if head:
            if cur['blocks'] or cur['id'].endswith('intro') is False:
                sections.append(cur)
            no, title, full = head
            sid = f"{unit['id']}-{len(sections)}"
            cur = dict(id=sid, no=no, title=title, page=bl['page'], blocks=[], head_small=bl['small'])
            # 제목 줄 뒤에 같은 문단으로 본문이 이어지는 경우가 있어 블록으로도 넣는다
            cur['blocks'].append(dict(bl, head=True))
        else:
            cur['blocks'].append(bl)
    sections.append(cur)
    # 위치만으로는 잘못 붙는 손필기 메모를 원본 이미지 기준으로 옮긴다 (unit, 쪽, 메모 앞부분, 옮길 조문 번호)
    for uid, pg, prefix, target in NOTE_MOVES:
        if uid != unit['id']:
            continue
        dest = next((s for s in sections if s['no'] == target), None)
        if not dest:
            continue
        for s in sections:
            if s is dest:
                continue
            for b in list(s['blocks']):
                if b['k'] == 'note' and b['page'] == pg and b['text'].startswith(prefix):
                    s['blocks'].remove(b)
                    dest['blocks'].append(b)
    sections = [s for s in sections if s['blocks']]
    # 작은 글씨 조문 판정: 본문(표·메모·※ 제외) 대부분이 작은 글씨
    for s in sections:
        # 작은 글씨 조문 = 제목·※·인용을 빼고 보통 크기 본문이 거의 없는 조문
        normal = 0
        for b in s['blocks']:
            if b['k'] != 'p' or b.get('quote') or text_of(b['runs']).lstrip().startswith('※'):
                continue
            runs = b['runs']
            if b.get('head'):
                t = text_of(runs)
                m = HEAD_RE.match(t)
                if m:
                    runs = slice_runs_simple(runs, m.end(), len(t))
            tot, sm = size_counts(runs)
            normal += tot - sm
        s['small'] = normal < 25
        for b in s['blocks']:
            b.pop('y', None)
            b.pop('x', None)
    return sections


def main():
    data = dict(units=[])
    for u in UNITS:
        doc, items = extract_unit(u)
        blocks = build_paragraphs(items)
        secs = sectionize(u, blocks)
        pages = list(range(u['start_page'], doc.page_count + 1))
        data['units'].append(dict(id=u['id'], name=u['name'], short=u['short'], pages=pages, sections=secs))
        print(u['id'], 'sections', len(secs), 'blocks', len(blocks))
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=0)


if __name__ == '__main__':
    main()
