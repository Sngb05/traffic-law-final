"""notes.json -> 사람이 읽는 마크다운 (검수용)"""
import json, sys
d = json.load(open(sys.argv[1], encoding='utf-8'))
only = sys.argv[2] if len(sys.argv) > 2 else None
def fmt(runs):
    out = ''
    for t, f in runs:
        if not f: out += t
        else: out += '{' + t + '|' + f + '}'
    return out
for u in d['units']:
    if only and u['id'] != only: continue
    print(f"# {u['name']}")
    for s in u['sections']:
        print(f"\n## [{s['id']}] {s['no']} {s['title']}  (p{s['page']}) {'[작은글씨조문]' if s.get('small') else ''}")
        for b in s['blocks']:
            if b['k'] == 'p':
                print(f"  {'·s ' if b['small'] else ''}p{b['page']}: {fmt(b['runs'])}")
            elif b['k'] == 'table':
                print(f"  TABLE p{b['page']} {'small' if b['small'] else ''}:")
                for r in b['rows']:
                    print('    | ' + ' | '.join(fmt(c) if c else '' for c in r))
            elif b['k'] == 'note':
                print(f"  ✍️ p{b['page']}: {b['text']}")
