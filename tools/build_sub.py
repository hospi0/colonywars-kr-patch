# -*- coding: utf-8 -*-
r"""자료실(System Database) 음성 자막 훅 (2026-12-16, docs §19) — build_front_ovl.build() 가 부름
  번역 data/sub/db_tr_*.txt («번호|구간 / 구간 …», 구간 = work/voice/db_asr.json 과 같은 수, 시각은 거기서) — 324~399(브리핑 낭독)는 화면 글과 같아 없음
  재생 상태 = 실행 파일 스트림 구조체 [0x80041004]: +0 = 2(클립) · +8 = 시작 MSF · +0x20 = 전체 길이 · ★+0x28 = «남은» 시간(1/300초, 줄어듦 — 12-16 «지난 시간»으로 잘못 봐 자막이 뒤에서 앞으로 나왔음) · [0x80040FE4] = 재생 단계(2 재생·6 켜지는 중·7 꺼지는 중, 그 밖 = 읽는 중이라 시각 못 믿음)
    → 자료실 목차 핸들 [0x800F708C](+4 수, +0x10 부터 24B, 첫 워드 = MSF)에서 같은 MSF 를 찾아 클립 번호
  그리기 = 화면 교체 0x8009B9EC 안 0x8009BA40 의 ClearOTagR 호출을 감싸서, 맨 앞 칸(OT 0)에 글자 → 반투명 검은 판 → tpage 순으로 넣음
    (OT 한 칸 안에서는 나중에 넣은 것이 먼저 그려짐) 글자 = 메뉴 글꼴 83(14줄)의 기본 그리기 0x800976E0"""
import os, sys, struct, json
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
import kenc, db_check
LINE_W, CX, Y2, PITCH, TICK = 520, 320, 343, 16, 16 / 300       # 줄 폭·가운데·아랫줄 y(함선 자료 ◀▶ 화살표 y 364 위)·줄 간격·시각 단위(초)
SP = 4
ADV = {'"': 8, '(': 4, ')': 4, ',': 5, '-': 8, '.': 4, '%': 7, '?': 8, '!': 4, '·': 4}
ADV.update({c: 8 for c in '024689ACEGIKMOQSTVXZ'}); ADV.update({c: 7 for c in '1357BDFHJLNPRUWY'}); ADV.update({'9': 7, '4': 7, '6': 8})   # 램의 글꼴 83 표와 대조(sim_sub.py)
def norm(s): return s.replace('«', '"').replace('»', '"').replace('·', ' ')
def w_of(s): return sum(SP if c == ' ' else 12 if '가' <= c <= '힣' else ADV[c] for c in s)
END = ('.', '?', '!', '."', '."')


def split_pages(t):
    """낱말 DP: 쪽 = 2줄까지, 쪽 수 최소 → 문장 끝에서 끊기 우선 · 짧은 꼬리 벌점. → [[줄,…],…]"""
    ws = t.split(' '); n = len(ws); W = [w_of(x) for x in ws]; pre = [0]
    for x in W: pre.append(pre[-1] + x + SP)
    wid = lambda i, j: pre[j] - pre[i] - SP
    INF = 1e18; best = [(INF, None)] * n + [(0, None)]
    for i in range(n - 1, -1, -1):
        for j in range(i + 1, n + 1):
            tot = wid(i, j)
            if tot <= LINE_W: lines = [(i, j)]; c = 0
            else:
                k = min((k for k in range(i + 1, j) if wid(i, k) <= LINE_W and wid(k, j) <= LINE_W), key=lambda k: max(wid(i, k), wid(k, j)), default=None)
                if k is None:
                    if tot > 2 * LINE_W: break
                    continue
                lines = [(i, k), (k, j)]; c = 0
            c += 1000 + (0 if ws[j - 1].endswith(END) else 120 if ws[j - 1].endswith(',') else 260) + (500 if tot < 130 and n > j - i else 0) + abs(tot - 700) * 0.15
            if best[j][0] + c < best[i][0]: best[i] = (best[j][0] + c, (j, lines))
    out = []; i = 0
    while i < n: j, L = best[i][1]; out.append([' '.join(ws[a:b]) for a, b in L]); i = j
    return out


