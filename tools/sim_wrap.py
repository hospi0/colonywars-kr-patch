# -*- coding: utf-8 -*-
r"""브리핑 줄 나누기 흉내 (2026-12-16, 하스피 «브리핑 띄어쓰기가 넓다») — 받은 브리핑 스테이트(work/state/u1216)
  램에 새 FRONT.OVL 을 올리고 0x800ac668(→ 새 줄 나누기)을 같은 글로 불러 줄·폭·여분·띄어쓰기 수를 찍는다.
  python tools/sim_wrap.py [파일.BRF ...]   (인자 없으면 스테이트에 있던 글)"""
import os, sys, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
from unicorn import *; from unicorn.mips_const import *
import build_front_ovl as F, build_game_ovl as G, kenc
sys.stdout.reconfigure(encoding='utf-8')
P = lambda a: a & 0x1FFFFF; END = 0x80000F00; ST = 0x800BD3F8
new, info, rep = F.build()
ram0 = bytearray(open(os.path.join(R, 'work', 'state', 'u1216', 'ram.bin'), 'rb').read())
M = {v: k for k, v in kenc.load().items()}
def dec(b):
    o = ''; i = 0
    while i < len(b):
        c = b[i]
        if c >= 0x80 and i + 1 < len(b): o += M.get((c - 0x80) * 96 + b[i + 1] - 0xA0, '?'); i += 2
        else: o += chr(c); i += 1
    return o
def run(text=None):
    ram = bytearray(ram0); ram[P(F.OVL_BASE):P(F.OVL_BASE) + len(new)] = new
    mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x200000); mu.mem_write(0, bytes(ram)); mu.mem_map(0x1F800000, 0x1000)
    def hook(uc, a, sz, _):
        if (a | 0x80000000) == G.LOADIMAGE: uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    mu.hook_add(UC_HOOK_CODE, hook)
    txt = struct.unpack_from('<I', ram, P(ST + 4))[0]
    if text is not None: txt = 0x801F8000; mu.mem_write(P(txt), text + b'\0\0')
    mu.reg_write(UC_MIPS_REG_SP, 0x801F0000); mu.reg_write(UC_MIPS_REG_RA, END)
    mu.reg_write(UC_MIPS_REG_A0, txt); mu.reg_write(UC_MIPS_REG_A1, ST)
    mu.emu_start(F.WRAP_FN, END, count=5000000)
    m = bytes(mu.mem_read(0, 0x200000)); g = lambda a: struct.unpack_from('<i', m, P(a))[0]
    n = g(ST + 8); out = []
    for i in range(n):
        L = m[P(ST + 0x34 + 64 * i):P(ST + 0x34 + 64 * i) + 64].split(b'\0')[0]
        out.append((len(L), g(ST + 0x8CC + 4 * i), g(ST + 0x994 + 4 * i), dec(L)))
    return mu.reg_read(UC_MIPS_REG_V0), out
if __name__ == '__main__':
    print(rep.get('줄 나누기'))
    files = sys.argv[1:]
    if not files:
        v0, out = run(); print('합계 바이트', v0)
        for l, ex, sp, s in out: print(f'{l:3} 여분{ex:4} 틈{sp:3} |{s}')
    else:
        import build_text; T = dict(build_text.build())
        for f in files:
            v0, out = run(T[f]); print(f, '줄', len(out), '최대 바이트', max(o[0] for o in out), '최대 여분', max(o[1] for o in out))
            for l, ex, sp, s in out: print(f'  {l:3} 여분{ex:4} 틈{sp:3} |{s}')
