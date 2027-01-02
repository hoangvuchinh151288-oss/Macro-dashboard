# Nguồn dữ liệu CORE — kết quả dò 26/11/2026

`tools/probe_sources.py` + workflow *Do nguon du lieu* (chỉ chạy khi bấm tay) thử 29 nguồn ứng viên **từ chính runner của GitHub**. Phải dò ở đó: môi trường phát triển chặn gần hết host ngoài package registry nên thử chỗ khác không nói lên gì.

**Chặn hẳn, đừng thử lại**: FRED timeout 60s cả bốn lần (`fredgraph.csv` lẫn `data/*.txt`) · stooq trả HTML chặn bot ở cả `stooq.com` và `stooq.pl` · Yahoo 429 ở mọi endpoint · LBMA và goldprice.org đều 403.

Vàng miếng trong nước cũng không lấy được từ runner: SJC `PriceService.ashx` trả 403, API Bảo Tín Minh Châu timeout 31s. Nhiều site Việt Nam chặn dải IP của GitHub — nhưng VCB XML thì chạy, nên là chặn theo từng nguồn chứ không phải chặn cả nước.

**Bốn field CORE còn lại phải nhập tay**: `fx.tg_tu_do_ban` và `fx.spread_emp` (giá chợ đen, không có nguồn gốc công khai nào) · `gold.sjc_mua` và `gold.sjc_ban` (SJC và BTMC đều không gọi được từ runner).

**Cập nhật 11/12/2026:** `fx.vcb_tienmat` (mua tiền mặt) tự lấy từ cùng dòng USD của VCB XML (thuộc tính `Buy`); thiếu `Buy` thì chỉ field này bỏ qua. `fx.nhnn_tc` lên CORE (ngưỡng 2 ngày) qua mô hình `bien_do_nhnn` trong `models.json`, kéo theo `fx.nhnn_tran`; TC vẫn nhập tay vì runner chưa gọi được sbv.gov.vn, nên sáng thứ Hai số thứ Sáu sẽ báo đỏ đến khi nhập.

**Chuỗi nguồn đang dùng:**

| Field | Nguồn 1 | Dự phòng |
|---|---|---|
| `oil.brent` | EIA RBRTE giao ngay `[PRIMARY]` | datasets/oil-prices → CNBC @LCO.1 |
| `oil.wti` | EIA RWTC giao ngay `[PRIMARY]` | datasets/oil-prices → CNBC @CL.1 |
| `gold.tg_usd` | api.gold-api.com XAU giao ngay | CNBC @GC.1 |
| `dxy.value` | CNBC `.DXY` (chỉ số ICE) | ECB → công thức DXY `[DERIVED]` |
| `fx.vcb_tienmat` | VCB XML, thuộc tính `Buy` | không có |

Ba điều phải nhớ khi sửa chuỗi này:

**EIA là chuỗi cũ, không phải nguồn mới.** FRED trước đây chỉ phát hành lại chuỗi giao ngay của EIA, nên thay FRED bằng EIA là giữ nguyên chuỗi số chứ không đổi công cụ. File `.xls` định dạng BIFF cũ, cần `pip install xlrd` trong workflow.

**CNBC `@LCO.1`/`@CL.1`/`@GC.1` là hợp đồng tương lai, khác giá giao ngay 2–3%.** Chỉ dùng làm dự phòng cuối và note phải ghi rõ. Riêng `.DXY` thì đúng là chỉ số ICE.

**Nguồn trả về ngày quan sát thì ghi ngày đó, không ghi ngày chạy.** Một bộ dữ liệu đóng băng sẽ trông như số mới nếu gán ngày hôm nay cho nó — `datasets/oil-prices` chạy được nhưng ngày chốt 17/11, và script từ chối mọi quan sát cũ hơn 7 ngày rồi rơi xuống nguồn kế tiếp.

## Đường cong liên ngân hàng và lãi suất huy động — kết quả dò 26/11