def clips():
    d = json.load(open(os.path.join(R, 'work', 'voice', 'db_asr.json'), encoding='utf-8')); _, T = db_check.load(); out = {}
    for k in sorted(T):
        v = T[k]
        if not v: continue
        seg = d['db_' + k]['seg']; assert len(seg) == len(v), k; dur = d['db_' + k]['dur']
        S = [(s[0], s[1], norm(x)) for s, x in zip(seg, v) if x]
        G = []                                                                 # 문장이 끝날 때까지 구간 합치기
        for s in S:
            if G and not G[-1][-1][2].endswith(END) and sum(len(x[2]) for x in G[-1]) < 170: G[-1].append(s)
            else: G.append([s])
        P = []
        for g in G:
            text = ' '.join(x[2] for x in g); marks = []; c = 0
            for a, b, x in g: marks += [(c, a), (c + len(x), b)]; c += len(x) + 1
            def tm(q):
                for (c0, t0), (c1, t1) in zip(marks, marks[1:]):
                    if q <= c1: return t0 + (t1 - t0) * max(0, q - c0) / max(1, c1 - c0)
                return marks[-1][1]
            c = 0
            for pg in split_pages(text):
                L = len(' '.join(pg)); P.append([tm(c + 1 if c else 0), tm(c + L), pg]); c += L + 1
        for i, p in enumerate(P):
            nx = P[i + 1][0] if i + 1 < len(P) else dur + 0.3
            p[1] = nx if nx - p[1] < 1.5 else p[1] + 0.8
        if P: P[0][0] = min(P[0][0], 0.2) if P[0][0] < 1 else P[0][0]; out[int(k)] = P
    return out


