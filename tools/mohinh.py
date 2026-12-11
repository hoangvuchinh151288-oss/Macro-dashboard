# -*- coding: utf-8 -*-
"""
Phep tinh cua cac mo hinh co field dan xuat, KHAI MOT NOI.

fetch_core.py (ghi field moi ngay) va check_all.py (kiem field khop phep tinh)
cung goi cac ham o day, de hai noi khong the tinh lech nhau.
Ham thuan: chi nhan so, khong doc file, khong goi mang.

Chay tay:  python3 tools/mohinh.py            in gia tri hien tai + kiem tra lich su
           python3 tools/mohinh.py --backtest  them bang kiem tra chieu VCB 5 phien

Mo hinh trong file:
  ap_luc_ty_gia  chi so ap luc ty gia tong hop (models.json -> ap_luc_ty_gia)
  premium_sjc    chenh vang SJC so gia the gioi quy doi (models.json -> gold_premium)
  cpi_nhom       tong hop CPI tu 11 nhom theo quyen so GSO (models.json -> cpi_nhom)
  signal_b       dieu kien that chinh sach B1/B2/B3 (models.json -> signal_b)
"""
import datetime

# ------------------------------------------------------------ hang so khai bao
# Nguong cham diem thanh phan. Day la LUA CHON CUA NGUOI LAP MO HINH (11/12/2026),
# khong uoc luong tu du lieu; khai lai o models.json -> ap_luc_ty_gia.thanh_phan.
ROOM_0, ROOM_100 = 2.0, 0.5          # % khoang cach VCB ban toi tran: >=2% -> 0 diem, <=0,5% -> 100
DTC_0, DTC_100 = -0.5, 0.5           # % thay doi TC 28 ngay: -0,5% -> 0 diem, +0,5% -> 100
SPREAD_0, SPREAD_100 = -200, 200     # dong, cho tu do ban - VCB ban
MUC_THAP, MUC_CAO = 35, 65
NGAY_LUI_TC = 28                     # ~20 phien
TUOI_TOI_DA = 3                      # ngay: VCB va gia tu do cu hon ngay tham chieu qua muc nay bi loai
TUOI_TC = 7                          # TC NHNN doi vai dong/ngay va history.js chi luu ~2 diem/tuan
OZ_MOI_LUONG = 37.5 / 31.1034768     # 1,20565 troy ounce / luong

# Quyen so ro CPI 2025-2030 (goc 2024), Cuc Thong ke, infographic CPI T1/2026.
QUYEN_SO = {
    'an_uong': 35.82, 'do_uong': 1.75, 'may_mac': 3.52, 'nha_o': 22.70,
    'thiet_bi': 5.14, 'y_te': 4.66, 'giao_thong': 9.98, 'tt_tt': 3.74,
    'giao_duc': 5.97, 'van_hoa': 3.14, 'khac': 3.58,
}
TEN_NHOM = {
    'an_uong': 'Hang an va DV an uong', 'do_uong': 'Do uong va thuoc la',
    'may_mac': 'May mac, mu non, giay dep', 'nha_o': 'Nha o, dien nuoc, chat dot, VLXD',
    'thiet_bi': 'Thiet bi va do dung gia dinh', 'y_te': 'Thuoc va dich vu y te',
    'giao_thong': 'Giao thong', 'tt_tt': 'Thong tin va truyen thong', 'giao_duc': 'Giao duc',
    'van_hoa': 'Van hoa, giai tri, du lich', 'khac': 'Hang hoa va dich vu khac',
}
# Nhan dung trong value cua cpi.nhom_mom va cpi.nhom_mom_cungky (data.js).
NHAN_NHOM = {
    'An uong': 'an_uong', 'Do uong': 'do_uong', 'May mac': 'may_mac', 'Nha o': 'nha_o',
    'Thiet bi': 'thiet_bi', 'Y te': 'y_te', 'Giao thong': 'giao_thong', 'TT-TT': 'tt_tt',
    'Giao duc': 'giao_duc', 'Van hoa': 'van_hoa', 'Khac': 'khac',
}
# Nhom co kenh du lieu rieng; nhom khac giu MoM cung thang nam truoc.
NHOM_CO_KENH = ('giao_thong',)


def _kep(x):
    return max(0.0, min(100.0, x))


# ------------------------------------------------------------ ap luc ty gia
def diem_room(tran, vcb):
    room = (tran - vcb) / tran * 100
    return room, _kep((ROOM_0 - room) / (ROOM_0 - ROOM_100) * 100)


def diem_dtc(tc, tc_truoc):
    d = (tc / tc_truoc - 1) * 100
    return d, _kep((d - DTC_0) / (DTC_100 - DTC_0) * 100)


def diem_spread(spread):
    return spread, _kep((spread - SPREAD_0) / (SPREAD_100 - SPREAD_0) * 100)