`tools/probe_reach.py` (bấm tay, bốn chế độ: mặc định đo kết nối · `--trich` xem số có trong HTML không · `--dao` tìm endpoint ẩn · `--servlet` thử endpoint tìm được).

**Đường cong liên ngân hàng: không tự động được từ GitHub Actions.** Đã thử tới cùng, kể cả trình duyệt headless (`tools/probe_sbv.py`, chạy với `nhom=sbv`).

Hai phát hiện xếp chồng:

1. **URL cũ đã chết.** `www.sbv.gov.vn/webcenter/portal/vi/menu/rm/ls/lsbqlnh` nay **redirect im lặng về trang chủ**. Đo bằng HTTP thuần thấy 200 và 424 KB "có từ khoá liên ngân hàng" — đó là menu của trang chủ mới, không phải bảng số. Trang chủ mới và URL cũ trả về đúng cùng 423.876 byte. *Nếu anh còn bookmark đường dẫn cũ để tra tay thì nó đang dẫn về trang chủ.*
2. **Cổng thống kê thật không với tới được.** Đường dẫn đúng là `https://dttktt.sbv.gov.vn/webcenter/portal/vi/menu/rm/ls/lsttlnh` — tìm ra bằng cách liệt kê link trên trang chủ mới. Nhưng subdomain `dttktt.sbv.gov.vn` **timeout ở tầng kết nối** từ runner, cả trang con lẫn trang gốc, cả urllib lẫn Chromium. Cùng loại với SJC (403) và BTMC (timeout): chặn theo IP.

Nên trình duyệt headless không cứu được — vấn đề không nằm ở render mà ở chỗ host không trả lời IP của GitHub. Muốn tự động thì phải chạy fetch từ một máy ở Việt Nam rồi push lên. **Hiện vẫn nhập tay.**

**Lãi suất huy động: được một ngân hàng.** BIDV lộ ba servlet trả JSON sạch, có số thật:

| Endpoint | Nội dung |
|---|---|
| `/ServicesBIDV/InterestDetailServlet` | niêm yết tại quầy |
| `/ServicesLaiSuatOnline/InterestDetailOnlineServlet` | lãi suất online |
| `/ServicesLaiSuatOnline/InterestDetailDepositsServlet` | tiền gửi có kỳ hạn |

Các ngân hàng khác đều không: VCB 200 nhưng dựng bằng JS và không lộ endpoint · VietinBank 405 · Agribank không lộ endpoint · Techcombank 404.

Một ngân hàng không dựng được bảng bốn tầng của `cof_4tang`. Nếu dùng, phải vào **field riêng có nhãn rõ là BIDV**, không được đổ vào `rates_tt1.big4_6_12t` — đó là mức của cả nhóm Big4, không phải của một ngân hàng.

---

# Hợp đồng mô hình — `tools/models.json` + `tools/check_models.py`

Nguyên tắc của bản 2027: **mô hình chuẩn trước, dữ liệu theo sau.** Mỗi mô hình khai rõ công thức, input, chiều dấu, ngưỡng và cách chấm trong `tools/models.json`. Field chỉ tồn tại nếu ít nhất một mô hình gọi tên nó — field không ai gọi là ứng viên bỏ, không cần quyết định thủ công từng nhóm.

```bash
python3 tools/check_models.py                 # chạy được từ bất kỳ cwd nào
python3 tools/check_models.py /đường/dẫn/repo
```

Exit `0` = không mô hình nào thiếu dữ liệu. Exit `1` = có mô hình ở trạng thái KHÔNG ĐỦ, **không được đăng kết luận của mô hình đó**. Exit `2` = không tìm thấy file. Báo cáo máy đọc được ghi ra `tools/models_report.json`.

## Ba loại input — chỉ loại đầu bị kiểm tuổi

