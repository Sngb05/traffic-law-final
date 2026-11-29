"""노트의 ※ 토론 질문과 서술형 문제를 짝짓는다 (글자 2-gram 유사도, 같은 단원 ±3 조문 안에서)."""
import json, re, sys
notes = json.load(open('content/notes.json', encoding='utf-8'))
qs = json.load(open('build/data/questions.json', encoding='utf-8'))
def grams(t):
    t = re.sub(r'[^가-힣A-Za-z0-9]', '', t)
    return {t[i:i+2] for i in range(len(t)-1)}
def sim(a, b):
    A, B = grams(a), grams(b)
    return len(A & B) / max(1, min(len(A), len(B)))
order = {}
blocks = []  # (unit, sec_index, sec_id, block_index, text)
for u in notes['units']:
    for si, s in enumerate(u['sections']):
        order[s['id']] = (u['id'], si)
        for bi, b in enumerate(s['blocks']):
            if b['k'] == 'p':
                t = ''.join(x[0] for x in b['runs']).strip()
                if t.startswith('※') and '?' in t:
                    blocks.append((u['id'], si, s['id'], bi, t))
essays = qs['essay']
pairs = []
for e in essays:
    eu, ei = order[e['sec']]
    for (u, si, sid, bi, t) in blocks:
        if u == eu and abs(si - ei) <= 3:
            pairs.append((sim(t, e['q'] + ' ' + e.get('prof', '')), e['id'], (sid, bi)))
pairs.sort(reverse=True)
used_e, used_b, match = set(), set(), {}
for sc, eid, bk in pairs:
    if sc < 0.35 or eid in used_e or bk in used_b:
        continue
    used_e.add(eid); used_b.add(bk); match[bk] = (eid, round(sc, 2))
unmatched_b = [(sid, bi, t) for (u, si, sid, bi, t) in blocks if (sid, bi) not in used_b]
unmatched_e = [e for e in essays if e['id'] not in used_e]
print('※질문 블록', len(blocks), '짝지음', len(match), '| 답안 없는 질문', len(unmatched_b), '| 질문에 안 붙은 서술형', len(unmatched_e))
low = sorted(match.items(), key=lambda kv: kv[1][1])[:8]
E = {e['id']: e for e in essays}
for (sid, bi), (eid, sc) in low:
    t = [x for x in blocks if x[2] == sid and x[3] == bi][0][4]
    print(f'  낮은점수 {sc} {sid} | {t[:50]} || {E[eid]["q"][:50]}')
print('--- 답안 없는 질문')
for sid, bi, t in unmatched_b: print('  ', sid, bi, t[:90])
json.dump({f'{sid}|{bi}': eid for (sid, bi), (eid, sc) in match.items()}, open('content/essay_map.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
