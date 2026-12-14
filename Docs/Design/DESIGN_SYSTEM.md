# DOCS/DESIGN/DESIGN_SYSTEM.MD — HỆ THỐNG THIẾT KẾ NEXTAI DESIGN SYSTEM
======================================================================
Phiên bản: 2.1 | Canonical Design Spec | Quản lý: Agent 11 (Designer)

---

## 1. NGUYÊN TẮC THIẾT KẾ (DESIGN PRINCIPLES)
- **High-End Dark Tech & Cyber Gaming**: Mang lại cảm giác công nghệ cao cấp, chuyên nghiệp, phản hồi mượt mà và trực quan.
- **Card-First Data Density**: Mọi khối thông tin phức tạp được nhóm vào các thẻ Card bo góc, có bóng mờ tinh tế và hiệu ứng hover nổi bật.
- **Zero-Ambiguity Feedback**: Mọi tương tác (Hover, Active, Loading, Empty, Error, Success) đều có trạng thái rõ ràng.
- **Strict WCAG 2.1 AA+ Accessibility**: Độ tương phản chữ và nền luôn đạt $\ge 4.5:1$.

---

## 2. BẢNG MÃ MÀU TOKENS (COLOR PALETTE)
| Token Name | Hex Code / Giá trị | Ý nghĩa & Vùng áp dụng |
| :--- | :--- | :--- |
| `--bg-primary` | `#0b0f19` | Nền chính toàn trang (Deep Navy/Black) |
| `--bg-surface` | `#111827` | Nền các thẻ Card, Modal, Panel điều khiển |
| `--bg-surface-elevated` | `#1f2937` | Nền các thành phần nổi, Dropdown, Tooltip |
| `--primary` | `#6366f1` | Màu chủ đạo (Electric Indigo / Violet) |
| `--primary-hover` | `#4f46e5` | Trạng thái hover nút chính |
| `--accent-cyan` | `#06b6d4` | Điểm nhấn công nghệ, AI Agent Badge, Glow effect |
| `--accent-emerald` | `#10b981` | Trạng thái Online, Thành công, Đã kích hoạt |
| `--accent-amber` | `#f59e0b` | Cảnh báo, Quota gần hết, Chờ duyệt |
| `--accent-rose` | `#f43f5e` | Lỗi hệ thống, Xóa dữ liệu, Offline |
| `--text-primary` | `#f9fafb` | Văn bản chính, Tiêu đề nổi bật |
| `--text-secondary` | `#9ca3af` | Văn bản phụ, nhãn mô tả, timestamp |
| `--border-subtle` | `#374151` | Đường viền phân cách mỏng |

---

## 3. TYPOGRAPHY & SPACING SCALE
- **Font Family**: `'Inter', system-ui, -apple-system, sans-serif`
- **Scale**:
  - `Display / H1`: `28px` (Bold 700, Line-height 1.2)
  - `Section / H2`: `20px` (SemiBold 600, Line-height 1.3)
  - `Card Title / H3`: `16px` (Medium 500, Line-height 1.4)
  - `Body Regular`: `14px` (Regular 400, Line-height 1.5)
  - `Caption / Small`: `12px` (Regular 400, Line-height 1.4)
- **Border Radius**:
  - `Small`: `6px` (Buttons, Inputs, Badges)
  - `Medium`: `12px` (Cards, Floating Overlay, Modals)
  - `Large`: `20px` (Outer Dialogs, HUD containers)

---

## 4. QUY TRÌNH DUYỆT THIẾT KẾ (DESIGN GATE CONTRACT)
- Mọi prototype phải được lưu trữ trong `design/prototypes/` kèm visual screenshot.
- Trạng thái duyệt được đồng bộ tự động vào `.ai/design/`.
- Frontend Agent chỉ được phép lấy thiết kế từ `design/approved/`.
