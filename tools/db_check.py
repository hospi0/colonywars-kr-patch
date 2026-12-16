# -*- coding: utf-8 -*-
"""자료실 번역 data/sub/db_tr_*.txt 구간 수·빠짐 검사"""
import json, glob, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(R, 'work', 'voice', 'db_asr.json'), encoding='utf-8'))
def load():
    T = {}
    for f in sorted(glob.glob(os.path.join(R, 'data', 'sub', 'db_tr_*.txt'))):
        for l in open(f, encoding='utf-8'):
            if '|' in l: k, t = l.rstrip('\n').split('|', 1); assert k not in T, k; T[k] = [x.strip() for x in t.split(' / ')]
    key = lambda k: ' / '.join(s[2] for s in d[k]['seg']); by = {key('db_' + k): v for k, v in T.items()}
    return T, {k[3:]: T.get(k[3:]) or by.get(key(k)) for k in d}
if __name__ == '__main__':
    import sys; sys.stdout.reconfigure(encoding='utf-8'); T, A = load()
    for k, v in T.items():
        n = len(d['db_' + k]['seg'])
        if len(v) != n: print('구간 수 다름', k, '원문', n, '번역', len(v))
    print('번역', len(T), '빠진 클립', [k for k, v in A.items() if v is None])
