"""content/ -> docs/data/ 로 사이트 데이터를 만든다.

- notes.json  : 노트(조문별 블록). 표는 이미지 + 강조 문구 목록으로 줄인다.
- cards.json  : 빈칸 카드. 보통 글씨 문장마다 '강조 빈칸' 후보와 '허 찌르기' 후보 위치를 미리 계산.
- questions.json : 객관식·서술형·헷갈리는 짝 (content/questions/*.json 병합 + 검증)
사용법: python3 tools/build.py
"""
import json, re, os, glob, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, 'content')
OUT = os.path.join(ROOT, 'build', 'data')
os.makedirs(OUT, exist_ok=True)

EMPH = set('burgch')
LEAD_RE = re.compile(r'^[\s\-–·•※\(\)\[\]「」『』“”"\'<>:,]*(?:[①-⑳]|\d+(?:의\d+)?[\.\)]|[a-z]\)|[가-하]\.|\(\d+\))?[\s\-–·•\(\)「」“”"\']*')
TRAIL_RE = re.compile(r'[\s,\.\)\]」』”"\'·:;]+$')
JOSA_RE = re.compile(r'(으로서|으로써|에서는|에게는|에서의|으로는|에서|에게|으로|로서|로써|까지|부터|이나|이란|란|은|는|이|가|을|를|의|에|와|과|도|만)$')
VERBISH_RE = re.compile(r'(거나|하|되|있|없|하여|하지|하거|하고|하며|하면|할|함|된|한|해|하는|되는|하게|따라|위하여|대하여|지|려|도록|다|고|며|면|서|어|아|여)$')
SPLIT_CH = set('()（）+※[]「」\n')
STOP = set('하나 등의 시의 그러하지 다음 각 호의 어느 하나에 해당하는 경우 그 이 등 및 또는 따른 따라 대하여 위하여 있는 하는 것 것을 것은 수 때 때에는 같다 말한다 해당 이하 이 조 경우에는 경우에 한다 아니 된다 있다 하여야 다만 그 밖에 밖의 위한 관한 의한 사람 사람은 사람이 다른 같은 모든'.split())

PATTERNS = [
    ('num', r'\d+(?:[\.,]\d+)?\s*(?:킬로미터|미터|센티미터|밀리미터|킬로그램|톤|명|인승|인|만원|원|일|년|개월|시간|분|초|세|퍼센트|%|km/h|km|m|cm|cc|회|배|단계|대|종|호)'),
    ('who', r'(?:시·도경찰청장|시도경찰청장|경찰청장|경찰서장|시장등|시장·군수·구청장|시장·군수|도로관리청|국가경찰위원회|행정안전부장관|국토교통부장관|자치경찰공무원|경찰공무원|모범운전자|도로교통공단|지방자치단체의 장|녹색어머니회|경찰보조자|교육감|특별시장)'),
    ('law', r'(?:대통령령|행정안전부령|국토교통부령|총리령|조례|시행규칙|시행령)'),
    ('range', r'(?:이상|이하|초과|미만|이내)'),
    ('duty', r'(?:하여야 한다|하여서는 아니 된다|아니 된다|할 수 있다|하게 할 수 있다|노력하여야 한다)'),
]


def text_of(runs):
    return ''.join(t for t, _ in runs)


def flags_at(runs):
    out = []
    for t, f in runs:
        out.extend([f] * len(t))
    return out


def split_sentences(runs):
    text = text_of(runs)
    depth, cuts = 0, []
    for i, ch in enumerate(text):
        if ch in '(（':
            depth += 1
        elif ch in ')）':
            depth = max(0, depth - 1)
        elif ch == '.' and i > 0 and text[i - 1] == '다' and depth == 0:
            prev = text[i - 2] if i >= 2 else ' '
            nxt = text[i + 1] if i + 1 < len(text) else ' '
            if not prev.isspace() and nxt.isspace():
                cuts.append(i + 1)
    if not cuts or cuts[-1] != len(text):
        cuts.append(len(text))
    res, start = [], 0
    for c in cuts:
        seg = slice_runs(runs, start, c)
        if text_of(seg).strip():
            res.append(seg)
        start = c
    return res


