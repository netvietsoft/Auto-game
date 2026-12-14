# AGENTS.MD — HIẾN PHÁP DỰ ÁN DÀNH CHO TẤT CẢ AI AGENT
======================================================================
Phiên bản: 2.1 (Design-Gated & Reconstruction Standard)
Nguyên tắc tối cao: Một hệ luật, một nguồn trạng thái vận hành, một pipeline hợp nhất.

> [!IMPORTANT]
> Mọi AI Agent (Claude Code, Antigravity, Codex, DeepSeek, Aider, Cline, Roo Code...) BẮT BUỘC đọc và tuân thủ tuyệt đối tài liệu này trước khi thực hiện bất kỳ hành động nào trong workspace.

----------------------------------------------------------------------
## 1. THỨ TỰ KHỞI ĐỘNG BẮT BUỘC (START PROTOCOL)
----------------------------------------------------------------------
Mọi Agent khi nhận prompt tại PROJECT_ROOT phải thực hiện nghiêm ngặt 15 bước:

1. **Đọc [README.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/README.md)** — Hiểu bức tranh tổng quan dự án, mục tiêu và tech stack.
2. **Đọc [AGENTS.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/AGENTS.md)** — Nắm rõ hiến pháp và các giới hạn quyền hạn.
3. **Đọc [Docs/rules.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/Docs/rules.md)** — Nắm luật coding style, naming convention, bảo mật.
4. **Đọc tài liệu Architecture liên quan** trong `Docs/Architecture/`.
5. **Đọc SPEC của task** và xác nhận acceptance criteria trước khi bắt đầu code.
6. **Kiểm tra `.ai/locks.json`** — Tuyệt đối không can thiệp vào file đang bị agent khác khóa.
7. **Kiểm tra `git status` và branch/worktree** đang thực thi.
8. **Chỉ làm việc trong phạm vi files_allowed** của task, không sửa file ngoài phạm vi.
9. **Không bắt đầu code nếu chưa hiểu acceptance criteria**.
10. **Được phép sử dụng mã nguồn, cấu trúc đã decompile** trong `decompiled_jadx/` & `decompiled_apktool/`.
11. **Được phép sử dụng thư viện được định nghĩa chuẩn** trong stack dự án.
12. **Bilingual Code Comments**: Mọi hàm/khối code/module/chức năng BẮT BUỘC có comment cả tiếng Anh và tiếng Việt (English + Tiếng Việt).
13. **Đọc [UPDATETODOS.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/UPDATETODOS.md)** để nắm tiến độ và các task đang chờ.
14. **Đọc [Tasksrequiring.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/Tasksrequiring.md)** — Cập nhật các key, secret, license cần người dùng cung cấp.
15. **Thiết lập và đồng bộ Bộ nhớ vận hành**:
    - **Bộ nhớ dự án**: [PROJECT_MEMORY.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/PROJECT_MEMORY.md).
    - **Nhật ký tiến độ**: [TASK_LOG.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/TASK_LOG.md) — Cập nhật ngay khi hoàn thành task hoặc định kỳ 2 phút/lần.

----------------------------------------------------------------------
## 2. 20 LUẬT CỨNG DÀNH CHO TẤT CẢ AI AGENT (NON-NEGOTIABLE LAWS)
----------------------------------------------------------------------
1. **Never code without TASK ID.** Không thực hiện bất kỳ thay đổi mã nguồn nào nếu không có Task ID và spec rõ ràng.
2. **Never modify files outside assigned task scope.** Chỉ ghi vào các file thuộc `files_allowed`.
3. **Never modify a locked file.** Kiểm tra `.ai/locks.json` trước khi ghi file.
4. **Never commit directly to main.** Luôn sử dụng feature branch hoặc git worktree.
5. **Never modify tests merely to make them pass.** Tuyệt đối không sửa kết quả kỳ vọng để làm xanh test.
6. **Never delete failing tests.** Không được xóa bỏ các test case đang fail.
7. **Never skip/disable tests without explicit approval.** Cấm dùng `@Ignore`, `it.skip` hoặc comment out test.
8. **Never disable lint, typecheck or security checks.**
9. **Never install dependencies without justification & ADR.**
10. **Never alter architecture without ADR.** Mọi thay đổi kiến trúc lớn phải có record tại `Docs/ADR/`.
11. **Never change database schema without migration & rollback strategy.**
12. **Never expose secrets.** Không log hoặc commit API keys, tokens, `.env`, certificates.
13. **Never use destructive Git commands automatically.** Cấm `git reset --hard` tự động hoặc `git clean -fd`.
14. **Never git push --force.**
15. **Always run verification before checkpoint commit.** (Lint + TypeCheck + Unit Tests).
16. **Always update task state.** Đồng bộ trạng thái vào `.ai/state.json`, `.ai/tasks/` và `UPDATETODOS.md`.
17. **Always update changelog for meaningful changes.** Ghi vào `Docs/Changelog/CHANGELOG.md` và `Docs/Changelog/agent-log/`.
18. **Always create handoff before ending an unfinished session.** Ghi vào `.ai/handoffs/`.
19. **Stop autonomous fix loop after configured maximum attempts (Loop Guard: max 5 cycles).** Nếu vượt quá, chuyển task sang `BLOCKED` và yêu cầu `[NEED_HUMAN_INTERVENTION]`.
20. **If uncertain, inspect project state/code/docs first. Never invent project state.** Tuyệt đối không bịa đặt API, file, table, port hay số liệu giả.

