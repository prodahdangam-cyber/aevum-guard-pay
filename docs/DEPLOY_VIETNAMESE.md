# Hướng dẫn Deploy & Quay Video Demo AevumGuardPay v2 trên Windows (Dành cho người không chuyên)

> **Mục tiêu:** Đưa hợp đồng `AevumGuardPay_v2` lên mạng thử nghiệm **QDay Aevum Testnet (Chain ID 44005)**, chạy giao diện web cục bộ, và quay video demo 3 phút để nộp cuộc thi **DoraHacks QDay Aevum Builder Challenge #1** trước **2026-12-11 08:00 UTC** (**15:00 giờ Việt Nam, UTC+7**).
>
> ⚠️ **Quy ước trong tài liệu:** Các bước gắn nhãn **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** là thao tác con người phải tự làm trực tiếp trên trình duyệt/ví (tuyệt đối không để script tự động vượt CAPTCHA hoặc tự ý ký giao dịch).

---

## Chuẩn bị ví trước khi bắt đầu (Tạo 3 tài khoản Testnet trong MetaMask)

1. Mở trình duyệt **Google Chrome** hoặc **Microsoft Edge**, cài tiện ích **MetaMask** nếu chưa có.
2. **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Tạo **3 tài khoản (Account) mới** chỉ dùng để test (KHÔNG dùng ví chứa tiền thật):
   - **Account 1 — Owner (Chủ ví trả tiền):** dùng để deploy hợp đồng, cấp quyền `tUSD8` và tạo ngân sách cho Agent.
   - **Account 2 — Agent EOA (Ví Bot/Agent):** dùng để chạy giao dịch thanh toán tự động trong hạn mức.
   - **Account 3 — Merchant (Người nhận tiền):** dùng để đăng ký tên định danh `acme.merchant` và nhận `tUSD8`.
   > *(Mẹo: Nếu muốn gọn hơn có thể dùng 2 ví: Account 1 làm Owner và Account 2 làm cả Merchant lẫn Agent — nhưng khi quay demo với 3 ví riêng sẽ rõ ràng hơn và tránh nhầm lẫn. Lưu ý: hợp đồng v2 cấm Agent tự trả cho chính mình và cấm Owner tự trả cho chính mình.)*

---

## Bước 1 — Nhận token miễn phí `tQDAY` (gas) và `tUSD8` (tiền test)

1. **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Mở trình duyệt và truy cập trang Faucet chính thức:  
   `https://faucet.qday.info/en`
2. Dán **địa chỉ ví công khai (`0x...`)** của **Account 1 (Owner)** vào ô nhập địa chỉ.
3. **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Tự tay bấm hoàn thành ô kiểm tra bảo mật **Cloudflare Turnstile ("Verify you are human")** ngay trên trình duyệt. *(Không dùng công cụ tự động vượt qua bước này.)*
4. Chọn nhận cả **`tQDAY`** (dùng làm phí gas) và **`tUSD8`** (stablecoin test, 6 số thập phân).
5. Lặp lại thao tác Faucet cho **Account 2 (Agent EOA)** và **Account 3 (Merchant)** (mỗi ví cần ít nhất một ít `tQDAY` để trả phí gas khi ký giao dịch trong lúc demo).
6. *(Tùy chọn)* Mở PowerShell tại thư mục `scratch\earn\qday\app` và chạy lệnh sau để kiểm tra số dư:
   ```powershell
   python -u tools/deploy.py balance 0xDIA_CHI_CONG_KHAI_CUA_BAN
   ```

---

## Bước 2 — Thêm mạng `QDay Aevum` vào MetaMask

