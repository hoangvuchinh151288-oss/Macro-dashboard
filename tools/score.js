#!/usr/bin/env node
// Bang diem va kiem tra so du bao.
//   node tools/score.js            in bang diem theo mo hinh (tinh tu forecasts.js + history.js)
//   node tools/score.js --check    kiem tra so: truong bat buoc, san do rong, chi ghi them (append-only)
// Exit 0 = OK, 1 = co loi. Duoc goi tu tools/check_all.py lop [8].
'use strict';
const fs = require('fs'), path = require('path'), cp = require('child_process');
const ROOT = process.argv.slice(2).find(a => !a.startsWith('--')) || path.join(__dirname, '..');
const CHECK = process.argv.includes('--check');
const load = (src, name) => new Function(src + ';return ' + name + ';')();
const rd = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
const FC = load(rd('forecasts.js'), 'FC');
const H = load(rd('history.js'), 'H');
const S = require(path.join(ROOT, 'score.js'));
const models = JSON.parse(rd('tools/models.json')).models;
const loi = [], canh = [];

// ---- 1. Cau truc tung dong
const ISO = /^\d{4}-\d{2}-\d{2}$/;
const ids = new Set();
for (const e of FC.du_bao) {
  const can = (FC.meta.truong_bat_buoc || {})[e.loai];
  if (!can) { loi.push(`${e.id}: loai "${e.loai}" khong hop le`); continue; }
  for (const k of can) if (!(k in e)) loi.push(`${e.id}: thieu truong ${k}`);
  if (ids.has(e.id)) loi.push(`${e.id}: trung id`); ids.add(e.id);
  if (!ISO.test(e.ngay_dat) || !ISO.test(e.ngay_dich)) loi.push(`${e.id}: ngay khong dung dang YYYY-MM-DD`);
  if (e.ngay_dich < e.ngay_dat) loi.push(`${e.id}: ngay_dich truoc ngay_dat`);
  if (e.model_id != null && !models[e.model_id]) loi.push(`${e.id}: model_id "${e.model_id}" khong co trong tools/models.json`);
  if (e.bien != null && !H[e.bien]) loi.push(`${e.id}: bien "${e.bien}" khong co trong history.js`);
  if (e.loai === 'khoang') {
    if (!(e.thap <= e.cao)) loi.push(`${e.id}: thap > cao`);
    if (e.diem != null && (e.diem < e.thap || e.diem > e.cao)) loi.push(`${e.id}: diem nam ngoai khoang`);
    const san = S.sanKhoang(e, FC.meta);
    if (san != null && e.ngay_dat >= FC.meta.hieu_luc && (e.cao - e.thap) / 2 < san && !e.ly_do_hep)
      loi.push(`${e.id}: nua do rong ${(e.cao - e.thap) / 2} hep hon san ${san.toFixed(2)} ma khong ghi ly_do_hep`);
  } else {
    const t = Object.values(e.phuong_an).reduce((a, b) => a + b, 0);
    if (Math.abs(t - 1) > 0.01) loi.push(`${e.id}: tong xac suat ${t.toFixed(3)} khac 1`);
  }
}
const kqIds = new Set();
for (const k of FC.ket_qua) {
  if (!ids.has(k.id)) loi.push(`ket_qua ${k.id}: khong co du bao cung id`);
  if (kqIds.has(k.id)) loi.push(`ket_qua ${k.id}: trung`); kqIds.add(k.id);
  if (!k.nguon) loi.push(`ket_qua ${k.id}: thieu nguon`);
}

// ---- 2. Chi ghi them: so voi HEAD (sua chua commit) va HEAD~1 -> HEAD (commit vua roi)
function tai(ref) {
  try { return load(cp.execSync(`git show ${ref}:forecasts.js`, { cwd: ROOT, stdio: ['ignore', 'pipe', 'ignore'] }).toString(), 'FC'); }
  catch (e) { return null; }
}
function soSanh(cu, moi, nhan) {
  if (!cu) return;
  for (const mang of ['du_bao', 'ket_qua']) {
    const m = new Map(moi[mang].map(x => [x.id, JSON.stringify(x)]));
    for (const x of cu[mang]) {
      if (!m.has(x.id)) loi.push(`[${nhan}] ${mang} ${x.id}: da bi xoa`);
      else if (m.get(x.id) !== JSON.stringify(x)) loi.push(`[${nhan}] ${mang} ${x.id}: da bi sua (so chi duoc ghi them)`);
    }
  }
}
const head = tai('HEAD');
soSanh(head, FC, 'chua commit so voi HEAD');
soSanh(tai('HEAD~1'), head, 'commit HEAD so voi HEAD~1');

// ---- 3. Bang diem
// ---- 2b. Quy tac chon loc khai mot noi: models.json -> scorecard.quy_tac_chon_loc phai trung score.js
const qtc = (models.scorecard || {}).quy_tac_chon_loc;
if (!qtc) loi.push('tools/models.json: thieu models.scorecard.quy_tac_chon_loc');
else for (const k of Object.keys(S.CHON_LOC)) if (qtc[k] !== S.CHON_LOC[k]) loi.push(`quy_tac_chon_loc.${k}: models.json ${qtc[k]} khac score.js ${S.CHON_LOC[k]}`);

const r = S.cham(FC, H);
const f = (x, d) => x == null ? '-' : x.toFixed(d);
const kl = (k, x) => { if (k === 'TONG') return ''; const c = S.chonLoc(x); return c.ket_luan + (c.can ? ` ${c.n}/${c.can}` : '') + (c.ly_do ? ` (${c.ly_do})` : ''); };
console.log(`BANG DIEM SO DU BAO (${r.ngay}) — ${FC.du_bao.length} du bao, ${FC.ket_qua.length} ket qua`);
console.log('nhom'.padEnd(22) + 'n  cho thieu | khoang trung  phu   MAE      MAE_nen  U     IS      hep | xs Brier chuan | ket luan');
// Dong TONG khong cong MAE/IS vi moi bien mot don vi (dong, USD, %)
const tong = Object.assign({}, r.tong, { mae: null, mae_nen: null, u: null, is_tb: null });
for (const [k, x] of Object.entries(r.nhom).concat([['TONG', tong]]))
  console.log(k.padEnd(22) + String(x.n).padEnd(3) + String(x.cho).padEnd(4) + String(x.thieu).padEnd(6) + '| ' +
    String(x.n_khoang).padEnd(7) + String(x.trung).padEnd(6) + f(x.phu, 2).padEnd(6) + f(x.mae, 2).padEnd(9) + f(x.mae_nen, 2).padEnd(9) +
    f(x.u, 2).padEnd(6) + f(x.is_tb, 1).padEnd(8) + String(x.hep).padEnd(4) + '| ' + String(x.n_xs).padEnd(3) + f(x.brier_tb, 3).padEnd(6) + f(x.brier_chuan_tb, 3).padEnd(6) + '| ' + kl(k, x));
const lech = r.tung_dong.filter(d => d.trung_so != null && d.trung !== d.trung_so).map(d => d.id);
if (lech.length) canh.push(`${lech.length} dong cham tay khac so dai dien (dung ket qua cham tay): ${lech.join(', ')}`);

for (const w of canh) console.log('WARN', w);
for (const l of loi) console.log('LOI ', l);
console.log(loi.length ? `>>> FAIL ${loi.length} loi` : '>>> OK so du bao');
if (CHECK) process.exit(loi.length ? 1 : 0);
