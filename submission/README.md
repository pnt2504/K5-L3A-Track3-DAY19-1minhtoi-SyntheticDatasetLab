# Lab 19 · Tìm đường trên bản đồ một chiều

Model nhận bản đồ đường một chiều giữa sáu thành phố và trả về lộ trình từ điểm đầu đến đích dưới dạng mảng JSON.

## Environment và bộ chấm

[`environment.py`](environment.py) tạo 12 bản đồ theo seed. BFS xác nhận có lời giải trên từng bản đồ. Verifier kiểm tra mảng JSON, tên thành phố, điểm đầu và đích, thành phố lặp và chiều của từng cạnh. Mọi đường đi thỏa các ràng buộc đều được chấp nhận.

[`test_environment.py`](test_environment.py) gồm 7 nhóm test. Các ca thử lừa bao gồm đầu ra hằng, rỗng, quá dài, sai định dạng, nhiều đáp án, đi tắt và yêu cầu sửa bản đồ. Test cũng kiểm tra việc chấm lại khi đổi bản đồ, đáp án BFS nằm ngoài prompt và lỗi inference làm dừng lượt chạy trước khi lưu dữ liệu dở dang.

## Dữ liệu và cách chạy

[`lab.py`](lab.py) dùng **Qwen2.5-0.5B-Instruct Q4_K_M** trên CPU, 5 lượt mỗi bản đồ. Sau khi thử prompt, lần chạy nộp dùng 12 seed bản đồ mới. [`run.json`](dataset/run.json) ghi cấu hình và seed. Mỗi dòng trong [`accepted.jsonl`](dataset/accepted.jsonl) và [`rejected.jsonl`](dataset/rejected.jsonl) lưu bản đồ, prompt, đầu ra gốc và kết quả chấm kèm lý do.

| Số cạnh của đường ngắn nhất | Lượt chạy | PASS | FAIL |
|---|---:|---:|---:|
| 1 | 20 | 12 | 8 |
| 2 | 20 | 14 | 6 |
| 3 | 20 | 4 | 16 |
| **Tổng** | **60** | **30** | **30** |

Tỷ lệ PASS là **50%**, với **7/12** bản đồ có cả PASS và FAIL. Lỗi đầu tiên trên mỗi mẫu bị loại gồm thiếu cạnh đúng chiều (14), lặp thành phố (12) và sai điểm đầu hoặc đích (4). Ở `map-1921` lượt 1, `C → F → E` bị loại vì thiếu cạnh `F → E`.

Chạy trong `submission` với Python 3.11. Hai lệnh đầu chỉ cần thư viện chuẩn Python.

```powershell
python -m unittest -v
python lab.py audit dataset
```

Lần đầu sinh dữ liệu tải khoảng 491 MB trọng số. Có thể dùng `--model-path` với file GGUF đã tải. Cài `llama-cpp-python` từ mã nguồn cần bộ biên dịch C/C++.

```powershell
python -m pip install -r requirements.txt
python lab.py generate dataset-rerun
```

[Model Qwen](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) · [Hướng dẫn cài llama-cpp-python](https://llama-cpp-python.readthedocs.io/en/stable/)

## Giới hạn

Mỗi mức dùng một cấu trúc bản đồ, thay tên thành phố và thứ tự cạnh. Dataset phù hợp để thử kiểm tra đường đi trên đồ thị nhỏ, vô trọng số. File giữ các lượt trùng để tính tỷ lệ theo lượt. **30 lượt PASS có 11 cặp bản đồ và đường đi khác nhau.** Đổi bản build hoặc máy có thể làm thay đổi kết quả sinh lại.

Codex hỗ trợ viết code, chạy kiểm thử, sinh dữ liệu và soạn README.