def slice_runs(runs, a, b):
    out, pos = [], 0
    for t, f in runs:
        s, e = pos, pos + len(t)
        lo, hi = max(a, s), min(b, e)
        if lo < hi:
            out.append([t[lo - s:hi - s], f])
        pos = e
    # 앞쪽 공백 제거
    while out and not out[0][0].strip():
        out.pop(0)
    if out:
        out[0][0] = out[0][0].lstrip()
    return out


def trim_span(text, a, b):
    seg = text[a:b]
    m = LEAD_RE.match(seg)
    if m:
        if m.end() >= len(seg):
            return a, a
        a += m.end()
        seg = text[a:b]
    m0 = re.match(r'^(의|은|는|이|가|을|를|에|와|과|로|으로)\s+', seg)
    if m0 and len(seg) > len(m0.group(0)) + 1:
        a += len(m0.group(0))
        seg = text[a:b]
    m2 = TRAIL_RE.search(seg)
    if m2:
        b -= len(m2.group(0))
        seg = text[a:b]
    m3 = re.search(r'[”"]?\s*(이란|란|이라 한다|라 한다)$', seg)
    if m3 and len(seg) - len(m3.group(0)) >= 2:
        b -= len(m3.group(0))
        seg = text[a:b]
    m4 = TRAIL_RE.search(seg)
    if m4:
        b -= len(m4.group(0))
        seg = text[a:b]
    # 여는 괄호만 있으면 괄호 앞까지 자른다
    if seg.count('(') > seg.count(')'):
        k = seg.rfind('(')
        b = a + k
        b = a + len(text[a:b].rstrip())
    return a, b


def word_spans(text, a, b):
    """[a,b) 구간을 어절로 나누고 조사를 뗀 (시작, 끝) 목록"""
    out = []
    for m in re.finditer(r'[^\s,]+', text[a:b]):
        s, e = a + m.start(), a + m.end()
        w = text[s:e]
        s2, e2 = trim_span(text, s, e)
        if e2 <= s2:
            continue
        w = text[s2:e2]
        j = JOSA_RE.search(w)
        if j:
            if len(w) - len(j.group(0)) < 2:
                continue  # 조사를 떼면 한 글자 -> 빈칸 가치 없음
            e2 -= len(j.group(0))
            w = text[s2:e2]
        if len(re.sub(r'[^가-힣A-Za-z0-9]', '', w)) < 2 or w in STOP:
            continue
        if VERBISH_RE.search(w) and not any(re.search(p, w) for _, p in PATTERNS):
            continue
        out.append((s2, e2))
    return out


def score_word(w):
    sc = len(re.sub(r'[^가-힣A-Za-z0-9]', '', w))
    if re.search(r'\d', w):
        sc += 6
    for _, p in PATTERNS[:3]:
        if re.search(p, w):
            sc += 5
    return sc


def emph_spans(runs):
    text = text_of(runs)
    fl = flags_at(runs)
    spans, i = [], 0
    while i < len(text):
        if set(fl[i]) & EMPH and text[i].strip() and text[i] not in SPLIT_CH:
            j = i
            while j < len(text) and (set(fl[j]) & EMPH or not text[j].strip()) and text[j] not in SPLIT_CH:
                j += 1
            a, b = trim_span(text, i, j)
            if b - a >= 2:
                spans.append((a, b))
            i = j
        else:
            i += 1
    # 문장 거의 전체가 강조면(굵은 목록 등) 앞의 번호만 뗀 뒤 핵심 어절로 줄인다
    out = []
    for a, b in spans:
        seg = text[a:b]
        if len(seg) <= 16:
            j = JOSA_RE.search(seg)
            if j and len(seg) - len(j.group(0)) >= 2 and not re.search(r'(이상|이하|미만|초과)$', seg):
                b -= len(j.group(0))
            out.append((a, b))
        else:
            ws = word_spans(text, a, b)
            for _, pat in PATTERNS:
                for m in re.finditer(pat, text[a:b]):
                    sp = (a + m.start(), a + m.end())
                    ws = [w for w in ws if not (w[0] < sp[1] and sp[0] < w[1])] + [sp]
            ws.sort(key=lambda s: -(score_word(text[s[0]:s[1]]) + (8 if any(re.fullmatch(p, text[s[0]:s[1]]) for _, p in PATTERNS) else 0)))
            pick = sorted(ws[:2] if len(seg) > 40 else ws[:1])
            out.extend(pick)
    # 최대 3개, 겹침 제거
    out = sorted(set(out))
    clean = []
    for s in out:
        if clean and s[0] < clean[-1][1]:
            continue
        clean.append(s)
    if len(clean) > 3:
        clean.sort(key=lambda s: -score_word(text[s[0]:s[1]]))
        clean = sorted(clean[:3])
    return clean


