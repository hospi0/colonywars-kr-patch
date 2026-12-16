# -*- coding: utf-8 -*-
r"""GAME.RSC 묶음 읽기·풀기 (2026-12-16) — 머리: u32 항목 수 + 항목(이름 12B … u32 위치). 크기 = 다음 항목 위치 − 내 위치(끝은 파일 끝)
  항목 크기: 콜로니 워즈 1 = 32B(위치 +16), 벤전스 = 20B(위치 +16)
  python tools/rsc.py list <GAME.RSC> [항목크기]
  python tools/rsc.py dump <GAME.RSC> <출력폴더> [항목크기]"""
import struct, sys, os
def entries(b, esz):
    n = struct.unpack_from('<I', b, 0)[0]; L = []
    for i in range(n):
        o = 4 + esz * i; L.append((b[o:o + 12].split(b'\0')[0].decode('latin1'), struct.unpack_from('<I', b, o + 16)[0]))
    out = []
    for i, (nm, off) in enumerate(L):
        end = L[i + 1][1] if i + 1 < n else len(b); assert off <= end <= len(b), (nm, off, end); out.append((nm, off, end - off))
    return out
if __name__ == '__main__':
    cmd, p = sys.argv[1], sys.argv[2]; b = open(p, 'rb').read()
    esz = int(sys.argv[4 if cmd == 'dump' else 3]) if len(sys.argv) > (4 if cmd == 'dump' else 3) else 32
    E = entries(b, esz)
    if cmd == 'list':
        for nm, o, s in E: print('%-14s %9d %9d' % (nm, o, s))
    else:
        d = sys.argv[3]; os.makedirs(d, exist_ok=True)
        for nm, o, s in E: open(os.path.join(d, nm), 'wb').write(b[o:o + s])
        print(len(E), '개 →', d)


def build(orig, esz, new):
    """orig = 원본 GAME.RSC 바이트, new = {이름: 새 바이트} → 새 GAME.RSC. 머리(첫 자료 앞까지)는 원본 그대로, 위치 칸(+16)만 고침.
    자료는 항목 순서대로 4바이트 맞춤(원본 크기도 4의 배수라 무변경 재조립 = 원본)"""
    import struct
    E = entries(orig, esz); assert all(E[i][1] < E[i + 1][1] for i in range(len(E) - 1)), '위치 순서가 항목 순서와 다름'
    head = bytearray(orig[:E[0][1]]); body = bytearray(); pos = E[0][1]
    for k, (nm, o, s) in enumerate(E):
        d = new.get(nm, orig[o:o + s]); d = d + b'\0' * (-len(d) % 4)
        struct.pack_into('<I', head, 4 + esz * k + 16, pos); body += d; pos += len(d)
    unknown = set(new) - {e[0] for e in E}; assert not unknown, ('없는 항목', unknown)
    return bytes(head + body)