def muc(idx):
    if idx is None:
        return 'khong du so'
    return 'thap' if idx < MUC_THAP else ('cao' if idx > MUC_CAO else 'trung tinh')


def ap_luc(tc=None, tc_truoc=None, vcb=None, tu_do=None):
    """Tra ve {'chi_so', 'muc', 'thanh_phan': [(ten, gia_tri, diem)]}.
    Thanh phan nao thieu so thi bo, chi so = binh quan thanh phan con lai.
    Can it nhat 2 thanh phan."""
    tp = []
    if tc and vcb:
        r, s = diem_room(round(tc * 1.05), vcb)
        tp.append(('room_tran', r, s))
    if tc and tc_truoc:
        r, s = diem_dtc(tc, tc_truoc)
        tp.append(('dtc_28n', r, s))
    if tu_do and vcb:
        r, s = diem_spread(tu_do - vcb)
        tp.append(('spread', r, s))
    if len(tp) < 2:
        return {'chi_so': None, 'muc': muc(None), 'thanh_phan': tp}
    idx = round(sum(s for _, _, s in tp) / len(tp))
    return {'chi_so': idx, 'muc': muc(idx), 'thanh_phan': tp}


def _iso(x):
    return datetime.date.fromisoformat(x) if isinstance(x, str) else x


def gia_tai(H, khoa, ngay, tuoi=TUOI_TOI_DA):
    """Diem cuoi cung cua chuoi H[khoa] co ngay <= ngay va khong cu hon `tuoi` ngay."""
    ngay = _iso(ngay)
    best = None
    for ng, gt, _ in H.get(khoa, []):
        d = _iso(ng)
        if d <= ngay and isinstance(gt, (int, float)):
            best = (d, gt)
    if best and (ngay - best[0]).days <= tuoi:
        return best
    return None


def ap_luc_tai_ngay(H, ngay):
    """Tinh chi so tai mot ngay chi tu history.js."""
    ngay = _iso(ngay)
    tc = gia_tai(H, 'nhnn_tc', ngay, tuoi=TUOI_TC)
    vcb = gia_tai(H, 'vcb_ban', ngay)
    td = gia_tai(H, 'tudo_ban', ngay)
    tr = gia_tai(H, 'nhnn_tc', ngay - datetime.timedelta(days=NGAY_LUI_TC), tuoi=10)
    return ap_luc(tc[1] if tc else None, tr[1] if tr else None,
                  vcb[1] if vcb else None, td[1] if td else None)


def mo_ta(kq):
    ten = {'room_tran': 'cach tran %.2f%%', 'dtc_28n': 'TC 28 ngay %+.2f%%', 'spread': 'tu do - VCB %+.0fd'}
    return ' · '.join((ten[t] % g).replace('.', ',') + ' -> %d diem' % round(s) for t, g, s in kq['thanh_phan'])


# ------------------------------------------------------------ vang
def premium_sjc(sjc_ban, tg_usd, vcb_ban):
    """Trieu dong/luong. SJC ban - (USD/oz x 1,20565 oz/luong x VCB ban)."""
    quy_doi = tg_usd * OZ_MOI_LUONG * vcb_ban
    return round((sjc_ban - quy_doi) / 1e6, 1), round(quy_doi / 1e6, 2)


# ------------------------------------------------------------ CPI theo nhom
def doc_nhom(txt):
    """'An uong -0,78 · Do uong +0,01 ...' -> {'an_uong': -0.78, ...}"""
    import re
    out = {}
    for nhan, k in NHAN_NHOM.items():
        m = re.search(re.escape(nhan) + r'\s+([+\-\u2212]?\d+(?:,\d+)?)', txt or '')
        if m:
            out[k] = float(m.group(1).replace('\u2212', '-').replace(',', '.'))
    return out


def cpi_tong_hop(mom_nhom, quyen_so=QUYEN_SO):
    """Sum quyen_so x MoM / 100 -> % MoM chung (xap xi: GSO dung quyen so
    da dieu chinh theo gia tuong doi, nen lech vai phan tram diem)."""
    thieu = [k for k in quyen_so if k not in mom_nhom]
    if thieu:
        return None, thieu
    return sum(quyen_so[k] * mom_nhom[k] for k in quyen_so) / 100, []


def cpi_du_phong(mom_cung_ky, kenh, quyen_so=QUYEN_SO):
    """Du phong MoM thang toi. Nhom co kenh lay tu `kenh` (dict), nhom khac giu
    MoM cung thang nam truoc. Tra ve (phan da biet, {nhom_thieu: quyen_so})
    de doc thanh: MoM = phan_da_biet + sum(quyen_so/100 x MoM nhom thieu)."""
    biet, thieu = 0.0, {}
    for k, w in quyen_so.items():
        if k in NHOM_CO_KENH:
            if k in kenh and kenh[k] is not None:
                biet += w * kenh[k] / 100
            else:
                thieu[k] = w
        else:
            biet += w * mom_cung_ky[k] / 100
    return biet, thieu


