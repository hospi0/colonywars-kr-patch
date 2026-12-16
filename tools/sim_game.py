# -*- coding: utf-8 -*-
r"""GAME.OVL 훅 흉내 (2026-12-16) — 비행 스테이트 램(work/state/usa1) + 새 GAME.OVL(꼬리 포함)을 0x800744A8 에 올리고 unicorn 으로
  LoadImage/MoveImage/DrawSync 는 기록용 가짜. python tools/sim_game.py"""
import os, sys, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
from unicorn import *; from unicorn.mips_const import *
import build_game_ovl as B, kenc
P = lambda a: a & 0x1FFFFF
END = 0x80000F00
def machine():
    out, info, rep = B.build()
    ram = bytearray(open(os.path.join(R, 'work', 'state', 'usa1', 'ram.bin'), 'rb').read())
    ram[P(B.OVL_BASE):P(B.OVL_BASE) + len(out)] = out
    mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x200000); mu.mem_write(0, bytes(ram)); mu.mem_map(0x1F800000, 0x1000)
    log = []
    def hook(uc, a, s, _):
        a |= 0x80000000; r = uc.reg_read
        if a == END: uc.emu_stop(); return
        if a in (B.LOADIMAGE, B.MOVEIMAGE, 0x8006AB40):
            if a == B.LOADIMAGE:
                x, y, w, h = struct.unpack('<4h', uc.mem_read(P(r(UC_MIPS_REG_A0)), 8)); log.append(('load', x, y, w, h, bytes(uc.mem_read(P(r(UC_MIPS_REG_A1)), w * h * 2))))
            elif a == B.MOVEIMAGE:
                x, y, w, h = struct.unpack('<4h', uc.mem_read(P(r(UC_MIPS_REG_A0)), 8)); log.append(('move', x, y, w, h, r(UC_MIPS_REG_A1), r(UC_MIPS_REG_A2)))
            uc.reg_write(UC_MIPS_REG_PC, r(UC_MIPS_REG_RA))
    mu.hook_add(UC_HOOK_CODE, hook)
    def call(fn, **regs):
        mu.reg_write(UC_MIPS_REG_SP, 0x801F0000); mu.reg_write(UC_MIPS_REG_RA, END)
        for k, v in regs.items(): mu.reg_write(getattr(sys.modules[__name__], 'UC_MIPS_REG_' + k.upper()), v & 0xFFFFFFFF)
        mu.emu_start(fn, END, count=2000000)
    return mu, call, log, info
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    mu, call, log, info = machine(); H = int(info['C']['H'], 16)
    s = kenc.enc('가A나') + b'\0'; mu.mem_write(P(0x801E0000), s)
    for off, what in ((0, '한글 가'), (2, '영문 A'), (3, '한글 나'), (0, '한글 가 다시(캐시)')):
        call(H, a0=0x801E0000 + off)
        v0 = mu.reg_read(UC_MIPS_REG_V0); v1 = mu.reg_read(UC_MIPS_REG_V1)
        print(what, '→ 변환값', struct.unpack('<i', struct.pack('<I', v0))[0], '더 넘김', v1)
    tbl = B.TABLE; e = struct.unpack('<8h', mu.mem_read(P(tbl + 16 * B.SCR), 16)); print('예비 항목', e)
    e0 = struct.unpack('<8h', mu.mem_read(P(tbl), 16)); print('표 항목 0(옮긴 뒤)', e0)
    moves = [l for l in log if l[0] == 'move']; loads = [l for l in log if l[0] == 'load']
    print('MoveImage', len(moves), moves[:2]); print('LoadImage', len(loads), [l[:5] for l in loads])
    if loads:
        px = loads[0][5]; rows = []
        for r_ in range(12):
            row = ''
            for b in px[r_ * 6:r_ * 6 + 6]: row += '%x%x' % (b & 15, b >> 4)
            rows.append(row.replace('0', '.'))
        print('\n'.join(rows))
