# 번호→한글 붙이기: python tools/tr_put.py <종류> <시작번호> < 번역줄(한 줄에 하나, 순서대로)
#   번호는 «아직 번역 안 된 고유 원문»의 순서가 아니라 «전체 고유 원문» 순서(uniq_all) — 다시 돌려도 같은 번호
import sys, re, os
sys.stdout.reconfigure(encoding='utf-8'); sys.stdin.reconfigure(encoding='utf-8')
k, st = sys.argv[1], int(sys.argv[2])
def uniq_all(k):
    seen = []
    for l in open(f'data/src/{k}.tsv', encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        i, t, m = (l.rstrip('\n').split('\t') + [''])[:3]
        if re.search(r'번역 안 함|번역 보류|허락 없이', m) or t in seen: continue
        seen.append(t)
    return seen
U = uniq_all(k); p = f'data/tr/{k}.tsv'
cur = {}
if os.path.exists(p):
    for l in open(p, encoding='utf-8'):
        if '\t' in l and not l.startswith('#'): a, b = l.rstrip('\n').split('\t', 1); cur[a] = b
L = [x.rstrip('\n') for x in sys.stdin if x.strip()]
for j, ko in enumerate(L): assert '\t' not in ko; cur[U[st + j]] = ko
with open(p, 'w', encoding='utf-8', newline='\n') as f:
    f.write('# 원문\t한글\n')
    for t in U:
        if t in cur: f.write(f'{t}\t{cur[t]}\n')
print(k, '붙임', len(L), f'({st}~{st + len(L) - 1})', '/ 전체', len(U), '번역됨', sum(1 for t in U if t in cur))