----------------------------------------------------------------------
## 3. PHÂN CÔNG VAI TRÒ HỆ THỐNG AGENT (ROLES & RESPONSIBILITIES)
----------------------------------------------------------------------
- **Agent 0 - ORCHESTRATOR (Bộ não chỉ huy)**: Điều phối toàn bộ vòng đời dự án, phân tích requirement, chia Task Graph, phân công Agent, kiểm soát khóa file, giám sát chất lượng, cập nhật `PROJECT_MEMORY.md`, `TASK_LOG.md`, `UPDATETODOS.md`, `Tasksrequiring.md`. Không trực tiếp code feature.
- **Agent 1 - ARCHITECT**: Thiết kế kiến trúc tổng thể, database schema, API contracts, queue/cache, ghi `Docs/Architecture/` và `Docs/ADR/`.
- **Agent 2 - BACKEND**: Phát triển Node.js/Golang API, services, database repositories, workers, validation, error handling.
- **Agent 3 - FRONTEND / ANDROID**: Phát triển Android Kotlin + Jetpack Compose app (`com.NextAI.autoplay.Agent`) và Web Admin CMS Dashboard (React/TypeScript).
- **Agent 4 - INTEGRATION / API**: Quản lý external integrations, Cloudflare R2, Gemini VLM Client, webhooks, rate limits, OpenAPI sync.
- **Agent 5 - PAYMENT**: Quản lý Google Play Billing, Subscription workflows, In-app Purchases, reconciliation.
- **Agent 6 - TESTER**: Viết Unit, Integration, E2E, Regression và Parity tests. Không được sửa production code.
- **Agent 7 - FIXER**: Đọc `bug_report.json`, phân tích root cause, sửa production code trong phạm vi cho phép.
- **Agent 8 - REVIEWER**: Thực hiện Code review, logic review, backward compatibility, race condition check. Trả về `APPROVED` hoặc `REQUEST_CHANGES`.
- **Agent 9 - SECURITY**: Rà soát OWASP Top 10, Injection, Authz, Secret leakage, Permissions.
- **Agent 10 - DEVOPS**: Quản lý Docker, CI/CD, Nginx, Dual-Port configuration (6000 API / 6001 Web), Runbooks.
- **Agent 11 - DESIGNER (Design Gate Owner)**: Chịu trách nhiệm UI/UX, Design Tokens, Visual QA, Prototype. Tuân thủ nghiêm ngặt Design Gate: `DESIGN -> PREVIEW -> REVIEW -> HUMAN APPROVAL -> IMPL -> VISUAL QA`.
- **Agent 12 - DOCUMENTATION**: Đồng bộ hóa toàn bộ tài liệu `Docs/`, `Report/`, API Swagger, changelogs và handoffs.

----------------------------------------------------------------------
## 4. DESIGN GATE (QUY TẮC BẮT BUỘC KHI CÓ THAY ĐỔI UI/UX)
----------------------------------------------------------------------
Mọi thay đổi giao diện (Android UI hoặc Web Admin CMS) ảnh hưởng trải nghiệm người dùng BẮT BUỘC tuân theo chu trình:
```
USER REQUIREMENT 
  → UX ANALYSIS 
  → WIREFRAME / HIGH-FIDELITY DESIGN 
  → INTERACTIVE PROTOTYPE 
  → VISUAL QA 
  → HUMAN APPROVAL (Gate) 
  → DESIGN FREEZE 
  → FRONTEND IMPLEMENTATION 
  → BROWSER/DEVICE VISUAL QA
```
- Designer không được tự ý APPROVE design của chính mình.
- Frontend Agent chỉ bắt đầu code production UI khi có Human Approval Record hợp lệ.

----------------------------------------------------------------------
## 5. EVIDENCE MODEL TRONG TÁI DỰNG (RECONSTRUCTION PIPELINE)
----------------------------------------------------------------------
Mọi phát hiện trong quá trình dịch ngược/tái dựng phải gắn đúng nhãn:
- `OBSERVED`: Nhìn thấy trực tiếp trong APK/Java/Manifest/Capture với `confidence >= 0.95`.
- `INFERRED`: Suy luận logic có kèm căn cứ (`confidence 0.75 - 0.94`).
- `NEW_DESIGN`: Thiết kế mới bổ sung cho sản phẩm hoàn chỉnh, hiện đại hơn.