| Khoá | Nghĩa | Ví dụ |
|---|---|---|
| `input` | số **đo được**, phải tươi theo tần suất mô hình | `oil.brent`, `yield_curve.on` |
| `tham_so` | hằng số hoặc mức chính sách, không có lịch cập nhật | `ppp_war.base_brent` 73, trần OMO 4,5%, xác suất KB |
| `lich_su` | chuỗi đã chốt theo thiết kế, không bao giờ mới | `cpi.t1_2026`, kiều hối thường niên |

Cả ba đều tính vào độ tin cậy trần và đều được coi là "field được gọi". Lần chạy đầu tiên (23/11) gắn `base_brent`, trần OMO và lãi suất Fed vào `input` nên bốn mô hình bị báo KHÔNG ĐỦ sai — tách ba loại mới ra đúng.

## Quy tắc đặt tần suất

**Tần suất của mô hình = tần suất công bố của input chậm nhất trong nhóm `input`**, không đặt theo mong muốn cập nhật. Nếu một input nhanh hơn hẳn phần còn lại thì tách thành mô hình riêng chứ không hạ ngưỡng cả cụm. Ví dụ `gap_ccs` để WEEKLY vì đường cong 3M/6M chỉ có quote tuần, dù O/N có hằng ngày.

## Độ tin cậy trần

Mỗi mô hình kế thừa mức **thấp nhất** trong các input của nó, theo thang `do_duoc → suy_ra → bao_chi → uoc_luong → lac_hau`. Ánh xạ từ nhãn tier nằm trong `tier_to_do_tin_cay` của `models.json`. Đây là chỗ sửa lỗi tháng 11/2026: EMP ghép một số VCB XML (gốc) với một số chợ đen (báo) nhưng hiện ra với độ chắc chắn như nhau.

## Sinh tự động — `tools/gen_registry.py`

```bash
python3 tools/gen_registry.py            # ghi lại index.html
python3 tools/gen_registry.py --check    # chỉ báo lệch, dùng trong CI
```

Script này **sinh toàn bộ `TIER_MAP`** và **danh sách `FIELD_CHUA_RENDER`** trong `index.html` từ `models.json`. Hai điểm mù cũ biến mất vì không còn hai đăng ký độc lập để quên:

| Khoá trong hợp đồng | Tier nhận được |
|---|---|
| `input` | tần suất của mô hình |
| `output` | tần suất của mô hình |
| `input_phu` | nới một bậc (CORE→WEEKLY→MONTHLY→QUARTERLY) |
| `tham_so`, `lich_su`, `doi_chieu` | **không vào `TIER_MAP`** — cố ý không kiểm tuổi |

Field được nhiều mô hình gọi lấy tier **chặt nhất**. Script in rõ field nào được thêm, field nào bị bỏ và vì sao (đã xóa khỏi `data.js` / không mô hình nào gọi / là tham số).

**Lưới an toàn render.** Field được mô hình gọi nhưng không panel nào có `drow` sẽ rơi xuống thẻ *LƯỚI AN TOÀN RENDER* ở cuối trang thay vì biến mất. Thẻ tự ẩn khi trống — trống là trạng thái mong muốn, còn field trong lưới nghĩa là nó hiển thị được nhưng chưa có chỗ đúng.

Đừng sửa tay khối giữa `// ═══ AUTO-GEN ... ═══` và `// ═══ /AUTO-GEN ═══`, và đừng sửa tay `TIER_MAP`: lần chạy sau sẽ ghi đè.

## Khi thêm mô hình mới

1. Khai đủ `cong_thuc`, `input`, `chieu_dau`, `nguong`, `tan_suat`, `cham_diem`. Thiếu `cham_diem` thì sau này không biết mô hình đúng hay sai.
2. Chạy `check_models.py`, đảm bảo không có `input_thieu`.
3. Chạy `gen_registry.py` — `TIER_MAP` và lưới an toàn tự cập nhật. Thêm `drow` vào panel đúng chỗ khi muốn field ra khỏi lưới.

## Phép tính khai một nơi — `tools/mohinh.py` (11/12/2026)

