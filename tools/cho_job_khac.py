# -*- coding: utf-8 -*-
"""
Cho job "Cap nhat field CORE" (update-core.yml) chay xong truoc khi job lay so
Viet Nam ghi vao data.js, de hai job khong cung luc day len main.

Dung GITHUB_TOKEN cua chinh lan chay (quyen actions: read), chi DOC danh sach
lan chay. Cho toi da --phut phut (mac dinh 15), het gio thi van di tiep: buoc
sau tu lay lai ban moi nhat va thu day lai neu bi tu choi.

Chay: python tools/cho_job_khac.py [--phut 15]
"""
import json
import os
import sys
import time
import urllib.request

API = os.environ.get('GITHUB_API_URL', 'https://api.github.com')
REPO = os.environ.get('GITHUB_REPOSITORY', '')
TOKEN = os.environ.get('GITHUB_TOKEN', '')
PHUT = int(sys.argv[sys.argv.index('--phut') + 1]) if '--phut' in sys.argv else 15


def dang_chay():
    n = 0
    for st in ('in_progress', 'queued'):
        url = '%s/repos/%s/actions/workflows/update-core.yml/runs?status=%s&per_page=5' % (API, REPO, st)
        req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + TOKEN,
                                                   'Accept': 'application/vnd.github+json'})
        with urllib.request.urlopen(req, timeout=20) as r:
            n += json.load(r).get('total_count', 0)
    return n


def main():
    if not (REPO and TOKEN):
        print('Khong co GITHUB_REPOSITORY/GITHUB_TOKEN, bo qua buoc cho.')
        return 0
    het = time.time() + PHUT * 60
    while True:
        try:
            n = dang_chay()
        except Exception as ex:
            print('Khong doc duoc danh sach lan chay (%s), di tiep.' % str(ex)[:120])
            return 0
        if n == 0:
            print('update-core khong chay, di tiep.')
            return 0
        if time.time() > het:
            print('update-core van chay sau %d phut, di tiep (buoc day se thu lai neu bi tu choi).' % PHUT)
            return 0
        print('update-core dang chay/cho (%d lan), doi 30 giay...' % n)
        time.sleep(30)


if __name__ == '__main__':
    sys.exit(main())
