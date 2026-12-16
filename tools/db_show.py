# -*- coding: utf-8 -*-
"""자료실 받아쓰기 보기(중복 클립은 첫 것만) — python tools/db_show.py 시작 끝"""
import json, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.stdout.reconfigure(encoding='utf-8')
d = json.load(open(os.path.join(R, 'work', 'voice', 'db_asr.json'), encoding='utf-8')); seen = set(); a, b = int(sys.argv[1]), int(sys.argv[2])
for k in sorted(d):
    t = ' / '.join(s[2] for s in d[k]['seg'])
    if t not in seen and a <= int(k[3:]) < b: print(k[3:], '%.0fs' % d[k]['dur'], t)
    seen.add(t)