1. **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Mở MetaMask -> bấm vào menu chọn mạng (góc trên bên trái) -> chọn **Add network** -> **Add a network manually** (Thêm mạng thủ công).
2. Điền **chính xác 100%** các thông số sau:
   - **Network name (Tên mạng):** `QDay Aevum`
   - **New RPC URL:** `https://rpc-test.qday.info`
   - **Chain ID:** `44005` *(mã Hex: `0xABE5`)*
   - **Currency symbol (Ký hiệu tiền tệ):** `tQDAY`
   - **Block explorer URL (Trình khám phá khối):** `https://explorer-test.qday.info`
3. Bấm **Save** và chuyển MetaMask sang mạng **QDay Aevum**.
   *(Cách nhanh hơn: Sau khi mở Web UI ở Bước 6, bạn có thể bấm nút **`1. Add / Switch Aevum`** rồi bấm **Approve** trên cửa sổ MetaMask.)*

---

## Bước 3 — Import Private Key (nếu cần) hoặc dùng ví MetaMask đã mở khóa

1. Nếu bạn đã tạo ví mới bằng lệnh `python -u tools/deploy.py keygen --out .env.local`, mở file `.env.local` trên máy cá nhân để lấy chuỗi `0x...` và vào MetaMask -> **Add account or hardware wallet** -> **Import account** -> dán khóa vào.
2. Nếu bạn tạo trực tiếp các Account 1, 2, 3 trong MetaMask như phần Chuẩn bị thì **không cần import thêm** — chỉ cần chắc chắn MetaMask đang mở khóa và đang chọn **Account 1 (Owner)** trên mạng **QDay Aevum**.
3. ⚠️ **Cảnh báo bảo mật:** Không bao giờ copy/chia sẻ Private Key hay 12 từ khóa khôi phục ra màn hình quay video, không đăng lên GitHub.

---

## Bước 4 — Dán hợp đồng vào Remix, Compile và Deploy

1. Mở trang Remix IDE trên trình duyệt: `https://remix.ethereum.org`
2. Ở cột trái **File Explorers**, bấm biểu tượng **Create new file**, đặt tên là: `AevumGuardPay.sol`.
3. Mở file `scratch\earn\qday\review\AevumGuardPay_v2.sol.txt` trên máy bạn, bấm `Ctrl+A` -> `Ctrl+C`, rồi dán toàn bộ vào file `AevumGuardPay.sol` trong Remix. *(Hợp đồng v2 viết khép kín 1 file, không cần import thư viện ngoài.)*
4. **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Chọn tab **Solidity Compiler** (biểu tượng chữ S bên trái) và cấu hình đúng như sau:
   - **Compiler:** `0.8.20+commit.a1b79de6` (hoặc bản `0.8.20`)
   - Bấm mở rộng mục **Advanced Configurations**:
     - **EVM Version:** chọn **`paris`** *(Rất quan trọng: tránh lỗi opcode `PUSH0`/`MCOPY` nếu node testnet chưa bật Shanghai/Cancun)*
     - Tích chọn **Enable optimization**: nhập **`200`**
   - Bấm nút **Compile AevumGuardPay.sol**. Chờ thấy dấu tích xanh lá (không có lỗi đỏ).
5. **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Chuyển sang tab **Deploy & Run Transactions** (biểu tượng Ethereum bên trái):
   - **Environment:** chọn **`Injected Provider - MetaMask`**. Kiểm tra dòng bên dưới hiện `Custom (44005) network` và đúng địa chỉ **Account 1 (Owner)**.
   - **Contract:** chọn **`AevumGuardPay - AevumGuardPay.sol`**.
   - Ngay bên cạnh nút cam **Deploy**, nhập tham số constructor `tUsd8Address`:
     ```text
     0x456569838f1d43009A91ebA4263147Afd7233483
     ```
   - Bấm **Deploy** -> MetaMask bật lên -> kiểm tra lại phí gas bằng `tQDAY` rồi bấm **Confirm**.
6. Chờ vài giây, nhìn xuống mục **Deployed Contracts** ở góc dưới bên trái Remix -> bấm biểu tượng **Copy** để sao chép **địa chỉ hợp đồng `AevumGuardPay`** vừa tạo (dạng `0x...`) và lưu lại.

