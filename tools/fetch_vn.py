# -*- coding: utf-8 -*-
"""
Lay cac so NGUON GOC trong nuoc ma runner GitHub o My khong vao duoc.
Chay tren runner tu dat o Viet Nam (may anh Chinh, nhan `vn`), workflow
.github/workflows/update-vn.yml. Them 02/01/2027.

Nguon (chi co quan/doanh nghiep cong bo, KHONG lay qua bao):
  tc   sbv.gov.vn/vi/tỷ-giá     -> fx.nhnn_tc, fx.nhnn_san (va fx.nhnn_tran qua derive)
  lnh  sbv.gov.vn/vi/lãi-suất1  -> yield_curve.on/w1/w2/m1/m3/m6/shape,
                                   irp.gap_1m, irp.gap_vnd_usd (tinh lai)
  sjc  sjc.com.vn PriceService  -> gold.sjc_mua, gold.sjc_ban (premium qua derive)

Do cau truc 02/01/2027 bang Chrome cua anh Chinh: trang ty gia va trang lai
suat cua sbv.gov.vn tra bang so NGAY TRONG HTML (khong can chay JavaScript),
khoi <div class="bi01-wrap"> gom <h3> tieu de, <div class="bi01-subnote"> ngay,
<table class="bi01-table">. sjc.com.vn hien trang kiem tra bot cua Cloudflare
ngay ca voi Chrome that, nen nguon SJC nhieu kha nang van hong; hong thi bo qua.

NGUYEN TAC (giong tools/fetch_core.py):
  1. Khong doc duoc thi BO QUA field, giu so cu. Khong bao gio ghi so doan.
  2. Moi so qua kiem tra bien do va muc thay doi so voi so cu.
  3. Chi ghi khi ngay cong bo MOI HON ngay dang co, hoac cung ngay ma so khac.
  4. Ghi bao cao tools/last_run_vn.json.
  5. Ghi file bang '\\n' (LF) ke ca tren Windows.

Chay:  python tools/fetch_vn.py                      (ghi that)
       python tools/fetch_vn.py --dry-run            (chi in)
       python tools/fetch_vn.py --chi tc,lnh         (chi mot so nguon)
       python tools/fetch_vn.py --tu-file tc=a.html lnh=b.html sjc=c.json
                                                     (doc file thay vi mang, de thu)
"""
import datetime
import html as htmlmod
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fetch_core as FC  # noqa: E402  dung chung field_block, derive, vn(), ...

DATA = os.path.join(ROOT, 'data.js')
REPORT = os.path.join(HERE, 'last_run_vn.json')
ARGS = sys.argv[1:]
DRY = '--dry-run' in ARGS
TODAY = FC.TODAY
DSTR = FC.DSTR

URL_TC = 'https://sbv.gov.vn/vi/t%E1%BB%B7-gi%C3%A1'
URL_LNH = 'https://sbv.gov.vn/vi/l%C3%A3i-su%E1%BA%A5t1'
URL_SJC = 'https://sjc.com.vn/GoldPrice/Services/PriceService.ashx'

HDR = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                     '(KHTML, like Gecko) Chrome/131.0 Safari/537.36',
       'Accept': 'text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8',
       'Accept-Language': 'vi-VN,vi;q=0.9,en;q=0.5'}

report = {'run_at_ict': TODAY.strftime('%Y-%m-%d %H:%M:%S'), 'may': os.environ.get('RUNNER_NAME', ''),
          'ok': {}, 'skipped': {}, 'written': [], 'source_tried': {}}


def _arg_list(flag):
    if flag not in ARGS:
        return []
    out = []
    for a in ARGS[ARGS.index(flag) + 1:]:
        if a.startswith('--'):
            break
        out.append(a)
    return out


CHI = set(','.join(_arg_list('--chi')).split(',')) - {''} or {'tc', 'lnh', 'sjc'}
TU_FILE = dict(a.split('=', 1) for a in _arg_list('--tu-file') if '=' in a)


