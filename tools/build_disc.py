# -*- coding: utf-8 -*-
r"""콜로니 워즈 1편 디스크 빌드 (2026-12-16 밤) — 원본 트랙 1(읽기만) → work/build/<장 이름> (Track 1).bin
  GAME.RSC = 원본 + 글 파일(build_text) + GAME.OVL·FRONT.OVL(한글 훅·화면 글) → 커지면 데이터 끝으로 옮기고 디렉터리·볼륨 크기·ZZZ.ZZZ(음악 트랙 더미) 고침
  write_image 는 뉴클리어 스트라이크 tools/build_poc.py 에서 옮김(cdecc.py 도). 트랙 2(음악)는 그대로 쓰면 됨(트랙마다 따로 bin).
  python tools/build_disc.py [장 0 1 …]          → 미리보기(메모리 안 조립·묶음 검산만, 파일 안 씀)
  python tools/build_disc.py --write [장 …]       → work/build/ 에 이미지 쓰기(★하스피 허락 받고)"""
import os, sys, struct, hashlib
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
import cdecc, disc, rsc, build_text, build_game_ovl, build_front_ovl, glob
os.makedirs(os.path.join(R, 'work', 'build'), exist_ok=True)
SEC = 2352
DUMMY = '/ZZZ.ZZZ'


