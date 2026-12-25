# Sổ Truyện Thông Minh

> Hướng dẫn tác giả cài đặt, vận hành kho truyện tại nhà và sử dụng các tính năng chính.

Sổ Truyện Thông Minh giúp tác giả nhớ lại truyện dài của mình mà không phải
đọc lại hàng trăm chương mỗi lần viết tiếp.

Ứng dụng lưu chương truyện, nhân vật, quan hệ, địa điểm, dữ kiện quan trọng
và manh mối chưa được trả. Mỗi dữ kiện đều gắn với chương, đoạn và câu gốc,
để tác giả bấm vào là kiểm chứng được ngay, thay vì phải tin một bản tóm tắt
không rõ lấy từ đâu.

Ứng dụng phù hợp nhất khi:

- Truyện đã dài và có nhiều nhân vật, bí mật hoặc tuyến truyện đan nhau.
- Tác giả cần biết một nhân vật đang ở đâu, biết điều gì, từ chương nào.
- Tác giả muốn theo dõi chi tiết đã gieo nhưng chưa trả, tránh quên hoặc trả
  trùng.
- Tác giả muốn kho truyện nằm trên máy của mình, không đưa nguyên văn truyện
  lên GitHub.

## Kho truyện nằm ở đâu?

Kho truyện nằm trên máy nhà của tác giả, trong thư mục `private-data/`.
Giao diện web chỉ là nơi mở và xem kho đó.

Điều này có nghĩa là:

- Máy nhà đang bật và ứng dụng đang chạy thì mới đọc được kho truyện.
- Tắt máy nhà thì giao diện vẫn có thể mở, nhưng không đọc được truyện.
- Nguyên văn truyện, kho dữ liệu, bản sao lưu và mật khẩu không được đưa lên
  GitHub.
- GitHub chỉ chứa mã nguồn của ứng dụng và tài liệu hướng dẫn.

## Chạy ứng dụng trên máy

### Chuẩn bị lần đầu

Cần có Python và Node.js trên máy. Tại thư mục gốc của dự án, chạy:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
```

### Mở ứng dụng để dùng tại máy

Mở hai cửa sổ dòng lệnh.

Cửa sổ thứ nhất chạy phần kho truyện:

```bash
cd backend
../.venv/bin/uvicorn app.main:app --reload --port 8000
```

Cửa sổ thứ hai chạy giao diện:

```bash
cd frontend
npm run dev
```

Sau đó mở `http://localhost:5173` trên trình duyệt.

Khi kho còn trống, có thể bấm **“Nạp 2 truyện mẫu để xem thử”** để xem giao
diện trước khi nhập truyện thật.

### Mở kho trên máy nhà để dùng từ xa

Nếu đã cấu hình đăng nhập và đường hầm bảo mật theo hướng dẫn riêng của máy
nhà, mỗi lần dùng chỉ cần chạy:

```bash
bash scripts/start_home_server.sh
```

Lệnh này bật kho truyện trên máy nhà và đường hầm cố định để giao diện web
kết nối vào. Nhấn `Ctrl+C` để dừng.

Chi tiết cấu hình đường hầm nằm trong
[docs/HUONG_DAN_TAILSCALE_VA_MO_MAY_NHA.md](docs/HUONG_DAN_TAILSCALE_VA_MO_MAY_NHA.md).

## Nhập truyện

1. Tạo một truyện mới trong ứng dụng.
2. Vào phần nhập chương.
3. Kéo thả file truyện vào vùng **“Kéo file vào đây hoặc bấm để chọn”**, hoặc
   bấm vào vùng đó để chọn file.
4. Xem trước số chương ứng dụng nhận diện được.
5. Kiểm tra tên chương và thứ tự chương, rồi xác nhận nhập.

Ứng dụng nhận file `.md`, `.txt` và `.docx`. Tiêu đề chương nên viết rõ, ví
dụ:

```markdown
# Chương 1: Gặp gỡ

Nội dung chương...
```

Có thể nhập một file chứa nhiều chương hoặc nhiều file, mỗi file một chương.
Không cần tự sửa truyện thành một khuôn cứng; chỉ cần tiêu đề chương đủ rõ để
ứng dụng tách đúng.

Lưu ý: chép file vào một thư mục trên máy chưa phải là nhập vào kho. File chỉ
vào kho khi tác giả nhập qua giao diện và xác nhận.

## Nhập dữ kiện

Dữ kiện là những điều cần nhớ rút ra từ chương truyện, ví dụ nhân vật sống ở
đâu, ai biết bí mật nào, quan hệ giữa hai người đã đổi ra sao, hoặc một chi
tiết đã được gieo để sau này trả.

Mỗi dữ kiện cần có câu gốc làm bằng chứng. Ứng dụng kiểm tra câu gốc có thật
trong chương và đoạn đã ghi hay không; câu không khớp sẽ bị loại và báo rõ.

Hiện tại, cách làm chính là:

1. Tác giả đưa chương mới vào kho một lần.
2. Muse đọc chương trong kho và rút dữ kiện kèm bằng chứng.
3. Tác giả xem lại những mục chưa chắc.
4. Dữ kiện được nạp ngược vào kho để lần sau tra cứu nhanh, không phải đọc
   lại toàn bộ truyện.

Cũng có thể kéo thả file dữ kiện `.json` vào vùng chọn file tương ứng trong
ứng dụng. Mọi chỗ chọn file đều hỗ trợ kéo thả hoặc bấm để chọn.