def blob():
    """→ (오프셋 표 u32×402(0 = 없음), 자료). 쪽 = <8H 시작·끝·길이·x1·둘째 줄 자리·x2·판 x·판 폭> + 줄\0 줄\0 (짝수 맞춤), 길이 0 = 끝"""
    M = kenc.load(); out = bytearray(b'\0\0'); out += b'\0\0'; tab = [0] * 402; stat = [0, 0, 0]
    for k, P in clips().items():
        tab[k] = len(out)
        for a, b, L in P:
            ws = [w_of(x) for x in L]; assert max(ws) <= LINE_W and len(L) <= 2, (k, L)
            xs = [CX - w // 2 for w in ws]; e = [kenc.enc(x, M) + b'\0' for x in L]; m = max(ws)
            body = e[0] + (e[1] if len(e) > 1 else b''); body += b'\0' * (len(body) & 1); n = 16 + len(body)
            out += struct.pack('<8H', int(a / TICK), int(b / TICK), n, xs[0], 16 + len(e[0]) if len(e) > 1 else 0, xs[-1], CX - m // 2 - 6, m + 12) + body
            stat[0] += 1; stat[1] = max(stat[1], len(body)); cps = len(''.join(L)) / max(.1, b - a); stat[2] = max(stat[2], cps) if b - a > 1.5 else stat[2]
        out += bytes(6); out += b'\0' * (-len(out) % 4)
    return tab, bytes(out), stat


def emit(tail, here, align, asm, hi, lo, C):
    tab, data, stat = blob()
    align(4); V_KEY = here(); tail.extend(b'\0' * 8)                            # 마지막 MSF · 그 클립 자료 주소(0 = 자막 없음)
    V_TAB = here(); tail.extend(struct.pack('<402I', *tab)); V_DAT = here(); tail.extend(data); align(16)
    C['SUB'] = here()
    tile = lambda: """
    li $t0,3
    sb $t0,3($s5)
    lui $t0,0x6200
    sw $t0,4($s5)
    sh $s6,8($s5)
    sh $s7,10($s5)
    lhu $t0,14($s3)
    nop
    sh $t0,12($s5)
    sh $s4,14($s5)
    lui $a0,0x8011
    lw $a0,0x32bc($a0)
    jal 0x80069fc4
    move $a1,$s5
    addiu $s5,$s5,16"""
    src = f"""
    addiu $sp,$sp,-0x40
    sw $ra,0x3c($sp)
    sw $s0,0x18($sp)
    sw $s1,0x1c($sp)
    sw $s2,0x20($sp)
    sw $s3,0x24($sp)
    sw $s4,0x28($sp)
    sw $s5,0x2c($sp)
    sw $s6,0x30($sp)
    sw $s7,0x34($sp)
    jal 0x8006b048
    nop
    lui $t0,0x8004
    lw $s0,0x1004($t0)
    nop
    beqz $s0,s_end
    addiu $t2,$zero,2
    lw $t1,0($s0)
    lw $t3,0x28($s0)
    bne $t1,$t2,s_end
    lw $t4,0xfe4($t0)
    lw $s1,0x20($s0)
    beq $t4,$t2,s_play
    addiu $t4,$t4,-6
    sltiu $t4,$t4,2
    beqz $t4,s_end
s_play:
    subu $s1,$s1,$t3
    bltz $s1,s_end
    srl $s1,$s1,4
    lw $s2,8($s0)
    lui $t3,{hi(V_KEY)}
    addiu $t3,$t3,{lo(V_KEY)}
    lw $t4,0($t3)
    lw $s3,4($t3)
    beq $t4,$s2,s_have
    nop
    lui $t5,0x800f
    lw $t5,0x708c($t5)
    move $s3,$zero
    beqz $t5,s_end
    move $t6,$zero
    addiu $t5,$t5,0x10
s_find:
    lw $t7,0($t5)
    addiu $t5,$t5,24
    beq $t7,$s2,s_found
    nop
    addiu $t6,$t6,1
    sltiu $t7,$t6,402
    bnez $t7,s_find
    nop
    j s_store
    nop
s_found:
    sll $t6,$t6,2
    lui $t7,{hi(V_TAB)}
    addu $t7,$t7,$t6
    lw $t7,{lo(V_TAB)}($t7)
    nop
    beqz $t7,s_store
    lui $s3,{hi(V_DAT)}
    addiu $s3,$s3,{lo(V_DAT)}
    addu $s3,$s3,$t7
    sw $s2,0($t3)
    j s_have
    sw $s3,4($t3)
s_store:
    move $s3,$zero
    sw $s2,0($t3)
    sw $zero,4($t3)
s_have:
    beqz $s3,s_end
    nop
s_page:
    lhu $t0,4($s3)
    lhu $t1,0($s3)
    beqz $t0,s_end
    lhu $t2,2($s3)
    sltu $t3,$s1,$t1
    bnez $t3,s_end
    sltu $t3,$s1,$t2
    bnez $t3,s_draw
    nop
    j s_page
    addu $s3,$s3,$t0
s_draw:
    lui $t0,0x8010
    lw $s2,-0x4790($t0)
    addiu $t1,$zero,83
    sw $t1,-0x4790($t0)
    lhu $s0,8($s3)
    lhu $a1,6($s3)
    addiu $a2,$zero,{Y2}
    addiu $s7,$zero,{Y2 - 2}
    beqz $s0,s_one
    addiu $s4,$zero,{PITCH + 1}
    addiu $a2,$zero,{Y2 - PITCH}
    addiu $s7,$zero,{Y2 - PITCH - 2}
    addiu $s4,$zero,{2 * PITCH + 1}
s_one:
    addiu $a0,$s3,16
    lui $a3,0x80
    jal 0x800976e0
    ori $a3,$a3,0x8080
    beqz $s0,s_box
    addu $a0,$s3,$s0
    lhu $a1,10($s3)
    addiu $a2,$zero,{Y2}
    lui $a3,0x80
    jal 0x800976e0
    ori $a3,$a3,0x8080
s_box:
    lui $t0,0x8010
    sw $s2,-0x4790($t0)
    lui $s5,0x8011
    lw $s5,0x32b8($s5)
    lhu $s6,12($s3)
    {tile()}
    {tile()}
    addiu $t0,$zero,1
    sb $t0,3($s5)
    lui $t0,0xe100
    ori $t0,$t0,0x200
    sw $t0,4($s5)
    lui $a0,0x8011
    lw $a0,0x32bc($a0)
    jal 0x80069fc4
    move $a1,$s5
    addiu $s5,$s5,8
    lui $t0,0x8011
    sw $s5,0x32b8($t0)
s_end:
    lw $ra,0x3c($sp)
    lw $s0,0x18($sp)
    lw $s1,0x1c($sp)
    lw $s2,0x20($sp)
    lw $s3,0x24($sp)
    lw $s4,0x28($sp)
    lw $s5,0x2c($sp)
    lw $s6,0x30($sp)
    lw $s7,0x34($sp)
    jr $ra
    addiu $sp,$sp,0x40
    """
    tail.extend(asm(src, here())); align(16)
    return dict(쪽=stat[0], 최대바이트=stat[1], 최대초당글자=round(stat[2], 1), 자료=len(data))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); want = [int(a) for a in sys.argv[1:]]; C = clips()
    for k in want:
        for a, b, L in C[k]: print(f'{k} {a:6.1f}~{b:6.1f} {" / ".join(L)}')
    fast = [(k, round(len("".join(L)) / (b - a), 1), L) for k, P in C.items() for a, b, L in P if b - a > 0 and len("".join(L)) / (b - a) > 11 and len("".join(L)) > 12]
    print('클립', len(C), '쪽', sum(len(P) for P in C.values()), '빠른 쪽(초당 11자 초과)', len(fast)); [print(' ', f) for f in fast[:25]]