Bốn mô hình có field dẫn xuất tính bằng hàm trong `tools/mohinh.py`: `ap_luc_ty_gia` (fx.ap_luc_tong_hop), `gold_premium` (gold.premium_sjc), `signal_b` (signals.signal_b), `cpi_nhom` (kiểm tổng và hệ số cpi.du_phong_t12). `fetch_core.py` gọi các hàm này để ghi field mỗi ngày, `check_all.py` lớp [7] gọi lại chính các hàm đó để kiểm field khớp input. Sửa ngưỡng hay hằng số thì sửa ở đầu `tools/mohinh.py` và ghi lại trong `models.json` của mô hình tương ứng. `python3 tools/mohinh.py --backtest` in kiểm tra chiều VCB 5 điểm (trong mẫu).

## Bài học từ lần sinh đầu tiên

Bản khai đặt `hqla_transform` ở CORE, nên mọi field `omo.*` thành ngưỡng 2 ngày và `check_all.py` báo 15 FAIL. Nhưng input chậm nhất của mô hình đó là `omo.trang_thai` (số tuần) và `omo.fx_swap_182d` (sự kiện) — đúng quy tắc phải là WEEKLY. Sửa lại còn 9 FAIL, và 9 field đó quá hạn thật vì dữ liệu dừng ở 18/11. **Khi `TIER_MAP` sinh tự động báo quá nhiều FAIL, kiểm `tan_suat` của mô hình trước khi nghi ngờ dữ liệu.**

---

# tools/check_all.py

Bộ kiểm tra bắt buộc chạy trước khi push.

```bash
python3 tools/check_all.py                 # chạy được từ bất kỳ cwd nào
python3 tools/check_all.py /đường/dẫn/repo
```

Exit `0` = đủ điều kiện push. Exit `1` = có FAIL, **không được push**. Exit `2` = không tìm thấy file.

## Dự báo tự động hằng ngày — `tools/du_bao_tu_dong.js` (02/01/2027)

Job *Cap nhat field CORE* ghi thêm tối đa 4 dự báo khoảng mỗi ngày vào `forecasts.js` cho VCB bán, DXY, vàng thế giới và Brent (mô hình `du_bao_tu_dong`, kỳ hạn 7 ngày, nhóm chấm `du_bao_tu_dong:<biến>`). Quy tắc khai một nơi ở `tools/models.json → du_bao_tu_dong.quy_tac`; sửa ở đó là đổi mô hình, phải ghi ngày sửa.

- Chỉ đặt khi biến có quan sát mới hơn nền của dự báo tự động trước, và nền không cũ quá `tuoi_nen_toi_da` (Brent 10 ngày vì EIA công bố trễ).
- Thử không ghi file: `node tools/du_bao_tu_dong.js --thu`.
- Sau commit đầu, job chạy `node tools/score.js --ghi-luc` rồi commit lần hai để ghi mốc. Vì vậy checkout dùng `fetch-depth: 0`.
- Lỗi ở bước dự báo không chặn số mới: job bỏ dự báo lần đó (`git checkout -- forecasts.js`) rồi đi tiếp.
- Dạng điểm của từng biến chọn trong mẫu ngày 02/01/2027, mẫu nhỏ; đó không phải bằng chứng kỹ năng. Kết luận chỉ từ dự báo ngoài mẫu ghi đúng hạn.

## Tín dụng và M2 — mô hình `tin_dung_m2` (02/01/2027)

Thay `cd_macro` và `dong_tien_rong` (đã chuyển sang `da_bo`). Bốn input nhập tay mỗi tháng, giá trị viết dạng `"+9,73% (T10/2026)"` hoặc `"+15,5% (21/12/2026)"` vì mô hình đọc cả kỳ chốt từ ngoặc:

