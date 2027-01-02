#!/usr/bin/env node
// Bang diem va kiem tra so du bao.
//   node tools/score.js            in bang diem theo mo hinh (tinh tu forecasts.js + history.js)
//   node tools/score.js --check    kiem tra so: truong bat buoc, san do rong, chi ghi them (append-only), moc ghi_luc
//   node tools/score.js --ghi-luc  ghi them moc commit dau tien cho cac du bao da commit ma chua co trong ghi_luc
// Exit 0 = OK, 1 = co loi. Duoc goi tu tools/check_all.py lop [8].
'use strict';
const fs = require('fs'), path = require('path'), cp = require('child_process');
const ROOT = process.argv.slice(2).find(a => !a.startsWith('--')) || path.join(__dirname, '..');
const CHECK = process.argv.includes('--check');
const GHI_LUC = process.argv.includes('--ghi-luc');
const git = a => cp.execSync('git ' + a, { cwd: ROOT, stdio: ['ignore', 'pipe', 'ignore'] }).toString();
const ngayVN = iso => new Date(Date.parse(iso) + 7 * 3600e3).toISOString().slice(0, 10);   // ngay theo gio Viet Nam
const load = (src, name) => new Function(src + ';return ' + name + ';')();
const rd = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
const FC = load(rd('forecasts.js'), 'FC');
const H = load(rd('history.js'), 'H');
const S = require(path.join(ROOT, 'score.js'));
const MJ = JSON.parse(rd('tools/models.json')), models = MJ.models, daBo = MJ.da_bo || {};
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
  if (e.model_id != null && !models[e.model_id] && !daBo[e.model_id]) loi.push(`${e.id}: model_id "${e.model_id}" khong co trong tools/models.json (models hoac da_bo)`);
  // Ngung dat du bao (02/01/2027): mo hinh co ngung_du_bao, mo hinh da chuyen sang da_bo, field trong scorecard.ngung_du_bao_field
  { const mh = e.model_id != null ? models[e.model_id] : null, ng = mh && mh.ngung_du_bao ? mh.ngung_du_bao.tu_ngay : null;
    if (ng && e.ngay_dat >= ng) loi.push(`${e.id}: mo hinh ${e.model_id} ngung dat du bao tu ${ng} (models.json -> ngung_du_bao)`);
    const db = e.model_id != null && !mh ? daBo[e.model_id] : null;
    if (db && db.ngay_bo && e.ngay_dat >= db.ngay_bo) loi.push(`${e.id}: mo hinh ${e.model_id} da chuyen sang da_bo ngay ${db.ngay_bo}, khong dat du bao moi`);
    const nf = e.model_id == null ? (((models.scorecard || {}).ngung_du_bao_field) || {})[e.field] : null;
    if (nf && nf.tu_ngay && e.ngay_dat >= nf.tu_ngay) loi.push(`${e.id}: field ${e.field} ngung dat du bao tu ${nf.tu_ngay} (scorecard.ngung_du_bao_field)`); }
  if (e.nhom != null && !(typeof e.nhom === 'string' && e.model_id != null && e.nhom.indexOf(e.model_id + ':') === 0)) loi.push(`${e.id}: nhom "${e.nhom}" phai bat dau bang model_id + ":"`);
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

// ---- 1b. Moc ghi so (ghi_luc): moi dong tro toi mot du bao, commit co that, ngay_ghi trung ngay commit (gio VN)
const glIds = new Set();
for (const g of FC.ghi_luc || []) {
  if (!ids.has(g.id)) loi.push(`ghi_luc ${g.id}: khong co du bao cung id`);
  if (glIds.has(g.id)) loi.push(`ghi_luc ${g.id}: trung`); glIds.add(g.id);
  if (!ISO.test(g.ngay_ghi || '')) { loi.push(`ghi_luc ${g.id}: ngay_ghi khong dung dang YYYY-MM-DD`); continue; }
  if (!g.commit) { loi.push(`ghi_luc ${g.id}: thieu commit`); continue; }
  let cd = null;
  try { cd = git(`show -s --format=%cI ${g.commit}`).trim(); } catch (e) { canh.push(`ghi_luc ${g.id}: khong doc duoc commit ${g.commit} (khong co git hoac clone nong)`); continue; }
  if (ngayVN(cd) !== g.ngay_ghi) loi.push(`ghi_luc ${g.id}: ngay_ghi ${g.ngay_ghi} khac ngay commit ${g.commit} (${ngayVN(cd)})`);
}
const thieuMoc = FC.du_bao.filter(e => !glIds.has(e.id)).map(e => e.id);
if (thieuMoc.length) canh.push(`${thieuMoc.length} du bao chua co moc ghi_luc (khong vao bang chung ky nang; commit roi chay --ghi-luc): ${thieuMoc.join(', ')}`);