def write_image(src, dst, files, new):
    img = bytearray(open(src, 'rb').read())
    nsec = len(img) // SEC
    last_end = max(l + (s + 2047) // 2048 for n, (l, s) in files.items() if l < nsec)
    assert nsec - last_end == 150
    post = img[last_end * SEC:]
    img = img[:last_end * SEC]
    cur = last_end
    place = {}
    for n, b in new.items():
        l, s = files[n]
        if (len(b) + 2047) // 2048 <= (s + 2047) // 2048:
            place[n] = l
            for k in range(0, len(b), 2048):
                p = (l + k // 2048) * SEC; sec = bytearray(img[p:p + SEC])
                ch = b[k:k + 2048]; sec[24:24 + 2048] = ch + b'\0' * (2048 - len(ch))
                cdecc.fix_any(sec, l + k // 2048); img[p:p + SEC] = sec
        else:
            place[n] = cur; ns = (len(b) + 2047) // 2048
            for k in range(ns):
                sec = bytearray(SEC); sec[1:11] = b'\xff' * 10
                sub = bytes([0, 0, 0x89 if k == ns - 1 else 0x08, 0]); sec[16:20] = sub; sec[20:24] = sub
                ch = b[k * 2048:k * 2048 + 2048]; sec[24:24 + len(ch)] = ch
                cdecc.set_header(sec, cur + k); cdecc.fix_sector(sec); img += sec
            cur += ns
    grow = cur - last_end
    for k in range(150):
        sec = bytearray(post[k * SEC:(k + 1) * SEC]); cdecc.fix_any(sec, cur + k); img += sec

    def fix_rec(name, lba=None, size=None):
        parts = name.strip('/').split('/')
        pvd_p = 16 * SEC + 24
        root = struct.unpack_from('<I', img, pvd_p + 158)[0]; rsz = struct.unpack_from('<I', img, pvd_p + 166)[0]
        dl, dsz = root, rsz
        for i, part in enumerate(parts):
            found = None
            for sn in range((dsz + 2047) // 2048):
                base = (dl + sn) * SEC + 24; j = 0
                while j < 2048:
                    L = img[base + j]
                    if L == 0: break
                    nm = bytes(img[base + j + 33:base + j + 33 + img[base + j + 32]]).decode('latin1').split(';')[0]
                    if nm == part: found = (base + j, dl + sn); break
                    j += L
                if found: break
            assert found, name
            p, secl = found
            if i < len(parts) - 1:
                dl = struct.unpack_from('<I', img, p + 2)[0]; dsz = struct.unpack_from('<I', img, p + 10)[0]; continue
            if lba is not None: struct.pack_into('<I', img, p + 2, lba); struct.pack_into('>I', img, p + 6, lba)
            if size is not None: struct.pack_into('<I', img, p + 10, size); struct.pack_into('>I', img, p + 14, size)
            sec = bytearray(img[secl * SEC:(secl + 1) * SEC]); cdecc.fix_any(sec); img[secl * SEC:(secl + 1) * SEC] = sec
    for n, b in new.items(): fix_rec(n, place[n], len(b))
    if grow:
        l, s = files[DUMMY]; fix_rec(DUMMY, l + grow)
        p = 16 * SEC + 24; v = struct.unpack_from('<I', img, p + 80)[0] + grow
        struct.pack_into('<I', img, p + 80, v); struct.pack_into('>I', img, p + 84, v)
        sec = bytearray(img[16 * SEC:17 * SEC]); cdecc.fix_any(sec); img[16 * SEC:17 * SEC] = sec
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, 'wb').write(img)
    print('옮김', {n: place[n] for n in new if place[n] != files[n][0]}, '늘어난 섹터', grow)



def make_rsc(orig_rsc):
    new = dict(build_text.build())
    for nm, mod in (('GAME.OVL', build_game_ovl), ('FRONT.OVL', build_front_ovl)):
        b = mod.build()[0]; new[nm] = b + b'\0' * (-len(b) % 4)
    out = rsc.build(orig_rsc, 32, new)
    # 검산: 새 묶음을 다시 풀면 바꾼 항목 = 새 바이트, 나머지 = 원본
    E0 = {n: orig_rsc[o:o + s] for n, o, s in rsc.entries(orig_rsc, 32)}
    for n, o, s in rsc.entries(out, 32):
        want = new.get(n, E0[n]); want = want + b'\0' * (-len(want) % 4)
        assert out[o:o + s] == want, ('묶음 검산 실패', n)
    return out, sorted(new), new['FRONT.OVL']


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    WRITE = '--write' in sys.argv
    discs = [int(a) for a in sys.argv[1:] if a.isdigit()] or [0, 1]
    for n in discs:
        src = disc.bin_path(n); files = {nm: (l, s) for nm, l, s in disc.files(src)}
        orig = disc.read('/GAME.RSC', src); new_rsc, changed, fe = make_rsc(orig)
        print(disc.NAMES[n], 'GAME.RSC', len(orig), '→', len(new_rsc), '바꾼 항목', len(changed))
        dst = os.path.join(R, 'work', 'build', disc.NAMES[n] + ' (Track 1).bin')
        nsec = (len(new_rsc) + 2047) // 2048; osec = (files['/GAME.RSC'][1] + 2047) // 2048
        print('  GAME.RSC 섹터', osec, '→', nsec, '(옮김)' if nsec > osec else '(제자리)', '· FRONT.OVL', files['/FRONT.OVL'][1], '→', len(fe))
        if not WRITE: continue
        write_image(src, dst, files, {'/GAME.RSC': new_rsc, '/FRONT.OVL': fe})   # 낱개 FRONT.OVL 도(어느 쪽을 읽는지 미확정 — 원본은 둘이 같음)
        # 동영상 자막(tools/mv_sub.py build 결과 work/movie/kr/) — 원래 자리·같은 섹터 수로 덮어씀
        import mv_sub
        want = sorted(x.split('/')[1] for x in mv_sub.load() if x.startswith(f'disc{n}/')); mv = mv_sub.put_movies(dst, n, files)
        assert sorted(x[0] for x in mv) == want, ('동영상 빠짐', set(want) ^ {x[0] for x in mv})
        for nm, l, cnt in mv:                          # 다시 읽어 확인: 데이터 = 구운 파일, 섹터 수 = 원본
            kr = open(os.path.join(mv_sub.OUT, f'disc{n}', nm + '.str'), 'rb').read(); f = open(dst, 'rb'); f.seek(l * SEC); raw = f.read(cnt * SEC); f.close()
            assert all(raw[i * SEC + 16:i * SEC + 2072] == kr[i * SEC + 16:i * SEC + 2072] for i in range(len(kr) // SEC)), nm
        print('  동영상 자막', len(mv), '편')
        # 검산: 새 이미지에서 다시 읽기
        assert disc.read('/GAME.RSC', dst) == new_rsc, '새 이미지 GAME.RSC 읽기 불일치'
        assert disc.read('/FRONT.OVL', dst) == fe, '새 이미지 FRONT.OVL 읽기 불일치'
        for nm in ('/SLUS_005.43', '/SYSTEM.CNF'):
            if nm in files: assert disc.read(nm, dst) == disc.read(nm, src), nm
        print('  →', dst, os.path.getsize(dst), 'md5', hashlib.md5(open(dst, 'rb').read()).hexdigest())