| Field | Nguồn | Độ trễ |
|---|---|---|
| `m2.tin_dung_ytd` | NHNN họp báo/thông cáo (thường qua báo) | theo họp báo |
| `m2.tong_ptt`, `m2.tien_gui_tctd` | sbv.gov.vn → Dữ liệu thống kê → Tổng phương tiện thanh toán | ~2 tháng |
| `rates_tt1.ldr_nhnn`, `rates_tt1.von_nh_tdh` | sbv.gov.vn → Thống kê một số chỉ tiêu cơ bản | ~1 tháng |

`m2.tin_dung_m2` do `fetch_core.py` tự tính (bước 7 của `derive`), `check_all.py` [7] tính lại. Chênh tín dụng − M2 chỉ tính khi hai số cùng tháng. Runner GitHub và trình duyệt cloud đều không vào được sbv.gov.vn (02/01/2027), nên chưa tự động được.

## Dự báo TC NHNN (02/01/2027)

TC vào `du_bao_tu_dong` với dạng `dong_luc_7n`: điểm = TC + 0,5 × (TC − TC 7 ngày trước). Chỉ đặt khi TC được nhập trong 3 ngày gần nhất (TC vẫn nhập tay). Kiểm trong mẫu 02/01/2027 trên 37 dự báo (06–12/2026): U 0,917 nhưng chỉ thắng giữ nguyên 14/35 lần; không phải bằng chứng kỹ năng. Quan hệ TC với USD/CNY và EUR cùng tuần yếu (tương quan −0,05 và −0,28), nên không dùng DXY/CNY làm biến dự báo. `fx.usd_cny` (tỷ giá chéo tham chiếu ECB qua Frankfurter) được lấy hằng ngày để kiểm lại sau 6 tháng.

## Ngừng đặt dự báo (02/01/2027)

`tools/score.js --check` báo LỖI khi có dự báo mới đặt từ ngày ngừng cho: mô hình có `ngung_du_bao` (`emp`, `bien_do_nhnn`), mô hình đã chuyển sang `da_bo` có `ngay_bo` (`turn_basis`), và field trong `scorecard.ngung_du_bao_field` khi dự báo không gắn mô hình (`fed.rate_range`). Dòng cũ trong sổ giữ nguyên và vẫn được chấm.

## Runner ở Việt Nam — `update-vn.yml`, `tools/fetch_vn.py` (02/01/2027)

Job `.github/workflows/update-vn.yml` chạy trên runner tự đặt ở máy anh Chính (nhãn `vn`), 08:40 và 15:40 ICT, để lấy số từ trang gốc trong nước mà runner GitHub ở Mỹ bị chặn:

| Nguồn | Field | Ghi chú |
|---|---|---|
| sbv.gov.vn/vi/tỷ-giá | `fx.nhnn_tc`, `fx.nhnn_san` (`fx.nhnn_tran` qua `derive`) | Bảng có sẵn trong HTML (dò 02/01/2027 bằng Chrome) |
| sbv.gov.vn/vi/lãi-suất1 | `yield_curve.on/w1/w2/m1/m3/m6/shape`, `irp.gap_1m`, `irp.gap_vnd_usd` | Dòng có dấu (*) là số tham chiếu ngày trước: bỏ qua. Hai gap tính lại với chân USD nhập tay trong `irp.thuc_te` |
| sjc.com.vn PriceService | `gold.sjc_mua`, `gold.sjc_ban` (premium qua `derive`) | sjc.com.vn bật kiểm tra bot Cloudflare cả với Chrome thật (02/01/2027): nhiều khả năng vẫn hỏng, hỏng thì bỏ qua |

