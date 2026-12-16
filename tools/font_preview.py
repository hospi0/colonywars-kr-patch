# -*- coding: utf-8 -*-
r"""한글 글꼴 후보 미리보기 (2026-12-16, 하스피 «글자가 전체적으로 두껍고 못생겼어»)
  tools/mkglyph.py 의 후보를 «실제 팔레트 색인 표»(훅 cfg['aa']와 같은 값)로 칠해 원래 영어 글씨(VRAM 그대로)와 나란히 4배
  위: 브리핑(메뉴 글꼴 팔레트 (656,506), 칸 14 · 1줄 아래) / 아래: 비행 좁은 글꼴(528,498, 일시 정지 메뉴 등)
  python tools/font_preview.py → work/font/후보비교_x4.png"""
import os, sys, struct, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
import mkglyph
NAMES = [('galmuri_bold', 'A 지금 (갈무리11 굵게)'), ('galmuri', 'B 갈무리11 보통'), ('nanum', 'C 나눔고딕 보통'), ('nanum_bold', 'D 나눔고딕 굵게')]
BG = (14, 40, 26)


def load(st):
    v = open(os.path.join(R, 'work', 'state', st, 'vram.bin'), 'rb').read()
    r = open(os.path.join(R, 'work', 'state', st, 'ram.bin'), 'rb').read()
    return (lambda x, y: struct.unpack_from('<H', v, (y * 1024 + x) * 2)[0]), r


def rgb(c): return ((c & 31) << 3, (c >> 5 & 31) << 3, (c >> 10 & 31) << 3)


def panel(st, mapget, fb, clutxy, lut, cell_h, rowoff, en, ko):
    px, r = load(st)
    clut = [px(clutxy[0] + i, clutxy[1]) for i in range(16)]
    def put(a, yy, xx, i):
        c = clut[i]
        if c: a[yy, xx] = rgb(c)          # 0x0000 = 투명
    cols = []
    for ch in en:
        m = mapget(r, ord(ch))
        if m < 0: cols.append(np.full((cell_h, 4, 3), BG, np.uint8)); continue
        x, y, cx, cy, w, h, mode, adv = struct.unpack_from('<8h', r, 0x4EB70 + 16 * (m + fb))
        a = np.zeros((cell_h, adv, 3), np.uint8); a[:] = BG
        for yy in range(min(h, cell_h)):
            for xx in range(min(w * 4, adv)):
                put(a, yy, xx, px(x + xx // 4, y + yy) >> (4 * (xx % 4)) & 15)
        cols.append(a)
    rows = []          # 영어 줄은 외곽선 색(색인 0)까지 칠하면 화면과 달라 보여 뺌
    for name, label in NAMES:
        cols = []
        for ch in ko:
            if ch == ' ': cols.append(np.full((cell_h, 4, 3), BG, np.uint8)); continue
            g = mkglyph.glyph(ch, name); a = np.zeros((cell_h, 12, 3), np.uint8); a[:] = BG
            for yy in range(12):
                for xx in range(12):
                    put(a, yy + rowoff, xx, lut[g[yy, xx]])
            cols.append(a)
        rows.append((label, np.concatenate(cols, 1)))
    return rows


def main():
    fe = panel('u1216', lambda r, c: struct.unpack_from('<i', r, 0xD168 + 0x100000 + 4 * c)[0], 83, (656, 506), [0, 10, 6, 3], 14, 1,
               'Navy fighters are currently on course for Midas.', '해군 전투기가 현재 미다스 우주항으로 향하고')
    gm = panel('usa1', lambda r, c: struct.unpack_from('<h', r, 0x3FC68 + 2 * c)[0], 84, (528, 498), [0, 6, 10, 15], 12, 0,
               'CONTINUE  MISSION BRIEF  AUDIO  QUIT  SELECT', '계속  임무 브리핑  오디오  종료  선택')
    S = 4; lab = ImageFont.truetype(mkglyph.FD + r'\nanum-gothic\NanumGothicBold.ttf', 26)
    allrows = [('[브리핑 화면]', None)] + fe + [('[일시 정지 메뉴]', None)] + gm
    W = max(a.shape[1] for _, a in allrows if a is not None) * S + 330
    H = sum((a.shape[0] * S + 14) if a is not None else 40 for _, a in allrows)
    out = Image.new('RGB', (W, H), (0, 0, 0)); d = ImageDraw.Draw(out); y = 0
    for label, a in allrows:
        if a is None: d.text((8, y + 6), label, (255, 220, 120), font=lab); y += 40; continue
        im = Image.fromarray(a).resize((a.shape[1] * S, a.shape[0] * S), Image.NEAREST)
        out.paste(im, (330, y)); d.text((8, y + a.shape[0] * S // 2 - 14), label, (255, 255, 255), font=lab); y += a.shape[0] * S + 14
    p = os.path.join(R, 'work', 'font', '후보비교_x4.png'); out.save(p); print(p)


if __name__ == '__main__': main()
