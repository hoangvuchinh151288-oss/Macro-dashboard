// ═══ CHAM DIEM SO DU BAO (forecasts.js) — chay duoc trong trinh duyet (window.SCORE) va node (require) ═══
// Khong co so viet tay: moi chi so tinh tu FC.du_bao, FC.ket_qua va H (history.js).
(function (root, factory) {
  var S = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = S; else root.SCORE = S;
})(this, function () {
  var DAY = 864e5;
  function ms(iso) { return Date.parse(iso + 'T00:00:00Z'); }
  function soNgay(a, b) { return Math.round((ms(b) - ms(a)) / DAY); }

  // Gia tri thuc te cho mot du bao. Tra ve {trang_thai:'co'|'cho'|'thieu', v, ngay, nguon}
  function thucTe(e, kq, H, homNay, meta) {
    if (kq) return { trang_thai: 'co', v: kq.gia_tri, pa: kq.phuong_an, ngay: kq.ngay, nguon: 'ket_qua', trung_ghi_nhan: kq.trung_ghi_nhan };
    if (e.ngay_dich > homNay) return { trang_thai: 'cho' };
    var tol = e.sai_lech_ngay != null ? e.sai_lech_ngay : (meta && meta.sai_lech_ngay_mac_dinh != null ? meta.sai_lech_ngay_mac_dinh : 3);
    var s = e.bien && H ? H[e.bien] : null, best = null;
    if (s) for (var i = 0; i < s.length; i++) {
      var d = s[i][0], v = s[i][1];
      if (typeof v !== 'number' || d > e.ngay_dich || d < e.ngay_dat) continue;
      if (soNgay(d, e.ngay_dich) > tol) continue;
      if (!best || d > best[0]) best = s[i];
    }
    if (best) return { trang_thai: 'co', v: best[1], ngay: best[0], nguon: 'history.js' };
    return { trang_thai: 'thieu' };
  }

  function sanKhoang(e, meta) {
    var s = meta && meta.san_1_tuan ? meta.san_1_tuan[e.bien] : null;
    if (s == null) return null;
    return s * Math.sqrt(Math.max(soNgay(e.ngay_dat, e.ngay_dich), 1) / 7);
  }

  function brier(p, pa) {
    var k, t = 0, ks = {};
    for (k in p) ks[k] = 1; ks[pa] = 1;
    for (k in ks) { var o = k === pa ? 1 : 0; t += Math.pow((p[k] || 0) - o, 2); }
    return t;
  }

  // Gia tri cuoi cung cua bien trong history.js co ngay <= ngay_dat: [ngay, v] hoac null
  function nenTai(e, H) {
    var s = e.bien && H ? H[e.bien] : null, best = null;
    if (s) for (var i = 0; i < s.length; i++) {
      if (typeof s[i][1] !== 'number' || s[i][0] > e.ngay_dat) continue;
      if (!best || s[i][0] >= best[0]) best = s[i];
    }
    return best;
  }

  // Moc ghi so: so ngay tu ngay_dat den commit dau tien (forecasts.js -> ghi_luc). null = chua co moc.
  function moc(e, gl, q) {
    if (!gl) return { tre_ghi: null, dung_han: false };
    var tre = soNgay(e.ngay_dat, gl.ngay_ghi);
    return { tre_ghi: tre, dung_han: tre <= (q || CHON_LOC).tre_toi_da_ngay };
  }

  function chamMot(e, kq, H, homNay, meta, gl) {
    var tt = thucTe(e, kq, H, homNay, meta), m = moc(e, gl),
        r = { id: e.id, nhom: e.nhom || e.model_id || ('field:' + e.field), loai: e.loai, trang_thai: tt.trang_thai, tre_ghi: m.tre_ghi, dung_han: m.dung_han };
    if (tt.trang_thai !== 'co') return r;
    if (e.loai === 'xac_suat') {
      if (!tt.pa) { r.trang_thai = 'thieu'; return r; }
      r.pa = tt.pa; r.brier = brier(e.phuong_an, tt.pa);
      if (e.chuan_xs) r.brier_chuan = brier(e.chuan_xs, tt.pa);
      return r;
    }
    var a = 1 - ((meta && meta.muc_tin_cay_danh_nghia) || 0.8), v = tt.v, diem = e.diem != null ? e.diem : (e.thap + e.cao) / 2;
    r.v = v; r.ngay_tt = tt.ngay; r.nguon_tt = tt.nguon;
    r.trung_so = v >= e.thap && v <= e.cao;
    r.trung = r.trung_so;                                   // tu 12/12: cham theo so, khong theo ket qua cham tay
    if (tt.trung_ghi_nhan != null) r.trung_ghi_nhan = tt.trung_ghi_nhan;   // chi de doi chieu
    r.ae = Math.abs(v - diem);
    // Chuan giu nguyen = gia tri cuoi cung history.js co ngay <= ngay_dat. Khong co lich su thi lui ve truong nen cua dong.
    var nen = nenTai(e, H);
    if (nen) { r.nen = nen[1]; r.nen_ngay = nen[0]; r.nen_nguon = 'history.js'; }
    else if (e.nen != null) { r.nen = e.nen; r.nen_ngay = e.nen_ngay; r.nen_nguon = 'so'; }
    r.ae_nen = r.nen != null ? Math.abs(v - r.nen) : null;
    r.trung_nen = r.nen != null ? Math.abs(v - r.nen) <= (e.cao - e.thap) / 2 : null;   // giu nguyen, cung do rong khoang
    r.ae_nen_cu = e.nen != null ? Math.abs(v - e.nen) : null;                         // nen ghi trong so, de doi chieu
    r.is = (e.cao - e.thap) + (2 / a) * Math.max(0, e.thap - v) + (2 / a) * Math.max(0, v - e.cao);
    var san = sanKhoang(e, meta);
    r.hep_hon_san = san != null && (e.cao - e.thap) / 2 < san;
    return r;
  }

  function cham(FC, H, homNay) {
    homNay = homNay || new Date().toISOString().slice(0, 10);
    var kqMap = {}, glMap = {}, i;
    for (i = 0; i < FC.ket_qua.length; i++) kqMap[FC.ket_qua[i].id] = FC.ket_qua[i];
    for (i = 0; i < (FC.ghi_luc || []).length; i++) if (!glMap[FC.ghi_luc[i].id]) glMap[FC.ghi_luc[i].id] = FC.ghi_luc[i];
    var ds = FC.du_bao.map(function (e) { return chamMot(e, kqMap[e.id], H, homNay, FC.meta, glMap[e.id]); });
    var dh = ds.filter(function (r) { return r.dung_han; });
    var nhom = function (r) { return r.nhom; }, tatCa = function () { return 'tat_ca'; };
    // nhom/tong: moi dong (tham khao). nhom_dung_han/tong_dung_han: chi dong co moc ghi dung han -> dung cho ket luan.
    return { ngay: homNay, tung_dong: ds, nhom: gop(ds, nhom), tong: gop(ds, tatCa).tat_ca,
             nhom_dung_han: gop(dh, nhom), tong_dung_han: gop(dh, tatCa).tat_ca || hoanTat(nhomRong()) };
  }

  function nhomRong() {
    return { n: 0, cho: 0, thieu: 0, ghi_muon: 0, n_khoang: 0, trung: 0, trung_so: 0, ae: 0, ae_nen: 0, n_nen: 0, trung_nen: 0,
             thang_nen: 0, thua_nen: 0, chi_mo_hinh: 0, chi_nen: 0, is: 0, hep: 0, n_xs: 0, brier: 0, brier_chuan: 0, n_chuan: 0 };
  }

  function gop(ds, khoa) {
    var g = {};
    ds.forEach(function (r) {
      var k = khoa(r), x = g[k] || (g[k] = nhomRong());
      x.n++; if (!r.dung_han) x.ghi_muon++;
      if (r.trang_thai === 'cho') { x.cho++; return; }
      if (r.trang_thai === 'thieu') { x.thieu++; return; }
      if (r.loai === 'xac_suat') { x.n_xs++; x.brier += r.brier; if (r.brier_chuan != null) { x.n_chuan++; x.brier_chuan += r.brier_chuan; } return; }
      x.n_khoang++; if (r.trung) x.trung++; if (r.trung_so) x.trung_so++;
      x.ae += r.ae; x.is += r.is; if (r.hep_hon_san) x.hep++;
      if (r.ae_nen != null) {
        x.n_nen++; x.ae_nen += r.ae_nen; if (r.trung_nen) x.trung_nen++;
        if (r.ae < r.ae_nen) x.thang_nen++; else if (r.ae > r.ae_nen) x.thua_nen++;
        if (r.trung && !r.trung_nen) x.chi_mo_hinh++; else if (!r.trung && r.trung_nen) x.chi_nen++;   // cho McNemar
      }
    });
    for (var k in g) hoanTat(g[k]);
    return g;
  }

  function hoanTat(x) {
    x.phu = x.n_khoang ? x.trung / x.n_khoang : null;
    x.mae = x.n_khoang ? x.ae / x.n_khoang : null;
    x.mae_nen = x.n_nen ? x.ae_nen / x.n_nen : null;
    x.u = x.mae_nen ? x.mae / x.mae_nen : null;    // chi dung khi moi dong deu co nen; xem n_nen
    x.phu_nen = x.n_nen ? x.trung_nen / x.n_nen : null;
    x.is_tb = x.n_khoang ? x.is / x.n_khoang : null;
    x.brier_tb = x.n_xs ? x.brier / x.n_xs : null;
    x.brier_chuan_tb = x.n_chuan ? x.brier_chuan / x.n_chuan : null;
    return x;
  }

  // Quy tac chon loc (giai doan 4). Phai trung voi tools/models.json -> models.scorecard.quy_tac_chon_loc;
  // tools/score.js --check bao loi neu lech.
  // tre_toi_da_ngay: chi tinh dong co commit dau tien khong muon hon ngay_dat qua so ngay nay (them 12/12/2026).
  var CHON_LOC = { n_toi_thieu: 20, u_toi_da: 1, trung_toi_thieu: 0.5, tre_toi_da_ngay: 1 };

  // Ket luan cho mot nhom: 'chua_du_mau' | 'giu' | 'xem_xet' | 'chua_co_chuan'
  function chonLoc(x, q) {
    q = q || CHON_LOC;
    if (x.n_xs > 0 && x.n_khoang === 0) {
      if (x.n_xs < q.n_toi_thieu) return { ket_luan: 'chua_du_mau', n: x.n_xs, can: q.n_toi_thieu };
      if (x.brier_chuan_tb == null) return { ket_luan: 'chua_co_chuan', n: x.n_xs };
      return x.brier_tb < x.brier_chuan_tb ? { ket_luan: 'giu', n: x.n_xs } : { ket_luan: 'xem_xet', n: x.n_xs, ly_do: 'Brier khong thap hon chuan' };
    }
    if (x.n_khoang < q.n_toi_thieu) return { ket_luan: 'chua_du_mau', n: x.n_khoang, can: q.n_toi_thieu };
    if (x.u == null || x.n_nen < x.n_khoang) return { ket_luan: 'chua_co_chuan', n: x.n_khoang };
    var lyDo = [];
    if (!(x.u < q.u_toi_da)) lyDo.push('U khong duoi ' + q.u_toi_da);
    if (x.phu < q.trung_toi_thieu) lyDo.push('trung duoi ' + Math.round(q.trung_toi_thieu * 100) + '%');
    return lyDo.length ? { ket_luan: 'xem_xet', n: x.n_khoang, ly_do: lyDo.join(', ') } : { ket_luan: 'giu', n: x.n_khoang };
  }

  return { cham: cham, sanKhoang: sanKhoang, soNgay: soNgay, chonLoc: chonLoc, nenTai: nenTai, CHON_LOC: CHON_LOC };
});
