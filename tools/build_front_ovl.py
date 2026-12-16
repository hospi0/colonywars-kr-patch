# -*- coding: utf-8 -*-
r"""FRONT.OVL(메뉴·브리핑·자료실) 한글 훅 (2026-12-16 밤, docs §12)
  메뉴 렌더러는 FRONT.OVL 자체 + 글자마다 tpage 계산 → 글꼴 재배치 없이 빈 VRAM(x 864~893, y 256~447)에 한글 캐시
  · 꼬리(= 0x800744A8 + 원래 크기): 공용 도우미(build_game_ovl.emit_helpers, 변환표 s32·글꼴 시작 0x800FB870·예비 항목 490)
  · 변환표(0x8010D168) 읽기 15곳을 제자리에서 «j 스텁» 으로 — 스텁은 원래 변환값(글꼴 시작 안 더함) 또는 한글 예비 번호를 돌려줌
  · 일본어 2바이트 경로(첫 바이트 0x80 이상 → 0x80096C3C)로 빠지는 «andi 0x80» 5곳을 0 으로
  python tools/build_front_ovl.py → work/build/FRONT.OVL"""
import os, sys, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
import build_game_ovl as G
asm, j_word = G.asm, G.j_word
OVL_BASE = 0x800744A8
MAP_FE, FONTBASE_FE = 0x8010D168, 0x800FB870
SCR_FE = 490                                   # 표 485칸 뒤 — 0x80050B10, 참조 없음·두 스테이트 0
# (이름, 구간 시작, 구간 끝, 포인터 레지스터, 포인터 스택 자리(없으면 None), 결과 레지스터)
SITES = [
    ('W1', 0x80096B24, 0x80096B30, 'a0', None, 'v1'),       # 폭: sll/addu/lw (루프 복귀 자리 = 구간 시작)
    ('M1', 0x800971C0, 0x800971D0, 's5', None, 'v1'),
    ('M2', 0x800974CC, 0x800974DC, 's3', None, 'v1'),
    ('M3', 0x80097770, 0x80097780, 's5', None, 'v1'),
    ('M4', 0x80097A7C, 0x80097A8C, 's6', None, 'v1'),
    ('M5', 0x80097D90, 0x80097DA0, 's7', None, 'v1'),
    ('M6', 0x8009908C, 0x8009909C, 'fp', None, 'v1'),
    ('W2', 0x800993AC, 0x800993B4, 'a0', None, 'v1'),       # 폭[]: addu/lw (sll 은 앞 분기 지연 슬롯)
    ('M7', 0x80099638, 0x80099648, 't0', 0x18, 'v1'),
    ('M8', 0x80099B3C, 0x80099B4C, 't0', 0x18, 'v1'),
    ('M9', 0x8009A068, 0x8009A078, 't0', 0x18, 'v1'),
    ('MA', 0x8009B710, 0x8009B720, 's5', None, 'v0'),
    ('MB', 0x800A5F04, 0x800A5F14, 't1', 0x18, 'a0'),
    ('MC', 0x800A9C30, 0x800A9C40, 't1', 0x10, 'v1'),
    ('MD', 0x800B66B4, 0x800B66C4, 't0', 0x18, 'v0'),
]
WRAP_FN, WIDTH_FE, WRAP_W, WRAP_MAXL = 0x800AC668, 0x80099370, 344, 34   # 브리핑 줄 나누기 · 폭 함수 · 줄 폭 · 줄 수 상한(2200/64)
STRIDE = [(0x800AD1DC, 0x24900050, 0x24900064),    # s0 = 구조체+0x10 + 0x50 → 줄 1 (0x34+0x2c → 0x34+0x40)
          (0x800AD348, 0x2610002C, 0x26100040), (0x800AD450, 0x2610002C, 0x26100040), (0x800AD45C, 0x2610002C, 0x26100040),
          (0x800ADB5C, 0x2692002C, 0x26920040), (0x800ADBA0, 0x2652002C, 0x26520040),
          (0x800AD228, 0x34020026, 0x34020040), (0x800AD334, 0x34020026, 0x34020040), (0x800AD37C, 0x34020026, 0x34020040),  # 그릴 글자 수
          # 오른쪽 위 메뉴 경로 상자(스크롤 글 상자 0x80098094, 생성 1곳) 글꼴 0(높이 5) → 83(메뉴 글꼴 높이 14)
          #   (12-16 하스피 «오른쪽 위 문구들이 자리를 잘 못잡네» — 줄 높이 = 글꼴 높이+1 = 6 에 한글 14 가 겹침,
          #    잘라 그리기 M4·M5 도 글꼴 기준 높이 5 로 한글을 자름) → 줄 높이 15·보이는 줄 2
          (0x8008E81C, 0x00002821, 0x34050053)]
