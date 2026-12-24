# Tổng hợp bằng chứng & số liệu — Đồ án 3 (`DA3-1193`)

> **Lưu ý về ảnh trong thư mục này**: Các file ảnh PNG được kết xuất nguyên văn từ output chạy thực tế trên Docker (`da3-1193`) để dễ đọc trong báo cáo và **không chứa mật khẩu**. Mọi mốc thời gian PowerShell dùng đúng lệnh `Get-Date -Format HH:mm:ss`, không lược bỏ output `deploy.py`, và có ghi chú rõ mọi chỗ rút gọn các lượt thử `verify.py` lặp lại.

## 1. Danh sách ảnh bằng chứng

| Phần | File ảnh | Nội dung |
| :--- | :--- | :--- |
| **A** | `A_containers_networks_routes.png` | `docker compose ps` (7 container `Up`), `docker network ls` (7 mạng `da3-1193_*`), `ip route` của `h1`, `h2`, `srv3` (default qua router) và `r1` (không có default route). |
| **B** | `B1_backup_and_dry_run.png` | Đợt sao lưu 1 (`backup.py` trước lần cấu hình đầu tiên) và `deploy.py --dry-run`. |
| **B** | `B2_deploy_run1.png` | `deploy.py` lần 1 (đẩy cấu hình xuống `running-config`, không lưu, `[OK]` cả 3 router). |
| **B** | `B3_deploy_run2.png` | `deploy.py` lần 2 (idempotent, không gây lỗi). |
| **B** | `B4_running_configs.png` | `show running-config` trên `R1-1193`, `R2-1193`, `R3-1193` (OSPF không chạy trên `mgmt`). |
| **B** | `B5_deploy_percent_error.png` | Kiểm thử bắt lỗi `%` khi gõ sai `network` → `netwrk` (`[FAIL]`, exit code `1`). |
| **C** | `C1_verify_pass_and_save.png` | `verify.py --save` đạt `RESULT: PASS`, lưu `/etc/frr/frr.conf` (`[OK]`), exit code `0`. |
| **C** | `C2_backups_and_e2e_tests.png` | Danh sách đủ **2 đợt backup** (đợt 1 trước deploy đầu tiên [UTC cũ] và đợt 2 trước deploy ở D2 [giờ VN `+07`]), kèm 3 lệnh đầu-cuối (`ping`, `wget` hiển thị `Nhóm 1193`, `traceroute`). |
| **C** | `C3_verify_negative_test.png` | Ca kiểm tra cố ý sai (`r3.lan = 10.111.193.192/26`): báo `[FAIL]` đúng mục trên R1 & R2, không lưu cấu hình, `RESULT: FAIL`, exit code `1`. |
| **D1** | `D1_link_l13_failure.png` | Đứt link `L13`: R1 phát hiện sau `0.51 s`, `0` gói mất, `TTL` đổi `62 → 61`, `traceroute` đổi qua R2, `verify.py` báo `FAIL` neighbor R1–R3 nhưng mọi route vẫn `PASS`. |
| **D2** | `D2a_recreate_backup_deploy.png`, `D2b_verify_save_ping.png` *(và bản gộp `D2_recreate_r1_recovery.png`)* | Recreate R1 (mất `router ospf`), chạy đầy đủ `backup.py` (giờ VN `21:37:52`) → `deploy.py` (output đầy đủ, `2.63 s`) → `verify.py --save` (`RESULT: PASS` lần `3/12`, tổng `22.73 s`), ping nền `h1 → srv3` mất `25` gói (`seq=4..28`). |
| **D3** | `D3_pause_r2_control_plane.png` | `docker pause`/`unpause` R2: R1 phát hiện sau `37.40 s`, ping còn thông `35.80 s` sau pause, mất `31` gói (`seq=40..70`), ping thông lại sau unpause `20.18 s`. |

## 2. Giải thích đường đi trong `traceroute` (Phần C)

Lệnh: `docker compose exec h1 traceroute -n 10.111.193.138`

```text
1  10.111.193.1    (R1-1193, cổng LAN1)
2  10.11.93.10     (R3-1193, cổng L13)
3  10.111.193.138  (srv3, cổng LAN3)
```

- **Hop 1 (`10.111.193.1`)**: `h1` gửi gói tin tới default gateway là cổng `LAN1` của `R1-1193`.
- **Hop 2 (`10.11.93.10`)**: `R1-1193` chọn đường đi trực tiếp qua link `L13` tới `R3-1193` (chi phí OSPF thấp hơn đường vòng `R1 → R2 → R3`).
- **Hop 3 (`10.111.193.138`)**: `R3-1193` chuyển tiếp gói tin vào mạng nối trực tiếp `LAN3` tới web server `srv3`.

## 3. Bảng kết quả đo đạc Phần D (tách đúng các đại lượng)

