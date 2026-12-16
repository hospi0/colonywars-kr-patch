# -*- coding: utf-8 -*-
"""DuckStation 세이브스테이트(.sav) → 스크린샷 · 메인 RAM 2MB · VRAM 1MB.

  python tools/state.py <SLPS-00830_1.sav> --out work/state/1

## 형식 (magic 'DUCC' · 테마 아쿠아리움 도구에서 가져옴)
```
0xA8 u32 미디어경로 길이 · 0xAC 오프셋 · 0xB0 subimage · 0xB4 스샷 압축(0=없음 2=zstd)
0xB8 스샷 폭 · 0xBC 높이 · 0xC0 크기 · 0xC4 오프셋                (RGBA8888)
0xC8 본체 압축(2=zstd) · 0xCC 압축 크기 · 0xD0 원본 크기 · 0xD4 오프셋
```
RAM 시작은 «본체 EXE 코드 조각»을 찾아 맞춘다(섹션 머리 길이를 믿지 않는다).
"""
import argparse, os, struct

HERE = os.path.dirname(os.path.abspath(__file__))
MAINEXE = os.path.join(HERE, '..', 'work', 'disc0', 'SLUS_005.43')   # 원본 실행 파일
PROBE = 0x80050000              # 패치가 안 건드리는 자리
BASE, HDR = 0x80010000, 0x800


def load(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'DUCC', '세이브스테이트가 아니다'
    scomp, sw, sh, ssize, soff = struct.unpack_from('<5I', d, 0xB4)
    comp, csize, usize, doff = struct.unpack_from('<4I', d, 0xC8)
    import zstandard as zstd
    dc = zstd.ZstdDecompressor()
    shot = d[soff:soff + ssize]
    if scomp:
        shot = dc.decompress(shot, max_output_size=1 << 24)
    body = d[doff:doff + csize]
    if comp:
        body = dc.decompress(body, max_output_size=max(usize, 1 << 26))
    return shot, (sw, sh), body


def split(body):
    exe = open(MAINEXE, 'rb').read()
    base = struct.unpack_from('<I', exe, 0x18)[0]          # 실행 파일 머리의 적재 주소(게임마다 다름)
    for k in range(0x1000, 0x8000, 0x400):                  # 코드 앞부분 조각으로 탐침 — 유일하게 맞고 RAM 이 2MB 안에 들어가는 자리
        probe = exe[HDR + k:HDR + k + 64]; p = body.find(probe)
        if p >= 0 and body.find(probe, p + 1) < 0 and p - (base + k - 0x80000000) >= 0: break
    else: raise AssertionError('RAM 을 못 찾음(본체 EXE 조각 없음)')
    ram0 = p - (base + k - 0x80000000)
    ram = body[ram0:ram0 + 0x200000]
    tag = struct.pack('<I', 8) + b'GPU-VRAM'
    v = body.find(tag)
    vram = None
    if v >= 0:
        v += len(tag)
        # 섹션 머리 뒤에 길이 필드가 있을 수 있다 — 1MB 가 딱 남는 첫 자리로 맞춘다
        v += 2                                          # ★12-16: 앞 2바이트(0x0200)는 VRAM 이 아님 — 안 빼면 화면·팔레트가 1화소 밀려 잉크 색 번호를 잘못 고른다
        for k in (0, 4, 8):
            if v + k + 0x100000 <= len(body):
                vram = body[v + k:v + k + 0x100000]
                break
    return ram, vram, ram0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sav'); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    shot, (w, h), body = load(a.sav)
    from PIL import Image
    Image.frombytes('RGBA', (w, h), shot).convert('RGB').save(os.path.join(a.out, 'screen.png'))
    ram, vram, ram0 = split(body)
    open(os.path.join(a.out, 'ram.bin'), 'wb').write(ram)
    if vram:
        open(os.path.join(a.out, 'vram.bin'), 'wb').write(vram)
    print('%s  스샷 %dx%d · 본체 %d B · RAM@0x%X · VRAM %s' % (a.sav, w, h, len(body), ram0, 'OK' if vram else '없음'))


if __name__ == '__main__':
    main()