def tai(kind, url, timeout=30, data=None):
    """Tai trang. Co --tu-file thi doc file. Nhan ra trang chan cua WAF
    (F5 'Request Rejected', Cloudflare 'Just a moment') va bao loi ro rang."""
    if kind in TU_FILE:
        t = io.open(TU_FILE[kind], encoding='utf-8').read()
    else:
        req = urllib.request.Request(url, headers=HDR, data=data)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            t = r.read().decode('utf-8', 'replace')
    if 'Request Rejected' in t[:3000]:
        raise ValueError('WAF cua trang tu choi (Request Rejected), %d byte' % len(t))
    if 'Just a moment' in t[:3000] or 'challenge-platform' in t[:5000]:
        raise ValueError('Cloudflare bat kiem tra bot')
    return t


# ------------------------------------------------------------ DOC BANG bi01
class Bi01(HTMLParser):
    """Gom moi khoi <div class="bi01-wrap">: tieu de h3, dong ghi chu
    bi01-subnote va cac dong <tr> cua bang (danh sach o). Chi doc chu."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.khoi = []
        self._div = 0          # do sau div ke tu khi vao mot bi01-wrap
        self._in = None        # 'h3' | 'note' | 'td' | None
        self._note_depth = None
        self._row = None
        self._cell = None

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get('class') or ''
        if tag == 'div':
            if 'bi01-wrap' in cls.split():
                self.khoi.append({'tieu_de': '', 'ghi_chu': '', 'dong': []})
                self._div = 1
                return
            if self._div:
                self._div += 1
                if 'bi01-subnote' in cls.split():
                    self._in, self._note_depth = 'note', self._div
        if not self._div:
            return
        if tag == 'h3':
            self._in = 'h3'
        elif tag == 'tr':
            self._row = []
        elif tag in ('td', 'th') and self._row is not None:
            self._cell = []
        elif tag == 'br' and self._cell is not None:
            self._cell.append(' ')

    def handle_endtag(self, tag):
        if not self._div:
            return
        if tag == 'div':
            if self._in == 'note' and self._div == self._note_depth:
                self._in = None
            self._div -= 1
        elif tag == 'h3' and self._in == 'h3':
            self._in = None
        elif tag in ('td', 'th') and self._cell is not None:
            self._row.append(re.sub(r'\s+', ' ', ''.join(self._cell)).strip())
            self._cell = None
        elif tag == 'tr' and self._row is not None:
            if self._row:
                self.khoi[-1]['dong'].append(self._row)
            self._row = None

    def handle_data(self, data):
        if not self._div:
            return
        k = self.khoi[-1]
        if self._cell is not None:
            self._cell.append(data)
        elif self._in == 'h3':
            k['tieu_de'] += data
        elif self._in == 'note':
            k['ghi_chu'] += data


def doc_bi01(h):
    p = Bi01()
    p.feed(h)
    for k in p.khoi:
        k['tieu_de'] = re.sub(r'\s+', ' ', k['tieu_de']).strip()
        k['ghi_chu'] = re.sub(r'\s+', ' ', k['ghi_chu']).strip()
    return p.khoi


def so_vn(s):
    """'25.706 VND' -> 25706.0 · '0,33' -> 0.33 · '836.382,0' -> 836382.0"""
    m = re.search(r'-?\d{1,3}(?:\.\d{3})+(?:,\d+)?|-?\d+(?:,\d+)?', s or '')
    if not m:
        raise ValueError('khong thay so trong %r' % (s or '')[:40])
    return float(m.group(0).replace('.', '').replace(',', '.'))


def ngay(s):
    m = re.search(r'(\d{2})/(\d{2})/(\d{4})', s or '')
    if not m:
        raise ValueError('khong thay ngay trong %r' % (s or '')[:60])
    return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))


# -------------------------------------------------------------- PARSER
def parse_tc(h):
    """-> {'tc': 25706, 'ngay_ap_dung': date, 'so_vb': '561/TB-NHNN', 'ngay_vb': date}"""
    for k in doc_bi01(h):
        if k['tieu_de'].lower() != 'tỷ giá trung tâm':
            continue
        if 'áp dụng cho ngày' not in k['ghi_chu']:
            raise ValueError('khoi ty gia trung tam khong ghi ngay ap dung: %r' % k['ghi_chu'][:80])
        out = {'ngay_ap_dung': ngay(k['ghi_chu'].split('áp dụng cho ngày', 1)[1])}
        for r in k['dong']:
            if len(r) < 2:
                continue
            nhan = r[0].lower()
            if 'đô la mỹ' in nhan:
                out['tc'] = so_vn(r[1])
            elif 'số văn bản' in nhan:
                out['so_vb'] = r[1]
            elif 'ngày ban hành' in nhan:
                out['ngay_vb'] = ngay(r[1])
        if 'tc' not in out:
            raise ValueError('khong thay dong 1 Do la My trong bang ty gia trung tam')
        return out
    raise ValueError('khong thay khoi "Tỷ giá trung tâm" (trang doi cau truc?)')


KY_HAN = {'qua đêm': 'on', '1 tuần': 'w1', '2 tuần': 'w2', '1 tháng': 'm1', '3 tháng': 'm3', '6 tháng': 'm6'}
NHAN = {'on': 'Qua dem', 'w1': '1 tuan', 'w2': '2 tuan', 'm1': '1 thang', 'm3': '3 thang', 'm6': '6 thang'}


def parse_lnh(h):
    """-> {'ngay': date, 'ky': {'on': (ls, doanh_so), ...}, 'tham_chieu': {'m6': 'ghi chu (*)'}}
    Dong co dau (*) la so THAM CHIEU cua mot ngay truoc, khong phai phien ngay ap dung: bo qua."""
    for k in doc_bi01(h):
        if 'liên ngân hàng' not in k['tieu_de'].lower():
            continue
        if 'Ngày áp dụng' not in k['ghi_chu']:
            continue
        out = {'ngay': ngay(k['ghi_chu']), 'ky': {}, 'tham_chieu': {}}
        chu_thich = ''
        for r in k['dong']:
            if r and r[0].lower().startswith('ghi chú'):
                chu_thich = ' '.join(r[1:]).strip()
        for r in k['dong']:
            if len(r) < 2:
                continue
            f = KY_HAN.get(r[0].strip().lower())
            if not f:
                continue
            if '(*)' in ' '.join(r[1:]):
                out['tham_chieu'][f] = chu_thich or '(*)'
                continue
            ls = so_vn(r[1])
            ds = so_vn(r[2]) if len(r) > 2 and re.search(r'\d', r[2]) else None
            out['ky'][f] = (ls, ds)
        if not out['ky']:
            raise ValueError('bang lien ngan hang khong co ky han nao doc duoc')
        return out
    raise ValueError('khong thay khoi "Lãi suất thị trường liên ngân hàng" co ngay ap dung')


def parse_sjc(t):
    """PriceService.ashx cua SJC (JSON). Chua thu duoc tu Viet Nam: cau truc theo
    tools/probe_sources.py. Chon dong 'SJC ... 1L', uu tien chi nhanh Ho Chi Minh.
    Don vi: chap nhan dong/luong (50-300 trieu) hoac nghin dong/luong (50.000-300.000)."""
    js = json.loads(t)
    rows = js.get('data') or []
    cand = [r for r in rows if 'SJC' in str(r.get('TypeName', '')) and '1L' in str(r.get('TypeName', ''))]
    hcm = [r for r in cand if 'Hồ Chí Minh' in str(r.get('BranchName', ''))]
    if not (hcm or cand):
        raise ValueError('khong thay dong vang mieng SJC 1L trong %d dong' % len(rows))
    r = (hcm or cand)[0]

    def gia(k_list):
        for k in k_list:
            if r.get(k) not in (None, ''):
                v = float(str(r[k]).replace(',', ''))
                if 50e3 <= v <= 300e3:
                    v *= 1000
                if not 50e6 <= v <= 300e6:
                    raise ValueError('gia SJC %s=%r ngoai bien' % (k, r[k]))
                return v
        raise ValueError('dong SJC thieu gia %s' % k_list)
    mua, ban = gia(('BuyValue', 'Buy')), gia(('SellValue', 'Sell'))
    if not mua < ban:
        raise ValueError('gia mua %s khong nho hon gia ban %s' % (mua, ban))
    ng = None
    for k in ('latestDate', 'LatestDate', 'date'):
        if js.get(k):
            try:
                ng = ngay(str(js[k]))
            except ValueError:
                pass
    return {'mua': mua, 'ban': ban, 'ngay': ng, 'loai': str(r.get('TypeName', ''))[:40],
            'chi_nhanh': str(r.get('BranchName', ''))[:30]}


# -------------------------------------------------------------- GHI
def ghi(d, dom, fn, gia_tri, ngay_qs, src, note, tier='OFFICIAL'):
    """Thay value/updated/source/note cua mot field. Giu kieu: field dang la so
    thi ghi so, dang la chuoi thi ghi chuoi."""
    loc = FC.field_block(d, dom, fn)
    if not loc:
        raise KeyError(dom + '.' + fn)
    b0, e0, b1, e1, blk = loc
    b = blk[b1:e1]
    la_so = re.search(r'value:\s*-?[\d.]+\s*,', b) is not None
    lit = str(gia_tri) if la_so else '"' + str(gia_tri) + '"'
    b = re.sub(r'value:\s*("(?:[^"\\]|\\.)*"|-?[\d.]+)', lambda m: 'value: ' + lit, b, count=1)
    b = re.sub(r'updated:\s*"[^"]*"', 'updated: "%s"' % ngay_qs.strftime('%d/%m/%Y'), b, count=1)
    b = re.sub(r'source:\s*"(?:[^"\\]|\\.)*"',
               lambda m: 'source: "[%s] auto %s"' % (tier, src.replace('"', "'")), b, count=1)
    b = re.sub(r'note:\s*"(?:[^"\\]|\\.)*"',
               lambda m: 'note: "%s"' % note.replace('\\', '').replace('"', "'"), b, count=1)
    return d[:b0] + blk[:b1] + b + blk[e1:] + d[e0:]


def con_moi(d, dom, fn, ngay_moi, gia_moi):
    """True neu nen ghi: ngay moi hon, hoac cung ngay ma so khac."""
    cu = FC.current_number(d, dom, fn)
    dcu = FC.field_updated(d, dom, fn)
    if dcu is None or ngay_moi > dcu:
        return True
    return ngay_moi == dcu and (cu is None or abs(cu - gia_moi) > 1e-9)


def kiem_tuoi(ng, toi_da):
    tuoi = (TODAY.date() - ng).days
    if tuoi < -1:
        raise ValueError('ngay %s o tuong lai' % ng)
    if tuoi > toi_da:
        raise ValueError('ngay %s da cu %d ngay (> %d)' % (ng, tuoi, toi_da))


def lech_qua(cu, moi, nguong):
    return cu and cu > 0 and abs(moi - cu) / cu > nguong


def lam_tc(d):
    kq = parse_tc(tai('tc', URL_TC))
    tc, ng = kq['tc'], kq['ngay_ap_dung']
    kiem_tuoi(ng, 7)
    if not 20000 < tc < 35000:
        raise ValueError('TC %s ngoai bien 20.000-35.000' % tc)
    cu = FC.current_number(d, 'fx', 'nhnn_tc')
    if lech_qua(cu, tc, 0.03):
        raise ValueError('TC %s lech > 3%% so so cu %s, can kiem tra tay' % (tc, cu))
    if not con_moi(d, 'fx', 'nhnn_tc', ng, tc):
        report['skipped']['fx.nhnn_tc'] = 'KHONG DOI: TC %s ap dung %s da co' % (FC.vn_int(tc), ng)
        return d
    vb = ('%s ngay %s' % (kq.get('so_vb', '?'), kq['ngay_vb'].strftime('%d/%m/%Y'))) if kq.get('ngay_vb') else kq.get('so_vb', '?')
    src = 'NHNN sbv.gov.vn Ty gia trung tam ap dung ngay %s, thong bao %s' % (ng.strftime('%d/%m/%Y'), vb)
    delta = '' if not cu else ', %+d dong so so truoc %s' % (tc - cu, FC.vn_int(cu))
    d = ghi(d, 'fx', 'nhnn_tc', int(tc), ng, src,
            'TU DONG (tools/fetch_vn.py, may o VN) chay %s: TC %s ap dung %s%s.' % (DSTR, FC.vn_int(tc), ng.strftime('%d/%m/%Y'), delta))
    san = int(round(tc * 0.95))
    d = ghi(d, 'fx', 'nhnn_san', san, ng, 'TC %s x 0,95 (%s)' % (FC.vn_int(tc), ng.strftime('%d/%m')),
            'TU DONG tinh: san -5%% = %s x 0,95 = %s, theo ngay TC %s.' % (FC.vn_int(tc), FC.vn_int(san), ng.strftime('%d/%m/%Y')),
            tier='DERIVED')
    report['ok']['fx.nhnn_tc'] = {'old': cu, 'new': tc, 'ngay_ap_dung': str(ng), 'van_ban': vb}
    report['ok']['fx.nhnn_san'] = {'new': san}
    report['written'] += ['fx.nhnn_tc', 'fx.nhnn_san']
    return d


def _usd(d, ky):
    loc = FC.field_block(d, 'irp', 'thuc_te')
    if not loc:
        return None
    m = re.search(r'value:\s*"([^"]*)"', loc[4][loc[2]:loc[3]])
    mm = re.search(re.escape(ky) + r'\s+(\d+,\d+)', m.group(1) if m else '')
    return float(mm.group(1).replace(',', '.')) if mm else None


def lam_lnh(d):
    kq = parse_lnh(tai('lnh', URL_LNH))
    ng = kq['ngay']
    kiem_tuoi(ng, 10)
    ghi_dc = []
    for f, (ls, ds) in kq['ky'].items():
        if not 0 <= ls <= 30:
            report['skipped']['yield_curve.' + f] = 'NGOAI BIEN 0-30%%: %s' % ls
            continue
        if not con_moi(d, 'yield_curve', f, ng, ls):
            report['skipped']['yield_curve.' + f] = 'KHONG DOI: %s phien %s da co' % (ls, ng)
            continue
        cu = FC.current_number(d, 'yield_curve', f)
        note = 'TU DONG (tools/fetch_vn.py, may o VN) chay %s: %s %s%%%s, phien %s.%s' % (
            DSTR, NHAN[f], FC.vn(ls, 2), (', doanh so %s ty' % FC.vn_int(ds)) if ds is not None else '',
            ng.strftime('%d/%m/%Y'), (' So truoc: %s.' % FC.vn(cu, 2)) if cu is not None else '')
        d = ghi(d, 'yield_curve', f, FC.vn(ls, 2), ng,
                'NHNN sbv.gov.vn Lai suat thi truong lien ngan hang, ngay ap dung %s' % ng.strftime('%d/%m/%Y'), note)
        report['ok']['yield_curve.' + f] = {'old': cu, 'new': ls, 'doanh_so': ds, 'ngay': str(ng)}
        report['written'].append('yield_curve.' + f)
        ghi_dc.append(f)
    for f, c in kq['tham_chieu'].items():
        report['skipped']['yield_curve.' + f] = 'DONG (*) la so tham chieu ngay truoc, khong ghi: %s' % c[:80]
    if not ghi_dc:
        return d
    # Duong cong tom tat va hai gap tinh tu duong cong: phai tinh lai ngay, neu
    # khong check_all [7] bao irp.gap_1m lech VND 1M.
    cv = lambda f: FC.vn(FC.current_number(d, 'yield_curve', f), 2) if FC.current_number(d, 'yield_curve', f) is not None else '-'
    dn = lambda f: FC.field_updated(d, 'yield_curve', f)
    phan = []
    for f, nh in (('on', 'O/N'), ('w1', '1T'), ('w2', '2T'), ('m1', '1M'), ('m3', '3M'), ('m6', '6M')):
        phan.append('%s %s%s' % (nh, cv(f), '' if dn(f) == ng else ' (%s)' % (dn(f).strftime('%d/%m') if dn(f) else '?')))
    d = ghi(d, 'yield_curve', 'shape', 'DUONG CONG %s (NHNN): %s' % (ng.strftime('%d/%m'), ' · '.join(phan)), ng,
            'NHNN sbv.gov.vn, tom tat tu cac field yield_curve',
            'TU DONG ghep tu yield_curve.* sau khi lay phien %s. Ky han ghi ngay trong ngoac la so cua phien khac.'
            % ng.strftime('%d/%m/%Y'), tier='DERIVED')
    for fn, vnd_f, usd_k, ten in (('gap_1m', 'm1', '1M', 'Gap CCS 1M'), ('gap_vnd_usd', 'on', 'O/N', 'Gap CCS qua dem')):
        v, u = FC.current_number(d, 'yield_curve', vnd_f), _usd(d, usd_k)
        if v is None or u is None or dn(vnd_f) != ng:
            report['skipped']['irp.' + fn] = 'BO QUA: thieu VND %s phien %s hoac USD %s trong irp.thuc_te' % (vnd_f, ng, usd_k)
            continue
        du = FC.field_updated(d, 'irp', 'thuc_te')
        g = round(v - u, 2)
        d = ghi(d, 'irp', fn, FC.vn(g, 2), ng,
                'VND %s %s (NHNN %s) - USD %s %s (irp.thuc_te %s)' % (usd_k, FC.vn(v, 2), ng.strftime('%d/%m'), usd_k, FC.vn(u, 2), du.strftime('%d/%m') if du else '?'),
                'TU DONG tinh: %s = %s - %s = %s dpt. Chan VND phien %s, chan USD %s (nhap tay).' % (
                    ten, FC.vn(v, 2), FC.vn(u, 2), FC.vn(g, 2), ng.strftime('%d/%m/%Y'), du.strftime('%d/%m/%Y') if du else '?'),
                tier='DERIVED')
        report['ok']['irp.' + fn] = {'new': g}
        report['written'].append('irp.' + fn)
    return d


def lam_sjc(d):
    body = None if 'sjc' in TU_FILE else b'method=GetCurrentGoldPricesByBranch&BranchId=1'
    kq = parse_sjc(tai('sjc', URL_SJC, data=body))
    ng = kq['ngay'] or TODAY.date()
    kiem_tuoi(ng, 3)
    for fn, v in (('sjc_mua', kq['mua']), ('sjc_ban', kq['ban'])):
        cu = FC.current_number(d, 'gold', fn)
        if lech_qua(cu, v, 0.15):
            report['skipped']['gold.' + fn] = 'LECH > 15%% so so cu %s (moi %s), can kiem tra tay' % (cu, v)
            continue
        if not con_moi(d, 'gold', fn, ng, v):
            report['skipped']['gold.' + fn] = 'KHONG DOI: %s ngay %s da co' % (v, ng)
            continue
        d = ghi(d, 'gold', fn, FC.vn_int(v), ng, 'SJC sjc.com.vn PriceService, %s, %s' % (kq['loai'], kq['chi_nhanh']),
                'TU DONG (tools/fetch_vn.py, may o VN) chay %s: SJC %s %s trieu/luong, ngay %s%s.' % (
                    DSTR, 'mua' if fn == 'sjc_mua' else 'ban', FC.vn(v / 1e6, 1), ng.strftime('%d/%m/%Y'),
                    '' if kq['ngay'] else ' (nguon khong ghi ngay, lay ngay chay)'), tier='PRIMARY')
        report['ok']['gold.' + fn] = {'old': cu, 'new': v, 'ngay': str(ng)}
        report['written'].append('gold.' + fn)
    return d


VIEC = [('tc', 'fx.nhnn_tc', lam_tc), ('lnh', 'yield_curve', lam_lnh), ('sjc', 'gold.sjc', lam_sjc)]


def main():
    d = io.open(DATA, encoding='utf-8').read()
    for kind, nhan, fn in VIEC:
        if kind not in CHI:
            continue
        for lan in (1, 2):
            try:
                d = fn(d)
                report['source_tried'][nhan] = 'OK' + (' (lan 2)' if lan == 2 else '')
                break
            except Exception as ex:
                msg = '%s %s' % (type(ex).__name__, str(ex)[:160])
                report['source_tried'][nhan] = msg
                # Trang doi cau truc hay so ngoai bien thi thu lai cung vo ich.
                if lan == 2 or isinstance(ex, (ValueError, KeyError)) and 'WAF' not in msg:
                    report['skipped'][nhan] = 'LOI: ' + msg
                    break
                time.sleep(5)

    if report['written']:
        d = FC.derive(d)      # tran bien do, ap luc ty gia, premium SJC, signal B
        report['derived'] = FC.report.get('derived', {})
        cu = re.search(r'(\n  meta:\s*\{.*?\bdate:\s*")([^"]*)(")', d, re.S)
        if cu:
            d = d[:cu.start(2)] + DSTR + d[cu.end(2):]
    report['summary'] = '%d ghi / %d bo qua' % (len(report['written']), len(report['skipped']))
    out = json.dumps(report, ensure_ascii=False, indent=2, default=str)
    print(out)
    if DRY:
        return 0
    if report['written']:
        with io.open(DATA, 'w', encoding='utf-8', newline='\n') as f:
            f.write(d)
        try:
            r = subprocess.run(['node', os.path.join(HERE, 'gen_history.js')],
                               capture_output=True, text=True, timeout=60)
            print((r.stdout or '').strip() or ('gen_history loi: ' + (r.stderr or '')[:200]))
        except Exception as ex:
            print('gen_history khong chay duoc: %s' % ex)
    with io.open(REPORT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(out + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