- Máy tắt thì job chờ trong hàng đợi (GitHub giữ tối đa 24 giờ), `update-core.yml` vẫn chạy trên máy GitHub như cũ. Hai job dùng nhóm concurrency riêng.
- `tools/cho_job_khac.py` đợi `update-core` chạy xong (tối đa 15 phút). `tools/chay_vn.py` lấy số trên bản main mới nhất, kiểm `truoc-commit`, commit, đẩy; bị từ chối thì làm lại từ đầu, tối đa 3 lần. `update-core.yml` bị từ chối thì rebase, xung đột thì cũng làm lại từ đầu.
- `.gitattributes` giữ LF cho mọi file văn bản vì Git trên Windows mặc định đổi sang CRLF, làm hỏng các regex đọc `data.js`.
- Sbv.gov.vn có WAF (F5): gọi dồn nhiều trang liền nhau thì bị trả "Request Rejected". Mỗi lần chạy chỉ gọi 2 trang.
- Chưa tự động: M2, LDR, BOP (trang thống kê sbv.gov.vn, chưa dò được cấu trúc vì WAF chặn), xăng (thông cáo Bộ Công Thương), TPCP 10Y, giá tự do, gap swap desk, LS huy động thực tế.
- Thử không cần mạng: `python tools/fetch_vn.py --dry-run --tu-file tc=a.html lnh=b.html sjc=c.json`.

## Hai pha — `--pha truoc-commit` / `--pha sau-commit`

```bash
python3 tools/check_all.py --pha truoc-commit   # lớp 1,2,3,4 — chặn commit
python3 tools/check_all.py --pha sau-commit     # lớp 5,5b,6 — chuông báo
python3 tools/check_all.py                      # tất cả, dùng khi push tay
```

Mọi lần chạy đều chạy **đủ bảy lớp và in đủ kết quả**; cờ `--pha` chỉ đổi lớp nào được tính vào mã thoát. Lỗi ngoài pha vẫn in ra dưới nhãn *lỗi ngoài pha này*.

| Pha | Lớp tính vào mã thoát | Vai trò |
|---|---|---|
| `truoc-commit` | 1, 2, 3, 4 — cú pháp, runtime, NaN, kiểu dữ liệu | bảo vệ trang đang chạy; chặn commit |
| `sau-commit` | 5, 5b, 6 — tuổi, nguồn CORE, mâu thuẫn chéo | chuông báo dữ liệu cũ; chạy sau commit |

**Vì sao phải tách.** Workflow cũ chạy fetch → check_all → commit. Dữ liệu cũ làm check_all FAIL ở lớp 5, job dừng, nên số VCB vừa lấy được cũng không vào được repo — dữ liệu cũ làm job hỏng, job hỏng làm dữ liệu cũ thêm. Ba lần chạy 23, 24, 25/11/2026 (run `45144750330`, `45380623267`, `45589770313`) đều như vậy: fetch lấy được `fx.vcb_mua` 25.600 → 25.640 rồi ném đi. Số mới lấy về luôn tốt hơn số cũ, nên không được chặn nó vì chỗ khác cũ. Chuông báo vẫn kêu — job vẫn đỏ khi dữ liệu quá hạn — chỉ không còn giam dữ liệu mới.

## Cấu trúc repo

Từ **v5.82 (01/11/2026)** dữ liệu tách khỏi render:

| File | Nội dung |
|---|---|
| `data.js` | `const D = {...}` — toàn bộ dữ liệu, 186 KB |
| `index.html` | chỉ còn render, 140 KB (trước khi tách: 326 KB một file) |

`index.html` nạp `<script src="data.js">` trước script render. `const D` khai báo ở top-level của classic script nên script sau nhìn thấy được.

Lý do tách: cập nhật trước đây là phẫu thuật regex trên file 326 KB, `git diff` không đọc được, và dữ liệu lẫn trong code render thì không tự động hoá được.

## Các lớp kiểm tra

