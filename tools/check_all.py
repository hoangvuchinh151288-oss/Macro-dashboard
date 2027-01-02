# -*- coding: utf-8 -*-
"""
Bo kiem tra truoc khi push VN Macro Dashboard.

Tu v5.82 du lieu nam o data.js, index.html chi con render.
Script doc CA HAI file.

Chay:  python3 tools/check_all.py                  (tu bat ky cwd nao)
       python3 tools/check_all.py duong/dan/repo
Exit 0 = du dieu kien push · 1 = co FAIL, KHONG push · 2 = khong tim thay file.

HAI PHA (--pha truoc-commit | sau-commit)
  Moi lan chay deu chay DU bay lop va in du ket qua; co `--pha` chi doi
  nhung lop nao duoc tinh vao ma thoat.
    truoc-commit : chi lop 1,2,3,4 (cu phap, runtime, NaN, kieu du lieu)
                   — nhung lop bao ve TRANG DANG CHAY. Chan commit.
    sau-commit   : chi lop 5,5b,6,7,8 (tuoi, nguon CORE, mau thuan cheo,
                   field dan xuat khop phep tinh, so du bao forecasts.js)
                   — chuong bao du lieu cu. Chay SAU commit.
    khong co co  : tinh tat ca, nhu truoc. Dung khi push tay.
Ly do tach: workflow cu chay fetch -> check_all -> commit. Du lieu cu lam
check_all FAIL o lop 5, job dung, nen so VCB vua lay duoc cung khong vao
duoc repo. Ba ngay 23-25/11/2026 deu nhu vay (run 45144750330, 45380623267,
45589770313): fetch lay duoc fx.vcb_mua 25.600 -> 25.640 roi vut di. So moi
lay ve luon tot hon so cu, nen khong duoc chan no vi cho khac cu.
"""
import re, sys, io, os, subprocess, datetime, tempfile, json

_args = [a for a in sys.argv[1:] if not a.startswith('--')]
_pha = None
if '--pha' in sys.argv:
    _i = sys.argv.index('--pha')
    if _i + 1 < len(sys.argv): _pha = sys.argv[_i + 1]
    if _pha in _args: _args.remove(_pha)
if _pha not in (None, 'truoc-commit', 'sau-commit'):
    print('--pha chi nhan: truoc-commit | sau-commit'); sys.exit(2)
LOP_CHAN = {'truoc-commit': ('[1]', '[2]', '[3]', '[4]', '[9]'),
            'sau-commit': ('[5]', '[6]', '[7]', '[8]')}.get(_pha)

ROOT = _args[0] if _args else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDX = os.path.join(ROOT, 'chuyen-sau.html')   # trang chuyen sau; index.html la trang de doc
DAT = os.path.join(ROOT, 'data.js')
for f in (IDX, DAT):
    if not os.path.isfile(f):
        print('KHONG TIM THAY FILE: %s' % f); sys.exit(2)