// ---- 2. Chi ghi them: so voi HEAD (sua chua commit) va HEAD~1 -> HEAD (commit vua roi)
function tai(ref) {
  try { return load(cp.execSync(`git show ${ref}:forecasts.js`, { cwd: ROOT, stdio: ['ignore', 'pipe', 'ignore'] }).toString(), 'FC'); }
  catch (e) { return null; }
}
function soSanh(cu, moi, nhan) {
  if (!cu) return;
  for (const mang of ['du_bao', 'ket_qua', 'ghi_luc']) {
    const m = new Map((moi[mang] || []).map(x => [x.id, JSON.stringify(x)]));
    for (const x of cu[mang] || []) {
      if (!m.has(x.id)) loi.push(`[${nhan}] ${mang} ${x.id}: da bi xoa`);
      else if (m.get(x.id) !== JSON.stringify(x)) loi.push(`[${nhan}] ${mang} ${x.id}: da bi sua (so chi duoc ghi them)`);
    }
  }
}
const head = tai('HEAD');
soSanh(head, FC, 'chua commit so voi HEAD');
soSanh(tai('HEAD~1'), head, 'commit HEAD so voi HEAD~1');

// ---- 2b. Quy tac chon loc khai mot noi: models.json -> scorecard.quy_tac_chon_loc phai trung score.js
const qtc = (models.scorecard || {}).quy_tac_chon_loc;
if (!qtc) loi.push('tools/models.json: thieu models.scorecard.quy_tac_chon_loc');
else for (const k of Object.keys(S.CHON_LOC)) if (qtc[k] !== S.CHON_LOC[k]) loi.push(`quy_tac_chon_loc.${k}: models.json ${qtc[k]} khac score.js ${S.CHON_LOC[k]}`);

// ---- 2c. --ghi-luc: ghi them moc cho du bao da commit ma chua co moc. Moc = commit dau tien cua forecasts.js chua id.
if (GHI_LUC) {
  const moi = [];
  for (const id of thieuMoc) {
    let dong = '';
    try { dong = git(`log --reverse --format=%H\\|%cI -S'"id":"${id}"' -- forecasts.js`).split('\n')[0]; } catch (e) {}
    if (!dong) { console.log(`bo qua ${id}: chua commit`); continue; }
    const [h, cd] = dong.split('|');
    moi.push({ id, ngay_ghi: ngayVN(cd), luc: cd, commit: h.slice(0, 7), tep: 'forecasts.js', cach: 'commit dau tien cua forecasts.js co id nay (tools/score.js --ghi-luc)' });
  }
  if (moi.length) {
    let src = rd('forecasts.js').replace(/\s*$/, '\n');
    const them = moi.map(x => ' ' + JSON.stringify(x)).join(',\n');
    if (FC.ghi_luc && FC.ghi_luc.length) src = src.replace(/\n\]\n\};\n$/, ',\n' + them + '\n]\n};\n');
    else if (FC.ghi_luc) src = src.replace(/ghi_luc: \[\s*\]\n\};\n$/, 'ghi_luc: [\n' + them + '\n]\n};\n');
    else src = src.replace(/\n\};\n$/, ',\nghi_luc: [\n' + them + '\n]\n};\n');
    if (load(src, 'FC').ghi_luc.length !== (FC.ghi_luc || []).length + moi.length) { console.log('LOI  khong chen duoc ghi_luc vao forecasts.js'); process.exit(1); }
    fs.writeFileSync(path.join(ROOT, 'forecasts.js'), src);
  }
  console.log(`ghi_luc: them ${moi.length} moc. Nho commit forecasts.js.`);
  process.exit(0);
}

