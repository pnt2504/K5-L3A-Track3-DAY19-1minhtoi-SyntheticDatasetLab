# Team

## Thông tin nhóm

- **Tên nhóm** `1minhtoi`
- **Lớp** `L3A`
- **Số thành viên** 1
- **Nơi nộp** [Bài nộp Lab 19](submission/README.md)
- **Task** Tìm đường giữa hai thành phố trên bản đồ đường một chiều.

## Thành viên

| STT | Họ và tên | MSSV | Vai |
| ---: | --- | --- | --- |
| 1 | Phan Nhật Trường | 2A202603459 | Environment, verifier, dataset và README |

## Cá nhân

## PhanNhatTruong-2A202603459

### Phần việc phụ trách

Phụ trách toàn bộ bài lab, gồm environment, verifier, sinh và lọc dataset, kiểm thử và README.

### Đóng góp cụ thể

Chọn bài toán tìm đường một chiều, kiểm tra verifier bằng các ca đi tắt và chạy Qwen trên 12 bản đồ. Codex hỗ trợ viết code, chạy kiểm thử, sinh dữ liệu và soạn README.

### Bằng chứng

- Environment tạo bản đồ theo seed. Verifier kiểm tra đầu ra JSON, điểm đầu và đích, thành phố lặp và chiều từng cạnh. [Environment và verifier](submission/environment.py)
- Ca thử lừa đưa đường `A → D` có đúng hai đầu nhưng thiếu cạnh trực tiếp. Verifier trả `missing_directed_edge`. [Kiểm thử](submission/test_environment.py)
- Model sinh 60 lượt trên 12 bản đồ, đạt 30 lượt và bị loại 30 lượt. Mã lỗi đầu tiên ở các mẫu bị loại gồm 14 lượt thiếu cạnh đúng chiều, 12 lượt lặp thành phố và 4 lượt sai điểm đầu hoặc đích. [Code sinh và chấm lại](submission/lab.py) · [Mẫu đạt](submission/dataset/accepted.jsonl) · [Mẫu bị loại](submission/dataset/rejected.jsonl)

Chạy từ thư mục gốc của repo để kiểm thử và đếm lại kết quả.

```powershell
python -m unittest discover -s submission -v
python submission/lab.py audit submission/dataset
```
