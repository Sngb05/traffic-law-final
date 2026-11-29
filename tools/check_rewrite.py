"""서술형 답안 다시쓰기 검증: 새 답안에 원래 없던 숫자·기관·법령 이름이 생겼는지, 길이"""
import json, re
WHO = r'(시·도경찰청장|시도경찰청장|경찰청장|경찰서장|시장등|도로관리청|국가경찰위원회|행정안전부령|대통령령|국토교통부령|헌법재판소|대법원|경찰공무원|모범운전자|도로교통공단|한국도로공사|제조사|운용자)'
for f in 'ABCD':
    old = {e['id']: e for e in json.load(open(f'work/q_before/{f}.json', encoding='utf-8'))['essay']}
    new = json.load(open(f'content/questions/{f}.json', encoding='utf-8'))['essay']
    lens = [len(e['model']) for e in new]
    changed = sum(1 for e in new if e['model'] != old[e['id']]['model'])
    print(f'{f}: {changed}/{len(new)} 바뀜, 길이 최대 {max(lens)} 평균 {sum(lens)//len(lens)}')
    for e in new:
        o = old[e['id']]
        src = o['model'] + ' ' + o.get('prof', '') + ' ' + o['q']
        nums_new = set(re.findall(r'\d+(?:\.\d+)?', e['model']))
        nums_src = set(re.findall(r'\d+(?:\.\d+)?', src))
        who_new = set(re.findall(WHO, e['model'])); who_src = set(re.findall(WHO, src))
        extra_n = nums_new - nums_src; extra_w = who_new - who_src
        if extra_n or extra_w or len(e['model']) > 380 or e['q'] != o['q'] or e.get('prof') != o.get('prof'):
            print('   !', e['id'], '새 숫자', sorted(extra_n), '새 주체', sorted(extra_w), '길이', len(e['model']), 'q/prof 변경' if (e['q'] != o['q'] or e.get('prof') != o.get('prof')) else '')