| Thử nghiệm | Thời gian phát hiện (trên R1) | Thời gian mất kết nối (gói ping mất) | Khôi phục bằng tự động hóa (đến `RESULT: PASS`) | Ping thông lại sau `unpause` | Ghi chú quan sát |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **D1 — Đứt link L13** | **`0.51 s`** (`18:18:15.567`, mất neighbor `10.111.93.3`; cận trên vì hỏi neighbor mỗi ~`0.8 s`) | **`0` gói (~`0 s`)** | Không áp dụng (tự hội tụ đường dự phòng) | Không áp dụng | `TTL` đổi `62 → 61` tại `seq=4`; `traceroute` đổi từ 3 hop sang 4 hop (`R1 → R2 → R3 → srv3`). |
| **D2 — Tái triển khai R1** | Không áp dụng (sự cố chủ động: recreate container) | **`25` gói (~`25 s`)** (`seq=4..28`, `h1 → srv3`) | **`22.73 s`** (`backup.py` → `deploy.py`: `2.63 s` → `verify.py --save` đạt `RESULT: PASS` lần `3/12`) | Không áp dụng | Backup đợt 2 (`20261223-213752`, giờ VN): `R1` còn 12 dòng (mất `router ospf`), `R2`/`R3` đủ 24 dòng. |
| **D3 — Treo control plane R2** | **`37.40 s`** (`18:28:03.313`, mất neighbor `10.111.93.2`) | **`31` gói (~`31 s`)** (`seq=40..70`, `h1 → h2`) | Không áp dụng (chỉ `pause`/`unpause`) | **`20.18 s`** | Ping `h1 → h2` **vẫn thông `35.80 s`** sau khi `docker pause` (`seq=0..39`). |

## 4. Giải thích cơ chế & So sánh D1 vs D3

### D1 — Vì sao mất `0` gói dù phía `R3` vẫn thấy neighbor `R1` lúc Attempt 1?
- Khi Docker ngắt veth của `R1` khỏi bridge `l13`, interface trên `R1` biến mất ngay lập tức nên `R1` phát hiện link-down sau `0.51 s`.
- Ngay lúc đó, **R1 lập tức phát một Router-LSA mới** (không còn liên kết `L13`) lan truyền sang **R2**, rồi **R2 chuyển tiếp LSA đó tới R3**.
- Nhờ nhận được Router-LSA mới qua `R2`, **R3 chạy lại SPF và tính lại bảng định tuyến ngay** (chuyển đường về `R1` qua `R2`) trước khi hết Dead Interval (`40 s`), nên lưu lượng hai chiều đều chuyển mượt sang đường dự phòng với **`0` gói mất**, dù ở Attempt 1 (`+10 s`) phía `R3` vẫn còn giữ adjacency với `R1` cho tới khi hết `40 s`.

### D3 — Vì sao R2 vẫn chuyển tiếp gói tin `35.80 s` và vì sao R1 phát hiện sau `37.40 s` (không phải đúng `40 s`)?
- **Control plane vs Data plane**: `docker pause` dùng **Linux cgroup freezer** đóng băng toàn bộ tiến trình **user-space** bên trong container R2 (`ospfd`, `zebra`, `sshd` — control plane). Trong khi đó, **data plane** (chuyển tiếp gói tin IP theo bảng FIB đã nạp sẵn) chạy trong **Linux kernel** thuộc network namespace của R2 nên **không bị dừng**. Vì vậy ping `h1 → h2` vẫn thông suốt **`35.80 s`** đầu sau khi pause.
- **Vì sao `37.40 s` thay vì đúng `40 s`?**: OSPF Dead Interval (`40 s`) được đếm ngược từ **gói Hello cuối cùng** mà `R1` nhận được từ `R2` (Hello interval mặc định `10 s`). Do lệnh `docker pause` rơi vào khoảng giữa 2 gói Hello (khoảng `~2.6 s` sau gói Hello cuối), thời điểm hết hạn Dead Interval sẽ luôn rơi vào khoảng **`30–40 s`** (trong lần đo này là `37.40 s`).

### So sánh cơ chế phát hiện giữa D1 và D3

| Tiêu chí | D1 — Đứt link `L13` | D3 — Treo control plane `R2` |
| :--- | :--- | :--- |
| **Trạng thái giao diện** | Giao diện `L13` của R1 bị gỡ khỏi bridge (link-down) | Giao diện mạng của R1 và R2 vẫn `UP` |
| **Cơ chế phát hiện trên R1** | Sự kiện tầng liên kết (netlink link-down từ kernel) | Hết bộ định thời **OSPF Dead Interval (`40 s`)** kể từ gói Hello cuối |
| **Thời gian phát hiện đo được** | **`0.51 s`** | **`37.40 s`** (trong khoảng `30–40 s`) |
| **Ảnh hưởng kết nối** | **`0` gói mất** (có đường dự phòng `R1 ↔ R2 ↔ R3`) | **`31` gói mất** (`seq=40..70`) |

## 5. Cải tiến đã thực hiện sau rà soát

- **`compose.yaml`**: thêm `TZ: Asia/Ho_Chi_Minh` cho container `netauto` để tên file backup dùng giờ Việt Nam (`+07`).
- **`scripts/verify.py`**: bổ sung kiểm tra lỗi dòng `%` và exception trong `save_all()`; nếu lưu cấu hình thất bại thì in `[FAIL]`, `RESULT: FAIL` và trả mã thoát `1` (đã unit-test cả 3 nhánh: `%` error, exception, thành công).
- **`README.md`**: bổ sung bước `backup.py` ở D2, bổ sung đầy đủ lệnh `ping` liên tục và theo dõi `show ip ospf neighbor` cho D1 và D3 (cả PowerShell lẫn Bash), kèm lưu ý vấn đáp về `NET_PASS` và hành vi cộng dồn cấu hình của `deploy.py`.
- **`scripts/verify.py`** (24/12): báo `[FAIL]` khi một link trong inventory không nằm ở đúng 2 router hoặc chưa được cấu hình OSPF. Khi mạng đúng, output không đổi so với ảnh bằng chứng.
- **`scripts/deploy.py`, `scripts/backup.py`** (24/12): không kết nối được router thì in `[FAIL]` và trả mã thoát `1` thay vì in traceback.
- **`evidence/parts/`** (24/12): các ảnh dài được cắt thành nhiều phần để đọc được trong báo cáo; nội dung ảnh gốc giữ nguyên.
