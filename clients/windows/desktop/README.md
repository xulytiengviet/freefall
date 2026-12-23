# Freefall VN cho Windows

**Chỉ cần nói, nó sẽ khớp.** Freefall VN đánh dấu vị trí bạn vừa nhắc tới và đợi bạn kiểm tra trước khi điều khiển chuột. Bạn có thể hỏi về nội dung đang xem hoặc chỉ trò chuyện bằng giọng nói.

[Tải bản cài Windows 0.3.0-vn.1](https://github.com/xulytiengviet/freefall/raw/refs/heads/main/clients/windows/desktop/download/Freefall-VN-0.3.0-vn.1-Windows.zip) · [Đối chiếu SHA-256](download/SHA256SUMS) · [Lấy khóa DeepSeek](https://platform.deepseek.com/api_keys)

![Cửa sổ chính của Freefall VN với tùy chọn chỉ hỏi, nút nói và vùng xem trước](preview.png)

*Ảnh giao diện Tk trong môi trường kiểm thử. Kiểu nút và phông chữ có thể khác trên Windows.*

## Bắt đầu

1. Giải nén cả ZIP rồi mở **Cai-dat.cmd**. Bộ cài dùng Python 3.11 trở lên có Tk. Nếu cần, chọn **Y** để WinGet cài Python 3.12 cho người dùng hiện tại. Nếu máy không có WinGet, cài [Python cho Windows](https://www.python.org/downloads/windows/) kèm Tcl/Tk rồi mở lại bộ cài.
2. Chọn **Nhập khóa API**, dán khóa cá nhân, bấm **Kiểm tra** rồi **Dùng khóa này**. Ô ghi nhớ là tùy chọn. Phép kiểm tra gọi danh sách mô hình, không kiểm tra số dư, mic hay quyền truy cập từng dịch vụ.
3. Mở ứng dụng cần dùng và để cửa sổ ở trạng thái bình thường. Chọn **Làm mới**, chọn cửa sổ rồi kiểm tra ảnh. Ở chế độ **Chỉ hỏi**, Freefall không chụp màn hình.
4. Đánh dấu đồng ý gửi dữ liệu đến DeepSeek. Bấm **Bắt đầu nói** hoặc nhấn **Ctrl + Alt + Space**. Thử nói “Trỏ chuột vào ô tìm kiếm”. Nhấn lần nữa để gửi. Bản ghi tự gửi sau 25 giây. Dùng **Esc** để bỏ bản ghi. Cũng có thể gõ và nhấn **Ctrl + Enter**.
5. Kiểm tra cả vòng tròn đỏ và ảnh phóng to. Chỉ bấm **Xác nhận** khi vị trí chính xác. Giữ yên chuột trong lúc chuyển cửa sổ. Sau một thao tác, bấm **Chụp lại** nếu muốn tiếp tục.

| Muốn làm gì | Câu lệnh mẫu | Kết quả mong đợi |
| --- | --- | --- |
| Hiểu thông báo | “Lỗi này có nghĩa là gì?” | Câu trả lời bằng tiếng Việt. Chọn **Nghe trả lời** để nghe giọng Stella hoặc Tide |
| Tìm một nút | “Trỏ vào nút phóng to trong tài liệu” | Dấu tròn ở vị trí đề xuất. Xác nhận để di chuyển con trỏ |
| Bấm chọn | “Bấm vào ô tìm kiếm” | Một cú bấm trái sau khi xác nhận |
| Đọc tiếp | “Cuộn xuống trong danh sách” | Một lần cuộn ba nấc tại vị trí đã chọn |

## Dữ liệu, chi phí và giới hạn

- Bản này chạy trên PC Windows 10/11 có Python và Tk tương thích. Không cần GPU rời, CUDA, máy chủ cục bộ hoặc gói mô hình. ZIP chưa ký số, không chứa Python. Chưa kiểm chứng trên mọi kiến trúc, màn hình và ứng dụng Windows.
- Phần AI dùng Internet và có thể tính phí theo [bảng giá của DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/). Một khóa cho [nhận dạng tiếng nói](https://api-docs.deepseek.com/guides/asr/), [DeepSeek Flash đọc ảnh](https://api-docs.deepseek.com/guides/vision/) và [đọc phản hồi](https://api-docs.deepseek.com/guides/tts/). Chỉ chọn **Nghe trả lời** khi muốn gửi văn bản phản hồi tới dịch vụ đọc.
- Mỗi lượt gửi câu yêu cầu, kèm đúng ảnh xem trước nếu bạn chọn cửa sổ. Khi dùng mic, âm thanh được gửi trước để nhận dạng. Ứng dụng không tự ghi lịch sử, bản ghi hay ảnh ra đĩa. Mỗi câu hỏi là một lượt độc lập. **Esc** hủy phần còn chờ, không thể thu hồi dữ liệu đã gửi hoặc đảo ngược cú bấm.
- Ảnh chỉ gồm vùng nội dung mà cửa sổ đã chọn trả về qua PrintWindow, giới hạn cạnh dài 1.600 pixel. Tiêu đề Windows, thanh tác vụ và cửa sổ bật lên riêng có thể nằm ngoài ảnh. Một số ứng dụng dùng GPU hoặc bảo vệ nội dung trả ảnh đen hoặc thiếu chi tiết. Không có cơ chế chụp toàn màn hình dự phòng.
- Kiểm tra kỹ trước khi gửi. Ảnh có thể chứa dữ liệu riêng tư, kể cả trong trình duyệt. Danh sách loại trừ chỉ nhận biết một số trình quản lý mật khẩu và công cụ hệ thống. Không dùng với tài khoản ngân hàng, mật khẩu hay thông tin bí mật. AI có thể nhận dạng sai.
- Mã giao diện chỉ nhận một đề xuất trỏ, bấm trái hoặc cuộn lên/xuống. Không có lệnh chạy chương trình, nhập văn bản vào ứng dụng khác hay tự lặp. Khi xác nhận, ứng dụng đối chiếu tiến trình, thời điểm khởi tạo, cửa sổ, kích thước và vùng ảnh gần đích. Ảnh quá 90 giây, nội dung thay đổi hoặc vị trí bị che sẽ yêu cầu thử lại. Không chạy bằng quyền quản trị để vượt giới hạn của cửa sổ.
- Tùy chọn **Ghi nhớ** dùng Windows Credential Manager với tên `Freefall.VN/DeepSeek`. Khi không có khóa đã lưu, ứng dụng nhận `DEEPSEEK_API_KEY` nếu người dùng đã đặt. **Xóa khóa** không sửa biến môi trường. Không gửi khóa trong báo lỗi.

## Khi cần khắc phục

| Tình huống | Cách xử lý |
| --- | --- |
| Không thấy cửa sổ | Bỏ thu nhỏ, chọn **Làm mới**, chọn lại cửa sổ. Một số ứng dụng bị loại trừ |
| Ảnh thay đổi hoặc không bấm được | Đợi nội dung ổn định, đóng lớp phủ, chọn **Chụp lại** rồi thử trỏ trước |
| Không ghi được giọng nói | Chọn mic mặc định, cấp quyền mic cho ứng dụng máy tính trong phần quyền riêng tư Windows. Có thể nhập lệnh bằng bàn phím |
| Không dùng được phím tắt | Ứng dụng khác có thể đang giữ tổ hợp phím. Dùng nút **Bắt đầu nói** |
| HTTP 401, 402 hoặc 429 | Kiểm tra khóa, số dư API hoặc chờ trước khi thử lại |
| Không tạo được lối tắt | Trong thư mục giải nén, chạy `py -3 -I -S -B FreefallVN.pyz` bằng Python 3.11 trở lên |

Cài theo tài khoản tại `%LOCALAPPDATA%\Programs\FreefallVN`. Mở lại qua Desktop hoặc Start. Để gỡ, đóng cửa sổ Freefall rồi chọn **Go cai dat Freefall VN** trong Start. Bộ gỡ xóa gói ứng dụng, biểu tượng, lối tắt của ứng dụng và khóa đã ghi nhớ. Python và tệp khác trong thư mục được giữ lại.

## Cho người phát triển

Đây là giao diện thử nghiệm riêng của [xulytiengviet/freefall](https://github.com/xulytiengviet/freefall), theo [giấy phép MIT](../../../LICENSE). Giao diện dùng lại bộ tạo yêu cầu DeepSeek, chuẩn tọa độ 0–1000, bộ đóng gói PCM và bộ điều khiển chuột Windows của Freefall. Biểu tượng dựa trên [SVG của Freefall](../../linux/packaging/freefall.svg). Bản này hoạt động độc lập với MSI, Rust CLI và WebSocket của dự án gốc.

Từ thư mục gốc trên Windows PowerShell, dùng Python 3.11 trở lên có Tk.

```powershell
py -3 clients/windows/desktop/build.py
Set-Location clients/windows/desktop
$env:PYTHONPATH = (Resolve-Path ../../../src).Path
py -3 -B -S -m unittest discover -s tests -v
Get-FileHash -Algorithm SHA256 .\dist\Freefall-VN-0.3.0-vn.1-Windows.zip
```

Bộ dựng tạo thư mục `dist`, chạy tự kiểm tra ngoại tuyến ở chế độ cách ly rồi tạo ZIP và `SHA256SUMS`. Để đối chiếu bản tải xuống, tính SHA-256 trên chính ZIP đã tải và so với [giá trị trong kho](download/SHA256SUMS). Bản dựng từ nguồn có thể khác ở các phiên bản zlib khác nhau.

Bộ kiểm thử thay thế HTTP, mic và thao tác chuột bằng dữ liệu mẫu. Trên Windows, ba kiểm thử bổ sung đọc cửa sổ con do bài kiểm thử tạo, kiểm tra cấu trúc WinMM và thử lưu/xóa một thông tin xác thực giả với tên ngẫu nhiên. Vẫn cần thử mic, loa, DPI và cửa sổ thực trên máy đích. Không có khóa API nào đi kèm.
