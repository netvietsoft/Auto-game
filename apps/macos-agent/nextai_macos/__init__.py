"""
NextAI AutoPlay — macOS Hybrid 2-Tier AI Game & Desktop Agent (`apps/macos-agent/`).
Trợ lý AI Lai 2 Tầng điều khiển chuột & phím động trên macOS (Apple Silicon M1–M4 & Intel x86_64).

Architecture / Kiến trúc:
- Uses native macOS Quartz CoreGraphics (`CGEvent`) + `screencapture` (Retina 2x -> 1x normalized).
- Shares Tier-1 CV Perception, Cubic Bezier MouseHumanizer, Hybrid Tactical Brain,
  Cyber Neon `Actions` Telemetry UI, and Backend Vision Gateway (`POST /api/v1/agent/decide`).
"""

__version__ = "2.6.0-macos-hybrid"