def rand_candidates(runs):
    text = text_of(runs)
    c = {}
    for kind, pat in PATTERNS:
        for m in re.finditer(pat, text):
            c[(m.start(), m.end())] = kind
    for s, e in word_spans(text, 0, len(text)):
        if not any(s < b and a < e for a, b in c):
            c[(s, e)] = 'word'
    return sorted([a, b, k] for (a, b), k in c.items())


NOISE_RE = re.compile(r'<\s*(?:개정|신설|타법개정|제목개정|일부개정)[^>]*>|\[\s*(?:전문개정|본조신설|시행일|제목개정|시행|법률|타법개정|일부개정)[^\]]*\]|\(\s*약칭[^)]*\)')
CITE_RE = re.compile(r'법률\s*제\d+호|현재시행법령|^\s*「[^」]+」?\s*$|^[^가-힣]*$')


def strip_noise(runs):
    text = text_of(runs)
    keep = [True] * len(text)
    for m in NOISE_RE.finditer(text):
        for i in range(m.start(), m.end()):
            keep[i] = False
    out, pos = [], 0
    for t, f in runs:
        seg = ''.join(ch for i, ch in enumerate(t) if keep[pos + i])
        pos += len(t)
        if seg:
            if out and out[-1][1] == f:
                out[-1][0] += seg
            else:
                out.append([seg, f])
    return out


def split_long(sents, limit=320):
    """너무 긴 문장(목록 전체 등)은 줄바꿈 경계에서 나눈다"""
    out = []
    for sent in sents:
        t = text_of(sent)
        if len(t) <= limit:
            out.append(sent)
            continue
        start, last_nl = 0, None
        for i, ch in enumerate(t):
            if ch == '\n':
                if i - start > limit * 0.5:
                    out.append(slice_runs(sent, start, i))
                    start = i + 1
        out.append(slice_runs(sent, start, len(t)))
    return [x for x in out if text_of(x).strip()]


def build_cards(notes):
    cards = []
    for u in notes['units']:
        for s in u['sections']:
            if s['title'] and s['no']:
                title_text = f"{s['no']}({s['title']})" if s['no'].startswith('제') else f"{s['no']} “{s['title']}”"
                off = len(title_text) - len(s['title']) - 1
                ws = [(a + off, b + off) for a, b in word_spans(s['title'], 0, len(s['title']))]
                if ws:
                    cards.append(dict(id=f"{s['id']}.t", u=u['id'], s=s['id'], p=s['page'], k='title',
                                      sm=bool(s.get('small')), r=[[title_text, 'b']], c=[[a, b, 'word'] for a, b in ws]))
            if s.get('small'):
                continue
            # 교수님 자료는 한 문장을 '- 운전자가 / - 1) …or' 처럼 여러 줄로 쪼개 놓은 곳이 많다.
            # 연속된 보통 글씨 문단을 줄바꿈으로 이어 붙인 뒤 '…다.' 단위로 다시 자른다.
            streams, cur = [], []
            for b in s['blocks']:
                ok = b['k'] == 'p' and not b['small'] and not b.get('quote')
                t = text_of(b['runs']).strip() if b['k'] == 'p' else ''
                if ok and (t.startswith('※') or CITE_RE.search(t)):
                    ok = False
                if ok and b.get('head') and re.fullmatch(r'\s*제\d+조(의\d+)?\s*\([^)]*\)\s*', t):
                    ok = False
                if ok:
                    runs = strip_noise(b['runs'])
                    if text_of(runs).strip():
                        cur.append((b['page'], runs))
                        continue
                if cur:
                    streams.append(cur)
                    cur = []
            if cur:
                streams.append(cur)
            n = 0
            for st in streams:
                runs, pages = [], []
                for i, (pg, r) in enumerate(st):
                    if i:
                        runs.append(['\n', ''])
                    pages.append((len(text_of(runs)), pg))
                    runs.extend([list(x) for x in r])
                for sent in split_long(split_sentences(runs)):
                    stt = text_of(sent).strip()
                    if len(re.sub(r'[^가-힣]', '', stt)) < 6:
                        continue
                    e = emph_spans(sent)
                    c = rand_candidates(sent)
                    if not e and not c:
                        continue
                    first = text_of(sent).strip()[:12]
                    full = text_of(runs)
                    off = full.find(first)
                    pg = [p for o, p in pages if o <= max(0, off)][-1] if pages else s['page']
                    cards.append(dict(id=f"{s['id']}.{n}", u=u['id'], s=s['id'], p=pg, k='law',
                                      r=sent, e=[list(x) for x in e], c=c))
                    n += 1
    return cards


