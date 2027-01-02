# -*- coding: utf-8 -*-
"""
Mot lan chay cua job lay so Viet Nam (.github/workflows/update-vn.yml):
lay ban main moi nhat -> tools/fetch_vn.py -> check_all truoc-commit ->
commit -> day len. Bi tu choi khi day (job khac vua day) thi LAM LAI TU DAU
tren ban moi, toi da 3 lan. Khong rebase: data.js va history.js co dong sat
nhau ma ca hai job cung sua (vd fx.ap_luc_tong_hop), rebase se xung dot.

Viet bang Python thay vi bash de chay duoc tren Windows ma khong can Git Bash.
Chay: python tools/chay_vn.py  [tham so chuyen cho fetch_vn.py, vd --tu-file ... de thu]
"""
import io
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def git(*a, check=True):
    print('+ git ' + ' '.join(a), flush=True)
    r = subprocess.run(['git'] + list(a), cwd=ROOT)
    if check and r.returncode:
        raise SystemExit('git %s loi (ma %d)' % (a[0], r.returncode))
    return r.returncode


def chay(*a):
    print('+ ' + ' '.join(a), flush=True)
    return subprocess.run([PY] + list(a), cwd=ROOT).returncode


def main():
    git('config', 'user.name', 'macro-dashboard-bot')
    git('config', 'user.email', '41898282+github-actions[bot]@users.noreply.github.com')
    for lan in (1, 2, 3):
        git('fetch', '--quiet', '--depth=1', 'origin', 'main')
        git('reset', '--quiet', '--hard', 'origin/main')
        chay('tools/fetch_vn.py', *sys.argv[1:])   # tham so them (vd --tu-file) chi de thu
        if chay('tools/check_all.py', '--pha', 'truoc-commit'):
            print('::error::check_all truoc-commit FAIL, khong commit')
            return 1
        git('add', 'data.js', 'history.js')
        if git('diff', '--cached', '--quiet', check=False) == 0:
            print('Khong co so moi tu nguon VN.')
            return 0
        git('add', 'tools/last_run_vn.json')
        sm = json.load(io.open(os.path.join(ROOT, 'tools', 'last_run_vn.json'), encoding='utf-8'))['summary']
        git('commit', '-q', '-m', 'auto VN: nguon goc trong nuoc (%s)' % sm)
        if git('push', 'origin', 'HEAD:main', check=False) == 0:
            return 0
        print('::warning::Day len bi tu choi (lan %d), lay ban moi va lam lai.' % lan)
        time.sleep(20)
    return 1


if __name__ == '__main__':
    sys.exit(main())
