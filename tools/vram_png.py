# VRAM(1MB) → 15비트 색 그림 + 4비트 회색(글꼴 판독용) 두 장. python tools/vram_png.py <vram.bin> <출력 앞이름>
import sys, numpy as np
from PIL import Image
v = np.frombuffer(open(sys.argv[1], 'rb').read(), '<u2').reshape(512, 1024)
r = (v & 31) << 3; g = (v >> 5 & 31) << 3; b = (v >> 10 & 31) << 3
Image.fromarray(np.dstack([r, g, b]).astype('u1')).save(sys.argv[2] + '_15.png')
n = np.frombuffer(open(sys.argv[1], 'rb').read(), 'u1'); lo = n & 15; hi = n >> 4
Image.fromarray((np.dstack([lo, hi]).reshape(512, 4096) * 17).astype('u1')).save(sys.argv[2] + '_4bit.png')
