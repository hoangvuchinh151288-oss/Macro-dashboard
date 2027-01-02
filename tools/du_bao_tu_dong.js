#!/usr/bin/env node
// Du bao tu dong hang ngay cho 4 bien ma job update-core da tu lay (mo hinh du_bao_tu_dong trong tools/models.json).
//   node tools/du_bao_tu_dong.js            ghi them du bao cho hom nay (gio Viet Nam) vao forecasts.js
//   node tools/du_bao_tu_dong.js --thu      in du bao se ghi, khong ghi file
//   node tools/du_bao_tu_dong.js --ngay YYYY-MM-DD   dat ngay_dat khac (chi de thu tren ban clone)
// Quy tac (khai mot noi: models.json -> du_bao_tu_dong.quy_tac; script doc tu do, khong co hang so rieng):
//   - chi dat khi bien co quan sat moi hon nen cua du bao tu dong truoc do, va nen khong cu qua tuoi_nen_toi_da
//   - diem theo dang cua tung bien (hoi_quy_tb hoac xu_huong), khoang = max(san, phan vi 80% |thay doi ky han| gan day)
//   - moi dong co id td_<bien>_<YYYYMMDD>, nhom du_bao_tu_dong:<bien>; so chi ghi them, khong sua dong cu
// Sau khi commit forecasts.js: node tools/score.js --ghi-luc roi commit lan nua (workflow lam viec nay).
'use strict';
const fs = require('fs'), path = require('path');
const ROOT = path.join(__dirname, '..');
const THU = process.argv.includes('--thu');
const iN = process.argv.indexOf('--ngay');
const DAY = 864e5, ms = d => Date.parse(d + 'T00:00:00Z');
const add = (d, n) => new Date(ms(d) + n * DAY).toISOString().slice(0, 10);
const soNgay = (a, b) => Math.round((ms(b) - ms(a)) / DAY);
const homNayVN = () => new Date(Date.now() + 7 * 3600e3).toISOString().slice(0, 10);
const load = (f, name) => new Function(fs.readFileSync(path.join(ROOT, f), 'utf8') + ';return ' + name + ';')();

const NGAY = iN > 0 ? process.argv[iN + 1] : homNayVN();
if (!/^\d{4}-\d{2}-\d{2}$/.test(NGAY || '')) { console.log('LOI ngay khong hop le: ' + NGAY); process.exit(1); }
const FC = load('forecasts.js', 'FC'), H = load('history.js', 'H');
const QT = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools', 'models.json'), 'utf8')).models.du_bao_tu_dong.quy_tac;

// Chuoi den ngay dat (khong nhin sang tuong lai)
function chuoi(bien) { return (H[bien] || []).filter(p => typeof p[1] === 'number' && p[0] <= NGAY); }
function phanVi(a, q) { if (!a.length) return null; const s = a.slice().sort((x, y) => x - y); return s[Math.floor(q * (s.length - 1))]; }
// |thay doi ky han h ngay| tren cua so `cua_so` ngay truoc nen; diem dich lay trong [t+h-3, t+h]
function bienDong(s, nen, h, cuaSo) {
  const c = [];
  for (const p of s) {
    if (p[0] < add(nen, -cuaSo) || add(p[0], h) > nen) continue;
    let y = null; for (const q of s) if (q[0] <= add(p[0], h) && q[0] >= add(p[0], h - 3)) y = q;
    if (y && y[0] > p[0]) c.push(Math.abs(y[1] - p[1]));
  }
  return c;
}
function diem(s, b, dang, qt) {
  const nen = b[0], v = b[1];
  if (dang === 'hoi_quy_tb') {
    const w = s.filter(p => p[0] <= nen && p[0] > add(nen, -qt.cua_so_tb_ngay)).map(p => p[1]);
    if (w.length < qt.so_diem_toi_thieu) return null;
    const tb = w.reduce((a, x) => a + x, 0) / w.length;
    return { v: v + qt.he_so_hoi_quy * (tb - v), giai_thich: `hoi quy ${qt.he_so_hoi_quy} ve TB ${qt.cua_so_tb_ngay} ngay ${tb.toFixed(2)} (${w.length} diem)` };
  }
  if (dang === 'xu_huong') {
    let o = null; for (const p of s) if (p[0] <= add(nen, -qt.cua_so_tb_ngay)) o = p;
    if (!o || o[0] < add(nen, -qt.cua_so_tb_ngay - 7)) return null;
    const tuan = (v - o[1]) / (soNgay(o[0], nen) / 7);
    return { v: v + qt.he_so_xu_huong * tuan * (qt.ky_han_ngay / 7), giai_thich: `xu huong ${qt.he_so_xu_huong} x thay doi BQ tuan ${tuan.toFixed(3)} tu ${o[0]}` };
  }
  if (dang === 'dong_luc_7n') {
    // Diem = nen + he_so_dong_luc x (nen - gia tri 7 ngay truoc). Gia tri 7 ngay truoc = quan sat cuoi <= nen-7, cu toi da 4 ngay.
    let o = null; for (const p of s) if (p[0] <= add(nen, -7)) o = p;
    if (!o || o[0] < add(nen, -11)) return null;
    return { v: v + qt.he_so_dong_luc * (v - o[1]), giai_thich: `dong luc ${qt.he_so_dong_luc} x thay doi 7 ngay ${(v - o[1]).toFixed(2)} (tu ${o[0]} = ${o[1]})` };
  }
  return null;
}

