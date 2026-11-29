"""예상문제 검증: 섹션·쪽 번호, 해설 속 인용문이 자료에 실제로 있는지, 정답 위치 분포"""
import json, re, glob, os, collections
notes = json.load(open('content/notes.json', encoding='utf-8'))
sec = {}
alltext = ''
for u in notes['units']:
    for s in u['sections']:
        parts = []
        for b in s['blocks']:
            if b['k'] == 'p': parts.append(''.join(t for t, f in b['runs']))
            elif b['k'] == 'note': parts.append(b['text'])
            elif b['k'] == 'table': parts.append(' '.join(''.join(t for t, f in c) for r in b['rows'] for c in r if c))
        txt = re.sub(r'\s+', '', ' '.join(parts))
        pages = {b['page'] for b in s['blocks']} | {s['page']}
        sec[s['id']] = (u['id'], pages, txt)
        alltext += txt
norm = lambda x: re.sub(r'[\s“”"\'‘’「」]', '', x)
alln = norm(alltext)
for f in sorted(glob.glob('content/questions/*.json')):
    d = json.load(open(f, encoding='utf-8'))
    bad_q, bad_p = [], []
    pos = collections.Counter(q['answer'] for q in d['mcq'])
    for kind in ('mcq', 'essay', 'pairs'):
        for q in d[kind]:
            if q['sec'] not in sec: bad_p.append((q['id'], 'sec?')); continue
            uid, pages, txt = sec[q['sec']]
            if q.get('page') not in pages and abs(q.get('page', 0) - min(pages)) > 2:
                bad_p.append((q['id'], q.get('page'), sorted(pages)[:4]))
            for m in re.finditer(r'["“]([^"”]{8,})["”]', q.get('explain', '') + q.get('diff', '')):
                quote = norm(m.group(1))
                if quote and quote not in alln:
                    # 앞 12자라도 있는지
                    if quote[:12] not in alln:
                        bad_q.append((q['id'], m.group(1)[:50]))
    print(os.path.basename(f), {k: len(d[k]) for k in ('mcq', 'essay', 'pairs')}, '정답위치', dict(sorted(pos.items())))
    print('   쪽/섹션 의심:', bad_p[:8])
    print('   인용 불일치:', len(bad_q), bad_q[:6])
