# -*- coding: utf-8 -*-
r"""안티 없는 글꼴 후보 (2026-12-16, 하스피 «무전 10 · HUD 9 · 모든 폰트에서 안티를 빼고 깔끔하게»)
  비행 = 512×240(화소가 세로로 긺 → 4:7 로 확대) · 메뉴 = 640×480(정사각 → 4:4)
  python tools/font_preview3.py → work/font/안티없음_후보.png"""
import os, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FD = r'C:\claude\utils\font'; GA = FD + r'\Galmuri-v2.40.3' + '\\'; NB = FD + r'\nanum-gothic\NanumGothicBold.ttf'; NR = FD + r'\nanum-gothic\NanumGothic.ttf'


def mono(c, path, sz):
    F = ImageFont.truetype(path, sz); im = Image.new('1', (24, 24)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((4, 4), c, 1, font=F)
    return np.array(im)


def cover(c, path, ink, thr):
    """큰 그림 → 잉크 높이 ink 로 줄여 문턱값"""
    S = 8; sz = 200
    while True:
        F = ImageFont.truetype(path, sz); d = ImageDraw.Draw(Image.new('L', (8, 8)))
        if max(d.textbbox((0, 0), x, font=F)[3] for x in '뷁를') - d.textbbox((0, 0), '한', font=F)[1] <= ink * S: break
        sz -= 1
    im = Image.new('L', (24 * S, 24 * S)); ImageDraw.Draw(im).text((4 * S, 4 * S), c, 255, font=F)
    return np.array(im, float).reshape(24, S, 24, S).mean((1, 3)) / 255 > thr


def bold(g):
    h = g.copy(); h[:, 1:] |= g[:, :-1]; return h


def line(text, fn, sp=4, pad=1, adv=None):
    gs = [None if c == ' ' else fn(c) for c in text]; A = [g for g in gs if g is not None]
    rows = np.nonzero(np.any(A, 0).any(1))[0]; cols = np.nonzero(np.any(A, 0).any(0))[0]
    hangul = np.any([fn(c) for c in '한뷁국를빼화'], 0); cols = np.nonzero(hangul.any(0))[0]; w = adv or cols[-1] - cols[0] + 1 + pad
    out = [np.zeros((14, sp), bool) if g is None else np.pad(g, 4)[rows[0] + 4:rows[0] + 18, cols[0] + 4:cols[0] + 4 + w] for g in gs]
    return np.concatenate(out, 1)


def main():
    RT, HT, MT = '여기는 미다스 우주항.공격받고 있다.지원 바란다.', '화물 수송선 공격받는 중 방어막 손상', '임무 브리핑 로그온 게임 재시작 해군 전투기가 현재'
    L = [('무전 A 갈무리9 굵게', RT, lambda c: bold(mono(c, GA + 'Galmuri9.ttf', 10)), (70, 190, 255), 7),
         ('무전 B 갈무리9', RT, lambda c: mono(c, GA + 'Galmuri9.ttf', 10), (70, 190, 255), 7),
         ('무전 C 나눔굵게10', RT, lambda c: cover(c, NB, 10, .45), (70, 190, 255), 7),
         ('무전 D 나눔 힌팅', RT, lambda c: mono(c, NB, 10), (70, 190, 255), 7),
         ('HUD A 갈무리9', HT, lambda c: mono(c, GA + 'Galmuri9.ttf', 10), (230, 230, 240), 7),
         ('HUD B 갈무리9 굵게', HT, lambda c: bold(mono(c, GA + 'Galmuri9.ttf', 10)), (230, 230, 240), 7),
         ('메뉴 A 갈무리11', MT, lambda c: mono(c, GA + 'Galmuri11.ttf', 12), (230, 235, 255), 4),
         ('메뉴 B 갈무리11굵게', MT, lambda c: mono(c, GA + 'Galmuri11-Bold.ttf', 12), (230, 235, 255), 4),
         ('메뉴 C 나눔굵게', MT, lambda c: cover(c, NB, 11, .45), (230, 235, 255), 4)]
    lab = ImageFont.truetype(NB, 24); X = 270; ims = []
    for n, t, f, col, ys in L:
        a = line(t, f); im = np.zeros(a.shape + (3,), np.uint8); im[:] = (10, 12, 28); im[a] = col
        ims.append((n, Image.fromarray(im).resize((a.shape[1] * 4, a.shape[0] * ys), Image.NEAREST)))
    out = Image.new('RGB', (X + max(i.width for _, i in ims), sum(i.height + 12 for _, i in ims))); d = ImageDraw.Draw(out); y = 0
    for n, i in ims: out.paste(i, (X, y)); d.text((8, y + i.height // 2 - 14), n, (255, 255, 255), font=lab); y += i.height + 12
    p = os.path.join(R, 'work', 'font', '안티없음_후보.png'); out.save(p); print(p, out.size)


if __name__ == '__main__': main()
