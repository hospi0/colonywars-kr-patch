# -*- coding: utf-8 -*-
"""MIPS 역어셈·참조 찾기(capstone, 2026-12-16, 뉴클리어 tools/mdis.py 옮김)
  python tools/mdis.py <exe|fe|game> 0x80012345 [바이트 수 16진]
  python tools/mdis.py <exe|fe|game> xref 0x80086bf0   → 그 주소를 lui+addiu/ori/lw/sw 로 만드는 곳
  적재: exe = SLUS_005.43(0x80010000, 머리 0x800) · fe = FRONT.OVL 0x800744A8(스테이트 RAM 대조) · game = GAME.OVL(미정)"""
import os, sys, struct, capstone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = {'exe': ('work/disc0/SLUS_005.43', 0x80010000, 0x800), 'fe': ('work/rsc/FRONT.OVL', 0x800744A8, 0), 'game': ('work/rsc/GAME.OVL', 0x800744A8, 0)}
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)
def load(t): p, base, hdr = T[t]; return open(os.path.join(ROOT, p), 'rb').read(), base, hdr
def dis(t, a, n):
    d, base, hdr = load(t); off = a - base + hdr
    return [(i.address, i.mnemonic, i.op_str) for i in md.disasm(d[off:off + n], a)]
def xref(t, target):
    d, base, hdr = load(t); hi = (target + 0x8000) >> 16 & 0xffff; lo = target & 0xffff; out = []
    W = struct.unpack_from('<%dI' % ((len(d) - hdr) // 4), d, hdr)
    for i, w in enumerate(W):
        if w >> 26 == 0xF and w & 0xffff == hi:                       # lui rt, hi
            rt = w >> 16 & 31
            for j in range(i + 1, min(i + 12, len(W))):
                v = W[j]; op = v >> 26
                if (v >> 21 & 31) == rt and v & 0xffff == lo and op in (0x09, 0x0D, 0x23, 0x2B, 0x21, 0x25, 0x24, 0x20, 0x28, 0x29): out.append(base + 4 * i); break
    return out
if __name__ == '__main__':
    t = sys.argv[1]
    if sys.argv[2] == 'xref':
        for a in xref(t, int(sys.argv[3], 16)): print('%08x' % a)
    else:
        for a, m, o in dis(t, int(sys.argv[2], 16), int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x80): print('%08x  %-9s %s' % (a, m, o))