---

## Bước 5 — Cấp quyền `tUSD8` (`Approve`) và cấp ngân sách cho Agent

> **Giải thích nhanh:** `AevumGuardPay` không giữ tiền của bạn. Tiền `tUSD8` vẫn nằm nguyên trong ví **Account 1 (Owner)** cho tới khi hóa đơn được thanh toán hợp lệ. Bạn chỉ cần cho phép hợp đồng chi tiêu tối đa một hạn mức (`Approve`), rồi đặt trần chi tiêu cho **Account 2 (Agent)**.

Bạn có thể làm bước này trực tiếp trên **Web UI (Bước 6)** cho đẹp khi quay demo, hoặc test trước trong Remix:
1. **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Trên Web UI (ở thẻ **Screen 3 — Scoped Agent Session**):
   - Ô `Approve tUSD8 Allowance to Vault (tUSD8)`: nhập `10.00` (tức `10,000,000` đơn vị do `tUSD8` dùng 6 số thập phân). Bấm **`Approve tUSD8`** -> bấm **Confirm** trên MetaMask.
   - Ô `Agent / Delegate Address`: dán địa chỉ **Account 2 (Agent EOA)**.
   - `Max Per Tx`: `1.00` | `Total Budget`: `5.00` | `Session TTL`: `3600`.
   - Bấm **`Grant Agent Session`** -> bấm **Confirm** trên MetaMask.

---

## Bước 6 — Chạy `web/server.py` trên Windows và mở `http://127.0.0.1:8787/`

1. Chép nội dung file `scratch\earn\qday\review\index_v2.html.txt` đè vào `scratch\earn\qday\app\web\index.html.txt` *(vì `web/server.py` đang đọc file `index.html.txt` trong thư mục `web/`)*.
2. Mở **PowerShell** (hoặc Command Prompt) trên Windows, đi vào thư mục `app`:
   ```powershell
   cd i:\Bench\scratch\earn\qday\app
   python -u web/server.py
   ```
   Màn hình sẽ hiện: `Serving AevumGuardPay UI at http://127.0.0.1:8787/` *(giữ cửa sổ PowerShell này mở suốt lúc demo)*.
3. **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Mở trình duyệt (cùng trình duyệt có MetaMask) và truy cập:  
   `http://127.0.0.1:8787/`
4. Dán **địa chỉ hợp đồng `AevumGuardPay`** đã copy ở Bước 4 vào ô **`Deployed AevumGuardPay v2 Address`**, rồi bấm **`2. Connect Wallet`** (xác nhận trên MetaMask).

---

## Bước 7 — Kịch bản 6 cảnh quay (6 Shots) cho Video Demo 3 phút

> **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Tự quay màn hình (OBS Studio, Windows Snipping Tool / Xbox Game Bar `Win+G`, hoặc Loom), nói rõ ràng hoặc chèn phụ đề, độ dài tối đa **3 phút**, đăng công khai không yêu cầu đăng nhập (YouTube Unlisted / Loom Public / Google Drive Public).