# (이름, 시작, 끝, 꼴, 스프라이트 레지스터, 항목 레지스터, 잘린 양 레지스터/남은 높이 스택 자리)
CLIPFIX = [('C8', 0x80099D24, 0x80099D34, 'sub', 's2', 's1', 't0'),     # M8 위 경계(브리핑)
           ('C5', 0x80097F0C, 0x80097F1C, 'sub', 's0', 's2', 's6'),     # M5 위 경계(스크롤 글 상자)
           ('C9', 0x8009A240, 0x8009A24C, 'min', 's1', 's2', 0x28),     # M9 아래 경계(브리핑)
           ('C4', 0x80097BE8, 0x80097BF4, 'min', 's0', 's2', 0x70)]     # M4 아래 경계(스크롤 글 상자)
ANDI80 = [0x8009715C, 0x80097484, 0x80097724, 0x8009EE7C, 0x80096C7C]
REG = {n: i for i, n in enumerate('zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split())}


def build():
    ovl = bytearray(open(os.path.join(R, 'work', 'rsc', 'FRONT.OVL'), 'rb').read()); assert len(ovl) % 4 == 0
    tail_base = OVL_BASE + len(ovl); tail = bytearray(); rep = {}
    def here(): return tail_base + len(tail)
    def align(n=4): tail.extend(b'\0' * (-len(tail) % n))
    word = lambda a: struct.unpack_from('<I', ovl, a - OVL_BASE)[0]
    def put(a, b): ovl[a - OVL_BASE:a - OVL_BASE + len(b)] = b
    cfg = dict(kinds=[(None, 1, 'menu')], cell_h=14, packs=[], cache_x=864, ncol=10, nslot=130, page_y=256, map=MAP_FE, msh=2, mld='lw', fontbase=FONTBASE_FE, table=G.TABLE, scr=SCR_FE)
    C, V, hi, lo = G.emit_helpers(tail, tail_base, cfg)
    ALLR = ['v0', 'v1', 'a0', 'a1', 'a2', 'a3', 't0', 't1', 't2', 't3', 't4', 't5', 't6', 't7', 't8', 't9']
    for name, a, z, ptr, soff, out in SITES:
        # 원래 명령 확인: 마지막은 lw out,0(at|v0), 그 앞 addu
        lw_ = word(z - 4); assert lw_ >> 26 == 0x23 and (lw_ >> 16 & 31) == REG[out] and lw_ & 0xFFFF == 0, (name, hex(lw_))
        if z - a == 16: assert word(a) == 0x3C018011 and word(a + 4) == 0x2421D168, name
        keep = [r for r in ALLR if r not in (out, ptr)]
        save = '\n'.join(f'sw ${r},{4 * k}($sp)' for k, r in enumerate(keep)); load = '\n'.join(f'lw ${r},{4 * k}($sp)' for k, r in enumerate(keep))
        st = ''
        if soff is not None:   # 스택에 둔 포인터도 같이 넘김(호출자 sp = 우리 sp + 0x50)
            st = f"""
    lw $at,{0x50 + soff}($sp)
    nop
    addu $at,$at,$v1
    sw $at,{0x50 + soff}($sp)"""
        C[name] = here()
        src = f"""
    addiu $sp,$sp,-0x50
    sw $ra,0x4c($sp)
    {save}
    sw ${ptr},0x48($sp)
    jal {C['H']}
    move $a0,${ptr}
    lw ${ptr},0x48($sp)
    nop
    addu ${ptr},${ptr},$v1
    {st}
    move ${out},$v0
    {load}
    lw $ra,0x4c($sp)
    addiu $sp,$sp,0x50
    j {z}
    nop
    """
        tail.extend(asm(src, here())); align(16)
        put(a, j_word(2, C[name]) + b'\0' * (z - a - 4)); rep[name] = f'{hex(a)}~{hex(z)} → {hex(C[name])}'
    # --- 브리핑 줄 나누기(12-16 하스피 «띄어쓰기가 넓다»): 원래 0x800ac668 은 «38바이트» 로 자르고 (344 − 폭)을 낱말 사이에
    #     나눠 양쪽 맞춤 → 한글(2바이트)은 줄이 짧아 틈이 벌어짐. ⇒ 폭(0x80099370, 한글 폭 셈) 344 이하·62바이트 이하로
    #     낱말 단위 채우기 + 줄 버퍼 간격 44 → 64(같은 2,200B 자리에 34줄, 한글 브리핑 최대 18줄) · 그릴 글자 수 0x26 → 0x40
    C['WRAP'] = here()
    tail.extend(asm(f"""
    addiu $sp,$sp,-0x40
    sw $ra,0x3c($sp)
    sw $s0,0x18($sp)
    sw $s1,0x1c($sp)
    sw $s2,0x20($sp)
    sw $s3,0x24($sp)
    sw $s4,0x28($sp)
    sw $s5,0x2c($sp)
    sw $s6,0x30($sp)
    move $s0,$a0
    move $s1,$a1
    move $s4,$zero
    sw $zero,8($s1)
outer:
    lw $t0,8($s1)
    nop
    sltiu $t1,$t0,{WRAP_MAXL}
    beqz $t1,w_end
    nop
    lbu $t1,0($s0)
    nop
    beqz $t1,w_end
    sll $t2,$t0,6
    addu $s2,$s1,$t2
    addiu $s2,$s2,0x34
    move $s3,$zero
    move $s5,$zero
    move $s6,$s0
    sb $zero,0($s2)
word:
    move $t3,$s3
    beqz $s3,cp
    addu $t4,$s2,$s3
    addiu $t5,$zero,0x20
    sb $t5,0($t4)
    addiu $t3,$s3,1
cp:
    move $t6,$s6
cp_loop:
    lbu $t5,0($t6)
    nop
    beqz $t5,cp_end
    addiu $t7,$zero,0x20
    beq $t5,$t7,cp_end
    addiu $t7,$zero,0x0d
    beq $t5,$t7,cp_end
    addiu $t7,$zero,0x0a
    beq $t5,$t7,cp_end
    sltiu $t7,$t3,63
    beqz $t7,cp_end
    addu $t4,$s2,$t3
    sb $t5,0($t4)
    addiu $t3,$t3,1
    j cp_loop
    addiu $t6,$t6,1
cp_end:
    addu $t4,$s2,$t3
    sb $zero,0($t4)
    sw $t3,0x10($sp)
    sw $t6,0x14($sp)
    jal {WIDTH_FE}
    move $a0,$s2
    lw $t3,0x10($sp)
    lw $t6,0x14($sp)
    sltiu $t1,$v0,{WRAP_W + 1}
    beqz $t1,too_long
    sltiu $t1,$t3,63
    beqz $t1,too_long
    nop
accept:
    beqz $s3,acc1
    nop
    addiu $s5,$s5,1
acc1:
    move $s3,$t3
    move $s6,$t6
    lbu $t5,0($t6)
    addiu $t7,$zero,0x20
    bne $t5,$t7,para_end
    nop
    j word
    addiu $s6,$s6,1
too_long:
    beqz $s3,acc1
    addu $t4,$s2,$s3
    sb $zero,0($t4)
    jal {WIDTH_FE}
    move $a0,$s2
    addiu $t1,$zero,{WRAP_W}
    subu $t1,$t1,$v0
    lw $t0,8($s1)
    nop
    sll $t2,$t0,2
    addu $t2,$t2,$s1
    sw $t1,0x8cc($t2)
    sw $s5,0x994($t2)
    addu $s4,$s4,$s3
    addiu $t0,$t0,1
    sw $t0,8($s1)
    j outer
    move $s0,$s6
para_end:
    lw $t0,8($s1)
    nop
    sll $t2,$t0,2
    addu $t2,$t2,$s1
    sw $zero,0x8cc($t2)
    addiu $t1,$zero,-2
    sw $t1,0x994($t2)
    addu $s4,$s4,$s3
    addiu $t0,$t0,1
    sw $t0,8($s1)
skip:
    lbu $t5,0($s6)
    addiu $t7,$zero,0x0d
    beq $t5,$t7,sk1
    addiu $t7,$zero,0x0a
    bne $t5,$t7,sk_end
    nop
sk1:
    j skip
    addiu $s6,$s6,1
sk_end:
    j outer
    move $s0,$s6
w_end:
    move $v0,$s4
    lw $ra,0x3c($sp)
    lw $s0,0x18($sp)
    lw $s1,0x1c($sp)
    lw $s2,0x20($sp)
    lw $s3,0x24($sp)
    lw $s4,0x28($sp)
    lw $s5,0x2c($sp)
    lw $s6,0x30($sp)
    jr $ra
    addiu $sp,$sp,0x40
    """, here())); align(16)
    assert word(WRAP_FN) == 0x27BDFFD0, hex(word(WRAP_FN))          # addiu sp,sp,-0x30
    put(WRAP_FN, j_word(2, C['WRAP']) + b'\0' * 4); rep['줄 나누기'] = f'{hex(WRAP_FN)} → {hex(C["WRAP"])}'
    for a, old, new_ in STRIDE:
        assert word(a) == old, (hex(a), hex(word(a))); put(a, struct.pack('<I', new_)); rep[hex(a)] = f'{hex(old)} → {hex(new_)}'
    # --- 경계 잘라 그리기 높이 묶기(12-16 하스피 «브리핑 한글 깨지는거 아직도 그래»): M8·M5 = 글자 높이 − 잘린 양,
    #     M9·M4 = min(남은 높이, «글꼴 기준 높이») — 브리핑 글꼴 253 은 기준 높이 19 라 한글 칸(14)에선 음수·초과
    #     → 캐시 열 통째(세로 줄). ⇒ M8·M5 는 0 아래로 안 내려가게, M9·M4 는 그 글자 자신의 높이(항목 +0xA)를 넘지 않게.
    for name, a, z, kind, spr, ent, src in CLIPFIX:
        orig_words = [word(a + 4 * k) for k in range((z - a) // 4)]
        C[name] = here()
        if kind == 'sub':      # lhu v0,0xa(ent); nop; subu v0,v0,src; sh v0,0x12(spr)
            assert orig_words == [0x94000000 | REG[ent] << 21 | REG['v0'] << 16 | 0xA, 0,
                                  REG['v0'] << 21 | REG[src] << 16 | REG['v0'] << 11 | 0x23,
                                  0xA4000000 | REG[spr] << 21 | REG['v0'] << 16 | 0x12], (name, [hex(w) for w in orig_words])
            body = f"""
    lhu $v0,0xa(${ent})
    nop
    subu $v0,$v0,${src}
    bgez $v0,ok_{name}
    nop
    move $v0,$zero
ok_{name}:
    sh $v0,0x12(${spr})
    j {z}
    nop
    """
        else:                  # lhu t0,src(sp); nop; sh t0,0x12(spr)
            assert orig_words == [0x97A80000 | src, 0, 0xA4000000 | REG[spr] << 21 | REG['t0'] << 16 | 0x12], (name, [hex(w) for w in orig_words])
            body = f"""
    lhu $t0,{src}($sp)
    lhu $at,0xa(${ent})
    nop
    subu $at,$at,$t0
    bgez $at,ok_{name}
    nop
    lhu $t0,0xa(${ent})
    nop
ok_{name}:
    sh $t0,0x12(${spr})
    lhu $t0,{src}($sp)
    j {z}
    nop
    """
        tail.extend(asm(body, here())); align(16)
        put(a, j_word(2, C[name]) + b'\0' * (z - a - 4)); rep[name] = f'{hex(a)}~{hex(z)} → {hex(C[name])} (높이 묶기)'
    for a in ANDI80:
        w = word(a); assert w >> 26 == 0x0C and w & 0xFFFF == 0x80, hex(w); put(a, struct.pack('<I', w & 0xFFFF0000)); rep[hex(a)] = 'andi 0x80 → 0'
    # --- 함선 자료 화면의 «글자 목록»(12-16 크래시, docs §20): 만들기 0x800B65E8(문자열·x·y·색 → 번호)은 첫 글자 0x80 이상이면
    #     등록 없이 돌아가서 그리기 0x800B69AC(번호)가 초기화 안 된 표를 읽고 무한 반복. 또 스프라이트 좌표를 만들 때 굳혀서
    #     한글 캐시가 바뀌면 딴 글자가 됨 ⇒ 문자열을 보관했다가 그릴 때 기본 그리기 0x80097118 로 바로 그림(번호 세기 0x8010D108 은 그대로)
    align(4); V_LIST = here(); tail.extend(b'\0' * (144 * 32))              # x·y·색·글꼴 시작 + 문자열 128B, 32칸(원래 한도 30)
    C['LMK'] = here()
    tail.extend(asm(f"""
    lui $t0,0x8011
    lw $v0,-0x2ef8($t0)
    nop
    sltiu $t1,$v0,32
    beqz $t1,l_ret
    addiu $t1,$v0,1
    sw $t1,-0x2ef8($t0)
    sll $t1,$v0,7
    sll $t2,$v0,4
    addu $t1,$t1,$t2
    lui $t3,{hi(V_LIST)}
    addiu $t3,$t3,{lo(V_LIST)}
    addu $t3,$t3,$t1
    sw $a1,0($t3)
    sw $a2,4($t3)
    sw $a3,8($t3)
    lui $t4,0x8010
    lw $t4,-0x4790($t4)
    addiu $t5,$zero,127
    sw $t4,12($t3)
    addiu $t3,$t3,16
l_cp:
    lbu $t6,0($a0)
    addiu $a0,$a0,1
    beqz $t6,l_z
    addiu $t5,$t5,-1
    sb $t6,0($t3)
    bnez $t5,l_cp
    addiu $t3,$t3,1
l_z:
    sb $zero,0($t3)
l_ret:
    jr $ra
    nop
    """, here())); align(16); C['LDR'] = here()
    tail.extend(asm(f"""
    lui $t0,0x8011
    lw $t1,-0x2ef8($t0)
    addiu $sp,$sp,-0x28
    sltu $t1,$a0,$t1
    beqz $t1,d_ret
    sw $ra,0x24($sp)
    sw $s0,0x20($sp)
    sll $t1,$a0,7
    sll $t2,$a0,4
    addu $t1,$t1,$t2
    lui $t3,{hi(V_LIST)}
    addiu $t3,$t3,{lo(V_LIST)}
    addu $t3,$t3,$t1
    lui $t4,0x8010
    lw $s0,-0x4790($t4)
    lw $t5,12($t3)
    lw $a1,0($t3)
    sw $t5,-0x4790($t4)
    lw $a2,4($t3)
    lw $a3,8($t3)
    sw $zero,0x10($sp)
    jal 0x80097118
    addiu $a0,$t3,16
    lui $t4,0x8010
    sw $s0,-0x4790($t4)
    lw $s0,0x20($sp)
d_ret:
    lw $ra,0x24($sp)
    addiu $sp,$sp,0x28
    jr $ra
    nop
    """, here())); align(16)
    for f_, w0, nm in ((0x800B65E8, 0x27BDFF88, 'LMK'), (0x800B69AC, 0x27BDFFD8, 'LDR')):
        assert word(f_) == w0, (hex(f_), hex(word(f_))); put(f_, j_word(2, C[nm]) + b'\0' * 4); rep[nm] = f'{hex(f_)} → {hex(C[nm])}'
    # --- 대문자 바꾸기 0x8008F518(성계 이름 제목): BIOS toupper 가 한글 뒤 바이트(0xA0~)까지 −0x20 해서 «갈로니거» → «히 니거»
    #     (12-16 하스피 제보, docs §23) ⇒ 같은 자리에서 a~z 만 바꾸는 루프로
    assert word(0x8008F518) == 0x27BDFFE8 and word(0x8008F538) == struct.unpack('<I', j_word(3, 0x8005AB20))[0] and word(0x8008F564) == 0x03E00008
    up = asm("""
u_l:
    lbu $v0,0($a0)
    nop
    beqz $v0,u_e
    addiu $v1,$v0,-0x61
    sltiu $v1,$v1,26
    beqz $v1,u_n
    nop
    addiu $v0,$v0,-0x20
    sb $v0,0($a0)
u_n:
    j u_l
    addiu $a0,$a0,1
u_e:
    jr $ra
    nop
    """, 0x8008F518); assert len(up) <= 0x54; put(0x8008F518, up + b'\0' * (0x54 - len(up))); rep['대문자'] = '0x8008f518 a~z 만'
    # 자료실 음성 자막: 프레임 시작 ClearOTagR 호출 → 감싸개(build_sub)
    import build_sub; rep['음성 자막'] = build_sub.emit(tail, here, align, asm, hi, lo, C)
    # ★0x8008DCD4(함수 0x8008DC54)는 아무도 안 부르는 죽은 코드 — 실제 화면 교체는 0x8009B9EC(호출 16곳)의 0x8009BA40
    assert word(0x8009BA40) == struct.unpack('<I', j_word(3, 0x8006B048))[0]; put(0x8009BA40, j_word(3, C['SUB']))
    # 바꾼 구간 한가운데로 들어오는 분기가 없어야 함
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN); md.skipdata = True
    orig = open(os.path.join(R, 'work', 'rsc', 'FRONT.OVL'), 'rb').read()
    for ins in md.disasm(orig, OVL_BASE):
        if ins.mnemonic.startswith('b') or ins.mnemonic == 'j':
            try: t = int(ins.op_str.split(',')[-1].strip(), 16)
            except ValueError: continue
            for name, a, z, *_ in SITES + CLIPFIX:
                if a < t < z and not (a <= ins.address < z): raise SystemExit(f'{name} 구간 안으로 들어오는 분기 {hex(ins.address)} → {hex(t)}')
            # 구간 안 명령이 분기 지연 슬롯이면 안 됨(구간 시작 바로 앞 명령이 분기)
    for name, a, z, *_ in SITES + CLIPFIX:
        prev = word(a - 4); op = prev >> 26
        if op in (1, 2, 3, 4, 5, 6, 7) or (op == 0 and (prev & 0x3F) in (8, 9)): raise SystemExit(f'{name} 구간 시작이 지연 슬롯')
    import build_ui; rep['화면 글'] = build_ui.apply('FRONT.OVL', ovl, tail, tail_base)   # 화면 글(ui.tsv): 제자리/꼬리로 옮기고 참조 고침
    out_ = bytes(ovl) + bytes(tail)
    info = dict(tail_base=hex(tail_base), tail=len(tail), size=len(out_), C={k: hex(v) for k, v in C.items()}, V={k: hex(v) for k, v in V.items()})
    return out_, info, rep


if __name__ == '__main__':
    out, info, rep = build()
    os.makedirs(os.path.join(R, 'work', 'build'), exist_ok=True); open(os.path.join(R, 'work', 'build', 'FRONT.OVL'), 'wb').write(out)
    import json; print(json.dumps(info, indent=1)); print('\n'.join(f'{k}: {v}' for k, v in rep.items()))
