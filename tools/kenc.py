# -*- coding: utf-8 -*-
r"""한글 인코딩 (2026-12-16, docs §8): 한글 음절 = 2바이트 (앞 0x80~0x9F, 뒤 0xA0~0xFF → 32×96 = 3,072자)
  코드는 data/charmap.tsv 에 고정(빌드마다 안 바뀜, 새 음절은 뒤에 덧붙임). ASCII 는 그대로, 그 밖 글자는 오류(빌드 실패)
  python tools/kenc.py update   → data/tr/*.tsv(와 data/sub/*.tsv 있으면) 의 음절을 charmap 에 반영"""
import os, sys, glob
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); CM = os.path.join(R, 'data', 'charmap.tsv')
def code(n): return bytes([0x80 + n // 96, 0xA0 + n % 96])
FULL = [chr(ord(c) + 0xFEE0) for c in '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-']
def hud_name(s):
    """HUD 표적 이름: 한글이 든 이름의 영숫자 → 전각 코드(한글과 같은 크기 그림, 12-16) — 원래 5px 숫자는 한글 옆에서 위첨자처럼 보임"""
    if not any('\uac00' <= c <= '\ud7a3' for c in s): return s
    return ''.join(chr(ord(c) + 0xFEE0) if chr(ord(c) + 0xFEE0) in FULL else c for c in s)
def load():
    L = [l.rstrip('\n').split('\t')[1] for l in open(CM, encoding='utf-8') if not l.startswith('#')] if os.path.exists(CM) else []
    return {c: i for i, c in enumerate(L)}
def update():
    M = load(); n0 = len(M); seen = {}
    for f in sorted(glob.glob(os.path.join(R, 'data', 'tr', '*.tsv')) + glob.glob(os.path.join(R, 'data', 'sub', 'db_tr_*.txt'))):   # 동영상 자막은 구워 넣으므로 제외
        sep = '\t' if f.endswith('.tsv') else '|'
        for l in open(f, encoding='utf-8'):
            if l.startswith('#') or sep not in l: continue
            for c in l.rstrip('\n').split(sep, 1)[1]:
                if '\uac00' <= c <= '\ud7a3': seen[c] = seen.get(c, 0) + 1
    for c in FULL: seen.setdefault(c, 0)                      # HUD 이름 속 영숫자(아래 hud_name)
    for c, _ in sorted(seen.items(), key=lambda x: -x[1]):
        if c not in M: M[c] = len(M)
    assert len(M) <= 32 * 96, '코드 공간 넘침'
    with open(CM, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# 번호\t음절\t코드(16진) — 번호는 고정, 새 음절은 뒤에\n')
        for c, i in sorted(M.items(), key=lambda x: x[1]): f.write(f'{i}\t{c}\t{code(i).hex()}\n')
    print('음절', len(M), '(새로', len(M) - n0, ')')
def enc(s, M=None):
    M = M or load(); out = bytearray()
    for c in s:
        if c in M: out += code(M[c])
        elif ord(c) < 0x80: out.append(ord(c))
        else: raise ValueError(f'인코딩 불가 글자 {c!r} in {s[:40]}')
    return bytes(out)
def dec(b, M=None):
    M = M or load(); inv = {v: k for k, v in M.items()}; out = []; i = 0
    while i < len(b):
        if 0x80 <= b[i] <= 0x9F and i + 1 < len(b) and b[i + 1] >= 0xA0: out.append(inv[(b[i] - 0x80) * 96 + b[i + 1] - 0xA0]); i += 2
        else: out.append(chr(b[i])); i += 1
    return ''.join(out)
if __name__ == '__main__' and sys.argv[1:] == ['update']:
    sys.stdout.reconfigure(encoding='utf-8'); update()
