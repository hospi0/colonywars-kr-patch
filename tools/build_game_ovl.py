# -*- coding: utf-8 -*-
r"""GAME.OVL 한글 훅 (2026-12-16 밤, docs §8~§10) — 실행 파일은 안 건드림
  꼬리(= 0x800744A8 + 원래 크기)에: 실행 파일 렌더러 묶음 사본 + 도우미 + 캐시 표 + 글꼴 재배치 표 + 한글 글자 그림
  · 사본 A = 0x8002E5D8~0x8002F05C (① 감싸개·②·③·①a/b/c·폭 셋), 사본 B = 0x80030D68~0x80031078 (① 본체)
    사본 안 jal 중 사본 범위 대상은 사본 주소로. 분기는 상대라 그대로.
  · GAME.OVL 의 호출 12곳(③ 4·①c 2·폭 5·폭[] 1)을 사본으로
  · 글자 읽기 교체: 지금은 ③(0x8002EAF0 대응) — ① 과 폭 함수는 다음 단계
  python tools/build_game_ovl.py → work/build/GAME.OVL (+ 보고)"""
import os, sys, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
from keystone import Ks, KS_ARCH_MIPS, KS_MODE_MIPS32, KS_MODE_LITTLE_ENDIAN
ks = Ks(KS_ARCH_MIPS, KS_MODE_MIPS32 + KS_MODE_LITTLE_ENDIAN)
OVL_BASE = 0x800744A8
EXE = open(os.path.join(R, 'work', 'disc0', 'SLUS_005.43'), 'rb').read()
def exe_bytes(a, z): return EXE[a - 0x80010000 + 0x800:z - 0x80010000 + 0x800]
COPY = [(0x8002E5D8, 0x8002F064), (0x80030D68, 0x80031078)]
# HUD 경고 줄(0x800875A0, «<이름>  공격받는 중» 최대 4줄): 시작 y = 105 − 줄 수×6, 줄 간격 6(영어 5px) → 한글 갈무리7(7px) 이라 8
HUDROW = [(0x80087628, 0x00041040, 0x00041080),     # sll v0,a0,1 → 2  ((a0×4 + 0)×2 = 줄 수×8)
          (0x8008762C, 0x00441021, 0x00401021),     # addu v0,v0,a0 → v0,v0,zero
          (0x800876F8, 0x26730006, 0x26730008)]     # addiu s3,s3,6 → 8
CALLS = {0x8002EA2C: [0x800E989C, 0x800E9948, 0x800E99E8, 0x800E9A98], 0x8002EDF4: [0x800EA078, 0x800EA18C],
         0x8002EF24: [0x80085D14, 0x80085DB8, 0x80085F60, 0x800BACA0, 0x800BACEC], 0x8002EFC4: [0x800E9388],
         0x8002ED70: [0x80085D58, 0x80085E1C, 0x80085FA4, 0x800876A0, 0x80088298, 0x80088694, 0x80088D8C, 0x800895C0, 0x80089724, 0x800899C4,
                      0x8008B258, 0x8009AA90, 0x800B5C24, 0x800BAAFC, 0x800BAD2C, 0x800E1C84, 0x800E97C8]}   # ① 입구(직전 폭 결과로 그림)
# 램 주소 (실행 파일)
MAP, FONTBASE, TABLE = 0x8003FC68, 0x80033D2C, 0x8004EB70
LOADIMAGE, MOVEIMAGE = 0x8006AE04, 0x8006AECC
SCR = 440                                       # 예비 표 항목(비행 중 ONE.INF 420개 뒤 — 버퍼는 FEGFX 485개 크기)
PAGE_X, PAGE_Y = 832, 256                      # 비행 글꼴·한글 캐시 페이지
NSLOT_MAX = 256
def asm(src, addr):
    enc, _ = ks.asm('.set noreorder\n.set noat\n' + src, addr); return bytes(enc)   # ★자동 nop 끼움 끄기(지연 슬롯을 손으로 채움)
def j_word(op, tgt): return struct.pack('<I', (op << 26) | ((tgt >> 2) & 0x3FFFFFF))


