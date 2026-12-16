# -*- coding: utf-8 -*-
r"""동영상(STR) 한글 자막 굽기 (2026-12-16, 하스피 «이제 동영상 한글화작업하자»)
  블러드 오멘 tools/movie_kr.py 를 옮김. data/sub/movie_ko.tsv(이름·시작·끝·한글) → work/movie/kr/<장>/<이름>.str
  ① ffmpeg psxstr 로 풀기(320×192, 30 fps) → 아래쪽에 한글(나눔고딕 Bold 4배 AA + 검은 테두리) 2줄까지
  ② psxavenc strcd(MDEC v2, XA 37.8 kHz 스테레오 4비트, 파일1·채널1, 2배속) 로 다시 인코드
     ★프레임 수 = 원본과 같게(모자라면 끝 프레임 복제, 넘치면 넘친 영상 섹터를 빈 섹터로)
  ③ 영상 섹터 서브모드 = 원본처럼 0x48 · 원본은 «데이터 → 빈 섹터 → EOF 전용 섹터 1개»(파일1·채널0·서브모드 0x80) 꼴
     → put_movies() 가 원래 자리(같은 섹터 수)에 데이터·빈 섹터·원본 마지막 EOF 섹터 순으로 씀(헤더 MSF·EDC/ECC 다시)
  python tools/mv_sub.py preview [장/이름…]  → work/movie/pv/<장>_<이름>.png
  python tools/mv_sub.py build [장/이름…]"""
import os, sys, subprocess, struct, glob, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cv2
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
FF = r'C:/claude/utils/ps1/ffmpeg.exe'; ENC = r'C:/claude/utils/ps1/psxavenc.exe'
FONT = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'
W, H, FPS = 320, 192, 30          # ★실제 30fps (프레임당 4.375섹터) — ffmpeg 이 알려 주는 15 는 틀림(12-16)
SIZE = 14; LINE_W = 296; LH = 16; BOTTOM = 186
SRC = os.path.join(ROOT, 'work', 'movie'); OUT = os.path.join(ROOT, 'work', 'movie', 'kr')
TSV = os.path.join(ROOT, 'data', 'sub', 'movie_ko.tsv')
SEC = 2352
VHDR = bytes.fromhex('60010180')


