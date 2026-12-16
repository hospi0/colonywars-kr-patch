# -*- coding: utf-8 -*-
"""자료실(System Database) 음성 DATABASE.PAK(XA 32채널 교차, 부머리 (1, 채널, 0x64, 4) = 모노 18.9 kHz) → 클립 wav
  목차 = DATABASE.INF «STDT»: u32 수(402) + 항목 24B (시작 섹터, 마지막 섹터, 0xBF000000, ?, 섹터 수, 섹터 수×64)
  클립 i = 시작 + 32k (k < 섹터 수) 섹터들(XA 채널 번호는 클립마다 매긴 값 0~, 32 고정 아님). 채널 255 = 채움.
  섹터를 모아 ffmpeg psxstr 로 풂(뉴클리어 스트라이크 tools/xa_dump.py 방식). 2026-12-16
  python tools/db_dump.py → work/voice/db/db_iii.wav + work/voice/db.tsv(번호·채널·시작·섹터 수·초)"""
import os, sys, subprocess, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import disc
FF = r'C:\claude\utils\ps1\ffmpeg.exe'


def main():
    p = disc.bin_path(0); l, s = [(l, s) for n, l, s in disc.files(p) if n == '/DATABASE.PAK'][0]; ns = (s + 2047) // 2048
    od = os.path.join(ROOT, 'work', 'voice', 'db'); os.makedirs(od, exist_ok=True)
    f = open(p, 'rb'); f.seek(l * 2352); raw = f.read(ns * 2352)
    import struct
    inf = open(os.path.join(ROOT, 'work', 'rsc', 'DATABASE.INF'), 'rb').read(); assert inf[:4] == b'STDT'
    E = [struct.unpack_from('<6I', inf, 8 + 24 * i) for i in range(struct.unpack_from('<I', inf, 4)[0])]
    tmp = tempfile.mkdtemp(); rows = []
    try:
        for i, (st, en, _, _, n, nb) in enumerate(E):
            assert en == st + 32 * (n - 1) and nb == n * 64, (i, st, en, n)
            secs = [raw[x * 2352:(x + 1) * 2352] for x in range(st, en + 1, 32)]
            assert len({q[17] for q in secs}) == 1 and all(q[18] & 4 for q in secs), ('클립 안 채널 섞임', i)
            # ffmpeg 은 채널 32 이상을 못 받음 → 추출용 사본만 채널 0 (소리 자료는 그대로)
            q = os.path.join(tmp, 'c.str'); open(q, 'wb').write(b''.join(x[:17] + b'\0' + x[18:21] + b'\0' + x[22:] for x in secs))
            w = os.path.join(od, 'db_%03d.wav' % i)
            subprocess.run([FF, '-v', 'error', '-y', '-f', 'psxstr', '-i', q, w], check=True)
            rows.append((i, secs[0][17], st, n, round(n * 4032 / 18900 * 1.0, 2)))
    finally:
        shutil.rmtree(tmp)
    open(os.path.join(ROOT, 'work', 'voice', 'db.tsv'), 'w', encoding='utf-8').write(
        'id\tch\tstart\tsectors\tsec\n' + ''.join('\t'.join(map(str, x)) + '\n' for x in rows))
    print('클립', len(rows), '섹터', sum(x[3] for x in rows), '분', round(sum(x[4] for x in rows) / 60, 1))


if __name__ == '__main__':
    main()
