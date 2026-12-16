# -*- coding: utf-8 -*-
r"""★지금 쓰는 것(12-16 하스피 «무전 10 · HUD 9 · 모든 폰트에서 안티를 빼고 깔끔하게») = 아래 SETS · main():
  종류마다 1비트 단색 글자 그림 data/glyph_<종류>.bin — 글자당 24B = u16×12줄(비트 0 = 왼쪽 화소), 첫 줄 위 4비트 = 전진폭
  그 아래 FONTS·glyph() 는 옛 12px 안티 후보(tools/font_preview.py 비교 그림용으로만 남김)
  --- 옛 설명: 한글 글자 그림 (2026-12-16): data/charmap.tsv 순서 → 12×12, 2비트(0 투명 · 1 옅음 · 2 중간 · 3 진함)
  → data/glyph12.bin (글자당 36B, 줄마다 3B, 앞 화소가 아래 비트). 잉크는 0~10줄(11줄) 안 — 영어 대문자와 같은 높이.
  단계 → 팔레트 색인은 훅(build_game_ovl.emit_helpers cfg['aa'])이 글꼴마다 고름.
  12-16 하스피 «글자가 전체적으로 두껍고 못생겼어» → 후보 FONTS 중 고름(미리보기 tools/font_preview.py)
  python tools/mkglyph.py [후보 이름]   (기본 = DEFAULT)"""
import os, sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
import kenc
FD = r'C:\claude\utils\font'
FONTS = {   # 이름: (글꼴 파일, 크기, 방식)  방식 bin = 픽셀 글꼴 그대로 · aa = 4배 그려 줄여 4단계
    'galmuri_bold': (FD + r'\Galmuri-v2.40.3\Galmuri11-Bold.ttf', 12, 'bin'),
    'galmuri':      (FD + r'\Galmuri-v2.40.3\Galmuri11.ttf', 12, 'bin'),
    'nanum':        (FD + r'\nanum-gothic\NanumGothic.ttf', 0, 'aa'),
    'nanum_bold':   (FD + r'\nanum-gothic\NanumGothicBold.ttf', 0, 'aa'),
}
DEFAULT = 'nanum_bold'          # 12-16 하스피 «전부 나눔고딕 굵게»
SZ, INK_H = 12, 11


def glyph(c, name):
    path, size, mode = FONTS[name]
    if mode == 'bin':
        F = ImageFont.truetype(path, size); im = Image.new('L', (SZ, SZ)); ImageDraw.Draw(im).text((0, -1 if name.startswith('galmuri') else 0), c, 255, F)
        g = (np.array(im) > 96).astype(np.uint8) * 3
        return g
    S = 4
    # 크기: '한'·'뷁' 잉크 높이가 INK_H 가 되게(4배 공간에서)
    F = ImageFont.truetype(path, _aa_size(path) * S // 4)
    im = Image.new('L', (SZ * S, SZ * S)); d = ImageDraw.Draw(im)
    l, t, r, b = d.textbbox((0, 0), '한', font=F)          # 모든 글자 같은 기준선(글자마다 맞추면 들쭉날쭉)
    cl, _, cr, _ = d.textbbox((0, 0), c, font=F)
    d.text(((SZ * S - (cr - cl)) // 2 - cl, -t), c, 255, font=F)
    a = np.array(im, float).reshape(SZ, S, SZ, S).mean((1, 3)) / 255
    return np.clip(np.round(a * 3.0 - 0.2), 0, 3).astype(np.uint8)


_SZC = {}
def _aa_size(path):
    if path in _SZC: return _SZC[path]
    S = 4
    for sz4 in range(30 * S, 8 * S, -1):        # 4배 글꼴 크기(4 단위 = 1px)
        F = ImageFont.truetype(path, sz4)
        d = ImageDraw.Draw(Image.new('L', (8, 8)))
        h = max(d.textbbox((0, 0), ch, font=F)[3] - d.textbbox((0, 0), '한', font=F)[1] for ch in '한뷁꿹를')
        w = max(d.textbbox((0, 0), ch, font=F)[2] - d.textbbox((0, 0), ch, font=F)[0] for ch in '뷁꿹를햄')
        if h <= INK_H * S and w <= SZ * S: _SZC[path] = sz4 * 4 // S; return _SZC[path]
    raise SystemExit('크기 못 찾음')


# 종류: (글꼴, 크기, 가로 1px 굵게, 위 여백 줄, 한글 전진폭) — 비행은 512×240 이라 화소가 세로로 길어 무전은 세로 획 2px
SETS = {'radio': (FD + r'\Galmuri-v2.40.3\Galmuri9.ttf', 10, True, 1, 11),
        'hud': (FD + r'\Galmuri-v2.40.3\Galmuri7.ttf', 8, False, 0, 8),
        'menu': (FD + r'\Galmuri-v2.40.3\Galmuri11.ttf', 12, False, 0, 12)}


def glyph1(c, kind):
    """→ (12×12 bool, 전진폭). 전각 영숫자(HUD 이름용)는 반각 글자 그림"""
    path, size, bold, top, adv = SETS[kind]; F = ImageFont.truetype(path, size)
    ascii_ = '\uff01' <= c <= '\uff5e'; ch = chr(ord(c) - 0xFEE0) if ascii_ else c
    im = Image.new('1', (24, 24)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((4, 4), ch, 1, font=F)
    a = np.array(im); g = a.copy()
    if bold:                                                  # 오른쪽으로 1px 굵게 — 다만 1px 틈(ㅐ·ㅔ·ㅃ 등)은 메우지 않음
        g[:, 1:-1] |= a[:, :-2] & ~a[:, 2:]
    y0 = 5; out = np.zeros((SZ, SZ), bool); out[top:] = g[y0:y0 + SZ - top, 4:4 + SZ]      # 갈무리 한글 잉크는 기준 1줄 아래에서 시작
    assert out.sum() == g.sum(), (c, kind, '잉크가 칸 밖')
    if ascii_: adv = int(F.getlength(ch)) + bold
    xs = np.nonzero(out.any(0))[0]; assert xs[-1] < adv, (c, kind, '전진폭보다 넓음')
    return out, adv


def main():
    M = kenc.load(); L = sorted(M, key=M.get); assert len(L) <= 1024      # 캐시 열쇠 = 코드 + 1024×종류
    for kind in SETS:
        out = bytearray()
        for c in L:
            g, adv = glyph1(c, kind); assert 0 < adv < 16
            for r, row in enumerate(g):
                v = sum(1 << k for k, p in enumerate(row) if p) | (adv << 12 if r == 0 else 0); out += v.to_bytes(2, 'little')
        open(os.path.join(R, 'data', f'glyph_{kind}.bin'), 'wb').write(out); print(kind, '글자', len(L), '바이트', len(out))


if __name__ == '__main__': main()
