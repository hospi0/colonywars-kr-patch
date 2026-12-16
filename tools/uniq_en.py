# 번역할 고유 원문 보기(아직 번역 안 된 것만): python tools/uniq_en.py <종류> [시작] [개수]
import sys, re, os
sys.stdout.reconfigure(encoding='utf-8')
k = sys.argv[1]; st = int(sys.argv[2]) if len(sys.argv) > 2 else 0; n = int(sys.argv[3]) if len(sys.argv) > 3 else 60
done = set()
p = f'data/tr/{k}.tsv'
if os.path.exists(p):
    for l in open(p, encoding='utf-8'):
        if '\t' in l and not l.startswith('#'): done.add(l.split('\t')[0])
seen = []; 
for l in open(f'data/src/{k}.tsv', encoding='utf-8'):
    if l.startswith('#') or not l.strip(): continue
    i, t, m = (l.rstrip('\n').split('\t') + [''])[:3]
    if re.search(r'번역 안 함|번역 보류|허락 없이', m) or t in done or t in seen: continue
    seen.append(t)
print('남음', len(seen))
for t in seen[st:st + n]: print(t)