# 자료끼리 내용이 어긋나는 곳 (노트 맨 위에 경고로 표시)
WARNINGS = [
    ('def', '26호', 22, '이 조문 아래 인용된 제44조④의 혈중알코올농도 "0.05퍼센트"는 옛 기준이에요. 현행 제44조④는 "0.03퍼센트 이상" (43조~벌칙 PDF 2쪽).'),
    ('def', '35호', 25, '35호의 "약물"(마약류관리법 + 화학물질관리법 환각물질)과 22쪽 제45조 괄호 속 약물 범위(마약·대마·향정신성의약품 + 행정안전부령)가 서로 달라요. 문제에 나오면 어느 조문 기준인지 확인.'),
]


def _grams(t):
    t = re.sub(r'[^가-힣A-Za-z0-9]', '', t)
    return {t[i:i + 2] for i in range(len(t) - 1)}


def _sim(a, b):
    A, B = _grams(a), _grams(b)
    return len(A & B) / max(1, min(len(A), len(B)))


def attach_essays(notes, essays):
    """서술형 답안을 노트 위치에 붙인다.
    1) ※ 토론 질문 문단 ↔ 서술형 (같은 단원 ±3조, 글자 2-gram 유사도)
    2) 남은 서술형 → 본문 속 '(※…)' 메모가 비슷한 문단 (±1조)
    3) 그래도 남으면 → 해당 조문 맨 끝"""
    order, callouts, inline = {}, [], []
    for u in notes['units']:
        for si, s in enumerate(u['sections']):
            order[s['id']] = (u['id'], si)
            for bi, b in enumerate(s['blocks']):
                if b['k'] != 'p':
                    continue
                t = text_of(b['runs']).strip()
                if t.startswith('※') and '?' in t:
                    callouts.append((u['id'], si, s['id'], bi, t))
                elif '※' in t:
                    inline.append((u['id'], si, s['id'], bi, t))
    pairs = []
    for e in essays:
        eu, ei = order[e['sec']]
        for (u, si, sid, bi, t) in callouts:
            if u == eu and abs(si - ei) <= 3:
                pairs.append((_sim(t, e['q'] + ' ' + e.get('prof', '')), e['id'], (sid, bi)))
    pairs.sort(reverse=True)
    block_ans, sec_ans, used, taken = {}, {}, set(), set()
    for sc, eid, bk in pairs:
        if sc < 0.35 or eid in used or bk in taken:
            continue
        used.add(eid)
        taken.add(bk)
        block_ans.setdefault(bk, []).append(eid)
    n_call = len(used)
    n_inline = 0
    for e in essays:
        if e['id'] in used:
            continue
        eu, ei = order[e['sec']]
        best = None
        for (u, si, sid, bi, t) in inline:
            if u != eu or abs(si - ei) > 1:
                continue
            for part in re.findall(r'※[^)]*', t):
                if len(_grams(part)) < 6:
                    continue
                sc = _sim(part, e['q'] + ' ' + e.get('prof', ''))
                if sc >= 0.45 and (best is None or sc > best[0]):
                    best = (sc, (sid, bi))
        if best:
            block_ans.setdefault(best[1], []).append(e['id'])
            n_inline += 1
        else:
            sec_ans.setdefault(e['sec'], []).append(e['id'])
        used.add(e['id'])
    print(f"서술형 답안 위치: 토론 질문 아래 {n_call}, 본문 메모 아래 {n_inline}, 조문 끝 {sum(len(v) for v in sec_ans.values())}")
    return block_ans, sec_ans


