# -*- coding: utf-8 -*-
r"""함선 자료 «글자 목록» 흉내(2026-12-16 크래시) — 크래시 스테이트 램에 새 FRONT.OVL: 초기화 → 만들기 → 그리기, 원본(한글)은 무한 반복 재현"""
import sys, os, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools')); sys.stdout.reconfigure(encoding='utf-8')
from unicorn import *; from unicorn.mips_const import *
import build_front_ovl as F, build_game_ovl as G, kenc
P = lambda a: a & 0x1FFFFF; END = 0x80000F00
new, info, rep = F.build(); old = open(os.path.join(R, 'work', 'rsc', 'FRONT.OVL'), 'rb').read(); ram0 = open(os.path.join(R, 'work', 'state', 'u1216e', 'ram.bin'), 'rb').read()
def mk(fix):
    ram = bytearray(ram0)
    if fix:
        for a in range(0, len(old), 4):                      # 코드만(실행 중 바뀐 변수는 살림)
            if old[a:a + 4] != new[a:a + 4]: ram[P(F.OVL_BASE) + a:P(F.OVL_BASE) + a + 4] = new[a:a + 4]
        ram[P(F.OVL_BASE) + len(old):P(F.OVL_BASE) + len(new)] = new[len(old):]
    mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x200000); mu.mem_write(0, bytes(ram)); mu.mem_map(0x1F800000, 0x1000); mu.n = 0
    def hook(uc, a, s, _):
        a |= 0x80000000
        if a == 0x80069FC4: mu.n += 1
        if a == G.LOADIMAGE: uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    mu.hook_add(UC_HOOK_CODE, hook); return mu
def call(mu, f, *a):
    mu.reg_write(UC_MIPS_REG_SP, 0x801FF000); mu.reg_write(UC_MIPS_REG_RA, END)
    for r, v in zip((UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3), a): mu.reg_write(r, v)
    mu.n = 0
    try: mu.emu_start(f, END, count=300000)
    except UcError: return 0, mu.n, False
    pc = mu.reg_read(UC_MIPS_REG_PC) | 0x80000000
    return mu.reg_read(UC_MIPS_REG_V0), mu.n, pc == END
for fix in (False, True):
    mu = mk(fix); w = lambda a, v: mu.mem_write(P(a), struct.pack('<I', v)); w(0x8010D108, 0); w(0x8010D110, 0); w(0x8010D100, 0); w(0x800FB870, 0x53)
    ids = []
    for i, t in enumerate(('S-5 뱀파이어', '자유 세계 연맹', 'S-5 Vampire', '레이저 1문')): mu.mem_write(P(0x801F0000), kenc.enc(t) + b'\0'); ids.append(call(mu, 0x800B65E8, 0x801F0000, 24, 200 + 20 * i, 0x808080)[0])
    print('고친 것' if fix else '원본', '번호', ids)
    for i in ids: _, n, ok = call(mu, 0x800B69AC, i); print('   번호', i, '그리기 목록', n, '개', '정상' if ok else '★크래시')
    print('   없는 번호 9 →', call(mu, 0x800B69AC, 9)[1:] if fix else '-')
