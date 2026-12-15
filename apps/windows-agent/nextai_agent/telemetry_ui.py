"""
Groktimus-Style Cyber Neon `Actions` Live Telemetry Panel (Tkinter UI + Headless PNG Renderer).
Bảng Giám sát Trực tiếp `Actions` phong cách Cyber Neon giống Groktimus (Giao diện Tkinter + Xuất ảnh PNG kiểm chứng).

Displays:
- Control status badge (`• AI Controlling` cyan / `• Human Control` amber / `• Dry-Run Replay` gold)
- Live HP & Resource vital bars + FSM State + FPS/Latency
- Virtual QWERTY Keyboard lighting up active keys (`1-4`, `Q`, `Space`, `T`, `Z`, `Esc`, ...)
- Curved Mouse Trajectory Pad + `(x, y)` coordinate readout + live `L` / `R` mouse button highlights
- One-click Toggle (`F8`) and Emergency Stop (`F9`) controls + recent decision log
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PIL import Image, ImageDraw

from .models import ActionTelemetrySnapshot, ControlMode

# Cyber Neon Design Tokens matching NextAI AutoPlay Agent v2.5.1
# Bảng màu Cyber Neon đồng bộ Design System của dự án
BG_DARK = "#090D16"
BG_CARD = "#151D2A"
BG_PAD = "#0D1320"
BORDER = "#233047"
CYAN = "#00F2FE"
EMERALD = "#00FF88"
GOLD = "#FFD700"
MAGENTA = "#FF007F"
DANGER = "#FF4D6D"
TEXT_MAIN = "#F1F5F9"
TEXT_MUTED = "#94A3B8"

KEYBOARD_ROWS: List[List[Tuple[str, str]]] = [
    [("esc", "Esc"), ("1", "1"), ("2", "2"), ("3", "3"), ("4", "4"), ("5", "5"), ("6", "6"), ("7", "7"), ("8", "8"), ("9", "9"), ("0", "0")],
    [("tab", "Tab"), ("q", "Q"), ("w", "W"), ("e", "E"), ("r", "R"), ("t", "T"), ("y", "Y"), ("u", "U"), ("i", "I"), ("o", "O"), ("p", "P")],
    [("a", "A"), ("s", "S"), ("d", "D"), ("f", "F"), ("g", "G"), ("h", "H"), ("j", "J"), ("k", "K"), ("l", "L"), ("enter", "Ent")],
    [("shift", "Shf"), ("z", "Z"), ("x", "X"), ("c", "C"), ("v", "V"), ("b", "B"), ("n", "N"), ("m", "M"), ("space", "Space")],
    [("ctrl", "Ctrl"), ("alt", "Alt"), ("cmd", "Cmd"), ("left", "Left"), ("pagedown", "PgDn"), ("f8", "F8"), ("f9", "F9")],
]


def render_actions_snapshot_png(
    snapshot: ActionTelemetrySnapshot,
    out_path: Path,
    game_frame: Optional[Image.Image] = None,
) -> Path:
    """Render a side-by-side Game + Actions Telemetry visual proof image (no display server required).
    Kết xuất ảnh kiểm chứng trực quan gồm Khung hình Game bên trái + Bảng Actions bên phải.
    """
    panel_w, panel_h = 380, 560
    if game_frame is not None:
        gw = 780
        gh = panel_h
        frame_resized = game_frame.convert("RGB").resize((gw, gh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (gw + panel_w + 16, panel_h + 16), BG_DARK)
        canvas.paste(frame_resized, (8, 8))
        px0 = gw + 12
        py0 = 8
        # Draw current AI cursor reticle + Bezier trail directly on game preview too!
        gdraw = ImageDraw.Draw(canvas)
        sx = gw / max(1, snapshot.screen_width)
        sy = gh / max(1, snapshot.screen_height)
        pts = [(int(8 + x * sx), int(8 + y * sy)) for (x, y) in snapshot.mouse_trail]
        if len(pts) >= 2:
            gdraw.line(pts, fill=CYAN, width=2)
        cx = int(8 + snapshot.mouse_x * sx)
        cy = int(8 + snapshot.mouse_y * sy)
        gdraw.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], outline=CYAN, width=2)
    else:
        canvas = Image.new("RGB", (panel_w + 16, panel_h + 16), BG_DARK)
        px0, py0 = 8, 8

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([px0, py0, px0 + panel_w, py0 + panel_h], radius=12, fill=BG_CARD, outline=BORDER, width=2)

    # Header & Control Mode Pill
    draw.text((px0 + 16, py0 + 14), "NextAI Actions", fill=TEXT_MAIN)
    mode_color = (
        CYAN if snapshot.control_mode == ControlMode.AI_CONTROLLING
        else GOLD if snapshot.control_mode == ControlMode.DRY_RUN_REPLAY
        else MAGENTA
    )
    mode_label = (
        "AI controlling" if snapshot.control_mode == ControlMode.AI_CONTROLLING
        else "Dry-Run Replay" if snapshot.control_mode == ControlMode.DRY_RUN_REPLAY
        else "Human control"
    )
    draw.ellipse([px0 + 16, py0 + 38, px0 + 24, py0 + 46], fill=mode_color)
    draw.text((px0 + 30, py0 + 36), f"{mode_label}  |  {snapshot.game_state.value}", fill=mode_color)

    # Vital bars (HP & Resource)
    bar_x = px0 + 16
    bar_w = panel_w - 32
    draw.text((bar_x, py0 + 60), f"HP: {snapshot.hp_pct:.0f}%   Resource: {snapshot.resource_pct:.0f}%   Enemies: {snapshot.enemies_count}   Loot: {snapshot.loot_count}", fill=TEXT_MUTED)
    draw.rectangle([bar_x, py0 + 78, bar_x + bar_w // 2 - 4, py0 + 88], fill=BG_PAD, outline=BORDER)
    draw.rectangle([bar_x, py0 + 78, bar_x + int((bar_w // 2 - 4) * max(0.0, min(1.0, snapshot.hp_pct / 100.0))), py0 + 88], fill=DANGER)
    rx = bar_x + bar_w // 2 + 4
    draw.rectangle([rx, py0 + 78, bar_x + bar_w, py0 + 88], fill=BG_PAD, outline=BORDER)
    draw.rectangle([rx, py0 + 78, rx + int((bar_w // 2 - 4) * max(0.0, min(1.0, snapshot.resource_pct / 100.0))), py0 + 88], fill=EMERALD)

    # Virtual Keyboard
    draw.text((px0 + 16, py0 + 102), "KEYBOARD", fill=TEXT_MUTED)
    active_set = {k.lower() for k in snapshot.active_keys}
    if snapshot.last_action:
        if snapshot.last_action.key:
            active_set.add(snapshot.last_action.key.lower())
        for ck in snapshot.last_action.combo_keys:
            active_set.add(ck.lower())

    ky = py0 + 120
    for row in KEYBOARD_ROWS:
        kx = px0 + 16
        for key_id, label in row:
            kw = 54 if key_id == "space" else 34 if len(label) >= 3 else 27
            is_on = key_id in active_set
            fill_c = CYAN if is_on else BG_PAD
            txt_c = BG_DARK if is_on else TEXT_MUTED
            draw.rounded_rectangle([kx, ky, kx + kw, ky + 24], radius=4, fill=fill_c, outline=BORDER)
            draw.text((kx + 5, ky + 6), label, fill=txt_c)
            kx += kw + 4
        ky += 28

    # Mouse Trajectory Pad + L/R mouse silhouette
    my = ky + 12
    draw.text((px0 + 16, my), "MOUSE", fill=TEXT_MUTED)
    pad_x, pad_y, pad_w, pad_h = px0 + 16, my + 18, 224, 130
    draw.rounded_rectangle([pad_x, pad_y, pad_x + pad_w, pad_y + pad_h], radius=8, fill=BG_PAD, outline=BORDER)

    if snapshot.mouse_trail:
        trail_pts = [
            (
                int(pad_x + (x / max(1, snapshot.screen_width)) * (pad_w - 8) + 4),
                int(pad_y + (y / max(1, snapshot.screen_height)) * (pad_h - 8) + 4),
            )
            for (x, y) in snapshot.mouse_trail
        ]
        if len(trail_pts) >= 2:
            draw.line(trail_pts, fill=CYAN, width=2)
        lx, ly = trail_pts[-1]
        draw.ellipse([lx - 4, ly - 4, lx + 4, ly + 4], fill=CYAN)
    draw.text((pad_x + pad_w - 78, pad_y + pad_h - 16), f"{snapshot.mouse_x}, {snapshot.mouse_y}", fill=TEXT_MAIN)

    # Mouse L / R buttons graphic (neatly inset rounded caps)
    mx = pad_x + pad_w + 14
    mw, mh = 110, 130
    draw.rounded_rectangle([mx, pad_y, mx + mw, pad_y + mh], radius=38, fill=BG_PAD, outline=BORDER, width=2)
    l_active = snapshot.left_down or (snapshot.last_action and snapshot.last_action.button == "left")
    r_active = snapshot.right_down or (snapshot.last_action and snapshot.last_action.button == "right")
    draw.rounded_rectangle([mx + 8, pad_y + 10, mx + mw // 2 - 2, pad_y + 62], radius=14, fill=CYAN if l_active else BG_CARD, outline=BORDER)
    draw.rounded_rectangle([mx + mw // 2 + 2, pad_y + 10, mx + mw - 8, pad_y + 62], radius=14, fill=CYAN if r_active else BG_CARD, outline=BORDER)
    draw.text((mx + 26, pad_y + 30), "L", fill=BG_DARK if l_active else TEXT_MAIN)
    draw.text((mx + mw // 2 + 22, pad_y + 30), "R", fill=BG_DARK if r_active else TEXT_MAIN)

    # Action Reason & Footer (ASCII-safe for Pillow built-in bitmap font)
    fy = pad_y + pad_h + 16
    act = snapshot.last_action
    act_line = f"{act.action} [{act.decision_source}]" if act else "idle"
    raw_reason = (act.reason if act else "Waiting for frame").replace("—", "-").replace("–", "-")
    reason_line = raw_reason.encode("ascii", errors="replace").decode("ascii")[:58]
    draw.text((px0 + 16, fy), f"Action: {act_line}", fill=EMERALD)
    draw.text((px0 + 16, fy + 18), reason_line, fill=TEXT_MUTED)
    draw.text((px0 + 16, fy + 40), f"FPS: {snapshot.fps:.1f} | CV: {snapshot.perception_ms:.1f}ms | Executed: {snapshot.actions_executed}", fill=TEXT_MUTED)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    return out_path


class ActionsTelemetryWindow:
    """Live Tkinter Cyber Neon `Actions` Telemetry Overlay (always-on-top optional).
    Cửa sổ giám sát `Actions` thời gian thực bằng Tkinter giao diện Cyber Neon.
    """

    def __init__(
        self,
        title: str = "NextAI AutoPlay — Actions Telemetry",
        on_toggle_control: Optional[Callable[[], None]] = None,
        on_emergency_stop: Optional[Callable[[], None]] = None,
        topmost: bool = True,
    ):
        import tkinter as tk

        self._tk = tk
        self.root = tk.Tk()
        self.root.title(title)
        self.root.configure(bg=BG_DARK)
        sw = max(800, int(self.root.winfo_screenwidth() or 1440))
        x_pos = max(20, sw - 420)
        self.root.geometry(f"400x600+{x_pos}+64")
        self.root.resizable(False, False)
        if topmost:
            self.root.attributes("-topmost", True)

        self._on_toggle = on_toggle_control
        self._on_stop = on_emergency_stop
        self._key_widgets: dict[str, tk.Label] = {}
        self._closed = False
        self.root.protocol("WM_DELETE_WINDOW", self._handle_close)

        self._build_layout()

    def _handle_close(self) -> None:
        self._closed = True
        if self._on_stop:
            self._on_stop()
        try:
            self.root.destroy()
        except Exception:
            pass

    def _build_layout(self) -> None:
        tk = self._tk
        card = tk.Frame(self.root, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=10)
        card.pack(fill="both", expand=True, padx=10, pady=10)

        tk.Label(card, text="Actions", fg=TEXT_MAIN, bg=BG_CARD, font=("Segoe UI", 14, "bold")).pack(anchor="w")
        self.lbl_mode = tk.Label(card, text="● Human control", fg=MAGENTA, bg=BG_CARD, font=("Segoe UI", 10, "bold"))
        self.lbl_mode.pack(anchor="w", pady=(2, 6))

        self.lbl_vitals = tk.Label(card, text="HP: 100% | Resource: 100% | State: UNKNOWN", fg=TEXT_MUTED, bg=BG_CARD, font=("Consolas", 9))
        self.lbl_vitals.pack(anchor="w", pady=(0, 8))

        # Virtual Keyboard Frame
        tk.Label(card, text="KEYBOARD", fg=TEXT_MUTED, bg=BG_CARD, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        kb_frame = tk.Frame(card, bg=BG_CARD)
        kb_frame.pack(fill="x", pady=(3, 10))
        for row in KEYBOARD_ROWS:
            rf = tk.Frame(kb_frame, bg=BG_CARD)
            rf.pack(anchor="w", pady=1)
            for key_id, label in row:
                w_chars = 6 if key_id == "space" else 4 if len(label) >= 3 else 3
                lbl = tk.Label(
                    rf,
                    text=label,
                    width=w_chars,
                    bg=BG_PAD,
                    fg=TEXT_MUTED,
                    font=("Consolas", 8, "bold"),
                    relief="solid",
                    bd=1,
                )
                lbl.pack(side="left", padx=1)
                self._key_widgets[key_id] = lbl

        # Mouse Pad + L/R Buttons Canvas
        tk.Label(card, text="MOUSE", fg=TEXT_MUTED, bg=BG_CARD, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.mouse_canvas = tk.Canvas(card, width=352, height=136, bg=BG_CARD, highlightthickness=0)
        self.mouse_canvas.pack(pady=(3, 8))

        # Action & Reason Readout
        self.lbl_action = tk.Label(card, text="Action: idle", fg=EMERALD, bg=BG_CARD, font=("Consolas", 9, "bold"), anchor="w", justify="left")
        self.lbl_action.pack(fill="x")
        self.lbl_reason = tk.Label(card, text="Waiting for game frame...", fg=TEXT_MUTED, bg=BG_CARD, font=("Segoe UI", 8), wraplength=350, anchor="w", justify="left")
        self.lbl_reason.pack(fill="x", pady=(2, 8))

        # Controls Row
        btn_row = tk.Frame(card, bg=BG_CARD)
        btn_row.pack(fill="x", pady=(4, 0))
        tk.Button(
            btn_row,
            text="Toggle AI / Human (F8)",
            bg="#0E3A4A",
            fg=CYAN,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            command=lambda: self._on_toggle() if self._on_toggle else None,
        ).pack(side="left", expand=True, fill="x", padx=(0, 4))
        tk.Button(
            btn_row,
            text="STOP (F9)",
            bg="#4A1220",
            fg=DANGER,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            command=lambda: self._on_stop() if self._on_stop else None,
        ).pack(side="left", expand=True, fill="x", padx=(4, 0))

    def update_snapshot(self, snap: ActionTelemetrySnapshot) -> None:
        """Refresh UI widgets safely from a live ActionTelemetrySnapshot.
        Cập nhật các thành phần giao diện từ trạng thái ActionTelemetrySnapshot mới nhất.
        """
        if self._closed:
            return
        mode_map = {
            ControlMode.AI_CONTROLLING: ("● AI controlling", CYAN),
            ControlMode.DRY_RUN_REPLAY: ("● Dry-Run Replay", GOLD),
            ControlMode.HUMAN_CONTROL: ("● Human control", MAGENTA),
            ControlMode.PAUSED: ("● Paused", GOLD),
            ControlMode.STOPPED: ("● Stopped", DANGER),
        }
        mtxt, mcol = mode_map.get(snap.control_mode, ("● Human control", MAGENTA))
        self.lbl_mode.config(text=f"{mtxt}   [{snap.game_state.value}]", fg=mcol)
        self.lbl_vitals.config(
            text=f"HP: {snap.hp_pct:.0f}% | Res: {snap.resource_pct:.0f}% | Mobs: {snap.enemies_count} | {snap.fps:.1f} FPS"
        )

        active_set = {k.lower() for k in snap.active_keys}
        if snap.last_action:
            if snap.last_action.key:
                active_set.add(snap.last_action.key.lower())
            for ck in snap.last_action.combo_keys:
                active_set.add(ck.lower())
        for key_id, widget in self._key_widgets.items():
            if key_id in active_set:
                widget.config(bg=CYAN, fg=BG_DARK)
            else:
                widget.config(bg=BG_PAD, fg=TEXT_MUTED)

        # Redraw Mouse Pad & L/R Buttons
        c = self.mouse_canvas
        c.delete("all")
        pad_w, pad_h = 228, 128
        c.create_rectangle(2, 4, 2 + pad_w, 4 + pad_h, fill=BG_PAD, outline=BORDER)
        if snap.mouse_trail:
            pts: List[int] = []
            for tx, ty in snap.mouse_trail:
                px = int(6 + (tx / max(1, snap.screen_width)) * (pad_w - 8))
                py = int(8 + (ty / max(1, snap.screen_height)) * (pad_h - 8))
                pts.extend([px, py])
            if len(pts) >= 4:
                c.create_line(*pts, fill=CYAN, width=2, smooth=True)
            c.create_oval(pts[-2] - 4, pts[-1] - 4, pts[-2] + 4, pts[-1] + 4, fill=CYAN, outline="")
        c.create_text(pad_w - 4, pad_h - 6, text=f"{snap.mouse_x}, {snap.mouse_y}", fill=TEXT_MAIN, anchor="se", font=("Consolas", 8))

        mx = pad_w + 18
        l_on = snap.left_down or (snap.last_action and snap.last_action.button == "left")
        r_on = snap.right_down or (snap.last_action and snap.last_action.button == "right")
        c.create_oval(mx, 4, mx + 98, 132, fill=BG_PAD, outline=BORDER, width=2)
        c.create_rectangle(mx + 6, 12, mx + 48, 66, fill=CYAN if l_on else BG_CARD, outline=BORDER)
        c.create_rectangle(mx + 50, 12, mx + 92, 66, fill=CYAN if r_on else BG_CARD, outline=BORDER)
        c.create_text(mx + 27, 39, text="L", fill=BG_DARK if l_on else TEXT_MAIN, font=("Segoe UI", 10, "bold"))
        c.create_text(mx + 71, 39, text="R", fill=BG_DARK if r_on else TEXT_MAIN, font=("Segoe UI", 10, "bold"))

        if snap.last_action:
            self.lbl_action.config(text=f"Action: {snap.last_action.action} ({snap.last_action.decision_source})")
            self.lbl_reason.config(text=snap.last_action.reason[:120])

        try:
            self.root.update_idletasks()
            self.root.update()
        except Exception:
            self._closed = True

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            try:
                self.root.destroy()
            except Exception:
                pass
