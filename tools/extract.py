# -*- coding: utf-8 -*-
r"""번역 대상 전수 추출 (2026-12-16) — work/rsc/(GAME.RSC 풀어 둔 것) → data/src/*.tsv
  열: id<TAB>원문<TAB>메모   (원문은 latin1 그대로, 탭·줄바꿈 없음)
  종류: brf 브리핑(줄) · msg 무전(줄의 마지막 탭 뒤) · cw 미션 목표 objective_text·표적 이름 newname
        vue 함선 자료(이름·역할·소속·무장) · slr 행성 이름(고정 칸 20B) · credits 스태프 롤(⛔허락 없이 번역 금지)
  왕복 검사: 같은 원문으로 다시 조립 → 원본과 바이트 같아야 함(rebuild() 는 빌더가 그대로 씀)
  python tools/extract.py"""
import os, re, sys, glob
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RSC = os.path.join(R, 'work', 'rsc')
sys.stdout.reconfigure(encoding='utf-8')

def lines(b): return re.split(rb'(?<=\n)', b)            # 줄 끝(CRLF) 포함해 자름

# 줄 단위 규칙: 파일 → [(줄번호, 앞, 글, 뒤)]
def brf(b):
    out = []
    for i, l in enumerate(lines(b)):
        m = re.match(rb'^([^\r\n\x00]*)(\x00*\r?\n?\x00*)$', l, re.S)
        if m and re.search(rb'[A-Za-z]', m.group(1)): out.append((i, b'', m.group(1), m.group(2)))
    return out
def msg(b):
    out = []
    for i, l in enumerate(lines(b)):
        m = re.match(rb'^((?:\d+|MESSAGE)[ \t][^\r\n]*\t)([^\t\r\n]*)(\r?\n?)$', l)
        if m and re.search(rb'[A-Za-z]', m.group(2)): out.append((i, m.group(1), m.group(2), m.group(3)))
    return out
def cw(b):
    out = []
    for i, l in enumerate(lines(b)):
        m = re.match(rb'^((?:objective_text|newname)[ \t]+)([^\r\n]*?)([ \t]*\r?\n?)$', l)
        if m: out.append((i, m.group(1), m.group(2), m.group(3)))
    return out
VUEK = rb'vname|vrole|vallegiance|vprimary\d|vsecondary\d'
def vue(b):
    out = []
    for i, l in enumerate(lines(b)):
        m = re.match(rb'^((?:' + VUEK + rb')[ \t]+)([^\r\n]*?)([ \t]*\r?\n?)$', l)
        if m: out.append((i, m.group(1), m.group(2), m.group(3)))
    return out
def credits(b):
    out = []
    for i, l in enumerate(lines(b)):
        m = re.match(rb'^([^\r\n]*)(\r?\n?)$', l)
        if m and re.search(rb'[A-Za-z]', m.group(1)) and not re.match(rb'^[\d\t -]+$', m.group(1)): out.append((i, b'', m.group(1), m.group(2)))
    return out
KINDS = [('brf', '*.BRF', brf), ('msg', '*.MSG', msg), ('cw', '*.CW', cw), ('vue', 'SHIPS.VUE', vue), ('credits', 'CREDITS.HMM', credits)]

def rebuild(b, rule, tr):
    """tr: {줄번호: 새 글(bytes)} — 없는 줄은 원문"""
    L = lines(b)
    for i, a, t, z in rule(b): L[i] = a + tr.get(i, t) + z
    return b''.join(L)

def slr(b):        # 0x50 기록, +0 'PLNT'+이름(NUL 채움, 24B 칸 → 글 20B)
    return [(k, b[k * 0x50 + 4:k * 0x50 + 24].split(b'\0')[0]) for k in range(len(b) // 0x50) if b[k * 0x50:k * 0x50 + 4] == b'PLNT']

def tsvq(t): return t.decode('latin1')
def main():
    os.makedirs(os.path.join(R, 'data', 'src'), exist_ok=True); tot = {}
    for kind, pat, rule in KINDS:
        rows = []
        for f in sorted(glob.glob(os.path.join(RSC, pat)), key=lambda p: [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', os.path.basename(p))]):
            b = open(f, 'rb').read(); nm = os.path.basename(f)
            assert rebuild(b, rule, {}) == b, ('왕복 실패', nm)
            for i, a, t, z in rule(b):
                assert b'\t' not in t and b'\n' not in t
                memo = a.decode('latin1').strip() if kind in ('cw', 'vue') else ''
                if kind == 'credits': memo = '⛔스태프 롤 — 허락 없이 번역 금지'
                if kind == 'msg' and a.startswith(b'MESSAGE'): memo = 'MESSAGE 꼴(게임이 읽는지 미확정)'
                rows.append(f'{nm}:{i}\t{tsvq(t)}\t{memo}')
        open(os.path.join(R, 'data', 'src', kind + '.tsv'), 'w', encoding='utf-8', newline='\n').write('# id(파일:줄)\t원문\t메모\n' + '\n'.join(rows) + '\n')
        tot[kind] = len(rows)
    b = open(os.path.join(RSC, 'ALL.SLR'), 'rb').read(); S = slr(b)
    open(os.path.join(R, 'data', 'src', 'slr.tsv'), 'w', encoding='utf-8', newline='\n').write('# id(ALL.SLR:기록)\t원문\t메모(칸 20B 고정)\n' + '\n'.join(f'ALL.SLR:{k}\t{tsvq(t)}\t' for k, t in S) + '\n')
    tot['slr'] = len(S)
    print('추출(왕복 검사 통과):', tot)
if __name__ == '__main__': main()
