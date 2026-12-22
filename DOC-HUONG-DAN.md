# AI-QC Runtime v0.1.1 — bản thử nội bộ có cổng kiểm thử cuối

Một phần bổ sung ngoại tuyến cho quy trình kiểm thử code. Không thay đổi bộ máy mô phỏng, cấu hình CORE hay GitHub. Không kết nối tự động với Antigravity, Gemini, hoặc dịch vụ tính phí.

## Chạy kiểm thử

Python 3.10+ và PyYAML theo `RUNTIME/requirements.txt`. Tại thư mục giải nén:

```sh
python -m unittest discover -s TESTS/runtime -v
```

## Duyệt một bản sửa code

1. Người điều phối cố định tên của người viết, người kiểm thử chính, người dự phòng và người duyệt cuối. Không dùng cùng một người cho hai vai trò.
2. Gửi bản thay đổi và tiêu chí kiểm thử cho người chính. Nếu có thông báo hết lượt hoặc không truy cập được, ghi lý do và đưa cùng bản sửa cho người dự phòng. Nếu đã có kết quả lỗi, sửa và kiểm lại; không đổi người chỉ để tìm kết quả đạt.
3. Giữ nguyên tệp được kiểm, nhật ký chạy test, lệnh chạy, số test và lỗi. Lập gói JSON theo mẫu sau (mã SHA-256 phải thay bằng giá trị của hai tệp thật; các điểm dưới đây chỉ minh họa).

```json
{
  "rounds": 1,
  "attempts": [
    {"reviewer": "antigravity", "status": "UNAVAILABLE", "reason": "chưa đăng nhập"},
    {"reviewer": "reviewer-b", "status": "PASS", "command": "python -m unittest",
     "tests": 26, "failures": 0, "artifact_sha256": "<sha256>", "log_sha256": "<sha256>"}
  ],
  "audit": {
    "auditor": "auditor-c", "reviewer": "reviewer-b",
    "artifact_sha256": "<sha256>", "log_sha256": "<sha256>",
    "scores": [25, 20, 15, 15, 10, 10, 5], "open_findings": [],
    "evidence_complete": true, "regression_clear": true, "audit_approved": true,
    "technical_gate": "PASS", "domain_gate": "PASS"
  }
}
```

```sh
python -m RUNTIME.final_review --packet review.json --artifact code.zip --log tests.log \
  --author developer-a --primary antigravity --fallback reviewer-b --auditor auditor-c
```

Mã thoát: 0 = đạt; 1 = không đạt; 2 = bị chặn vì thiếu đầu vào. Khi tệp thay đổi, chạy lại kiểm thử rồi tạo bằng chứng mới. Cổng này **không chạy lệnh do gói kiểm thử khai báo**, không xác thực danh tính và không tự dò hạn mức. Nó kiểm tra bằng chứng được người điều phối xác nhận; không dùng như một chốt an ninh cho đầu vào không đáng tin cậy.