| Cảnh (Shot) | Thời lượng | Thao tác trên màn hình & Nội dung thuyết minh |
|---|---|---|
| **Shot 1: Mạng Aevum & Số dư trực tiếp** | `0:00 – 0:30` | Mở `http://127.0.0.1:8787/`. Bấm **`1. Add / Switch Aevum`** và **`2. Connect Wallet`**. Chỉ rõ Chain ID `44005`, số block mới nhất, số dư `tQDAY` và `tUSD8` (`0x4565...3483`, 6 decimals). Dán địa chỉ `AevumGuardPay` đã deploy. |
| **Shot 2: Confirmation of Payee (Chống giả mạo địa chỉ)** | `0:30 – 1:00` | Chuyển MetaMask sang **Account 3 (Merchant)** `[BẮT BUỘC NGƯỜI THỰC HIỆN]`. Ở **Screen 2**, nhập `acme.merchant` + `Acme Cloud API` -> bấm **`Register My Handle`** và ký MetaMask. Thử **`Verify Payee`** với địa chỉ đúng (hiện `CONFIRMED`) và một địa chỉ sai (hiện `MISMATCH`). |
| **Shot 3: Approve `tUSD8` & Cấp ngân sách cho Agent** | `1:00 – 1:30` | Chuyển MetaMask về **Account 1 (Owner)** `[BẮT BUỘC NGƯỜI THỰC HIỆN]`. Ở **Screen 3**, bấm **`Approve tUSD8`** (`10.00`), điền địa chỉ **Account 2 (Agent)** với `Max Per Tx = 1.00`, `Total Budget = 5.00`, `TTL = 3600`, bấm **`Grant Agent Session`** và ký MetaMask. |
| **Shot 4: Agent tự thanh toán hóa đơn trong hạn mức** | `1:30 – 2:00` | Chuyển MetaMask sang **Account 2 (Agent)** `[BẮT BUỘC NGƯỜI THỰC HIỆN]` (Web UI v2 sẽ tự động cập nhật ví đang kết nối). Ở **Screen 4**, nhập `INV-2026-0001`, `0.50 tUSD8`, Payee = **Account 3**, Handle = `acme.merchant`, Payer = **Account 1** -> bấm **`Pay as Agent`** và ký MetaMask. Bấm **`Check Remaining`** để cho thấy ngân sách giảm còn `4.50 tUSD8`. |
| **Shot 5: Kiểm thử rào chắn an toàn & Công tắc ngắt khẩn cấp** | `2:00 – 2:35` | Chứng minh 3 lớp bảo vệ: (a) bấm **`Pay as Agent`** lại với `INV-2026-0001` -> báo lỗi `INVOICE_ALREADY_SETTLED` (chống trả trùng); (b) đổi số tiền thành `2.00` + `INV-2026-0002` -> báo `EXCEEDS_MAX_PER_TX`; (c) chuyển MetaMask về **Account 1 (Owner)** `[BẮT BUỘC NGƯỜI THỰC HIỆN]`, bấm **`Revoke Agent Session Now`**, sau đó chuyển lại Agent thử trả -> bị chặn ngay với `SESSION_INACTIVE_OR_REVOKED`. |
| **Shot 6: Nhật ký On-chain & Bằng chứng Explorer** | `2:35 – 3:00` | Ở **Screen 6**, bấm **`Fetch Recent Events`** để hiển thị log `InvoiceSettled` trực tiếp từ RPC, bấm link **`tx ↗`** mở trang `https://explorer-test.qday.info/tx/...` xác nhận giao dịch thật trên chuỗi, và tóm tắt giá trị thực tiễn cho AI Agent & B2B. |

---

## Kiểm tra cuối cùng trước khi nộp lên DoraHacks

- [ ] Đổi tên `AevumGuardPay_v2.sol.txt` -> `AevumGuardPay.sol` và `index_v2.html.txt` -> `index.html` (và cập nhật `server.py` nếu cần) trước khi đẩy lên GitHub công khai kèm `LICENSE` (MIT) và `.gitignore` (chặn `.env*`).
- [ ] Ghi rõ địa chỉ contract đã deploy và ít nhất **1 link tx `InvoiceSettled`** trên `explorer-test.qday.info` vào `README.md`.
- [ ] Mở link video demo ở cửa sổ ẩn danh (Incognito) để chắc chắn giám khảo xem được không cần đăng nhập.
- [ ] **`[BẮT BUỘC NGƯỜI THỰC HIỆN]`** Nộp bài tại `https://dorahacks.io/hackathon/qday/detail` trước **2026-12-11 08:00 UTC (15:00 UTC+7)**.