## Dữ kiện thường, dữ kiện quan trọng và manh mối

Không phải dữ kiện nào cũng là manh mối. Ứng dụng tách rõ ba việc khác nhau:

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Dữ kiện thường | Thông tin nền, chủ yếu dùng trong một chương hoặc để hiểu nhân vật | Nhân vật làm thêm buổi tối, quê ở xa, mặc một bộ đồ |
| Dữ kiện quan trọng | Điều ảnh hưởng tới nhiều chương sau, quan hệ, bí mật hoặc hướng truyện | Hai nhân vật đã ký thỏa thuận, một người biết bí mật của người kia |
| Manh mối | Câu hỏi đã gieo nhưng chưa có lời giải, cần theo dõi để sau này trả | Vì sao món đồ được bán rẻ bất thường? Hai hình xăm giống nhau có liên hệ gì? |

Chỉ dữ kiện được đánh dấu rõ là manh mối mới vào danh sách manh mối đang treo.
Ứng dụng không tự biến mọi dữ kiện, mọi bí mật hay mọi câu có chữ “hứa”,
“nợ”, “bí mật” thành manh mối.

Số **“Manh mối chưa trả”** ở trang tổng quan gồm manh mối đang treo, quá hạn
và tạm gác lại. Danh sách trong tab Manh mối tách ba nhóm này ra để dễ xem,
nhưng tổng số vẫn khớp với trang tổng quan.

Đề xuất “có thể đã trả” chỉ là gợi ý để tác giả kiểm tra. Nó chưa được tính
là đã trả cho tới khi tác giả xác nhận.

### Chi tiết đáng chú ý nhưng chưa rõ có quan trọng không

Có những chi tiết lúc mới xuất hiện chưa đủ căn cứ để gọi là manh mối. Ví dụ
ở chương 12, một nhân vật lộ hình xăm ở cánh tay. Khi chưa có thêm dấu hiệu,
chi tiết này được ghi là dữ kiện thường nhưng **đáng chú ý, chờ dấu hiệu
sau**.

Đến chương 15, một nhân vật khác cũng có hình xăm ở cùng vị trí. Lúc đó hai
dữ kiện được nối với nhau, cả hai được nâng thành dữ kiện quan trọng, và câu
hỏi “hai người có liên hệ gì qua hình xăm này?” mới thành manh mối thật.

Nếu chưa có chương 15, ứng dụng không đoán bừa. Chi tiết cứ nằm ở trạng thái
đáng chú ý để chờ chương sau.

Tác giả vẫn là người quyết định cuối cùng: có thể ghim một dữ kiện lên mức
quan trọng, hạ xuống mức thường, đánh dấu thành manh mối hoặc bỏ đánh dấu.

## Dòng thời gian và địa điểm

Dòng thời gian cho thấy nhân vật đang ở đâu theo từng chương. Tác giả có thể
kéo thả địa điểm, kéo nhân vật giữa các địa điểm và sửa lại bằng tay; phần đã
sửa tay được giữ, không bị lần đồng bộ sau ghi đè lặng lẽ.

Chỉ nơi chốn thật mới thành địa điểm trên bản đồ. Mốc thời gian như “Ngày 5”
hoặc một câu dữ kiện dài không được xếp thành địa điểm. Nhân vật chưa rõ vị
trí sẽ nằm ở nhóm **“Chưa rõ ở đâu”**; ứng dụng không đoán vị trí chỉ vì tên
nhân vật được nhắc tới.

## Sao lưu

Nên sao lưu kho truyện thường xuyên, nhất là trước khi nhập nhiều chương mới
hoặc sửa dữ liệu lớn. Bản sao lưu nằm ngoài GitHub và nên được giữ ở nơi tác
giả kiểm soát, giống như giữ bản thảo gốc.

Khi khôi phục thử, ứng dụng giải nén vào thư mục riêng để kiểm tra trước,
không ghi đè kho đang chạy.

## Nếu không mở được kho

Hãy kiểm tra lần lượt:

1. Máy nhà có đang bật không?
2. Phần kho truyện trên máy nhà có đang chạy không?
3. Đường hầm bảo mật có đang bật không?
4. Có đang mở đúng địa chỉ giao diện và đăng nhập đúng tài khoản không?

Nếu giao diện báo kho trên máy nhà đang đóng, thường là máy nhà đã tắt, ứng
dụng trên máy nhà chưa chạy, hoặc đường hầm chưa bật.

## Tài liệu cho người phát triển

Phần trên là hướng dẫn cho tác giả và người dùng. Tài liệu kỹ thuật cho người
phát triển và trợ lý viết code nằm riêng ở:

- [setup.md](setup.md) — kiểm tra môi trường và giới hạn an toàn dữ liệu.
- [AGENTS.md](AGENTS.md) — luật làm việc, kiểm tra và gộp thay đổi.
- [SRS.md](SRS.md) — yêu cầu và thiết kế của ứng dụng.
- [ISSUES.md](ISSUES.md) — trạng thái các đợt thẻ việc và phần chưa xong.
- [docs/BAN_GIAO_TRIEN_KHAI_VA_TIEN_DO.md](docs/BAN_GIAO_TRIEN_KHAI_VA_TIEN_DO.md) — danh sách kiểm tra bàn giao và tiến độ hiện tại.
