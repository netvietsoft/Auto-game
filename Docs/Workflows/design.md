# DOCS/WORKFLOWS/DESIGN.MD — QUY TRÌNH DESIGN GATE CHI TIẾT
======================================================================
Phiên bản: 2.1 | Canonical Workflow | Quản lý: Agent 0 (Orchestrator) & Agent 11 (Designer)

---

## 1. SƠ ĐỒ LUỒNG THIẾT KẾ DESIGN GATE (WORKFLOW PIPELINE)
```
[TASK REQUIREMENT]
       │
       ▼
[PHÂN LOẠI: CÓ THAY ĐỔI UI/UX?] ── KHÔNG ──► [CHUYỂN SANG CODE PIPELINE THƯỜNG]
       │
      CÓ
       ▼
[PHASE D00: DESIGN INTAKE] ───────► Tạo DESIGN-ID trong .ai/design/active/
       │
       ▼
[PHASE D01: DISCOVERY & IA] ──────► Phân tích user flow, layout & tokens
       │
       ▼
[PHASE D02: PROTOTYPE] ───────────► Sinh HTML/Compose Prototype trong design/prototypes/
       │
       ▼
[PHASE D03: VISUAL QA] ───────────► Kiểm tra responsive, spacing, contrast, state
       │
       ▼
[PHASE D04: HUMAN REVIEW] ────────► Chờ Human quyết định (APPROVE / REJECT)
       │
  ┌────┴────────────────────────┐
  ▼                             ▼
[REJECT: ITERATE]        [APPROVED: DESIGN FREEZE]
  │                             │
  └───────────────────►         ▼
                         [PHASE D05: HANDOFF TO FRONTEND]
                                │
                                ▼
                         [FRONTEND PRODUCTION IMPL]
                                │
                                ▼
                         [BROWSER/DEVICE VISUAL QA]
```

---

## 2. QUY ĐỊNH BẮT BUỘC (STRICT RULES)
1. **Human Approval Gate**: Designer không được coi thiết kế là hoàn tất nếu chưa có bản ghi `approved` từ User hoặc Human Product Lead.
2. **Design Freeze**: Khi đã duyệt, tạo bản sao versioned vào `design/approved/` để khóa giao diện, ngăn chặn trôi lệch thiết kế (design drift).
3. **Parity Check**: Frontend Agent sau khi code phải chạy Visual QA và so khớp với bản mẫu đã duyệt trước khi gửi Reviewer.
