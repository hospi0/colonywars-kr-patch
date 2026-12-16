# -*- coding: utf-8 -*-
"""동영상 STR(두 장) → raw 2352 섹터 사본 work/movie/<장>/<이름>.str + 소리 wav (2026-12-16)
  utils/ps1/str_extract.py 방식(섹터 통째) → ffmpeg psxstr. 같은 이름이 두 장에 있으면(LOGO 등) 바이트 같은지 대조
  python tools/mv_dump.py"""
import os, sys, subprocess, json, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import disc
U = r'C:\claude\utils\ps1'
def main():
    info = {}
    for n in (0, 1):
        p = disc.bin_path(n); f = open(p, 'rb'); od = os.path.join(ROOT, 'work', 'movie', 'disc%d' % n); os.makedirs(od, exist_ok=True)
        for nm, l, s in disc.files(p):
            if not nm.upper().endswith('.STR'): continue
            k = os.path.basename(nm)[:-4]; ns = (s + 2047) // 2048; f.seek(l * 2352); raw = f.read(ns * 2352)
            q = os.path.join(od, k + '.str'); open(q, 'wb').write(raw); w = os.path.join(od, k + '.wav')
            subprocess.run([os.path.join(U, 'ffmpeg.exe'), '-v', 'error', '-y', '-f', 'psxstr', '-i', q, '-vn', w], check=True)
            pr = json.loads(subprocess.run([os.path.join(U, 'ffprobe.exe'), '-v', 'error', '-f', 'psxstr', '-show_streams', '-show_format', '-of', 'json', q], capture_output=True, text=True).stdout)
            v = [x for x in pr['streams'] if x['codec_type'] == 'video'][0]; a = [x for x in pr['streams'] if x['codec_type'] == 'audio']
            info['%d/%s' % (n, k)] = dict(lba=l, sectors=ns, md5=hashlib.md5(raw).hexdigest(), w=v['width'], h=v['height'], fps=v.get('r_frame_rate'),
                                          dur=round(float(pr['format'].get('duration', 0)), 1), audio=(a[0]['sample_rate'], a[0]['channels']) if a else None)
            print(n, k, info['%d/%s' % (n, k)])
    json.dump(info, open(os.path.join(ROOT, 'work', 'movie', 'info.json'), 'w'), indent=1)
if __name__ == '__main__': main()
