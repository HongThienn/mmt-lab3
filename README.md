# Đồ án 3: Tự động hóa mạng trên nền container — CSC11004

- **Mã nhóm**: `K = 1193` (`X = 11`, `Y = 93`)
- **Thành viên**: Trần Kiến Hòa (`24120313`), Võ Trúc Quỳnh (`24120427`), Trần Hồng Thiên (`24120453`)
- **Tổng 4 chữ số cuối MSSV**: `0313 + 0427 + 0453 = 1193`
- **Tên project Docker Compose**: `da3-1193`
- **Hostname các router**: `R1-1193`, `R2-1193`, `R3-1193`

## 1. Cấu trúc thư mục

```text
da3-1193/
├── compose.yaml                # 7 container & 7 mạng Docker (nat-unprotected cho link/LAN)
├── router/                     # Image FRRouting 8.4.4 trên Ubuntu 24.04 + SSH
├── netauto/                    # Image Python 3.12 (Netmiko, Jinja2, PyYAML)
├── web/
│   └── index.html              # Trang web của srv3 (hiển thị "Nhóm 1193")
├── scripts/
│   ├── devices.py              # Module đọc inventory & tạo cấu hình kết nối Netmiko
│   ├── inventory.yaml          # Nguồn dữ liệu duy nhất cho 3 router (không ghi cứng IP)
│   ├── templates/
│   │   └── ospf.j2             # Template Jinja2 sinh cấu hình loopback & OSPF area 0
│   ├── backup.py               # Sao lưu running-config vào backups/<hostname>-<timestamp>.cfg
│   ├── deploy.py               # Sinh & đẩy cấu hình (không lưu), hỗ trợ --dry-run & bắt lỗi %
│   ├── verify.py               # Kiểm tra hostname, OSPF Full neighbors (theo ID), route OSPF, hỗ trợ --save
│   └── backups/                # Các bản sao lưu .cfg
└── evidence/                   # Ảnh chụp bằng chứng Phần A–D và bảng tổng hợp số liệu (parts/: ảnh cắt nhỏ dùng trong báo cáo)
```

## 2. Bảng địa chỉ của nhóm (`K = 1193`, `X = 11`, `Y = 93`)

| Mạng Docker | Subnet | Gateway (bridge) | Địa chỉ IP tĩnh |
| :--- | :--- | :--- | :--- |
| `mgmt` | `172.20.93.0/24` | `172.20.93.254` | `netauto .10`, `r1 .11`, `r2 .12`, `r3 .13` |
| `l12` (R1–R2) | `10.11.93.0/29` | `10.11.93.6` | `r1 .1`, `r2 .2` |
| `l13` (R1–R3) | `10.11.93.8/29` | `10.11.93.14` | `r1 .9`, `r3 .10` |
| `l23` (R2–R3) | `10.11.93.16/29` | `10.11.93.22` | `r2 .17`, `r3 .18` |
| `lan1` (R1) | `10.111.193.0/26` | `10.111.193.62` | `r1 .1`, `h1 .10` |
| `lan2` (R2) | `10.111.193.64/26` | `10.111.193.126` | `r2 .65`, `h2 .74` |
| `lan3` (R3) | `10.111.193.128/26` | `10.111.193.190` | `r3 .129`, `srv3 .138` |

| Router | Hostname | Loopback (`/32`) | IP `mgmt` |
| :--- | :--- | :--- | :--- |
| `r1` | `R1-1193` | `10.111.93.1/32` | `172.20.93.11` |
| `r2` | `R2-1193` | `10.111.93.2/32` | `172.20.93.12` |
| `r3` | `R3-1193` | `10.111.93.3/32` | `172.20.93.13` |

> **Lưu ý bảo mật**: Mật khẩu tài khoản `netadmin` trên router **chỉ** truyền qua biến môi trường `NET_PASS`, không lưu trong bất kỳ file nào của dự án.

## 3. Yêu cầu môi trường

- **Docker Engine 28 trở lên** và **Docker Compose v2** (nhóm chạy trên Docker 29.10.1). Kiểm tra bằng `docker version` và `docker compose version`.
- Docker đang chạy và máy có Internet ở lần build đầu tiên (tải image và gói cài đặt).
- Các dải `172.20.93.0/24`, `10.11.93.0/27`, `10.111.193.0/24` chưa bị mạng Docker khác sử dụng.
- Mọi lệnh bên dưới chạy trong thư mục chứa `compose.yaml`.

