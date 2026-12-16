# -*- coding: utf-8 -*-
r"""코드 속 화면 문자열 후보 (2026-12-16): FRONT.OVL·GAME.OVL·실행 파일 → work/code_cand.tsv (직접 판정용)
  NUL 로 끝나는 출력 가능 문자열 중 파일 이름·밑줄 식별자·디버그/라이브러리 글을 규칙으로 거른다. 칸 = 다음 문자열 전까지 바이트(제자리 예산)"""
import re, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = [('FRONT.OVL', 'work/rsc/FRONT.OVL'), ('GAME.OVL', 'work/rsc/GAME.OVL'), ('SLUS_005.43', 'work/disc0/SLUS_005.43')]
BAD = re.compile(r'(\.(STR|BND|VAG|CW|INF|VUE|TIM|DAT|CNF|LST|AIF|OVL|RSC|PAK|MSG|BRF|ZER|TMD|SLR);?1?$)|^[A-Z0-9_]+$|%[sdxX0-9]|ERROR|error|Error|^Cdl|^CD_|Sync|DrawSync|MoveImage|SetGraph|interrupt|^v[a-z_0-9]+$|^m_[a-z_]+$|Sony Computer|\\\\|MDEC|^[a-z_]+$|PANE|alloc', re.I * 0)
def cands(b):
    out = []
    for m in re.finditer(rb'(?<=\x00)[\x20-\x7e\xa0-\xff][\x09\x0a\x0d\x20-\x7e\xa0-\xff]{1,}(?=\x00)', b):
        s = m.group().decode('latin1')
        if not re.search(r'[A-Za-z]{2}', s) or BAD.search(s.strip()): continue
        e = m.end()
        while e < len(b) and b[e] == 0: e += 1
        out.append((m.start(), s, e - m.start()))
    return out
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); rows = []
    for nm, p in SRC:
        C = cands(open(os.path.join(R, p), 'rb').read())
        rows += [f'{nm}:{o:06x}\t{s}\t칸{w}' for o, s, w in C]; print(nm, len(C))
    open(os.path.join(R, 'work', 'code_cand.tsv'), 'w', encoding='utf-8', newline='\n').write('\n'.join(r.replace('\n', '\\n').replace('\r', '\\r') if False else r for r in rows) + '\n')

# ── 화면 글 범위 → data/src/ui.tsv (2026-12-16) ──
RANGES = [('FRONT.OVL', 'work/rsc/FRONT.OVL', 0x12720, 0x150D0), ('GAME.OVL', 'work/rsc/GAME.OVL', 0x29C8, 0x3BA0)]
SKIP = [(r'(\.(BND|INF|PAK|BRF|TIM|VAG)$|^SUN[ABC]$)', '파일·모델 이름 — 번역 안 함'), (r'^(del|end)$', '입력 키 — 원문 유지(번역 안 함)'), (r'(stutter|timeouts|%d.*%d|no xa file)', '디버그 — 번역 안 함'), (r'(\\|\.CW$|\.STR;1$|^amount:)', '파일 경로·디버그 — 번역 안 함'), (r'^(All\*cheats\*off|Tranquillex|Memo\*X33RTY|Commander\*Jeffer|Hestas\*Retort|lZaampy.*)$', '치트 암호(입력값) — 번역 안 함'),
        (r'^Planet name \d+\.+$|^Dummy Select Mission|^(Test Screen|TEST SCREEN|XA TRACK TEST|Play End Movie|Play Act Movie1?|Continue Campaign[23]|Select Mission \d|Select Act|LEVEL SELECT|Select Level|Supercooled Weapons|Infinite Secondary Weapons|Infinite Energy)$', '개발용·디버그 메뉴 추정 — 번역 보류'),
        (r'^(BASLUS-\d+|bu[01]0:|COLONY WARS:)$', '메모리 카드 파일 이름 — 번역 안 함'),
        (r'^(English)$', '언어 이름 — 확인 필요')]
def ui_rows():
    rows = []
    for nm, p, a, z in RANGES:
        b = open(os.path.join(R, p), 'rb').read()
        for m in re.finditer(rb'[\x20-\x7e\xa0-\xfe][\x0a\x0d\x20-\x7e\xa0-\xfe]*(?=\x00)', b[a:z]):
            o = a + m.start(); s = m.group().decode('latin1')
            if o > a and b[o - 1] not in (0, 0xFF): continue           # 문자열 머리가 아님
            if not re.search(r'[A-Za-z]{2}', s): continue
            e = o + len(m.group())
            while e < len(b) and b[e] == 0: e += 1
            memo = next((t for r_, t in SKIP if re.search(r_, s)), '')
            if nm == 'FRONT.OVL' and 0x12918 <= o < 0x12A30 and re.fullmatch(r'[A-Z0-9]+', s): memo = '행성 텍스처 이름 — 번역 안 함'
            rows.append(f'{nm}:{o:06x}\t{s.replace(chr(13), "{CR}").replace(chr(10), "{LF}")}\t칸{e - o - 1}B' + (' · ' + memo if memo else ''))
    return rows
def write_ui():
    rows = ui_rows(); assert not any('\t' in r.split('\t', 1)[1].rsplit('\t', 1)[0] for r in rows)
    open(os.path.join(R, 'data', 'src', 'ui.tsv'), 'w', encoding='utf-8', newline='\n').write('# id(파일:위치)\t원문\t메모(칸 = 끝 NUL 1B 빼고 제자리에 쓸 수 있는 바이트)\n' + '\n'.join(rows) + '\n')
    print('ui', len(rows))
