# Đồ án 3: Tự động hóa mạng trên nền container — CSC11004

- **Mã nhóm**: `K = 1193` (`X = 11`, `Y = 93`)
- **Thành viên (MSSV)**: `24120313`, `24120427`, `24120453`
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
└── evidence/                   # Ảnh chụp bằng chứng Phần A–D và bảng tổng hợp số liệu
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

## 3. Các lệnh dựng mô hình, cấu hình và kiểm tra từ đầu (theo đúng thứ tự)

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

- **D1 (Đứt link L13)**:
  ```bash
  docker compose exec h1 traceroute -n 10.111.193.138
  docker network disconnect da3-1193_l13 da3-1193-r1-1
  docker compose exec h1 traceroute -n 10.111.193.138
  docker compose exec netauto python verify.py
  ```
  *(Lưu ý: khi kết nối lại bằng `docker network connect --ip 10.11.93.9 da3-1193_l13 da3-1193-r1-1`, Docker có thể báo trùng route `10.11.93.8/29` do OSPF đã học đường dự phòng qua R2 — thực hiện D2 bên dưới sẽ tái tạo sạch giao diện L13 cho R1.)*

- **D2 (Tái triển khai R1 từ inventory/template)**:
  ```bash
  docker compose up -d --force-recreate --no-deps r1
  docker compose exec r1 vtysh -c "show running-config"
  docker compose exec netauto python deploy.py
  docker compose exec netauto python verify.py --save
  ```

- **D3 (Treo control plane của R2)**:
  ```bash
  docker pause da3-1193-r2-1
  # Theo dõi ping h1 -> 10.111.193.74 và show ip ospf neighbor trên R1
  docker unpause da3-1193-r2-1
  ```

## 4. Dọn dẹp

```bash
docker compose down
```
