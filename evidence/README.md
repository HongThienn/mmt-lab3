# Tổng hợp bằng chứng & số liệu — Đồ án 3 (`DA3-1193`)

## 1. Danh sách ảnh chụp bằng chứng

| Phần | File ảnh | Nội dung |
| :--- | :--- | :--- |
| **A** | `A_containers_networks_routes.png` | `docker compose ps` (7 container `Up`), `docker network ls` (7 mạng `da3-1193_*`), `ip route` của `h1`, `h2`, `srv3` (default qua router) và `r1` (không có default route). |
| **B** | `B1_backup_and_dry_run.png` | `backup.py` chạy trước thay đổi (tạo 3 file `<hostname>-<timestamp>.cfg`) và `deploy.py --dry-run`. |
| **B** | `B2_deploy_run1.png` | `deploy.py` lần 1 (đẩy cấu hình vào running-config, không lưu, `[OK]` cả 3 router). |
| **B** | `B3_deploy_run2.png` | `deploy.py` lần 2 (idempotent, không lỗi). |
| **B** | `B4_running_configs.png` | `show running-config` trên `R1-1193`, `R2-1193`, `R3-1193` (không có mạng `mgmt` `172.20.93.0/24`). |
| **B** | `B5_deploy_percent_error.png` | Kiểm thử bắt lỗi `%` khi gõ sai `network` → `netwrk` (`[FAIL]`, exit code `1`). |
| **C** | `C1_verify_pass_and_save.png` | `verify.py --save` đạt `RESULT: PASS`, lưu `/etc/frr/frr.conf` (`[OK]`), exit code `0`. |
| **C** | `C2_backups_and_e2e_tests.png` | Danh sách file backup và 3 lệnh đầu-cuối (`ping`, `wget` hiển thị `Nhóm 1193`, `traceroute`). |
| **C** | `C3_verify_negative_test.png` | Ca kiểm tra cố ý sai (sửa `r3.lan` thành `10.111.193.192/26`): báo `[FAIL]` đúng mục trên R1 & R2, không lưu cấu hình, `RESULT: FAIL`, exit code `1`. |
| **D1** | `D1_link_l13_failure.png` | Đứt link `L13`: phát hiện trên R1 sau `0.51s`, `0` gói mất, TTL đổi `62 → 61`, traceroute chuyển qua R2, `verify.py` báo `FAIL` neighbor R1–R3 nhưng mọi route vẫn `PASS`. |
| **D2** | `D2_recreate_r1_recovery.png` | Recreate R1 (mất `router ospf`), khôi phục bằng `deploy.py` + `verify.py --save` mất `20.67s`. |
| **D3** | `D3_pause_r2_control_plane.png` | `docker pause`/`unpause` R2: R1 phát hiện sau `37.40s`, ping còn thông `35.80s` sau pause, mất `31` gói (`seq=40..70`), thông lại sau unpause `20.18s`. |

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

## 3. Bảng kết quả đo đạc Phần D (tách riêng các đại lượng)

| Thử nghiệm | Thời gian phát hiện (trên R1) | Thời gian mất kết nối (gói ping mất) | Thời gian khôi phục bằng tự động hóa | Ghi chú quan sát |
| :--- | :--- | :--- | :--- | :--- |
| **D1 — Đứt link L13** | **`0.51 s`** (`18:18:15.567`, mất neighbor `10.111.93.3`) | **`0` gói (~`0 s`)** | *(không áp dụng — tự hội tụ dự phòng)* | `TTL` đổi từ `62` → `61` ngay tại `seq=4`. Đường đi đổi từ 3 hop (`R1 → R3 → srv3`) sang 4 hop (`R1 → R2 → R3 → srv3`). `verify.py` báo `FAIL` neighbor giữa R1–R3 nhưng toàn bộ route vẫn `PASS`. |
| **D2 — Tái triển khai R1** | *(sự cố chủ động: recreate container)* | *(chưa chạy ping nền)* | **`20.67 s`** (`deploy.py`: `2.77 s`, `verify.py --save` `RESULT: PASS` ở lần thử `3/12`) | Trước khi `deploy.py`, `show running-config` trên `R1-1193` không còn `interface lo` IP `/32` và `router ospf`. Sau `20.67 s`, cả 3 router đạt `RESULT: PASS` và đã lưu `/etc/frr/frr.conf`. |
| **D3 — Treo control plane R2** | **`37.40 s`** (`18:28:03.313`, mất neighbor `10.111.93.2`) | **`31` gói (~`31 s`)** (`seq=40..70`) | **`20.18 s`** (ping thông lại sau `unpause`) | Ping `h1 → h2` **vẫn thông `35.80 s`** sau khi `docker pause` (`seq=0..39` thông bình thường). |

## 4. Giải thích cơ chế & So sánh D1 vs D3

### Vì sao ở D3, R2 vẫn chuyển tiếp gói tin khi FRR đã dừng?
- `docker pause` sử dụng **Linux cgroup freezer** để đóng băng toàn bộ tiến trình **user-space** bên trong container R2 — tức là đóng băng **control plane** (`ospfd`, `zebra`, `sshd`).
- Trong khi đó, **data plane** (chuyển tiếp gói tin IP dựa trên bảng định tuyến FIB đã cài sẵn) chạy trực tiếp trong **Linux kernel** thuộc network namespace của R2 nên **không bị dừng**.
- Vì vậy, gói tin ICMP từ `h1` tới `h2` vẫn được kernel của R2 forward bình thường suốt **`35.80 s`** đầu sau khi pause, cho tới khi `R1` (và `R3`) hết hạn **OSPF Dead Interval (~40 s)** không nhận được gói Hello nên gỡ neighbor `10.111.93.2` và rút route tới `lan2` (`10.111.193.64/26`).

### So sánh cơ chế phát hiện giữa D1 và D3

| Tiêu chí | D1 — Đứt link `L13` | D3 — Treo control plane `R2` |
| :--- | :--- | :--- |
| **Trạng thái giao diện** | Giao diện mạng của R1 bị gỡ khỏi bridge `l13` (link-down) | Giao diện mạng của R1 và R2 vẫn `UP` |
| **Cơ chế phát hiện trên R1** | Sự kiện tầng liên kết (netlink link-down từ kernel) | Hết bộ định thời giao thức (**OSPF Dead Interval = 40 s**) do mất gói Hello |
| **Thời gian phát hiện đo được** | **`0.51 s`** (gần như tức thời) | **`37.40 s`** (chậm, xấp xỉ Dead Interval) |
| **Ảnh hưởng kết nối** | **`0` gói mất** (có đường dự phòng `R1 → R2 → R3`) | **`31` gói mất** (R2 nằm trên đường đi tới `lan2` và mất neighbor sau ~37 s) |
| **Bài học bổ sung ở D1** | Đầu `R3` không bị gỡ veth nên tại Attempt 1 (`+10 s`) R3 vẫn còn giữ neighbor R1 cho tới khi hết Dead Interval (`40 s`), minh họa cùng lúc cả hai cơ chế trong một thử nghiệm. | Tách biệt rõ **control plane** (FRR user-space) và **data plane** (Linux kernel FIB). |