const moi = [], bao = [];
const ids = new Set(FC.du_bao.map(e => e.id));
for (const [bien, c] of Object.entries(QT.bien)) {
  const s = chuoi(bien);
  const b = s[s.length - 1];
  if (!b) { bao.push(`${bien}: chua co quan sat`); continue; }
  const tuoi = soNgay(b[0], NGAY);
  if (tuoi > c.tuoi_nen_toi_da) { bao.push(`${bien}: nen ${b[0]} cu ${tuoi} ngay (> ${c.tuoi_nen_toi_da}), khong dat`); continue; }
  const truoc = FC.du_bao.filter(e => e.model_id === 'du_bao_tu_dong' && e.bien === bien);
  const nenTruoc = truoc.reduce((m, e) => e.nen_ngay > m ? e.nen_ngay : m, '');
  if (nenTruoc && b[0] <= nenTruoc) { bao.push(`${bien}: chua co quan sat moi hon ${nenTruoc}, khong dat`); continue; }
  const id = `td_${bien}_${NGAY.replace(/-/g, '')}`;
  if (ids.has(id)) { bao.push(`${bien}: da co ${id}`); continue; }
  const d = diem(s, b, c.dang, QT);
  if (!d) { bao.push(`${bien}: khong du lich su cho dang ${c.dang}`); continue; }
  const h = QT.ky_han_ngay;
  const bd = bienDong(s, b[0], h, QT.cua_so_bien_dong_ngay);
  const san = (FC.meta.san_1_tuan || {})[bien] != null ? FC.meta.san_1_tuan[bien] * Math.sqrt(h / 7) : 0;
  const q = bd.length >= QT.so_diem_toi_thieu ? phanVi(bd, 0.8) : null;
  const nua = Math.max(san, q || 0);
  if (!(nua > 0)) { bao.push(`${bien}: khong tinh duoc do rong khoang`); continue; }
  const r = x => Number(x.toFixed(c.so_le));
  // Lam tron ra ngoai de nua do rong khong hep hon san sau khi lam tron
  const buoc = Math.pow(10, -c.so_le);
  const lo = Math.floor((d.v - nua) / buoc) * buoc, hi = Math.ceil((d.v + nua) / buoc) * buoc;
  moi.push({
    id, model_id: 'du_bao_tu_dong', nhom: 'du_bao_tu_dong:' + bien, bien, field: c.field, loai: 'khoang',
    ngay_dat: NGAY, ngay_dich: add(NGAY, h), diem: r(d.v), thap: r(lo), cao: r(hi), nen: b[1], nen_ngay: b[0],
    nguon_goc: 'tools/du_bao_tu_dong.js (job update-core), quy tac models.json du_bao_tu_dong',
    ghi_chu: `Dang ${c.dang}: ${d.giai_thich}. Nua do rong ${nua.toFixed(c.so_le + 1)} = max(san ${san.toFixed(2)}, phan vi 80% |thay doi ${h} ngay| ${QT.cua_so_bien_dong_ngay} ngay truoc nen ${q == null ? 'khong du diem' : q.toFixed(2)} tren ${bd.length} cap). Nen ${b[0]} ${b[2] || ''}.`.replace(/\s+/g, ' ').trim()
  });
}

for (const x of bao) console.log('bo qua ' + x);
for (const e of moi) console.log(`dat ${e.id}: ${e.diem} [${e.thap}; ${e.cao}] dich ${e.ngay_dich}, nen ${e.nen} (${e.nen_ngay})`);
if (THU || !moi.length) { console.log(`du_bao_tu_dong: ${moi.length} du bao${THU ? ' (chay thu, khong ghi)' : ''}`); process.exit(0); }

const fp = path.join(ROOT, 'forecasts.js');
const src = fs.readFileSync(fp, 'utf8');
const moc = '\n],\nket_qua: [';
if (src.split(moc).length !== 2) { console.log('LOI khong tim thay diem chen (cuoi mang du_bao) trong forecasts.js'); process.exit(1); }
const out = src.replace(moc, ',\n' + moi.map(e => ' ' + JSON.stringify(e)).join(',\n') + moc);
const kiem = new Function(out + ';return FC;')();
if (kiem.du_bao.length !== FC.du_bao.length + moi.length) { console.log('LOI chen xong nhung so dong khong khop'); process.exit(1); }
fs.writeFileSync(fp, out);
console.log(`du_bao_tu_dong: ghi them ${moi.length} du bao vao forecasts.js`);
