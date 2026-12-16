# -*- coding: utf-8 -*-
r"""확정 글꼴(안티 없음)을 받은 비행 스테이트 화면 위에 영어와 나란히 얹은 미리보기(12-16) → work/font/비행_적용미리보기.png"""
import os, sys, numpy as np
from PIL import Image
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
import mkglyph, kenc
v = np.frombuffer(open(os.path.join(R, 'work', 'state', 'usa1', 'vram.bin'), 'rb').read(), '<u2').reshape(512, 1024)[:240, :512]
fb = np.stack([(v & 31) << 3, (v >> 5 & 31) << 3, (v >> 10 & 31) << 3], -1).astype(int)
def put(s, kind, x, y, col):
    for c in s:
        if c in ' _': x += 4; continue
        if c in '.,': fb[y + 9:y + 11, x:x + 2] = np.minimum(255, fb[y + 9:y + 11, x:x + 2] + col); x += 4; continue
        g, adv = mkglyph.glyph1(c, kind); h = min(12, 240 - y); a = fb[y:y + h, x:x + 12]; a[g[:h]] = np.minimum(255, a[g[:h]] + col); x += adv
put('여기는 미다스 우주항.공격받고 있다.지원 바란다.', 'radio', 110, 72, (66, 255, 255))
for k, s in enumerate(('민간_수송선_476  공격받는 중', '화물_수송선_314  공격받는 중')): put(kenc.hud_name(s), 'hud', 10, 110 + 8 * k, (176, 184, 200))
p = os.path.join(R, 'work', 'font', '비행_적용미리보기.png')
Image.fromarray(fb.astype('u1')).resize((1536, 1200), Image.NEAREST).save(p); print(p)