// ---- 3. Bang diem. Ket luan chi tinh tren dong co moc ghi dung han; cot "moi dong" de tham khao.
const r = S.cham(FC, H);
const f = (x, d) => x == null ? '-' : x.toFixed(d);
const kl = (k, x) => { if (k === 'TONG') return ''; const c = S.chonLoc(x); return c.ket_luan + (c.can ? ` ${c.n}/${c.can}` : '') + (c.ly_do ? ` (${c.ly_do})` : ''); };
const mc = x => (x.chi_mo_hinh + x.chi_nen) ? `${x.chi_mo_hinh}/${x.chi_nen}` : '-';
console.log(`BANG DIEM SO DU BAO (${r.ngay}) — ${FC.du_bao.length} du bao, ${FC.ket_qua.length} ket qua, ${(FC.ghi_luc || []).length} moc ghi`);
console.log(`Nen giu nguyen = gia tri history.js cuoi cung <= ngay dat. Dung han = commit dau tien <= ngay dat + ${S.CHON_LOC.tre_toi_da_ngay} ngay.`);
const dau = 'n  cho thieu | khoang trung nen_tr phu   MAE      MAE_nen  U     IS      hep MH/nen | xs Brier chuan';
const dong = (k, x) => k.padEnd(24) + String(x.n).padEnd(3) + String(x.cho).padEnd(4) + String(x.thieu).padEnd(6) + '| ' +
    String(x.n_khoang).padEnd(7) + String(x.trung).padEnd(6) + String(x.trung_nen).padEnd(7) + f(x.phu, 2).padEnd(6) + f(x.mae, 2).padEnd(9) + f(x.mae_nen, 2).padEnd(9) +
    f(x.u, 2).padEnd(6) + f(x.is_tb, 1).padEnd(8) + String(x.hep).padEnd(4) + mc(x).padEnd(7) + '| ' + String(x.n_xs).padEnd(3) + f(x.brier_tb, 3).padEnd(6) + f(x.brier_chuan_tb, 3).padEnd(6);
// Dong TONG khong cong MAE/IS vi moi bien mot don vi (dong, USD, %)
const boTong = t => Object.assign({}, t, { mae: null, mae_nen: null, u: null, is_tb: null });
console.log('\n[A] CHI DONG GHI DUNG HAN — dung cho ket luan');
console.log('nhom'.padEnd(24) + dau + '| ket luan');
const tenNhom = Object.keys(r.nhom);
for (const k of tenNhom) { const x = r.nhom_dung_han[k] || S.cham({ meta: FC.meta, du_bao: [], ket_qua: [] }, H).tong_dung_han; console.log(dong(k, x) + '| ' + kl(k, x)); }
console.log(dong('TONG', boTong(r.tong_dung_han)));
console.log('\n[B] MOI DONG, KE CA GHI BU MUON — chi tham khao');
console.log('nhom'.padEnd(24) + dau + '| ghi muon');
for (const k of tenNhom) console.log(dong(k, r.nhom[k]) + '| ' + r.nhom[k].ghi_muon);
console.log(dong('TONG', boTong(r.tong)) + '| ' + r.tong.ghi_muon);
const lech = r.tung_dong.filter(d => d.trung_ghi_nhan != null && d.trung_ghi_nhan !== d.trung_so).map(d => d.id);
if (lech.length) canh.push(`${lech.length} dong cham tay luc do khac cham theo so (bang diem dung cham theo so): ${lech.join(', ')}`);

for (const w of canh) console.log('WARN', w);
for (const l of loi) console.log('LOI ', l);
console.log(loi.length ? `>>> FAIL ${loi.length} loi` : '>>> OK so du bao');
if (CHECK) process.exit(loi.length ? 1 : 0);
