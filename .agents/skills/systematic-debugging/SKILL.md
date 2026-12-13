---
name: systematic-debugging
description: Dùng khi gặp lỗi test đỏ, lỗi chạy ứng dụng hoặc sửa lỗi theo nhận xét QC trên PR của Smart Story Bible.
---
# Chẩn đoán và sửa lỗi có hệ thống

## Quy trình 4 bước (không đoán mò)
1. **Tái hiện ổn định:** Ghi rõ lệnh hoặc thao tác gây lỗi và thông báo lỗi chính xác. Không sửa mã khi chưa tái hiện được lỗi.
2. **Tìm nguyên nhân gốc:** Đọc stacktrace, kiểm tra dữ liệu đầu vào và đoạn mã liên quan trực tiếp; tránh đọc lan man toàn kho.
3. **Khóa lỗi bằng test:** Viết một ca kiểm thử tối giản tái hiện đúng lỗi đó và xác nhận nó đỏ.
4. **Sửa tối thiểu & xác minh:** Sửa đúng nguyên nhân gốc, chạy lại ca test mới cùng toàn bộ kiểm thử liên quan và `python3 scripts/check_harness.py`.

## Kỷ luật dự án (theo AGENTS.md & HARNESS.md)
- Tôn trọng giới hạn **tối đa 3 vòng sửa** trên một PR. Nếu vòng thứ 3 vẫn chưa đạt, dừng ngay và báo Waku quyết định.
- Sau mỗi vòng sửa đạt test, giữ commit sạch trên nhánh để có thể quay lại; không ghi đè lịch sử (`force push`) làm mất bản tốt nhất.
- Không tiện tay sửa lỗi không thuộc phạm vi thẻ hiện tại — ghi lại thành đề xuất thẻ mới.
