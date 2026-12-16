# -*- coding: utf-8 -*-
r"""글 파일 재삽입 (2026-12-16): work/rsc 원본 + data/tr 번역 → {이름: 새 바이트} (brf·msg·cw·vue·slr)
  번역 없는 줄은 원문 그대로. 인코딩 불가 글자는 오류. slr 은 20B 칸 넘으면 오류.
  python tools/build_text.py  → 파일별 크기 변화 보고"""
import os, sys, glob, re, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
import extract as E, kenc
def trmap(k):
    p = os.path.join(R, 'data', 'tr', k + '.tsv'); m = {}
    for l in open(p, encoding='utf-8'):
        if l.startswith('#') or '\t' not in l: continue
        a, b = l.rstrip('\n').split('\t', 1); m[a] = b
    return m
def build():
    M = kenc.load(); out = {}
    for kind, pat, rule in E.KINDS:
        if kind == 'credits': continue                                   # ⛔ 스태프 롤 허락 전
        tm = trmap(kind)
        for f in sorted(glob.glob(os.path.join(R, 'work', 'rsc', pat))):
            b = open(f, 'rb').read(); tr = {}
            for i, a, t, z in rule(b):
                en = t.decode('latin1')
                if en in tm: tr[i] = kenc.enc(kenc.hud_name(tm[en]) if a.startswith(b'newname') else tm[en], M)
            nb = E.rebuild(b, rule, tr)
            if nb != b: out[os.path.basename(f)] = nb
    b = bytearray(open(os.path.join(R, 'work', 'rsc', 'ALL.SLR'), 'rb').read()); tm = trmap('slr')
    for k, t in E.slr(bytes(b)):
        en = t.decode('latin1')
        if en in tm:
            kb = kenc.enc(tm[en], M); assert len(kb) <= 19, ('행성 이름 칸 넘침', tm[en])
            b[k * 0x50 + 4:k * 0x50 + 24] = kb + b'\0' * (20 - len(kb))
    out['ALL.SLR'] = bytes(b)
    return out
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); O = build()
    rows = []
    for nm, nb in O.items():
        ob = open(os.path.join(R, 'work', 'rsc', nm), 'rb').read(); rows.append((nm, len(ob), len(nb)))
    import collections; s = collections.defaultdict(lambda: [0, 0, 0, 0])
    for nm, a, b in rows:
        k = nm.rsplit('.', 1)[-1]; s[k][0] += a; s[k][1] += b; s[k][2] = max(s[k][2], b); s[k][3] = max(s[k][3], b / a)
    for k, (a, b, mx, r) in s.items(): print(f'{k:4} 원본 {a:7} → {b:7} ({b / a:.2f}배) 최대 파일 {mx} 최대 배율 {r:.2f}')
    print('합계 증가', sum(b - a for _, a, b in rows))
