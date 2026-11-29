"""문제 출제용 입력 파일(work/chunk-*.md)을 만든다."""
import json, sys
d = json.load(open('content/notes.json', encoding='utf-8'))
def fmt(runs):
    return ''.join(t if not f else '{' + t + '|' + f + '}' for t, f in runs)
def sec_md(u, s):
    out = [f"\n## [{s['id']}] {s['no']} {s['title']}  (원본 {u['short']} {s['page']}쪽){'  ※작은글씨조문 — 제목만 공부' if s.get('small') else ''}"]
    for b in s['blocks']:
        if b['k'] == 'p':
            tag = '(작은글씨) ' if b['small'] else ''
            tag += '(인용조문) ' if b.get('quote') else ''
            out.append(f"- p{b['page']} {tag}{fmt(b['runs'])}")
        elif b['k'] == 'table':
            out.append(f"- p{b['page']} [표] 이미지: docs/img/{b['img']}")
            for r in b['rows']:
                out.append('    | ' + ' | '.join(fmt(c) if c else '' for c in r))
        elif b['k'] == 'note':
            out.append(f"- p{b['page']} ✍️손필기메모: {b['text']}")
    return '\n'.join(out)
units = {u['id']: u for u in d['units']}
def chunk(name, parts):
    md = []
    for uid, lo, hi in parts:
        u = units[uid]
        md.append(f"# 단원: {u['name']} (unit id: {uid}, 원본 페이지 이미지: docs/img/{uid}-p<쪽>.jpg)")
        for i, s in enumerate(u['sections']):
            if lo <= i <= hi:
                md.append(sec_md(u, s))
    open(f'work/chunk-{name}.md', 'w', encoding='utf-8').write('\n'.join(md))
    print(name, sum(len(x) for x in md))
idx = {u['id']: {s['id']: i for i, s in enumerate(u['sections'])} for u in d['units']}
chunk('A', [('def', 0, 99), ('tc', 0, 99)])
chunk('B', [('a3', 0, idx['a3']['a3-28'])])
chunk('C', [('a3', idx['a3']['a3-29'], 999)])
chunk('D', [('a43', 0, 999)])
