# -*- coding: utf-8 -*-
r"""오버레이 속 화면 글(data/src/ui.tsv + data/tr/ui.tsv) 넣기 (2026-12-16 밤)
  · 번역 바이트 ≤ 칸 → 제자리(나머지 NUL)
  · 넘치면 꼬리에 새로 두고 참조를 고침: «lui X,hi … addiu/ori X,X,lo» 짝(사이에 X 를 읽는 명령 없음·X 를 덮어쓰는 짝만) + 정렬된 포인터 워드
    참조를 하나도 못 찾거나 안전하지 않은 짝이 있으면 오류(번역을 칸에 맞게 줄이거나 따로 판정)
  apply(name, ovl, tail, tail_base) → 보고 dict"""
import os, sys, re, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
import kenc
OVL_BASE = 0x800744A8


def load():
    tr = {}
    for l in open(os.path.join(R, 'data', 'tr', 'ui.tsv'), encoding='utf-8'):
        if l.startswith('#') or '\t' not in l: continue
        a, b = l.rstrip('\n').split('\t', 1); tr[a] = b
    rows = []
    for l in open(os.path.join(R, 'data', 'src', 'ui.tsv'), encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        p = l.rstrip('\n').split('\t'); f, off = p[0].split(':'); w = int(re.search(r'칸(\d+)B', p[2]).group(1))
        rows.append((f, int(off, 16), p[1], w, tr.get(p[1])))
    return rows


def reads_reg(w, r):
    """명령 w 가 레지스터 r 을 읽는지(대략: rs·rt 필드 검사, 저장·분기·R형 포함)"""
    op = w >> 26; rs = w >> 21 & 31; rt = w >> 16 & 31
    if op == 0: return rs == r or rt == r
    if op in (0x0F,): return False
    if op in (0x28, 0x29, 0x2B, 0x04, 0x05): return rs == r or rt == r    # 저장·beq/bne 는 rt 도 읽음
    if op in (0x02, 0x03): return False
    return rs == r


def find_refs(ovl, addr):
    W = struct.unpack_from('<%dI' % (len(ovl) // 4), ovl); hi = (addr + 0x8000) >> 16 & 0xFFFF; hi_u = addr >> 16; lo = addr & 0xFFFF
    pairs, bad, words = [], [], []
    for i, w in enumerate(W):
        if w == addr: words.append(i * 4)
        if w >> 26 == 0x0F and (w & 0xFFFF) in (hi, hi_u):
            rt = w >> 16 & 31
            for j in range(i + 1, min(i + 16, len(W))):
                v = W[j]; op = v >> 26
                if (v >> 21 & 31) == rt and v & 0xFFFF == lo and op in (0x09, 0x0D) and ((op == 0x09 and w & 0xFFFF == hi) or (op == 0x0D and w & 0xFFFF == hi_u)):
                    if (v >> 16 & 31) == rt and not any(reads_reg(W[k], rt) for k in range(i + 1, j)): pairs.append((i * 4, j * 4, op))
                    else: bad.append((hex(OVL_BASE + i * 4), hex(OVL_BASE + j * 4)))
                    break
                if (v >> 21 & 31) == rt and v & 0xFFFF == lo:              # lw/sw 등 직접 접근 — 옮기면 안 됨
                    bad.append((hex(OVL_BASE + i * 4), hex(OVL_BASE + j * 4), 'mem')); break
                if op not in (0x02, 0x03) and (v >> 16 & 31) == rt and op != 0 and op not in (0x28, 0x29, 0x2B, 0x04, 0x05): break   # rt 덮어씀
    return pairs, bad, words


def apply(name, ovl, tail, tail_base, M=None):
    M = M or kenc.load(); rep = dict(inplace=0, moved=0, same=0, refs=0)
    def here(): return tail_base + len(tail)
    for f, off, en, w, ko in load():
        if f != name: continue
        if ko is None or ko == en: rep['same'] += 1; continue
        kb = kenc.enc(ko, M)
        assert ovl[off:off + len(en)] == en.encode('latin1'), (name, hex(off), en)
        if len(kb) <= w:
            ovl[off:off + w + 1] = kb + b'\0' * (w + 1 - len(kb)); rep['inplace'] += 1; continue
        addr = OVL_BASE + off; pairs, bad, words = find_refs(ovl, addr)
        if bad or not (pairs or words): raise SystemExit(f'{name}:{off:06x} «{en}» 옮길 수 없음 — 짝 {len(pairs)} 포인터 {len(words)} 위험 {bad}')
        tail.extend(b'\0' * (-len(tail) % 4)); na = here(); tail.extend(kb + b'\0')
        for i, j, op in pairs:
            l = struct.unpack_from('<I', ovl, i)[0]; v = struct.unpack_from('<I', ovl, j)[0]
            nhi = ((na + 0x8000) >> 16 if op == 0x09 else na >> 16) & 0xFFFF
            struct.pack_into('<I', ovl, i, (l & 0xFFFF0000) | nhi); struct.pack_into('<I', ovl, j, (v & 0xFFFF0000) | (na & 0xFFFF))
        for i in words: struct.pack_into('<I', ovl, i, na)
        rep['moved'] += 1; rep['refs'] += len(pairs) + len(words)
    return rep


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for nm in ('FRONT.OVL', 'GAME.OVL'):
        ovl = bytearray(open(os.path.join(R, 'work', 'rsc', nm), 'rb').read()); tail = bytearray()
        print(nm, apply(nm, ovl, tail, OVL_BASE + len(ovl)), '꼬리', len(tail))