def slim_notes(notes, essays=()):
    block_ans, sec_ans = attach_essays(notes, list(essays)) if essays else ({}, {})
    out = dict(units=[])
    for u in notes['units']:
        uu = dict(id=u['id'], name=u['name'], short=u['short'], pages=u['pages'], sections=[])
        for s in u['sections']:
            ss = dict(id=s['id'], no=s['no'], title=s['title'], page=s['page'], small=bool(s.get('small')), blocks=[])
            for (wu, wno, wp, wt) in WARNINGS:
                if wu == u['id'] and wno == s['no']:
                    ss['blocks'].append(dict(k='w', p=wp, t=wt))
            for bi, b in enumerate(s['blocks']):
                if b['k'] == 'p':
                    bb = dict(k='p', p=b['page'], r=b['runs'])
                    if (s['id'], bi) in block_ans:
                        bb['ans'] = block_ans[(s['id'], bi)]
                    if b['small']:
                        bb['sm'] = 1
                    if b.get('quote'):
                        bb['q'] = 1
                    if b.get('head'):
                        bb['h'] = 1
                    ss['blocks'].append(bb)
                elif b['k'] == 'table':
                    em = []
                    for row in b['rows']:
                        for cell in row:
                            if not cell:
                                continue
                            for a, bnd in emph_spans_raw(cell):
                                em.append(text_of(cell)[a:bnd])
                    ss['blocks'].append(dict(k='t', p=b['page'], img=b.get('img'), em=dedupe(em),
                                             txt=' / '.join(text_of(c) for row in b['rows'] for c in row if c)[:600]))
                elif b['k'] == 'note':
                    ss['blocks'].append(dict(k='n', p=b['page'], t=b['text'], d=1 if b.get('drawing') else 0))
            if sec_ans.get(s['id']):
                ss['ans'] = sec_ans[s['id']]
            uu['sections'].append(ss)
        out['units'].append(uu)
    return out


def emph_spans_raw(runs):
    text = text_of(runs)
    fl = flags_at(runs)
    spans, i = [], 0
    while i < len(text):
        if set(fl[i]) & EMPH and text[i].strip():
            j = i
            while j < len(text) and (set(fl[j]) & EMPH or not text[j].strip()):
                j += 1
            a, b = trim_span(text, i, j)
            if b - a >= 2:
                spans.append((a, b))
            i = j
        else:
            i += 1
    return spans


def dedupe(xs):
    seen, out = set(), []
    for x in xs:
        x = x.strip()
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def build_questions(notes):
    secs = {s['id']: (u['id'], s) for u in notes['units'] for s in u['sections']}
    merged = dict(mcq=[], essay=[], pairs=[])
    problems = []
    for f in sorted(glob.glob(os.path.join(CONTENT, 'questions', '*.json'))):
        d = json.load(open(f, encoding='utf-8'))
        for kind in merged:
            for q in d.get(kind, []):
                if q.get('sec') not in secs:
                    problems.append(f"{os.path.basename(f)} {q.get('id')}: 없는 섹션 {q.get('sec')}")
                    continue
                q['u'] = secs[q['sec']][0]
                if kind == 'mcq':
                    if len(q.get('choices', [])) != 4 or not (0 <= q.get('answer', -1) < 4):
                        problems.append(f"{q.get('id')}: 보기/정답 형식 오류")
                        continue
                    q['choices'] = [re.sub(r'^\s*[①②③④]\s*', '', c) for c in q['choices']]
                merged[kind].append(q)
    for p in problems:
        print('  ! ', p)
    return merged


def main():
    notes = json.load(open(os.path.join(CONTENT, 'notes.json'), encoding='utf-8'))
    cards = build_cards(notes)
    qs = build_questions(notes)
    slim = slim_notes(notes, qs['essay'])
    dump = lambda o, n: json.dump(o, open(os.path.join(OUT, n), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    dump(slim, 'notes.json')
    dump(cards, 'cards.json')
    dump(qs, 'questions.json')
    law = [c for c in cards if c['k'] == 'law']
    print(f"cards: 문장 {len(law)} (강조 빈칸 가능 {sum(1 for c in law if c['e'])}), 제목 {len(cards) - len(law)}")
    print(f"questions: mcq {len(qs['mcq'])}, essay {len(qs['essay'])}, pairs {len(qs['pairs'])}")
    for n in ('notes.json', 'cards.json', 'questions.json'):
        print(n, os.path.getsize(os.path.join(OUT, n)) // 1024, 'KB')


if __name__ == '__main__':
    main()