| # | Kiểm tra | Bắt được gì |
|---|---|---|
| 1 | **Syntax** — ghi từng `<script>` ra file rồi `node --check` | Lỗi cú pháp JS |
| 2 | **Runtime** — chạy toàn bộ script với DOM giả lập | Tham chiếu tới section đã xoá, sai kiểu khi render. `node --check` không bắt được loại này |
| 3 | **NaN / undefined** | Giá trị rò rỉ ra HTML hiển thị |
| 4 | **Kiểu dữ liệu** | Chuỗi văn xuôi nhồi vào field lẽ ra là số (danh sách `NUMFIELDS`) |
| 5 | **Tier age** | Field quá ngưỡng tuổi của tier theo `TIER_MAP`. Quá hạn CORE = FAIL, các tier khác = WARN |
| 5b | **Nguồn của CORE** | Field CORE dùng `[PRESS]`. Nguồn tổng hợp đã từng ghi sai lãi suất Big4 6,60–6,80% trong khi VCB thực tế 3,00/5,40 |
| 6 | **Mâu thuẫn chéo** | Một chỉ tiêu được nhắc ở nhiều field với giá trị khác nhau — tức một nơi đã cập nhật, nơi kia chưa. Hiện đối chiếu **11 chỉ tiêu** |
| 7 | **Field dẫn xuất** | `fx.nhnn_tran`, `fx.spread_emp`, `ppp_war.war_premium` khớp phép tính từ input (giai đoạn 1, 11/12/2026) |
| 8 | **Sổ dự báo** — `node tools/score.js --check` | `forecasts.js` bị sửa hoặc xoá dòng cũ, thiếu trường bắt buộc, khoảng hẹp hơn sàn lịch sử mà không ghi lý do |

## Ghi chú thiết kế

**Lớp 1 phải ghi ra file.** `node --check /dev/stdin` cho kết quả sai, đã gặp.

**Lớp 2 là bắt buộc.** Đã có lần cả trang trắng vì lỗi runtime mà lớp 1 không bắt được.

**Lớp 6 chỉ quét `value:`, không quét `note:`.** Note chứa chuỗi lịch sử hợp lệ nên quét cả file sinh ra hàng chục cảnh báo giả. Cách làm: lấy giá trị của field chuẩn (`oil.brent`, `fx.nhnn_tc`, `fx.vcb_ban`, `yield_curve.on`), rồi tìm trong các value khác những lần nhắc **có nhãn** như `Brent 109,86`. Lệch nhau nghĩa là một nơi đã cập nhật, nơi kia chưa.

Lớp 6 bỏ qua value chứa các dấu hiệu bản ghi lịch sử có chủ đích: `→`, `Chuỗi:`, `DU BAO CU`, `DA LAC HAU`, `giu lai de DOI CHIEU`, `SO CU`. Khi cố tình lưu số cũ để đối chiếu, dùng một trong các cụm này để không bị cảnh báo giả.

**Lớp 6 cũng bỏ qua value của đường cong khác**: `USD LIEN NGAN HANG`, `DUONG CONG USD`. Đường cong USD liên ngân hàng dùng đúng nhãn kỳ hạn như VND (`O/N`, `1M`), nên không có nhãn phân biệt thì lớp 6 báo mâu thuẫn giả. Gặp ngày 05/11: `irp.thuc_te` ghi `USD ... O/N 3,85` bị báo lệch với `yield_curve.on = 3,70`. **Khi thêm field nhắc kỳ hạn của một đường cong không phải VND, phải có nhãn `USD` trong value.**

## Khi thêm field mới

- Field lẽ ra là số → thêm tên vào `NUMFIELDS` (lớp 4).
- **Field mới phải thêm `drow(...)` vào panel trong `index.html`, KHÔNG chỉ thêm vào `TIER_MAP`.** `TIER_MAP` chỉ bật kiểm tra tuổi; nó **không** làm field hiện trên trang. Gặp 13/11: bốn field thêm trong một tuần (`gap_swap_mkt`, `bom_du_test`, `mua_spot_25500`, `trangthai_usd_q3`) đều có trong `data.js` và qua đủ 7 lớp kiểm tra, nhưng **không hiện trên dashboard** vì panel `omo` render bằng danh sách `drow` cố định. Bảy lớp kiểm tra không bắt được lỗi này — chỉ render check bằng Chromium mới thấy. **Sau khi thêm field, luôn mở trang và tìm chuỗi trong `value` để xác nhận nó hiện.**
- Field cần theo dõi độ tươi → thêm vào `TIER_MAP` trong `index.html`. **Field không nằm trong `TIER_MAP` sẽ không bao giờ bị kiểm tra tuổi** — đây là nguồn điểm mù đã gặp nhiều lần. Ví dụ đã làm đúng: `omo.fx_swap_182d` (thêm 05/11) được đăng ký ngay vào `WEEKLY`.
- Chỉ tiêu hay bị nhắc lại ở nhiều panel → thêm vào `CANON` (lớp 6).

