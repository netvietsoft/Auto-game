"""
NextAI Windows Hybrid AI Game Agent Package (TASK-046)
Gói AI Game Agent Lai 2 Tầng cho Windows thuộc nền tảng NextAI AutoPlay Agent.

Architecture / Kiến trúc:
- Tier 1 (Fast Reflex CV Loop): Real-time HUD, enemy, loot & minimap perception on CPU.
- Tier 2 (Tactical Vision-LLM): Calls Backend `/api/v1/agent/decide` or direct Vision API.
- Humanized Actuation: Cubic Bezier mouse paths + Win32 hardware scancode SendInput + Human Takeover.
"""

__version__ = "2.6.0"
__all__ = ["__version__"]
