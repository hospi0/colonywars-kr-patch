# -*- coding: utf-8 -*-
r"""비행 화면 글자 크기 후보 (2026-12-16, 하스피 «무전이랑 ui폰트크기가 좀 커서 … 겹치는 경우»)
  원래 영어(비행 스테이트 VRAM 그대로) vs 한글 후보: 무전·좁은 글꼴 = 나눔고딕 굵게 잉크 높이 12/10/9 · HUD(5px) = 갈무리7·갈무리9
  python tools/font_preview2.py → work/font/비행_크기비교_x4.png"""
import os, sys, struct, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
FD = r'C:\claude\utils\font'
v = open(os.path.join(R, 'work', 'state', 'usa1', 'vram.bin'), 'rb').read(); ram = open(os.path.join(R, 'work', 'state', 'usa1', 'ram.bin'), 'rb').read()
px = lambda x, y: struct.unpack_from('<H', v, (y * 1024 + x) * 2)[0]
rgb = lambda c: ((c & 31) << 3, (c >> 5 & 31) << 3, (c >> 10 & 31) << 3)
mp = [struct.unpack_from('<h', ram, 0x3FC68 + 2 * c)[0] for c in range(256)]
BG = (6, 6, 16)


def latin(text, fb, rows):
    cols = []
    for ch in text:
        m = mp[ord(ch)]
        if m < 0: cols.append(np.full((rows, 4, 3), BG, np.uint8)); continue
        x, y, cx, cy, w, h, mode, adv = struct.unpack_from('<8h', ram, 0x4EB70 + 16 * (m + fb))
        clut = [px(cx + i, cy) for i in range(16)]
        a = np.zeros((rows, max(adv, 1), 3), np.uint8); a[:] = BG
        for yy in range(min(h, rows)):
            for xx in range(min(w * 4, adv)):
                i = px(x + xx // 4, y + yy) >> (4 * (xx % 4)) & 15
                if clut[i]: a[yy, xx] = rgb(clut[i])
        cols.append(a)
    return np.concatenate(cols, 1)


def korean(text, path, ink, mode, color, rows, adv_pad=1):
    S = 4; cols = []
    for ch in text:
        if ch == ' ': cols.append(np.full((rows, 4 if ink > 8 else 3, 3), BG, np.uint8)); continue
        if mode == 'bin':
            F = ImageFont.truetype(path, ink if ink != 7 else 8); im = Image.new('L', (16, 16)); d = ImageDraw.Draw(im)
            l, t, r_, b = d.textbbox((0, 0), '한', font=F); d.text((0, -t), ch, 255, font=F)
            g = (np.array(im) > 96).astype(np.float32); ww = int(np.nonzero(g.any(0))[0].max()) + 1 if g.any() else 4
            g = g[:rows, :ww]
        else:
            sz = 60
            while True:
                F = ImageFont.truetype(path, sz); d = ImageDraw.Draw(Image.new('L', (8, 8)))
                if d.textbbox((0, 0), '뷁', font=F)[3] - d.textbbox((0, 0), '한', font=F)[1] <= ink * S: break
                sz -= 1
            cw = ink + 1; im = Image.new('L', (cw * S, rows * S)); d = ImageDraw.Draw(im)
            t = d.textbbox((0, 0), '한', font=F)[1]; cl, _, cr, _ = d.textbbox((0, 0), ch, font=F)
            d.text(((cw * S - (cr - cl)) // 2 - cl, -t), ch, 255, font=F)
            g = np.round(np.array(im, float).reshape(rows, S, cw, S).mean((1, 3)) / 255 * 3 - 0.2).clip(0, 3) / 3
        a = np.zeros((rows, g.shape[1] + adv_pad, 3), np.uint8); a[:] = BG
        for c in range(3): a[:, :g.shape[1], c] = (BG[c] * (1 - g) + color[c] * g).astype(np.uint8)
        cols.append(a)
    return np.concatenate(cols, 1)


def main():
    CY = (110, 200, 255); WH = (230, 230, 240)
    rows = [('[무전] 한글 지금(12)', korean('여기는 미다스 우주항. 공격받고 있다.', FD + r'\nanum-gothic\NanumGothicBold.ttf', 11, 'aa', CY, 14)),
            ('  한글 10', korean('여기는 미다스 우주항. 공격받고 있다.', FD + r'\nanum-gothic\NanumGothicBold.ttf', 10, 'aa', CY, 14)),
            ('  한글 9', korean('여기는 미다스 우주항. 공격받고 있다.', FD + r'\nanum-gothic\NanumGothicBold.ttf', 9, 'aa', CY, 14)),
            ('[HUD] 한글 지금(12)', korean('화물 수송선 314', FD + r'\nanum-gothic\NanumGothicBold.ttf', 11, 'aa', WH, 14)),
            ('  한글 갈무리7', korean('화물 수송선 314 공격받는 중', FD + r'\Galmuri-v2.40.3\Galmuri7.ttf', 7, 'bin', WH, 8)),
            ('  한글 갈무리9', korean('화물 수송선 314 공격받는 중', FD + r'\Galmuri-v2.40.3\Galmuri9.ttf', 9, 'bin', WH, 10))]
    S = 4; lab = ImageFont.truetype(FD + r'\nanum-gothic\NanumGothicBold.ttf', 24)
    W = max(a.shape[1] for _, a in rows) * S + 320; H = sum(a.shape[0] * S + 16 for _, a in rows)
    out = Image.new('RGB', (W, H), (0, 0, 0)); d = ImageDraw.Draw(out); y = 0
    for name, a in rows:
        out.paste(Image.fromarray(a).resize((a.shape[1] * S, a.shape[0] * S), Image.NEAREST), (320, y))
        d.text((8, y + a.shape[0] * S // 2 - 12), name, (255, 255, 255), font=lab); y += a.shape[0] * S + 16
    p = os.path.join(R, 'work', 'font', '비행_크기비교_x4.png'); out.save(p); print(p)


if __name__ == '__main__': main()