# Sổ dự báo — `forecasts.js` + `score.js` (giai đoạn 2, 11/12/2026)

**Mục đích:** mỗi dự báo là một dòng cố định, chấm tự động, so với cách "giữ nguyên".

| File | Vai trò |
|---|---|
| `forecasts.js` | `const FC = {meta, du_bao, ket_qua}`. **Chỉ ghi thêm.** Đặt lại dự báo = thêm dòng mới với id mới |
| `score.js` | Hàm chấm dùng chung cho trình duyệt (`SCORE.cham`) và node |
| `tools/score.js` | In bảng điểm; `--check` kiểm tra sổ (lớp 8 của check_all) |

**Một dòng khoảng** cần: `id, model_id (null nếu chưa gắn), bien (khoá trong history.js hoặc null), field, loai:"khoang", ngay_dat, ngay_dich, diem, thap, cao, nen, nen_ngay, nguon_goc`. Tuỳ chọn: `sai_lech_ngay` (mặc định 3), `ly_do_hep`, `ghi_chu`.
**Một dòng xác suất** (Fed, kịch bản): `loai:"xac_suat", phuong_an:{A:p,...}`, chuẩn thị trường ở `chuan_xs`.

**Chấm:** lấy `ket_qua` cùng id; nếu không có thì lấy số `history.js` trong `[ngay_dich − sai_lech_ngay, ngay_dich]`. Chỉ số: trúng khoảng, MAE điểm giữa, MAE giữ nguyên, U = tỷ số hai MAE, interval score α = 0,2, Brier cho xác suất.

**Sàn độ rộng** (`meta.san_1_tuan`): nửa độ rộng ≥ sàn × √(số ngày/7), áp từ `meta.hieu_luc`. Sàn = phân vị 80% của |thay đổi 1 tuần| trên lịch sử git 03–12/2026.

**Chuẩn so sánh** của từng mô hình khai ở `models.json` (`chuan_so_sanh`, giải thích ở `_chuan_so_sanh`). Hiện `giu_nguyen` và `cme_fedwatch` tính được; `mom_cung_ky_nam_truoc` tương đương YoY giữ nguyên (xem `_chuan_so_sanh`); `duong_cong_tuong_lai` và `cung_ky_nam_truoc` cần chuỗi chưa có trong `history.js` nên tạm dùng giữ nguyên.

**Dữ liệu ban đầu:** 49 dự báo tuần ghi bù từ bảng chấm điểm (04–08/2026, id `bf_*`, dùng kết quả chấm tay lúc đó) và 13 dự báo đặt 05–13/11 cho 31/12 và các mốc tháng 12.

**Chọn lọc mô hình (giai đoạn 4):** `score.js` → `chonLoc` cho mỗi nhóm một kết luận: chưa đủ mẫu (dưới 20 dự báo đã chấm), giữ (U < 1 và trúng khoảng ≥ 50%; xác suất: Brier thấp hơn chuẩn), hoặc xem xét chuyển sang trang chuyên sâu / bỏ. Số ngưỡng khai một nơi ở `models.json` → `scorecard.quy_tac_chon_loc`; `score.js --check` báo lỗi nếu `CHON_LOC` trong `score.js` lệch. Kết luận chỉ là đề xuất: chuyển hay bỏ mô hình vẫn sửa tay vào `da_bo` kèm số liệu.
