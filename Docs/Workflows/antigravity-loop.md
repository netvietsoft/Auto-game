# DOCS/WORKFLOWS/ANTIGRAVITY-LOOP.MD — VÒNG LẶP SỬA LỖI VÀ CHỐNG VÔ HẠN (LOOP GUARD)
======================================================================
Phiên bản: 2.1 | Canonical Workflow | Quản lý: Agent 0 (Orchestrator)

---

## 1. SƠ ĐỒ ANTIGRAVITY LOOP
```
[CODE AGENT] ───► [TEST RUNNER]
                        │
                      FAIL?
                        ▼
                [bug_report.json]
                        │
                        ▼
                 [FIXER AGENT]
                        │
                        ▼
                [SỬA CODE SCOPE]
                        │
                        ▼
                 [TEST RUNNER]
                   │        │
                 FAIL      PASS ──► [REVIEWER] ──► [SECURITY] ──► [MERGE]
                   │
                   ▼ (Chu kỳ lặp)
          [KIỂM TRA LOOP GUARD]
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
 [Số lần < 5]          [Số lần >= 5: BLOCKED]
 (Tiếp tục Fix)        (Tạo ESCALATION_REQUIRED -> Dừng ngay)
```

---

## 2. QUY TẮC BẢO VỆ (LOOP GUARD CRITERIA)
- **Số lần sửa tối đa**: 5 chu kỳ (`max_fix_cycles: 5`).
- **Thời gian tối đa**: 30 phút.
- **Khi chạm trần**:
  - Chuyển Task sang `.ai/tasks/blocked/`.
  - Ghi thông báo `[NEED_HUMAN_INTERVENTION]`.
  - CẤM Agent tự động tăng số lần lặp hoặc cố sửa vô hạn gây tiêu tốn token và phá vỡ cấu trúc.