def load():
    subs = {}
    for l in open(TSV, encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        n, a, b, t = l.rstrip('\n').split('\t')[:4]
        if not t.strip(): continue
        subs.setdefault(n, []).append((float(a), float(b), t.strip()))
    return subs


_f = None
def font():
    global _f
    if _f is None: _f = ImageFont.truetype(FONT, SIZE * 4)
    return _f


def tw(s): return font().getlength(s) / 4


def wrap(t):
    """낱말 단위 균형 줄바꿈(꼬리 낱말 혼자 남기지 않게) → 줄 목록"""
    ws = t.split(' '); n = len(ws)
    def lines_for(k):
        @functools.lru_cache(None)
        def f(i, k):
            if k == 1:
                w = tw(' '.join(ws[i:]))
                return (w * w if w <= LINE_W else 1e18, [n])
            r = (1e18, None)
            for j in range(i + 1, n - k + 2):
                w = tw(' '.join(ws[i:j]))
                if w > LINE_W: break
                c, cut = f(j, k - 1)
                if c + w * w < r[0]: r = (c + w * w, [j] + cut)
            return r
        c, cut = f(0, k)
        if cut is None or c >= 1e18: return None
        out, i = [], 0
        for j in cut: out.append(' '.join(ws[i:j])); i = j
        return out
    for k in range(1, n + 1):
        ls = lines_for(k)
        if ls: return ls
    return [t]


def pages(a, b, t):
    """2줄 넘으면 쪽 나눔 — 쪽 시간은 글자 수 비율"""
    ls = wrap(t)
    if len(ls) <= 2: return [(a, b, ls)]
    k = (len(ls) + 1) // 2; groups = [ls[i * len(ls) // k:(i + 1) * len(ls) // k] for i in range(k)]
    tot = sum(len(''.join(g)) for g in groups); out = []; t0 = a
    for g in groups:
        t1 = t0 + (b - a) * len(''.join(g)) / tot; out.append((t0, t1, g)); t0 = t1
    return out


def draw(fr, lines):
    S = 4; im = Image.new('L', (W * S, H * S), 0); d = ImageDraw.Draw(im); f = font()
    y0 = BOTTOM - LH * len(lines)
    for k, l in enumerate(lines):
        x = (W * S - f.getlength(l)) / 2; d.text((x, (y0 + k * LH) * S), l, font=f, fill=255)
    a = np.asarray(im.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
    o = np.clip(cv2.GaussianBlur(cv2.dilate(a, np.ones((3, 3), np.uint8)), (3, 3), 0.7) * 2.0, 0, 1)   # 검은 테두리
    out = fr.astype(np.float32) * (1 - o[..., None] * 0.9)
    out = out * (1 - a[..., None]) + 245 * a[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


def src_of(n):
    dk, nm = n.split('/'); return os.path.join(SRC, dk, nm + '.str')


def frames_of(d):
    fr = set()
    for i in range(len(d) // SEC):
        s = d[i * SEC:(i + 1) * SEC]
        if not s[18] & 0x04 and s[24:28] == VHDR: fr.add(struct.unpack_from('<I', s, 32)[0])
    return len(fr)


def data_sectors(d):
    """원본 데이터 섹터 수(끝 빈 섹터·EOF 전용 섹터 앞까지)"""
    ns = len(d) // SEC
    while ns and d[(ns - 1) * SEC + 18] & 0x7F == 0: ns -= 1
    return ns


def cue_at(cs, i):
    t = i / FPS
    for a, b, ls in cs:
        if a <= t < b: return ls
    return None


def decode(src, sel=None):
    args = [FF, '-hide_banner', '-loglevel', 'error', '-f', 'psxstr', '-i', src, '-map', '0:v']
    if sel is not None: args += ['-vf', 'select=eq(n\\,%d)' % sel, '-vframes', '1']
    p = subprocess.run(args + ['-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    frs = np.frombuffer(p.stdout, np.uint8); return frs[:len(frs) // (W * H * 3) * W * H * 3].reshape(-1, H, W, 3)


def preview(names):
    subs = load(); os.makedirs(os.path.join(SRC, 'pv'), exist_ok=True)
    for n in names or sorted(subs):
        cs = [p for a, b, t in subs[n] for p in pages(a, b, t)]
        tiles = [Image.fromarray(draw(decode(src_of(n), int((a + b) / 2 * FPS))[0], ls)).resize((W * 2, H * 2), Image.NEAREST) for a, b, ls in cs]
        cols = 3; rows = (len(tiles) + cols - 1) // cols
        sh = Image.new('RGB', (cols * W * 2, rows * H * 2), (255, 0, 255))
        for k, t in enumerate(tiles): sh.paste(t, ((k % cols) * W * 2, (k // cols) * H * 2))
        p = os.path.join(SRC, 'pv', n.replace('/', '_') + '.png'); sh.save(p); print(n, len(cs), '쪽 →', p)


def build(names):
    subs = load()
    for n in names or sorted(subs):
        src = src_of(n); od = os.path.join(OUT, n.split('/')[0]); os.makedirs(od, exist_ok=True)
        cs = [p for a, b, t in subs[n] for p in pages(a, b, t)]
        d0 = open(src, 'rb').read(); nf0 = frames_of(d0); nd0 = data_sectors(d0)
        base = os.path.join(od, n.split('/')[1]); wav, raw, mkv, dst = base + '.wav', base + '.rgb', base + '.mkv', base + '.str'
        subprocess.run([FF, '-y', '-hide_banner', '-loglevel', 'error', '-f', 'psxstr', '-i', src, '-map', '0:a', '-c:a', 'pcm_s16le', '-ar', '37800', '-ac', '2',
                        '-af', 'apad=pad_dur=10', wav], check=True)
        frs = decode(src)
        with open(raw, 'wb') as fo:
            for i, fr in enumerate(frs):
                ls = cue_at(cs, i); fo.write((draw(fr, ls) if ls else fr).tobytes())
        ok = False
        for pad in (0, 1, 2, 3, 4, 6, 8):                    # 끝 프레임 pad 장 복제
            subprocess.run([FF, '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-framerate', str(FPS),
                            '-i', raw, '-i', wav, '-vf', 'tpad=stop_mode=clone:stop=%d' % pad, '-c:v', 'ffv1', '-c:a', 'pcm_s16le', '-shortest', mkv], check=True)
            subprocess.run([ENC, '-q', '-t', 'strcd', '-v', 'v2', '-f', '37800', '-b', '4', '-c', '2', '-F', '1', '-C', '1', '-s', '%dx%d' % (W, H),
                            '-r', str(FPS), '-x', '2', mkv, dst], check=True)
            nf = frames_of(open(dst, 'rb').read())
            if nf >= nf0: ok = True; break
        assert ok, (n, '프레임 수 못 맞춤', nf, nf0)
        d = bytearray(open(dst, 'rb').read())
        assert d[18] & 4; del d[:SEC]                         # 맨 앞 소리 섹터 1개 빼기 → 원본처럼 영상 7 + 소리 1 배치(1섹터 넘침도 막음)
        ns = len(d) // SEC; cut = 0
        for i in range(ns):                                   # 원본보다 많은 끝 프레임 → 빈 섹터
            o = i * SEC
            if not d[o + 18] & 0x04 and d[o + 24:o + 28] == VHDR and struct.unpack_from('<I', d, o + 32)[0] > nf0:
                d[o + 16:o + 24] = bytes([1, 0, 0, 0, 1, 0, 0, 0]); d[o + 24:o + SEC] = bytes(SEC - 24); cut += 1
        def is_video(i):
            o = i * SEC
            return not d[o + 18] & 0x04 and d[o + 24:o + 28] == VHDR
        while not is_video(ns - 1): ns -= 1; del d[ns * SEC:]   # 마지막 영상 섹터 뒤는 걷어 냄
        for i in range(ns):                                   # 영상 섹터 서브모드 = 원본처럼 0x48
            o = i * SEC
            if d[o + 24:o + 28] == VHDR and not d[o + 18] & 0x04:
                d[o + 18] = d[o + 22] = 0x48
        assert ns <= nd0, (n, '원본 데이터 섹터보다 큼', ns, nd0)
        open(dst, 'wb').write(d)
        for f in (wav, raw, mkv): os.remove(f)
        print('%-11s 프레임 %d = 원본 · %d / %d 섹터 · 자막 %d쪽 (끝 복제 %d · 넘친 섹터 비움 %d)' % (n, nf0, ns, nd0, len(cs), pad, cut), flush=True)


def put_movies(img_path, disc_no, dir_lba):
    """자막 구운 STR → 이미지(work/build …bin)의 원래 자리. 같은 섹터 수: 데이터 · 빈 섹터(원본 모양) · 원본 마지막 EOF 섹터.
    dir_lba = {'/ACT/ACT1.STR': (lba, size)} — 돌려줌 [(이름, lba, 섹터 수)]"""
    import cdecc
    out = []
    f = open(img_path, 'r+b')
    for p in sorted(glob.glob(os.path.join(OUT, 'disc%d' % disc_no, '*.str'))):
        nm = os.path.basename(p)[:-4].upper()
        key = [k for k in dir_lba if os.path.basename(k).upper() == nm + '.STR']
        assert len(key) == 1, (nm, key)
        lba, size = dir_lba[key[0]]; n0 = (size + 2047) // 2048
        d = open(p, 'rb').read(); ns = len(d) // SEC
        orig = open(os.path.join(SRC, 'disc%d' % disc_no, nm + '.str'), 'rb').read()
        assert len(orig) // SEC == n0 and orig[(n0 - 1) * SEC + 18] & 0x80, (nm, '원본 끝이 EOF 섹터가 아님')
        assert ns <= n0 - 1, nm
        for i in range(n0):
            if i < ns: sec = bytearray(d[i * SEC:(i + 1) * SEC])
            elif i == n0 - 1: sec = bytearray(orig[i * SEC:(i + 1) * SEC])           # 원본 EOF 전용 섹터
            else: sec = bytearray(orig[(n0 - 2) * SEC:(n0 - 1) * SEC])               # 원본 빈 섹터(EOF 바로 앞) 본뜸
            sec[0:12] = b'\x00' + b'\xff' * 10 + b'\x00'
            cdecc.set_header(sec, lba + i); cdecc.fix_any(sec, lba + i)
            f.seek((lba + i) * SEC); f.write(sec)
        out.append((nm, lba, n0))
    f.close()
    return out


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'preview'
    {'preview': preview, 'build': build}[cmd](sys.argv[2:])