def yoy_chuoi(yoy_truoc, mom_nay, mom_cung_ky_nam_truoc):
    """(1+YoY_t) = (1+YoY_t-1) x (1+MoM_t) / (1+MoM_t-12). Don vi %."""
    return ((1 + yoy_truoc / 100) * (1 + mom_nay / 100) / (1 + mom_cung_ky_nam_truoc / 100) - 1) * 100


# ------------------------------------------------------------ Signal B
def signal_b(H, ngay, omo, so_phien=5):
    """B1 VCB ban cach tran <= 1% · B2 O/N binh quan 14 ngay > OMO + 1,0 ·
    B3 chi so ap luc > 65 o ca `so_phien` diem VCB gan nhat. Dat 2/3 -> that.
    Tra ve {'B1': True/False/None, ...} (None = khong du so)."""
    ngay = _iso(ngay)
    tc, vcb = gia_tai(H, 'nhnn_tc', ngay, tuoi=TUOI_TC), gia_tai(H, 'vcb_ban', ngay)
    b1 = None
    if tc and vcb:
        b1 = diem_room(round(tc[1] * 1.05), vcb[1])[0] <= 1.0
    on = [gt for ng, gt, _ in H.get('on', [])
          if isinstance(gt, (int, float)) and 0 <= (ngay - _iso(ng)).days < 14]
    b2 = (sum(on) / len(on) > omo + 1.0) if (on and omo is not None) else None
    ngay_vcb = sorted({_iso(ng) for ng, _, _ in H.get('vcb_ban', []) if _iso(ng) <= ngay})[-so_phien:]
    ds = [ap_luc_tai_ngay(H, d)['chi_so'] for d in ngay_vcb]
    b3 = None if (len(ds) < so_phien or any(x is None for x in ds)) else all(x > MUC_CAO for x in ds)
    dat = sum(1 for x in (b1, b2, b3) if x)
    co_so = sum(1 for x in (b1, b2, b3) if x is not None)
    return {'B1': b1, 'B2': b2, 'B3': b3, 'dat': dat, 'co_so': co_so,
            'on_bq': round(sum(on) / len(on), 2) if on else None, 'b3_chuoi': ds}


# ------------------------------------------------------------ kiem tra lich su
def backtest(H, buoc=5, nguong_tang=0.1):
    """Du bao chieu VCB ban sau `buoc` diem lich su. Chi so > 65 -> du bao TANG
    (>= +0,1%); con lai -> du bao KHONG TANG. Chuan so sanh: buoc ngau nhien
    (luon du bao khong doi = khong tang). TRONG MAU: chuoi nay cung la chuoi
    dung de xem dinh dang; nguong khong toi uu hoa theo no nhung van khong
    phai kiem tra ngoai mau."""
    vc = [(_iso(n), g) for n, g, _ in H.get('vcb_ban', []) if isinstance(g, (int, float))]
    n = trung = trung_rw = co_tin_hieu = 0
    for i in range(len(vc) - buoc):
        d, g = vc[i]
        kq = ap_luc_tai_ngay(H, d)
        if kq['chi_so'] is None:
            continue
        tang = (vc[i + buoc][1] / g - 1) * 100 >= nguong_tang
        du_bao = kq['chi_so'] > MUC_CAO
        n += 1
        co_tin_hieu += du_bao
        trung += (du_bao == tang)
        trung_rw += (not tang)
    return {'n': n, 'trung': trung, 'trung_buoc_ngau_nhien': trung_rw, 'so_lan_bao_cao': co_tin_hieu}


if __name__ == '__main__':
    import io, json, os, re, sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    t = io.open(os.path.join(root, 'history.js'), encoding='utf-8').read()
    H = {m.group(1): json.loads(m.group(2)) for m in re.finditer(r'^  "(\w+)": (\[.*\])', t, re.M)}
    cuoi = max(_iso(n) for n, _, _ in H['vcb_ban'])
    kq = ap_luc_tai_ngay(H, cuoi)
    print('Ap luc ty gia tai %s: %s (%s) · %s' % (cuoi, kq['chi_so'], kq['muc'], mo_ta(kq)))
    print('Signal B tai %s:' % cuoi, signal_b(H, cuoi, 4.5))
    m, _ = cpi_tong_hop({'an_uong': -0.78, 'do_uong': 0.01, 'may_mac': -0.23, 'nha_o': -0.17, 'thiet_bi': 0.06,
                         'y_te': 0.10, 'giao_thong': -10.51, 'tt_tt': -0.23, 'giao_duc': 0.36,
                         'van_hoa': -0.24, 'khac': 0.17})
    print('CPI T11/2026 tong hop tu 11 nhom: %.2f%% (GSO -1,41%%)' % m)
    if '--backtest' in sys.argv:
        print('Kiem tra chieu VCB 5 diem (TRONG MAU):', backtest(H))
