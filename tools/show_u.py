# 전체 고유 원문 번호와 함께 보기: python tools/show_u.py <종류> <시작> <끝>
import sys, re
sys.stdout.reconfigure(encoding='utf-8')
exec(open('tools/tr_put.py', encoding='utf-8').read().split('U = uniq_all')[0].replace("k, st = sys.argv[1], int(sys.argv[2])", ""))
U = uniq_all(sys.argv[1])
for i in range(int(sys.argv[2]), min(int(sys.argv[3]), len(U))): print(i, U[i])
print('전체', len(U))
