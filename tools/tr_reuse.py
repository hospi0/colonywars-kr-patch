# 다른 종류에 이미 있는 같은 원문 번역을 가져와 채움: python tools/tr_reuse.py <대상 종류> <출처 종류…>
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
exec(open('tools/tr_put.py', encoding='utf-8').read().split('U = uniq_all')[0].replace("k, st = sys.argv[1], int(sys.argv[2])", ""))
k = sys.argv[1]; src = {}
for s in sys.argv[2:]:
    for l in open(f'data/tr/{s}.tsv', encoding='utf-8'):
        if '\t' in l and not l.startswith('#'): a, b = l.rstrip('\n').split('\t', 1); src.setdefault(a.strip().lower(), b)
p = f'data/tr/{k}.tsv'; cur = {}
if os.path.exists(p):
    for l in open(p, encoding='utf-8'):
        if '\t' in l and not l.startswith('#'): a, b = l.rstrip('\n').split('\t', 1); cur[a] = b
U = uniq_all(k); n = 0
for t in U:
    if t not in cur and t.strip().lower() in src: cur[t] = src[t.strip().lower()]; n += 1
with open(p, 'w', encoding='utf-8', newline='\n') as f:
    f.write('# 원문\t한글\n')
    for t in U:
        if t in cur: f.write(f'{t}\t{cur[t]}\n')
print(k, '가져옴', n, '/ 번역됨', sum(1 for t in U if t in cur), '/', len(U))
