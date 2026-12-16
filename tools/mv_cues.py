# -*- coding: utf-8 -*-
r"""동영상 자막 구간 나누기 (2026-12-16) — work/movie/mv_words.json(낱말 시각) → work/movie/cues_en.tsv
  문장 끝(. ? !)에서 나누고, 7초·영어 90자 넘는 문장은 쉼표·접속어 앞에서 더 나눔.
  끝 = 마지막 낱말 끝 + 0.3초(다음 구간 시작 −0.05 까지) · 최소 1.2초
  번역은 data/sub/movie_ko.tsv(이름·시작·끝·한글) — 이 표의 시각을 그대로 옮겨 씀
  python tools/mv_cues.py"""
import json, os, re, sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAXS, MAXC = 7.0, 90
SKIP = {'disc0/LOGO', 'disc1/LOGO'}


def split_long(ws):
    """ws = [(a,b,낱말)] 한 문장 → 길면 쉼표·접속어 앞에서 나눔(재귀, 가장 가운데 가까운 자리)"""
    text = ''.join(w[2] for w in ws).strip()
    if ws[-1][1] - ws[0][0] <= MAXS and len(text) <= MAXC or len(ws) < 6: return [ws]
    cand = []
    for i in range(4, len(ws) - 3):                  # 조각마다 4낱말 이상
        if ws[i - 1][2].rstrip().endswith((',', ';', ':')): cand.append(i)
        elif ws[i][2].strip().lower() in ('and', 'but', 'then', 'before', 'as', 'while', 'until', 'where', 'which', 'who', 'though'): cand.append(i)
    if not cand:                                   # 쉼표·접속어가 없으면 가장 크게 쉬는 자리
        rg = range(4, len(ws) - 3)
        if not rg: return [ws]
        cand = [max(rg, key=lambda i: ws[i][0] - ws[i - 1][1])]
    mid = (ws[0][0] + ws[-1][1]) / 2
    i = min(cand, key=lambda i: abs(ws[i][0] - mid))
    return split_long(ws[:i]) + split_long(ws[i:])


def main():
    W = json.load(open(os.path.join(ROOT, 'work', 'movie', 'mv_words.json'), encoding='utf-8'))
    out = []
    for n in sorted(W):
        if n in SKIP or not W[n]: continue
        sents, cur = [], []
        ws = [[max(a, b - 1.2), b, t] for a, b, t in W[n]]          # 음악 위로 늘어진 낱말 시각 당김
        for k, w in enumerate(ws):
            if cur and w[0] - cur[-1][1] > 1.5:                               # 1.5초 넘게 쉬면 나눔
                if len(cur) <= 2:                                              # 문장 첫 낱말만 앞 시각에 붙은 것 → 다음 낱말 앞으로
                    for j, x in enumerate(cur): x[0] = x[1] = w[0] - 0.3 * (len(cur) - j)
                else: sents.append(cur); cur = []
            cur.append(w)
            if re.search(r'[.?!]["\']?$', w[2].strip()): sents.append(cur); cur = []
        if cur: sents.append(cur)
        cues = [c for s in sents for c in split_long(s)]
        k = 0                                             # 두 낱말 이하 조각 → 문장이 이어지는 쪽에 붙임
        while k < len(cues):
            c = cues[k]; end_p = re.search(r'[.?!]["\']?$', c[-1][2].strip())
            if len(c) <= 2 and len(cues) > 1:
                prev_open = k > 0 and not re.search(r'[.?!]["\']?$', cues[k - 1][-1][2].strip())
                if prev_open or (k > 0 and end_p and k + 1 == len(cues)): cues[k - 1] += c; del cues[k]; continue
                if not end_p and k + 1 < len(cues): cues[k + 1] = c + cues[k + 1]; del cues[k]; continue
            k += 1
        rows = []
        for k, c in enumerate(cues):
            a = c[0][0]; b = c[-1][1] + 0.3
            b = max(b, a + 1.2)
            if k + 1 < len(cues): b = min(b, cues[k + 1][0][0] - 0.05)
            rows.append((n, round(a, 2), round(b, 2), ''.join(w[2] for w in c).strip()))
        out += rows
    p = os.path.join(ROOT, 'work', 'movie', 'cues_en.tsv')
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# 이름\t시작\t끝\t영어\n')
        for r in out: f.write('%s\t%.2f\t%.2f\t%s\n' % r)
    print('구간', len(out), '→', p)


if __name__ == '__main__': main()
