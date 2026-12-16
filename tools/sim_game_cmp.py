# -*- coding: utf-8 -*-
r"""원래 실행 파일 렌더러 vs 꼬리 사본(트램펄린 경유) — 같은 영어 문자열이면 램 결과 동일해야 함 + 한글 문자열 결과 보기 (2026-12-16)
  python tools/sim_game_cmp.py"""
import os, sys, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
from unicorn.mips_const import *
import sim_game as S, build_game_ovl as B, kenc
sys.stdout.reconfigure(encoding='utf-8')
mu, call, log, info = S.machine(); P = S.P
tail_base = info['tail_base']; tail_end = tail_base + info['tail']
call(int(info['C']['R'], 16))                      # 글꼴 재배치 먼저(양쪽 같은 조건)
base = bytes(mu.mem_read(0, 0x200000))
STR = 0x801E0000; ST = 0x801E1000
def run(fn, s, kind, fb):
    mu.mem_write(0, base); mu.mem_write(P(STR), s + b'\0'); mu.mem_write(P(B.FONTBASE), struct.pack('<i', fb))
    if kind == '3':
        mu.mem_write(P(ST), struct.pack('<6i', 40, 100, 0, 0, 0, 200)); call(fn, a0=STR, a1=ST)
    elif kind == '1c': call(fn, a0=STR, a1=40, a2=100)
    elif kind == 'w': call(fn, a0=STR)
    return bytes(mu.mem_read(0, 0x200000)), mu.reg_read(UC_MIPS_REG_V0)
def diff(a, b):
    d = [i for i in range(0x200000) if a[i] != b[i] and not (P(tail_base) <= i < P(tail_end)) and not (0x1E0000 <= i < 0x1F0000)]
    return d
copy = lambda a: int(info['copy'][hex(0x8002e5d8)], 16) + a - 0x8002E5D8 if a < 0x80030D68 else int(info['copy'][hex(0x80030d68)], 16) + a - 0x80030D68
import numpy as np
for fb in (0, 0x54, 242):
    for kind, orig in (('3', 0x8002EA2C), ('1c', 0x8002EDF4), ('1c', 0x8002ED70), ('w', 0x8002EE70), ('w', 0x8002EF24), ('w', 0x8002EFC4)):
        s = b'Hello [Pilot] 123, ready?'
        A, va = run(orig, s, kind, fb); Bm, vb = run(copy(orig), s, kind, fb)
        a = np.frombuffer(A, 'u1'); b = np.frombuffer(Bm, 'u1'); idx = np.nonzero(a != b)[0]
        idx = [i for i in idx if not (P(tail_base) <= i < P(tail_end)) and not (0x1E0000 <= i < 0x1F0000)]
        print(f'글꼴시작 {fb:3} {kind:2} {hex(orig)}: 영어 v0 {va}/{vb} 램 차이 {len(idx)}', [hex(0x80000000 + i) for i in idx[:6]])
# 한글: 폭 함수와 ③ 결과
s = kenc.enc('적 전투기 격추') 
for fb in (0x54,):
    for fn in (0x8002EF24,):
        _, v = run(copy(fn), s, 'w', fb); _, ve = run(copy(fn), b'ABCDE', 'w', fb); print('한글 폭', v, '영어 ABCDE 폭', ve)
    log.clear(); A, _ = run(copy(0x8002EA2C), s, '3', fb)
    print('③ 한글: LoadImage', len([l for l in log if l[0] == 'load']), '예비 항목', struct.unpack('<8h', A[P(B.TABLE) + 16 * B.SCR:][:16]))
    log.clear(); A, _ = run(copy(0x8002EDF4), s, '1c', fb)
    print('① 한글: LoadImage', len([l for l in log if l[0] == 'load']))