TMP = tempfile.mkdtemp(prefix='dashchk_')
html = io.open(IDX, encoding='utf-8').read()
data = io.open(DAT, encoding='utf-8').read()
c = data + '\n' + html          # nguon gop, dung cho cac check quet noi dung
TODAY = datetime.date.today()
fail = []; warn = []
print('index.html %d KB · data.js %d KB' % (len(html) // 1024, len(data) // 1024))

# ---------------------------------------------------------------- [1] SYNTAX
# Phai ghi ra FILE roi node --check. `node --check /dev/stdin` cho ket qua sai.
inline = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)
# File JS cuc bo ma trang nap bang <script src>, theo dung thu tu trong trang
# (data.js, history.js, forecasts.js, score.js). Runtime test nap y nhu trinh duyet.
SRC = []
for _s in re.findall(r'<script[^>]*\bsrc="([^"]+)"', html):
    _p = os.path.join(ROOT, _s)
    if '//' not in _s and os.path.isfile(_p):
        SRC.append((_s, io.open(_p, encoding='utf-8').read()))
if not any(n == 'data.js' for n, _ in SRC): SRC.insert(0, ('data.js', data))
units = SRC + [('index.html script[%d]' % i, s) for i, s in enumerate(inline) if s.strip()]
for name, src in units:
    fn = os.path.join(TMP, re.sub(r'\W+', '_', name) + '.js')
    io.open(fn, 'w', encoding='utf-8').write(src)
    r = subprocess.run(['node', '--check', fn], capture_output=True, text=True)
    if r.returncode != 0:
        fail.append('[1] SYNTAX %s: %s' % (name, r.stderr.strip()[:300]))
print('[1] Syntax: %d unit, %s' % (len(units), 'FAIL' if any(f.startswith('[1]') for f in fail) else 'OK'))

# --------------------------------------------------------------- [2] RUNTIME
# node --check chi bat cu phap. Da co lan ca trang trang vi tham chieu section da xoa.
mock = '''
global.document={getElementById:()=>({innerHTML:'',appendChild:()=>{},style:{},classList:{add:()=>{},remove:()=>{},toggle:()=>{}},querySelectorAll:()=>[],addEventListener:()=>{}}),
querySelector:()=>null,querySelectorAll:()=>[],createElement:()=>({style:{},classList:{add:()=>{}},appendChild:()=>{},setAttribute:()=>{}}),addEventListener:()=>{},body:{innerHTML:'',appendChild:()=>{}}};
global.window={addEventListener:()=>{},location:{href:''},matchMedia:()=>({matches:false,addEventListener:()=>{}})};
global.alert=()=>{}; global.console=console; global.navigator={userAgent:''};
'''
rt = os.path.join(TMP, 'runtime.js')
io.open(rt, 'w', encoding='utf-8').write(mock + '\n' + '\n'.join(t for _, t in SRC) + '\n' + '\n'.join(inline))
r = subprocess.run(['node', rt], capture_output=True, text=True, timeout=60)
if r.returncode != 0: fail.append('[2] RUNTIME: ' + r.stderr.strip()[:500])
print('[2] Runtime render: %s' % ('FAIL' if r.returncode != 0 else 'OK'))

# ------------------------------------------------------- [3] NaN / undefined
for m in re.finditer(r'NaN', c):
    ctx = c[max(0, m.start() - 70):m.start() + 40]
    if 'isNaN' in ctx or 'Number.NaN' in ctx or '!NaN' in ctx: continue
    fail.append('[3] NaN ro ri: ...%s...' % ctx.replace('\n', ' '))
for m in re.finditer(r'(undefined|\[object Object\])', c):
    ctx = c[max(0, m.start() - 60):m.start() + 30]
    if 'typeof' in ctx or '!== undefined' in ctx or '=== undefined' in ctx or 'undefined)' in ctx: continue
    warn.append('[3] %s: ...%s...' % (m.group(1), ctx.replace('\n', ' ')[:110]))
print('[3] NaN/undefined: %d loi, %d canh bao' % (
    len([f for f in fail if f.startswith('[3]')]), len([w for w in warn if w.startswith('[3]')])))

# ------------------------------------------------------ [4] SAI KIEU DU LIEU
NUMFIELDS = ['on','w1','w2','m1','ls_omo','gap_vnd_usd','gap_1m','vcb_mua','vcb_ban','nhnn_tc',
             'tn_lon_6_12t','tn_vua_6_12t','us10y','brent','wti']
for m in re.finditer(r'(\w+):\s*\{[^{}]*?value:\s*"([^"]*)"', data):
    fn, v = m.group(1), m.group(2)
    if re.search(r'[A-Za-zÀ-ỹ]+\s*%(?![\w])', v) and not re.search(r'\d\s*%', v):
        fail.append('[4] KIEU DL: %s value co chu truoc dau %% -> "%s"' % (fn, v[:70]))
    if fn in NUMFIELDS:
        if len(v) > 28 or re.search(r'[A-Za-zÀ-ỹ]{3,}', v.replace('dpt', '').replace('d)', '')):
            fail.append('[4] KIEU DL: %s le ra la SO, value="%s"' % (fn, v[:70]))
print('[4] Kieu du lieu: %s' % ('FAIL' if any(f.startswith('[4]') for f in fail) else 'OK'))

# ------------------------------------------- [5] TIER AGE + nguon cua CORE
# Doc ngay cap nhat va source tu data.js, doc TIER_MAP tu index.html.
i = data.find('const D = {'); start = data.find('{', i); d = 0
for j in range(start, len(data)):
    if data[j] == '{': d += 1
    elif data[j] == '}': d -= 1
    if d == 0: end = j + 1; break
Dtxt = data[start:end]; upd = {}; srcmap = {}
for m in re.finditer(r"\n  (\w+):\s*\{", Dtxt):
    dn = m.group(1); s = m.start(0) + len(m.group(0)) - 1; dd = 0
    for j in range(s, len(Dtxt)):
        if Dtxt[j] == '{': dd += 1
        elif Dtxt[j] == '}': dd -= 1
        if dd == 0: e = j + 1; break
    for mm in re.finditer(r"(\w+):\s*\{([^{}]*?)\}", Dtxt[s:e]):
        inner = mm.group(2)
        dm = re.search(r'updated:\s*"(\d{2}/\d{2}/\d{4})"', inner)
        sm = re.search(r'source:\s*"(\[[A-Z]+\])', inner)
        if dm: upd[dn + '.' + mm.group(1)] = dm.group(1)
        if sm: srcmap[dn + '.' + mm.group(1)] = sm.group(1)
i = html.find('const TIER_MAP'); j = html.find('\n};', i); over = []; core = []
for m in re.finditer(r"(CORE|WEEKLY|MONTHLY|QUARTERLY):\s*\{[^}]*?days:\s*(\d+),\s*fields:\s*\[(.*?)\]", html[i:j], re.S):
    nm, days = m.group(1), int(m.group(2))
    for f in re.findall(r"'([^']+)'", m.group(3)):
        if nm == 'CORE': core.append(f)
        dt = upd.get(f)
        if not dt: over.append((nm, f, 'KHONG KHOP', 999)); continue
        a = (TODAY - datetime.datetime.strptime(dt, '%d/%m/%Y').date()).days
        if a > days: over.append((nm, f, dt, a))
over.sort(key=lambda o: -o[3])
# Bon field CORE nay chi nhap tay (tools/README.md): runner khong goi duoc nguon nao.
# Nguong 2 ngay cua CORE danh cho field tu dong. Field tay chi FAIL khi cu hon
# CORE_TAY_DAYS ngay, truoc do la WARN. Nho vay dau X do chi con hai nghia:
# fetch tu dong hong, hoac so nhap tay da cu hon mot tuan.
CORE_TAY = {'fx.tg_tu_do_ban', 'fx.spread_emp', 'gold.sjc_mua', 'gold.sjc_ban'}
CORE_TAY_DAYS = 7
for o in over:
    nang = o[0] == 'CORE' and not (o[1] in CORE_TAY and o[3] <= CORE_TAY_DAYS)
    (fail if nang else warn).append('[5] QUA HAN %s %s (%s, %sd)' % (o[0], o[1], o[2], o[3]))
print('[5] Tier age: %d qua han (%d CORE)' % (len(over), len([o for o in over if o[0] == 'CORE'])))

# Field CORE khong duoc lay tu bao chi tong hop. Nguon tong hop da tung ghi sai
# lai suat Big4 6,60-6,80% trong khi VCB thuc te 3,00/5,40.
for f in core:
    if srcmap.get(f) == '[PRESS]':
        warn.append('[5b] NGUON YEU: CORE %s dang dung [PRESS] — can nguon [OFFICIAL]/[PRIMARY]' % f)
print('[5b] Nguon CORE: %d field dung [PRESS]' % len([w for w in warn if w.startswith('[5b]')]))

# --------------------------------------------------- [6] MAU THUAN CHEO
# Doi chieu FIELD CHUAN voi cac lan nhac CO NHAN o value khac.
# Khong quet note: note chua chuoi lich su hop le -> hang chuc canh bao gia.
def _field_value(dom, fn):
    dm = re.search(r'\n  ' + dom + r':\s*\{', data)
    if not dm: return None
    b0 = data.find('{', dm.start()); dd = 0
    for j in range(b0, len(data)):
        if data[j] == '{': dd += 1
        elif data[j] == '}': dd -= 1
        if dd == 0: e0 = j + 1; break
    blk = data[b0:e0]
    fm = re.search(r'\b' + fn + r':\s*\{', blk)
    if not fm: return None
    b1 = blk.find('{', fm.start()); dd = 0
    for j in range(b1, len(blk)):
        if blk[j] == '{': dd += 1
        elif blk[j] == '}': dd -= 1
        if dd == 0: e1 = j + 1; break
    vm = re.search(r'value:\s*("(?:[^"\\]|\\.)*"|-?[\d.]+)', blk[b1:e1])
    return vm.group(1).strip('"') if vm else None

def _norm(t):
    """Chuan hoa so VN: '.' la phan cach nghin, ',' la thap phan.
    25.637 -> 25637 · 3.880,97 -> 3880,97 · 5.00 -> 5,00 (mot dau cham + 2 so = thap phan)."""
    if t is None: return None
    m = re.search(r'\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?', str(t))
    if not m: return None
    v = m.group(0)
    if re.fullmatch(r'\d+\.\d{1,2}', v): return v.replace('.', ',')   # 5.00 -> 5,00
    return v.replace('.', '')

CANON = [
    ('Brent',      'oil',           'brent',    r'Brent[^0-9]{0,14}(\d{2,3},\d{2})'),
    ('WTI',        'oil',           'wti',      r'WTI[^0-9]{0,14}(\d{2,3},\d{2})'),
    ('TC NHNN',    'fx',            'nhnn_tc',  r'TC NHNN[^0-9]{0,14}(\d{2}\.?\d{3})'),
    ('VCB ban',    'fx',            'vcb_ban',  r'VCB ban[^0-9]{0,14}(\d{2}\.?\d{3})'),
    ('VCB mua',    'fx',            'vcb_mua',  r'VCB mua[^0-9]{0,14}(\d{2}\.?\d{3})'),
    ('O/N',        'yield_curve',   'on',       r'O/N[^0-9]{0,10}(\d,\d{2})'),
    ('TT2 1M',     'yield_curve',   'm1',       r'TT2 1M[^0-9]{0,10}(\d,\d{2})'),
    ('DXY',        'dxy',           'value',    r'DXY[^0-9]{0,12}(\d{2,3},\d{2})'),
    ('Vang TG',    'gold',          'tg_usd',   r'[Vv]ang (?:the gioi|TG)[^0-9]{0,16}(\d\.\d{3},\d{2})'),
    ('LS OMO',     'omo',           'ls_omo',   r'LS OMO[^0-9]{0,12}(\d,\d)'),
    ('US 10Y',     'trump_tracker', 'us10y',    r'US 10Y[^0-9]{0,12}(\d[,.]\d{2})'),
]
# Bo qua value la ban ghi lich su co chu dich: chuoi mui ten, du bao cu giu de doi chieu.
# Dau hieu value KHONG phai so cua chi tieu dang doi chieu, nen bo qua:
#   - ban ghi lich su co chu dinh (→, Chuoi:, SO CU, DU BAO CU...)
#   - value cua DUONG CONG KHAC: USD lien ngan hang cung co nhan 'O/N', '1M' nhu VND.
#     Gap 05/11: irp.thuc_te ghi 'USD ... O/N 3,85' bi bao mau thuan voi yield_curve.on 3,70.
#     Khi them field nhac ky han cua mot duong cong khac, phai co nhan 'USD' trong value.
HIST = ('→', 'DU BAO CU', 'DA LAC HAU', 'giu lai de DOI CHIEU', 'Chuoi:', 'SO CU', 'GHI NHAN MISS',
        'USD LIEN NGAN HANG', 'DUONG CONG USD')
allvals = [v for v in re.findall(r'value:\s*"((?:[^"\\]|\\.)*)"', data)
           if not any(h in v for h in HIST)]
for label, dom, fn, pat in CANON:
    canon = _norm(_field_value(dom, fn))
    if not canon: continue
    bad = set()
    for v in allvals:
        for hit in re.findall(pat, v):
            if _norm(hit) != canon: bad.add(hit)
    if bad:
        warn.append('[6] %s: field chuan %s.%s = %s nhung value khac con nhac %s'
                    % (label, dom, fn, canon, sorted(bad)[:6]))
print('[6] Mau thuan cheo: %d canh bao (%d chi tieu doi chieu)'
      % (len([w for w in warn if w.startswith('[6]')]), len(CANON)))

# --------------------------------------------- [7] FIELD DAN XUAT KHOP PHEP TINH
# fetch_core.py tinh lai ba field nay moi lan chay (xem derive()). Lop nay bat
# truong hop sua tay mot input ma quen field dan xuat, hoac sua tay field dan
# xuat. Truoc 11/12/2026: nhnn_tran tinh tu TC cu, spread_emp lech 5/24 ngay.
def _upd(dom, fn):
    dm = re.search(r'\n  ' + dom + r':\s*\{', data)
    if not dm: return None
    m = re.search(r'\b' + fn + r':\s*\{[^{}]*?updated:\s*"(\d{2}/\d{2}/\d{4})"', data[dm.start():])
    return datetime.datetime.strptime(m.group(1), '%d/%m/%Y').date() if m else None

def _num(t):
    if t is None: return None
    s = str(t).strip().replace('−', '-')
    m = re.match(r'([+-]?)\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?', s)
    if not m: return None
    v = float(m.group(2).replace('.', '') + ('.' + m.group(3) if m.group(3) else ''))
    return -v if m.group(1) == '-' else v

_tc, _tran = _num(_field_value('fx', 'nhnn_tc')), _num(_field_value('fx', 'nhnn_tran'))
if _tc and _tran is not None and round(_tc * 1.05) != _tran:
    fail.append('[7] fx.nhnn_tran = %s nhung TC %s x 1,05 = %s' % (_tran, _tc, round(_tc * 1.05)))
_br, _base, _wp = (_num(_field_value('oil', 'brent')), _num(_field_value('ppp_war', 'base_brent')),
                   _num(_field_value('ppp_war', 'war_premium')))
if _br and _base and _wp is not None and abs(round(_br - _base, 1) - _wp) > 0.051:
    fail.append('[7] ppp_war.war_premium = %s nhung Brent %s - base %s = %.1f' % (_wp, _br, _base, _br - _base))
_free, _vcb, _emp = (_num(_field_value('fx', 'tg_tu_do_ban')), _num(_field_value('fx', 'vcb_ban')),
                     _num(_field_value('fx', 'spread_emp')))
_df, _dv, _de = _upd('fx', 'tg_tu_do_ban'), _upd('fx', 'vcb_ban'), _upd('fx', 'spread_emp')
if _free and _emp is not None:
    _vcb_ngay = None
    _hp = os.path.join(ROOT, 'history.js')
    if os.path.isfile(_hp):
        for _m in re.finditer(r'\["(\d{4}-\d{2}-\d{2})",(-?[\d.]+),', re.search(
                r'"vcb_ban": (\[.*\])', io.open(_hp, encoding='utf-8').read()).group(1)):
            if _df and _m.group(1) == _df.isoformat(): _vcb_ngay = float(_m.group(2))
    if _vcb_ngay is None and _dv == _df: _vcb_ngay = _vcb
    if _vcb_ngay is None:
        warn.append('[7] spread_emp: khong co gia VCB cung ngay cho tu do %s de doi chieu' % _df)
    elif round(_free - _vcb_ngay) != _emp:
        fail.append('[7] fx.spread_emp = %s nhung cho tu do %s - VCB %s (%s) = %s'
                    % (_emp, _free, _vcb_ngay, _df, round(_free - _vcb_ngay)))
    if _de and _df and _de != _df:
        warn.append('[7] spread_emp ghi ngay %s, khac ngay cho tu do %s' % (_de, _df))
# gap_1m (kiem dinh 11/12/2026): nhap tay, phai bang VND 1M (yield_curve.m1) tru USD 1M doc tu irp.thuc_te.
_m1, _g1 = _num(_field_value('yield_curve', 'm1')), _num(_field_value('irp', 'gap_1m'))
_usd1m = re.search(r'1M\s+(\d+,\d+)', str(_field_value('irp', 'thuc_te') or ''))
if _m1 is not None and _g1 is not None and _usd1m:
    _u = _num(_usd1m.group(1))
    if abs(round(_m1 - _u, 2) - _g1) > 0.0051:
        fail.append('[7] irp.gap_1m = %s nhung VND 1M %s - USD 1M %s = %.2f' % (_g1, _m1, _u, _m1 - _u))
# Ba mo hinh them 11/12/2026: phep tinh nam o tools/mohinh.py (fetch_core.py dung chung).
sys.path.insert(0, os.path.join(ROOT, 'tools'))
try:
    import mohinh as _M
except Exception as _ex:
    _M = None
    fail.append('[7] khong nap duoc tools/mohinh.py: %s' % _ex)
if _M:
    _H = {}
    _hp = os.path.join(ROOT, 'history.js')
    if os.path.isfile(_hp):
        _H = {m.group(1): json.loads(m.group(2)) for m in re.finditer(
            r'^  "(\w+)": (\[.*\])', io.open(_hp, encoding='utf-8').read(), re.M)}
    # ap_luc_tong_hop: tinh lai bang input hien tai, cung quy tac tuoi voi fetch_core
    _ap, _da = _num(_field_value('fx', 'ap_luc_tong_hop')), _upd('fx', 'ap_luc_tong_hop')
    _tc, _dtc = _num(_field_value('fx', 'nhnn_tc')), _upd('fx', 'nhnn_tc')
    if _ap is not None and _vcb and _dv:
        _tcok = _tc if (_tc and _dtc and 0 <= (_dv - _dtc).days <= _M.TUOI_TC) else None
        _tdok = _free if (_free and _df and abs((_dv - _df).days) <= _M.TUOI_TOI_DA) else None
        _tr = _M.gia_tai(_H, 'nhnn_tc', _dv - datetime.timedelta(days=_M.NGAY_LUI_TC), tuoi=10)
        _kq = _M.ap_luc(_tcok, _tr[1] if _tr else None, _vcb, _tdok)
        if _kq['chi_so'] is not None and _kq['chi_so'] != _ap:
            fail.append('[7] fx.ap_luc_tong_hop = %s nhung tinh lai tu input hien tai = %s (%s)'
                        % (_ap, _kq['chi_so'], _M.mo_ta(_kq)))
        if _da and _da != _dv:
            warn.append('[7] ap_luc_tong_hop ghi ngay %s, khac ngay VCB ban %s' % (_da, _dv))
    # premium_sjc
    _sjc, _xau, _pr = (_num(_field_value('gold', 'sjc_ban')), _num(_field_value('gold', 'tg_usd')),
                       _num(_field_value('gold', 'premium_sjc')))
    if _sjc and _xau and _vcb and _pr is not None:
        _ds = [x for x in (_upd('gold', 'sjc_ban'), _upd('gold', 'tg_usd'), _dv) if x]
        if len(_ds) == 3 and (max(_ds) - min(_ds)).days <= 1:
            _p2, _ = _M.premium_sjc(_sjc, _xau, _vcb)
            if abs(_p2 - _pr) > 0.051:
                fail.append('[7] gold.premium_sjc = %s nhung SJC %s - XAU %s x 1,20565 x VCB %s = %s'
                            % (_pr, _sjc, _xau, _vcb, _p2))
    # tin_dung_m2: m2.tin_dung_m2 phai bang tinh lai tu input hien tai
    _tdm = str(_field_value('m2', 'tin_dung_m2') or '')
    if _tdm:
        _k = _M.tin_dung_m2(*[str(_field_value(a, b) or '') for a, b in (('m2', 'tin_dung_ytd'), ('m2', 'tong_ptt'),
                             ('rates_tt1', 'ldr_nhnn'), ('rates_tt1', 'von_nh_tdh'))],
                            chi_tieu_txt=str(_field_value('m2', 'chi_tieu_tin_dung') or ''))
        if _k['td'] is None or _k['m2'] is None:
            fail.append('[7] tin_dung_m2: khong doc duoc m2.tin_dung_ytd hoac m2.tong_ptt (dang "+x,xx%% (T10/2026)" hoac "(dd/mm/yyyy)")')
        elif _tdm != _k['mo_ta']:
            fail.append('[7] m2.tin_dung_m2 khac tinh lai tu input hien tai: %s' % _k['mo_ta'][:160])
    # CPI theo nhom: quyen so khop, tong quyen so x MoM nhom ~ MoM chung GSO, he so du phong khop
    _qs = _M.doc_nhom(str(_field_value('cpi', 'quyen_so') or ''))
    if _qs and _qs != _M.QUYEN_SO:
        fail.append('[7] cpi.quyen_so trong data.js khac QUYEN_SO trong tools/mohinh.py')
    if _qs and abs(sum(_qs.values()) - 100) > 0.05:
        fail.append('[7] cpi.quyen_so cong lai %.2f, khong phai 100' % sum(_qs.values()))
    for _fn, _goc in (('nhom_mom', str(_field_value('cpi', 'moi_nhat') or '')),
                      ('nhom_mom_cungky', str(_field_value('cpi', 'nhom_mom_cungky') or ''))):
        _mn = _M.doc_nhom(str(_field_value('cpi', _fn) or ''))
        _mm = re.search(r'([+\-\u2212]?\d+,\d+)% MoM', _goc) if _fn == 'nhom_mom' else re.search(r'Chung\s+([+\-]?\d+,\d+)', _goc)
        if not _mn: continue
        _t, _thieu = _M.cpi_tong_hop(_mn)
        if _thieu:
            fail.append('[7] cpi.%s thieu nhom: %s' % (_fn, ', '.join(_thieu)))
        elif _mm and abs(_t - _num(_mm.group(1))) > 0.10:
            fail.append('[7] cpi.%s: tong quyen so x MoM = %.2f, MoM chung %s lech qua 0,10dpt' % (_fn, _t, _mm.group(1)))
    _cky = _M.doc_nhom(str(_field_value('cpi', 'nhom_mom_cungky') or ''))
    _dp = re.search(r'MoM = (\d+,\d+) \+ (\d+,\d+) x', str(_field_value('cpi', 'du_phong_t12') or ''))
    if _cky and _dp:
        _b, _th = _M.cpi_du_phong(_cky, {})
        _hs = sum(_th.values()) / 100
        if abs(_b - _num(_dp.group(1))) > 0.0051 or abs(_hs - _num(_dp.group(2))) > 0.00051:
            fail.append('[7] cpi.du_phong_t12 ghi %s + %s x giao thong, tinh lai %.2f + %.4f'
                        % (_dp.group(1), _dp.group(2), _b, _hs))
print('[7] Field dan xuat: %d loi' % len([f for f in fail if f.startswith('[7]')]))

# ------------------------------------------------------ [8] SO DU BAO
# forecasts.js chi duoc ghi them; moi du bao du truong; khoang khong hep hon
# san lich su (tu ngay hieu_luc). Logic nam o tools/score.js de trinh duyet
# va CI dung chung mot cach cham.
if os.path.isfile(os.path.join(ROOT, 'forecasts.js')):
    r = subprocess.run(['node', os.path.join(ROOT, 'tools', 'score.js'), ROOT, '--check'],
                       capture_output=True, text=True, timeout=60)
    for ln in r.stdout.splitlines():
        if ln.startswith('LOI '): fail.append('[8] ' + ln[4:])
        elif ln.startswith('WARN '): warn.append('[8] ' + ln[5:])
    if r.returncode != 0 and not any(f.startswith('[8]') for f in fail):
        fail.append('[8] tools/score.js loi: ' + (r.stderr.strip() or r.stdout.strip())[:300])
    # Kiem dinh 11/12/2026: du bao tuan khong duoc ghi vao so tu 13/11. Bao khi
    # du bao moi nhat da cu hon 8 ngay (chu ky dat du bao la hang tuan).
    _nd = re.findall(r'"ngay_dat":"(\d{4}-\d{2}-\d{2})"', io.open(os.path.join(ROOT, 'forecasts.js'), encoding='utf-8').read())
    if _nd:
        _tuoi = (TODAY - datetime.date.fromisoformat(max(_nd))).days
        if _tuoi > 8:
            warn.append('[8] du bao moi nhat trong forecasts.js dat ngay %s, cu %d ngay (chu ky tuan: <= 8)' % (max(_nd), _tuoi))
    print('[8] So du bao: %d loi' % len([f for f in fail if f.startswith('[8]')]))
else:
    print('[8] So du bao: khong co forecasts.js, bo qua')

# ------------------------------------------- [9] PHAN VUNG KB TREN TRANG DE DOC
# index.html chep kb_hormuz.phan_vung_brent vao hang KB_VUNG de to mau den Brent
# (kiem dinh 11/12/2026: nguong cu 'premium > 25 = KB-D' lech phan vung). Lop nay
# bat truong hop sua models.json ma quen sua trang.
_idx_de = os.path.join(ROOT, 'index.html')
_mj = os.path.join(ROOT, 'tools', 'models.json')
if os.path.isfile(_idx_de) and os.path.isfile(_mj):
    _pv = json.load(io.open(_mj, encoding='utf-8'))['models'].get('kb_hormuz', {}).get('phan_vung_brent', {})
    _txt = io.open(_idx_de, encoding='utf-8').read()
    _n9 = 0
    for _q, _z in _pv.items():
        if not isinstance(_z, dict): continue
        _mq = re.search(_q + r':\{[^}]*?B:([\d.]+),C:([\d.]+),D:([\d.]+)\}', _txt)
        _can = (_z['B'][0], _z['C'][0], _z['D'][0])
        if not _mq:
            fail.append('[9] index.html KB_VUNG thieu quy %s co trong models.json' % _q); _n9 += 1
        elif tuple(float(x) for x in _mq.groups()) != tuple(float(x) for x in _can):
            fail.append('[9] index.html KB_VUNG %s = %s, models.json = %s' % (_q, _mq.groups(), _can)); _n9 += 1
    print('[9] Phan vung KB tren index.html: %d loi' % _n9)
else:
    print('[9] Phan vung KB: thieu index.html hoac models.json, bo qua')

print('\n' + '=' * 60)
# `fail` giu moi loi tim duoc; `chan` la nhung loi duoc tinh vao ma thoat cua
# pha dang chay. Loi ngoai pha van IN RA, chi khong chan.
chan = fail if LOP_CHAN is None else [f for f in fail if f.startswith(LOP_CHAN)]
ngoai_pha = [f for f in fail if f not in chan]
if _pha:
    print('PHA: %s — chi lop %s duoc tinh vao ma thoat'
          % (_pha, '/'.join(LOP_CHAN)))
if chan:
    print('*** FAIL (%d) — %s ***'
          % (len(chan), 'KHONG DUOC COMMIT' if _pha == 'truoc-commit' else 'KHONG DUOC PUSH'))
    for f in chan[:25]: print(' ', f)
if ngoai_pha:
    print('--- %d loi ngoai pha nay (van phai sua, khong chan o day) ---' % len(ngoai_pha))
    for f in ngoai_pha[:25]: print(' ', f)
if warn:
    print('--- WARN (%d) ---' % len(warn))
    for w in warn[:30]: print(' ', w)
if not chan:
    print('>>> PASS%s' % (' pha %s' % _pha if _pha else ' — du dieu kien push'))
sys.exit(1 if chan else 0)