## 4. Các lệnh dựng mô hình, cấu hình và kiểm tra từ đầu (theo đúng thứ tự)

### Bước 1 — Đặt biến môi trường `NET_PASS` và dựng mô hình

Trên **Windows PowerShell**:
```powershell
$env:NET_PASS = "<mat-khau-cua-nhom>"
docker compose up -d --build
```

Trên **Linux / macOS / WSL**:
```bash
export NET_PASS='<mat-khau-cua-nhom>'
docker compose up -d --build
```

*(Nếu chạy lại từ đầu để vấn đáp: chạy `docker compose down` trước rồi chạy các lệnh trên.)*

### Bước 2 — Kiểm tra hạ tầng (Phần A)

```bash
docker compose ps
docker network ls --filter name=da3-1193
docker compose exec h1 ip route
docker compose exec h2 ip route
docker compose exec srv3 ip route
docker compose exec r1 ip route
```

### Bước 3 — Quy trình tự động hóa (Phần B & C)

```bash
# 1. Sao lưu running-config trước khi thay đổi
docker compose exec netauto python backup.py

# 2. Xem trước cấu hình sinh ra từ inventory.yaml + templates/ospf.j2
docker compose exec netauto python deploy.py --dry-run

# 3. Đẩy cấu hình xuống 3 router (không lưu)
docker compose exec netauto python deploy.py

# 4. Chạy lại lần 2 để kiểm chứng không gây lỗi (idempotent)
docker compose exec netauto python deploy.py

# 5. Kiểm tra trạng thái & chỉ lưu cấu hình khi RESULT: PASS
docker compose exec netauto python verify.py --save
```

Xem cấu hình đang chạy trên 3 router:
```bash
docker compose exec r1 vtysh -c "show running-config"
docker compose exec r2 vtysh -c "show running-config"
docker compose exec r3 vtysh -c "show running-config"
```

### Bước 4 — Kiểm tra đầu-cuối từ máy host

```bash
docker compose exec h1 ping -c 3 10.111.193.74
docker compose exec h1 wget -qO- http://10.111.193.138
docker compose exec h1 traceroute -n 10.111.193.138
```

### Bước 5 — Ca kiểm tra cố ý sai (Negative test)

1. Mở `scripts/inventory.yaml`, sửa tạm `lan` của `r3` từ `10.111.193.128/26` thành `10.111.193.192/26`.
2. Chạy `docker compose exec netauto python verify.py --save`.
3. Xác nhận script báo `[FAIL]` đúng ở mục `OSPF route to R3-1193 LAN 10.111.193.192/26`, **không lưu cấu hình**, in `RESULT: FAIL` và trả mã thoát `1` (`echo $LASTEXITCODE` trên PowerShell hoặc `echo $?` trên Linux/macOS).
4. Sửa lại `scripts/inventory.yaml` về `10.111.193.128/26`.

### Bước 6 — Các thử nghiệm sự cố (Phần D)

Mở 2–3 cửa sổ terminal song song để quan sát đồng thời `ping`, `show ip ospf neighbor` và ghi mốc thời gian bằng `Get-Date -Format HH:mm:ss` (Windows PowerShell) hoặc `date +%T` (Linux / macOS / WSL / Git Bash).

- **D1 (Đứt link L13)**:
  - *Terminal 1 (ping liên tục `h1 → srv3`)*:
    ```bash
    docker compose exec h1 ping 10.111.193.138
    ```
  - *Terminal 2 (theo dõi neighbor OSPF trên R1)*:
    ```powershell
    # Windows PowerShell
    while ($true) { Get-Date -Format HH:mm:ss; docker compose exec r1 vtysh -c "show ip ospf neighbor"; Start-Sleep 1 }
    ```
    ```bash
    # Linux / macOS / WSL
    while true; do date +%T; docker compose exec r1 vtysh -c "show ip ospf neighbor"; sleep 1; done
    ```
  - *Terminal 3 (gây sự cố & kiểm tra)*:
    ```powershell
    # Windows PowerShell (trên Bash thay Get-Date bằng: date +%T)
    docker compose exec h1 traceroute -n 10.111.193.138
    Get-Date -Format HH:mm:ss; docker network disconnect da3-1193_l13 da3-1193-r1-1
    docker compose exec h1 traceroute -n 10.111.193.138
    docker compose exec netauto python verify.py
    ```
  *(Lưu ý: khi kết nối lại bằng `docker network connect --ip 10.11.93.9 da3-1193_l13 da3-1193-r1-1`, Docker có thể báo trùng route `10.11.93.8/29` do OSPF đã học đường dự phòng qua R2 — thực hiện D2 bên dưới sẽ tái tạo sạch giao diện L13 cho R1.)*