def pack_fonts():
    """ONE.INF 항목 0~83(무전)·84~227(좁은) → 페이지 (832,256) 안 열 쌓기. 돌려줌: [(i, sx, sy, w, h, dx, dy)], 캐시 시작 x"""
    b = open(os.path.join(R, 'work', 'rsc', 'ONE.INF'), 'rb').read(); E = [struct.unpack_from('<8h', b, 16 * i) for i in range(len(b) // 16)]
    out = []; x = PAGE_X
    for a, z in ((0, 84), (84, 228), (242, 384)):          # 무전(장식)·좁은·HUD 5px(표적 이름)
        H = max(E[i][5] for i in range(a, z)); per = 240 // H; idx = list(range(a, z))
        while idx:
            col = idx[:per]; idx = idx[per:]; cw = max(E[i][4] for i in col)
            for k, i in enumerate(col): out.append((i, E[i][0], E[i][1], E[i][4], E[i][5], x, PAGE_Y + k * H))
            x += cw
    return out, x



def emit_helpers(tail, tail_base, cfg):
    """도우미 H(글자 → 변환값)·R(글꼴 재배치, packs 비면 바로 돌아감)·U(글자 올리기) + 자료. 돌려줌: C(코드 주소), V(자료 주소)"""
    def here(): return tail_base + len(tail)
    def align(n=4): tail.extend(b'\0' * (-len(tail) % n))
    # 2) 자료: 캐시 표·버퍼·재배치 표·글자 그림
    packs, cache_x, ncol, nslot, PAGE_Y, MAP, MSH, MLD, FONTBASE, TABLE, SCR = (cfg[k] for k in ('packs', 'cache_x', 'ncol', 'nslot', 'page_y', 'map', 'msh', 'mld', 'fontbase', 'table', 'scr'))
    # 글꼴 종류(12-16 하스피 «무전 10 · HUD 9 · 안티 빼고 깔끔하게»): (글꼴 시작 번호, 잉크 팔레트 색인 하나, 글자 그림 이름)
    #   글자 그림 = tools/mkglyph.py data/glyph_<이름>.bin (1비트, 24B, 첫 줄 위 4비트 = 전진폭). 종류 0 = 기본 · 캐시 열쇠 = 코드 + 1024×종류
    KINDS = cfg['kinds']; assert KINDS[0][0] is None and len(KINDS) <= 4
    CH = cfg.get('cell_h', 12); ROWOFF = (CH - 12) // 2; BUFSZ = 6 * CH          # 칸 높이(메뉴 14 = 글꼴 높이 — 경계 잘라 그리기가 글꼴 높이를 씀)
    align(4); V_INIT = here(); tail += b'\0' * 4                        # 재배치 끝 표지(쓰지 않음 — 표 x 로 판정)
    V_RR = here(); tail += b'\0' * 4                                   # 돌려 쓰기 다음 칸
    V_BUFI = here(); tail += b'\0' * 4                                 # 버퍼 고리 번호
    V_SLOTOF = here(); tail += b'\xff' * 4096                          # 열쇠(코드 + 1024×종류) → 칸(0xFF 없음)
    align(4); V_CODEOF = here(); tail += b'\xff\xff' * NSLOT_MAX        # 칸 → 코드
    align(4); V_RECT = here(); tail += b'\0' * 8                        # LoadImage RECT
    V_BUF = here(); tail += b'\0' * (BUFSZ * 64)                       # 4비트 펴기 버퍼 64개 고리
    V_INK = here(); tail += bytes(k[1] for k in KINDS).ljust(4, b'\0')
    V_VAR = here()
    for k, (fb, _, _) in enumerate(KINDS[1:], 1): tail += struct.pack('<2h', fb, k)
    tail += struct.pack('<2h', -1, 0)
    V_PACK = here()
    for i, sx, sy, w, h, dx, dy in packs: tail += struct.pack('<8h', i, sx, sy, w, h, dx, dy, 0)
    tail += struct.pack('<8h', -1, 0, 0, 0, 0, 0, 0, 0)
    V_GLY = {}
    for nm in dict.fromkeys(k[2] for k in KINDS): align(4); V_GLY[nm] = here(); tail += open(os.path.join(R, 'data', f'glyph_{nm}.bin'), 'rb').read()
    align(4); V_GLYT = here(); tail += struct.pack('<4I', *[V_GLY[KINDS[min(k, len(KINDS) - 1)][2]] for k in range(4)])     # 종류 → 글자 그림 시작

    # 전각 영숫자(저장 데이터 이름 «ＣＯＬＯＮＹ　ＷＡＲＳ：…», SJIS 0x81·0x82 + 0x40~0x9F) → ASCII 로 풀어 원래 글꼴로 (12-16 하스피 제보)
    SJ = bytearray(b' ' * 192)
    for c_ in range(0x21, 0x7F):
        e_ = chr(c_ + 0xFEE0).encode('cp932', 'ignore')
        if len(e_) == 2 and e_[0] in (0x81, 0x82) and 0x40 <= e_[1] < 0xA0: SJ[(e_[0] - 0x81) * 96 + e_[1] - 0x40] = c_
    V_SJ = here(); tail += SJ
    HSZ = 0x300                                                        # 도우미 H 자리 크기(뒤에 R 0x100 · U)
    align(16)
    # 3) 코드
    C = {}
    hi = lambda v: (v + 0x8000) >> 16 & 0xFFFF; lo = lambda v: ((v & 0xFFFF) ^ 0x8000) - 0x8000   # ★addiu 는 부호 있는 16비트
    # --- 도우미 H: a0 = 글자 포인터 → v0 = 변환값(글꼴 시작 더하기 전, -1 = 공백), v1 = 더 넘길 바이트(0/1)
    #     쓰는 레지스터: v0 v1 a0~a3 t0~t9 at ra (부르는 쪽 스텁이 보존). 스택 0x40.
    C['H'] = here()
    src = f"""
    addiu $sp,$sp,-0x40
    sw $ra,0x3c($sp)
    sw $s0,0x38($sp)
    sw $s1,0x34($sp)
    sw $s2,0x30($sp)
    lbu $t0,0($a0)
    nop
    sltiu $t1,$t0,0x80
    bnez $t1,ascii
    sltiu $t1,$t0,0xa0
    beqz $t1,ascii
    nop
    lbu $t2,1($a0)
    nop
    sltiu $t1,$t2,0xa0
    bnez $t1,blank_sj
    nop
    addiu $t0,$t0,-0x80
    sll $t1,$t0,5
    sll $t0,$t0,6
    addu $t0,$t0,$t1
    addiu $t2,$t2,-0xa0
    addu $s0,$t0,$t2
    lui $t3,{hi(FONTBASE)}
    lw $t3,{lo(FONTBASE)}($t3)
    lui $t4,{hi(V_VAR)}
    addiu $t4,$t4,{lo(V_VAR)}
vloop:
    lh $t5,0($t4)
    lh $t6,2($t4)
    bltz $t5,nohud
    nop
    bne $t5,$t3,vloop
    addiu $t4,$t4,4
    sll $t6,$t6,10
    addu $s0,$s0,$t6
nohud:
    jal {here()}+{HSZ}
    nop
    lui $t0,{hi(V_SLOTOF)}
    addiu $t0,$t0,{lo(V_SLOTOF)}
    addu $t0,$t0,$s0
    lbu $s1,0($t0)
    nop
    sltiu $t1,$s1,0xff
    bnez $t1,have
    nop
    lui $t3,{hi(V_RR)}
    lw $s1,{lo(V_RR)}($t3)
    nop
    addiu $t4,$s1,1
    sltiu $t5,$t4,{nslot}
    bnez $t5,rr_ok
    nop
    move $t4,$zero
rr_ok:
    sw $t4,{lo(V_RR)}($t3)
    lui $t5,{hi(V_CODEOF)}
    addiu $t5,$t5,{lo(V_CODEOF)}
    sll $t6,$s1,1
    addu $t5,$t5,$t6
    lhu $t6,0($t5)
    nop
    sltiu $t7,$t6,0x1000
    beqz $t7,old_free
    nop
    lui $t7,{hi(V_SLOTOF)}
    addiu $t7,$t7,{lo(V_SLOTOF)}
    addu $t7,$t7,$t6
    addiu $t8,$zero,0xff
    sb $t8,0($t7)
old_free:
    sh $s0,0($t5)
    sb $s1,0($t0)
    move $a0,$s0
    jal {here()}+{HSZ + 0x100}
    move $a1,$s1
have:
    li $t0,{ncol}
    divu $zero,$s1,$t0
    mflo $t1
    mfhi $t2
    sll $t3,$t2,1
    addu $t3,$t3,$t2
    addiu $t3,$t3,{cache_x}
    li $t5,{CH}
    multu $t1,$t5
    mflo $t4
    addiu $t4,$t4,{PAGE_Y}
    lui $t6,{hi(FONTBASE)}
    lw $t6,{lo(FONTBASE)}($t6)
    lui $t7,{hi(TABLE)}
    addiu $t7,$t7,{lo(TABLE)}
    sll $t8,$t6,4
    addu $t8,$t8,$t7
    lh $t9,4($t8)
    lh $t5,6($t8)
    addiu $t8,$t7,{SCR * 16}
    sh $t3,0($t8)
    sh $t4,2($t8)
    sh $t9,4($t8)
    sh $t5,6($t8)
    li $t9,{CH}
    sh $t9,10($t8)
    sh $zero,12($t8)
    srl $t3,$s0,10
    sll $t3,$t3,2
    lui $t4,{hi(V_GLYT)}
    addu $t4,$t4,$t3
    lw $t4,{lo(V_GLYT)}($t4)
    andi $t5,$s0,1023
    sll $t3,$t5,4
    sll $t5,$t5,3
    addu $t3,$t3,$t5
    addu $t3,$t3,$t4
    lhu $t9,0($t3)
    nop
    srl $t9,$t9,12
    sh $t9,14($t8)
    sltiu $t3,$t9,9
    li $t9,3
    subu $t9,$t9,$t3
    sh $t9,8($t8)
    li $v0,{SCR}
    subu $v0,$v0,$t6
    j done
    li $v1,1
blank_sj:
    sltiu $t1,$t2,0x40
    bnez $t1,blank
    addiu $t1,$t0,-0x81
    sltiu $t3,$t1,2
    beqz $t3,blank
    sll $t3,$t1,5
    sll $t1,$t1,6
    addu $t1,$t1,$t3
    addu $t1,$t1,$t2
    lui $t3,{hi(V_SJ)}
    addu $t3,$t3,$t1
    lbu $t0,{lo(V_SJ)}-0x40($t3)
    lui $t1,{hi(MAP)}
    addiu $t1,$t1,{lo(MAP)}
    sll $t0,$t0,{MSH}
    addu $t1,$t1,$t0
    {MLD} $v0,0($t1)
    j done
    addiu $v1,$zero,1
blank:
    li $v0,-1
    j done
    li $v1,0
ascii:
    lui $t1,{hi(MAP)}
    addiu $t1,$t1,{lo(MAP)}
    sll $t0,$t0,{MSH}
    addu $t1,$t1,$t0
    {MLD} $v0,0($t1)
    li $v1,0
done:
    lw $ra,0x3c($sp)
    lw $s0,0x38($sp)
    lw $s1,0x34($sp)
    lw $s2,0x30($sp)
    jr $ra
    addiu $sp,$sp,0x40
    """
    code = asm(src, here()); assert len(code) <= HSZ, len(code); tail += code + b'\0' * (HSZ - len(code))
    # --- R: 글꼴 재배치(표 항목 0 의 x 가 원래 512 이면 V_PACK 대로 MoveImage + 표 고침)
    C['R'] = here(); assert C['R'] == C['H'] + HSZ
    src = f"""
    addiu $sp,$sp,-0x30
    sw $ra,0x2c($sp)
    sw $s0,0x28($sp)
    sw $s1,0x24($sp)
    lui $s1,{hi(TABLE)}
    addiu $s1,$s1,{lo(TABLE)}
    lh $t0,0($s1)
    li $t1,{packs[0][1] if packs else 0x7fff}
    bne $t0,$t1,r_end
    nop
    lui $s0,{hi(V_PACK)}
    addiu $s0,$s0,{lo(V_PACK)}
r_loop:
    lh $t0,0($s0)
    nop
    bltz $t0,r_end
    nop
    lh $t1,2($s0)
    lh $t2,4($s0)
    lh $t3,6($s0)
    lh $t4,8($s0)
    sh $t1,0x10($sp)
    sh $t2,0x12($sp)
    sh $t3,0x14($sp)
    sh $t4,0x16($sp)
    addiu $a0,$sp,0x10
    lh $a1,10($s0)
    lh $a2,12($s0)
    jal {MOVEIMAGE}
    nop
    lh $t0,0($s0)
    lh $t1,10($s0)
    lh $t2,12($s0)
    sll $t0,$t0,4
    addu $t0,$t0,$s1
    sh $t1,0($t0)
    sh $t2,2($t0)
    j r_loop
    addiu $s0,$s0,16
r_end:
    lw $ra,0x2c($sp)
    lw $s0,0x28($sp)
    lw $s1,0x24($sp)
    jr $ra
    addiu $sp,$sp,0x30
    """
    code = asm(src, here()); assert len(code) <= 0x100; tail += code + b'\0' * (0x100 - len(code))
    # --- U: 글자 올리기 a0 = 코드, a1 = 칸 → 1비트 12줄을 잉크 색인 하나의 4비트로 펴서 LoadImage(rect, buf)
    C['U'] = here(); assert C['U'] == C['H'] + HSZ + 0x100
    src = f"""
    addiu $sp,$sp,-0x28
    sw $ra,0x24($sp)
    sw $s0,0x20($sp)
    srl $v1,$a0,10
    andi $a0,$a0,1023
    lui $a2,{hi(V_INK)}
    addu $a2,$a2,$v1
    lbu $a2,{lo(V_INK)}($a2)
    sll $v1,$v1,2
    lui $t0,{hi(V_GLYT)}
    addu $t0,$t0,$v1
    lw $t0,{lo(V_GLYT)}($t0)
    sll $t1,$a0,4
    sll $t2,$a0,3
    addu $t1,$t1,$t2
    addu $t0,$t0,$t1
    lui $t3,{hi(V_BUFI)}
    lw $t4,{lo(V_BUFI)}($t3)
    nop
    addiu $t5,$t4,1
    andi $t5,$t5,63
    sw $t5,{lo(V_BUFI)}($t3)
    li $t5,{BUFSZ}
    multu $t4,$t5
    mflo $t5
    lui $s0,{hi(V_BUF)}
    addiu $s0,$s0,{lo(V_BUF)}
    addu $s0,$s0,$t5
    move $t7,$s0
    li $t8,{BUFSZ // 4}
u_z:
    sw $zero,0($t7)
    addiu $t8,$t8,-1
    bnez $t8,u_z
    addiu $t7,$t7,4
    addiu $t7,$s0,{ROWOFF * 6}
    li $t8,12
u_row:
    lhu $t9,0($t0)
    addiu $t0,$t0,2
    li $t4,6
u_px:
    andi $t1,$t9,1
    subu $t1,$zero,$t1
    and $t1,$t1,$a2
    srl $t2,$t9,1
    andi $t2,$t2,1
    subu $t2,$zero,$t2
    and $t2,$t2,$a2
    sll $t2,$t2,4
    or $t1,$t1,$t2
    sb $t1,0($t7)
    srl $t9,$t9,2
    addiu $t4,$t4,-1
    bnez $t4,u_px
    addiu $t7,$t7,1
    addiu $t8,$t8,-1
    bnez $t8,u_row
    nop
    li $t0,{ncol}
    divu $zero,$a1,$t0
    mflo $t1
    mfhi $t2
    sll $t3,$t2,1
    addu $t3,$t3,$t2
    addiu $t3,$t3,{cache_x}
    li $t5,{CH}
    multu $t1,$t5
    mflo $t4
    addiu $t4,$t4,{PAGE_Y}
    lui $a0,{hi(V_RECT)}
    addiu $a0,$a0,{lo(V_RECT)}
    sh $t3,0($a0)
    sh $t4,2($a0)
    li $t5,3
    sh $t5,4($a0)
    li $t5,{CH}
    sh $t5,6($a0)
    jal {LOADIMAGE}
    move $a1,$s0
    lw $ra,0x24($sp)
    lw $s0,0x20($sp)
    jr $ra
    addiu $sp,$sp,0x28
    """
    code = asm(src, here()); assert len(code) <= 0x200; tail += code + b'\0' * (0x200 - len(code))
    V = dict(SLOTOF=V_SLOTOF, CODEOF=V_CODEOF, PACK=V_PACK, GLYT=V_GLYT, BUF=V_BUF)
    return C, V, hi, lo

def build():
    ovl = bytearray(open(os.path.join(R, 'work', 'rsc', 'GAME.OVL'), 'rb').read()); assert len(ovl) % 4 == 0
    tail_base = OVL_BASE + len(ovl); tail = bytearray(); rep = {}
    def here(): return tail_base + len(tail)
    def align(n=4): tail.extend(b'\0' * (-len(tail) % n))
    # 1) 렌더러 묶음 사본
    cmap = {}
    for a, z in COPY:
        align(16); cmap[(a, z)] = here(); tail += exe_bytes(a, z)
    def to_copy(addr):
        for (a, z), c in cmap.items():
            if a <= addr < z: return c + (addr - a)
        return None
    for (a, z), c in cmap.items():                          # 사본 안 jal 고치기
        o = c - tail_base
        for k in range(0, z - a, 4):
            w = struct.unpack_from('<I', tail, o + k)[0]
            if w >> 26 in (2, 3):                              # ★j·jal 둘 다(절대 주소) — j 를 빼먹으면 루프가 원본으로 돌아감
                op = w >> 26; t = 0x80000000 | ((w & 0x3FFFFFF) << 2); nt = to_copy(t)
                if nt: struct.pack_into('<I', tail, o + k, (op << 26) | ((nt >> 2) & 0x3FFFFFF)); rep[hex(c + k)] = f'{"j" if op == 2 else "jal"} {hex(t)}→{hex(nt)}'
    cfg = dict(kinds=[(None, 1, 'radio'), (242, 1, 'hud'), (84, 15, 'radio')], packs=None, cache_x=None, ncol=None, nslot=None, page_y=PAGE_Y, map=MAP, msh=1, mld='lh', fontbase=FONTBASE, table=TABLE, scr=SCR)
    cfg['packs'], cfg['cache_x'] = pack_fonts(); cfg['ncol'] = (PAGE_X + 64 - cfg['cache_x']) // 3; cfg['nslot'] = min(NSLOT_MAX, cfg['ncol'] * 20)
    C, V, hi, lo = emit_helpers(tail, tail_base, cfg); cache_x, nslot, ncol = cfg['cache_x'], cfg['nslot'], cfg['ncol']
    # --- S3: ③ 글자 읽기 스텁 (사본 0x8002EAF0 대응 자리에서 jal) — 입력 s6, 출력 s2(글꼴 시작 더한 번호, -1 공백), 한글이면 s6 += 1
    C['S3'] = here()
    keep = ['a0', 'a1', 'a2', 'a3', 't0', 't1', 't2', 't3', 't4', 't5', 't6', 't7', 't8', 't9', 'v1']
    save = '\n'.join(f'sw ${r},{4 * k}($sp)' for k, r in enumerate(keep)); load = '\n'.join(f'lw ${r},{4 * k}($sp)' for k, r in enumerate(keep))
    src = f"""
    addiu $sp,$sp,-0x50
    sw $ra,0x4c($sp)
    {save}
    jal {C['H']}
    move $a0,$s6
    addu $s6,$s6,$v1
    bgez $v0,s3_pos
    move $s2,$v0
    j s3_sp
    li $s2,-1
s3_pos:
    lui $t0,{hi(FONTBASE)}
    lw $t0,{lo(FONTBASE)}($t0)
    nop
    addu $s2,$s2,$t0
s3_sp:
    {load}
    lw $ra,0x4c($sp)
    jr $ra
    addiu $sp,$sp,0x50
    """
    code = asm(src, here()); tail += code; align(16)
    # 사본 ③ 자리 바꾸기: 0x8002EAF0..0x8002EB28 → jal S3 / nop / j 0x8002EB2C / nop
    c3 = to_copy(0x8002EAF0); o = c3 - tail_base; tgt = to_copy(0x8002EB2C)
    tail[o:o + 16] = j_word(3, C['S3']) + b'\0' * 4 + j_word(2, tgt) + b'\0' * 4
    rep['③ 글자 읽기'] = f'{hex(c3)} → S3 {hex(C["S3"])}'
    # --- 일반 j 스텁: 사본 구간 [a,z) 를 «j 스텁 / nop…» 으로, 스텁은 H 부른 뒤 out = (v0<0 ? -1 : v0+글꼴 시작), ptr += v1, post 실행 후 j back
    ALLR = ['v0', 'v1', 'a0', 'a1', 'a2', 'a3', 't0', 't1', 't2', 't3', 't4', 't5', 't6', 't7', 't8', 't9']
    def jstub(name, a, z, ptr, off, out, back, post='', end2=False, fill=None):
        keep = [r for r in ALLR if r not in (out, ptr)]
        save = '\n'.join(f'sw ${r},{4 * k}($sp)' for k, r in enumerate(keep)); load = '\n'.join(f'lw ${r},{4 * k}($sp)' for k, r in enumerate(keep))
        e2 = ''
        if end2:
            e2 = f"""
    lbu $at,{off}(${ptr})
    nop
    bnez $at,{name}_go
    nop
    j {name}_ret
    li ${out},-2
{name}_go:"""
        C[name] = here()
        src = f"""
    addiu $sp,$sp,-0x50
    sw $ra,0x4c($sp)
    {save}
    sw ${ptr},0x48($sp)
    {e2}
    jal {C['H']}
    addiu $a0,${ptr},{off}
    lw ${ptr},0x48($sp)
    nop
    addu ${ptr},${ptr},$v1
    bgez $v0,{name}_pos
    nop
    j {name}_ret
    li ${out},-1
{name}_pos:
    lui $at,{hi(FONTBASE)}
    lw $at,{lo(FONTBASE)}($at)
    nop
    addu ${out},$v0,$at
{name}_ret:
    {load}
    lw $ra,0x4c($sp)
    addiu $sp,$sp,0x50
    {post}
    j {back}
    nop
    """
        code = asm(src, here()); tail.extend(code); align(16)
        ca = to_copy(a); o = ca - tail_base; n = z - a
        body = j_word(2, C[name]) + b'\0' * 4 if fill is None else fill
        assert len(body) <= n, name
        tail[o:o + n] = body + b'\0' * (n - len(body))
        rep[name] = f'{hex(a)}~{hex(z)} 사본 {hex(ca)} → {hex(C[name])} → {hex(back)}'
        return ca
    # ② 회전: 0x8002E778~0x8002E7A8 (루프가 E778 로 돌아옴) ptr s7 → v1
    jstub('S2', 0x8002E778, 0x8002E7A8, 's7', 0, 'v1', to_copy(0x8002E7A8))
    # 폭(가운데) 0x8002EE9C~0x8002EEC8: a0 은 이미 +1 → off -1, out v1, 돌아가기 전 v0 = 글꼴 시작
    jstub('SW1', 0x8002EE9C, 0x8002EEC8, 'a0', -1, 'v1', to_copy(0x8002EEC8), post=f'lui $v0,{hi(FONTBASE)}\n    lw $v0,{lo(FONTBASE)}($v0)')
    jstub('SW2', 0x8002EF50, 0x8002EF7C, 'a0', -1, 'v1', to_copy(0x8002EF7C), post=f'lui $v0,{hi(FONTBASE)}\n    lw $v0,{lo(FONTBASE)}($v0)')
    jstub('SW3', 0x8002F000, 0x8002F024, 'a0', 0, 'v0', to_copy(0x8002F024))
    # ① 본체 두 갈래: 0x80030E34(좁은 글꼴)·0x80030F34 — 스텁이 끝(-2)·공백(-1)·번호(글꼴 시작 더함) 판정, 돌아와서 분기
    for nm, a, neg, cont in (('S1a', 0x80030E34, 0x80030F24, 0x80030E58), ('S1b', 0x80030F34, 0x80031020, 0x80030F58)):
        ca = to_copy(a); stub_back = ca + 8
        def br(op, rs, rt, pc, to): return struct.pack('<I', (op << 26) | (rs << 21) | (rt << 16) | (((to - pc - 4) >> 2) & 0xFFFF))
        I = lambda src_, pc: asm(src_, pc)
        fill = (b'\0' * 4 + I('lh $s2,0xc($t6)', ca + 4) + I('addiu $at,$zero,-2', ca + 8)
                + br(4, 16, 1, ca + 12, to_copy(0x80031030)) + b'\0' * 4
                + br(1, 16, 0, ca + 20, to_copy(neg)) + I('sw $t3,8($a1)', ca + 24) + b'\0' * 8)
        assert len(fill) == cont - a, (nm, len(fill))
        jstub(nm, a, cont, 't2', 0, 's0', stub_back, end2=True, fill=bytes(fill))
        tail[ca - tail_base:ca - tail_base + 4] = j_word(2, C[nm])
    # --- 트램펄린: GAME 에서 ③·①c 부를 때 먼저 글꼴 재배치(R) — ①a 는 그리기 전에 글꼴 첫 항목으로 tpage 를 정함
    TR = {}
    for tgt in (0x8002EA2C, 0x8002EDF4, 0x8002ED70):
        TR[tgt] = here()
        src = f"""
    addiu $sp,$sp,-0x20
    sw $ra,0x1c($sp)
    sw $a0,0x10($sp)
    sw $a1,0x14($sp)
    sw $a2,0x18($sp)
    sw $a3,0x0c($sp)
    jal {C['R']}
    nop
    lw $ra,0x1c($sp)
    lw $a0,0x10($sp)
    lw $a1,0x14($sp)
    lw $a2,0x18($sp)
    lw $a3,0x0c($sp)
    j {to_copy(tgt)}
    addiu $sp,$sp,0x20
    """
        tail.extend(asm(src, here())); align(16)
    # 사본 안으로 «다른 곳에서» 들어오는 분기가 바꾼 구간 한가운데를 가리키면 안 됨
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN); md.skipdata = True
    regions = [(0x8002EAF0, 0x8002EB2C), (0x8002E778, 0x8002E7A8), (0x8002EE9C, 0x8002EEC8), (0x8002EF50, 0x8002EF7C), (0x8002F000, 0x8002F024),
               (0x80030E34, 0x80030E58), (0x80030F34, 0x80030F58)]
    for a, z in COPY:
        for ins in md.disasm(exe_bytes(a, z), a):
            if ins.mnemonic.startswith('b') or ins.mnemonic in ('j',):
                try: t = int(ins.op_str.split(',')[-1].strip(), 16)
                except ValueError: continue
                for ra_, rz in regions:
                    if ra_ < t < rz and not (ra_ <= ins.address < rz):
                        raise SystemExit(f'구간 안으로 들어오는 분기 {hex(ins.address)} → {hex(t)}')
    # 4) GAME.OVL 호출 12곳 → 사본(③·①c 는 트램펄린)
    for tgt, sites in CALLS.items():
        for s in sites:
            o = s - OVL_BASE; w = struct.unpack_from('<I', ovl, o)[0]; assert w == struct.unpack('<I', j_word(3, tgt))[0], (hex(s), hex(w))
            struct.pack_into('<I', ovl, o, struct.unpack('<I', j_word(3, TR.get(tgt, to_copy(tgt))))[0])
    for a, old, new_ in HUDROW:
        o = a - OVL_BASE; assert struct.unpack_from('<I', ovl, o)[0] == old, hex(a); struct.pack_into('<I', ovl, o, new_)
    import build_ui; rep['화면 글'] = build_ui.apply('GAME.OVL', ovl, tail, tail_base)   # 화면 글(ui.tsv): 제자리/꼬리로 옮기고 참조 고침
    out = bytes(ovl) + bytes(tail)
    info = dict(tail_base=tail_base, tail=len(tail), size=len(out), cache_x=cache_x, nslot=nslot, ncol=ncol, C={k: hex(v) for k, v in C.items()},
                copy={hex(a): hex(c) for (a, z), c in cmap.items()}, V={k: hex(v) for k, v in V.items()})
    return out, info, rep


if __name__ == '__main__':
    out, info, rep = build()
    os.makedirs(os.path.join(R, 'work', 'build'), exist_ok=True); open(os.path.join(R, 'work', 'build', 'GAME.OVL'), 'wb').write(out)
    import json; print(json.dumps(info, indent=1)); print('jal 고침', len(rep))