- **D2 (Tái triển khai R1 từ inventory/template)**:
  > Nhớ đảm bảo đã đặt `$env:NET_PASS` (PowerShell) hoặc `export NET_PASS` (Bash) trong cửa sổ terminal hiện tại trước khi chạy `--force-recreate`.
  - *Terminal 1 (ping liên tục `h1 → srv3`)*:
    ```bash
    docker compose exec h1 ping 10.111.193.138
    ```
  - *Terminal 2 (tái triển khai & khôi phục theo đúng quy trình `backup.py` → `deploy.py` → `verify.py --save`)*:
    ```powershell
    # Windows PowerShell (trên Bash thay Get-Date bằng: date +%T)
    docker compose up -d --force-recreate --no-deps r1
    docker compose exec r1 vtysh -c "show running-config"
    Get-Date -Format HH:mm:ss
    docker compose exec netauto python backup.py
    docker compose exec netauto python deploy.py
    docker compose exec netauto python verify.py --save
    Get-Date -Format HH:mm:ss
    ```

- **D3 (Treo control plane của R2)**:
  - *Terminal 1 (ping liên tục `h1 → h2` đi qua R2)*:
    ```bash
    docker compose exec h1 ping 10.111.193.74
    ```
  - *Terminal 2 (theo dõi neighbor OSPF trên R1)*:
    ```powershell
    # Windows PowerShell
    while ($true) { Get-Date -Format HH:mm:ss; docker compose exec r1 vtysh -c "show ip ospf neighbor"; Start-Sleep 1 }
    ```
    ```bash
    # Linux / macOS / WSL
    while true; do date +%T; docker compose exec r1 vtysh -c "show ip ospf neighbor"; sleep 1; done
    ```
  - *Terminal 3 (`pause` rồi `unpause` sau khi thấy mất kết nối)*:
    ```powershell
    # Windows PowerShell (trên Bash thay Get-Date bằng: date +%T)
    Get-Date -Format HH:mm:ss; docker pause da3-1193-r2-1
    # Chờ R1 mất neighbor 10.111.93.2 (~30–40s) và ping mất khoảng 10s
    Get-Date -Format HH:mm:ss; docker unpause da3-1193-r2-1
    ```

### Lưu ý khi vấn đáp
- **Mã thoát**: cả ba script trả mã khác `0` khi có lỗi. Nếu không kết nối được router, `deploy.py` in `[FAIL]` rồi dừng; `backup.py` in `[FAIL]` nhưng vẫn sao lưu các router còn lại.
- **`verify.py` kiểm tra cả link trong inventory**: mỗi link phải có mặt ở đúng 2 router và phải có dòng `network <link> area 0` trên router. Khi mọi thứ đúng, script không in thêm dòng nào; khi sai, script in `[FAIL]` chỉ ra link bị sai.
- **Biến môi trường `NET_PASS`**: phải đặt lại mỗi khi mở terminal mới; nếu thiếu, container router sẽ thoát với mã `1` (kể cả khi `--force-recreate` R1 ở D2).
- **`deploy.py` chỉ thêm/cập nhật, không xóa dòng cũ**: nếu sửa sai một giá trị `network` hoặc `loopback` trong `inventory.yaml` rồi chạy `deploy.py`, dòng cấu hình sai vẫn còn trong `running-config`. Cách sạch nhất là recreate router đó (`docker compose up -d --force-recreate --no-deps <router>`), rồi chạy lại `backup.py` → `deploy.py` → `verify.py --save`.

## 5. Dọn dẹp

```bash
docker compose down
```

## 6. Đóng gói bài nộp

Sau khi đã commit bản cuối, chạy lệnh sau. `git archive` chỉ lấy file được Git theo dõi nên file zip không có `.git` và `__pycache__`:

```bash
git archive --format=zip --prefix=da3-1193/ -o DA3-1193-24120313-24120427-24120453.zip HEAD
```
