"""Run AutoGame with graceful termination. Chạy AutoGame và lưu bài học khi dừng."""
import signal
import sys

from .core_loader import load_macos_profile
from .macos_runner import MacOSGameAgentRunner


def main() -> None:
    """Stop through the runner's normal finalization. Dừng qua luồng lưu bình thường."""
    runner = MacOSGameAgentRunner(load_macos_profile("poe2_click_to_move"), mode="live",
                                  enable_backend=False, max_duration_minutes=float(sys.argv[1]))
    signal.signal(signal.SIGTERM, lambda *_: runner.request_stop())
    signal.signal(signal.SIGINT, lambda *_: runner.request_stop())
    runner.run_live(start_active=True)


if __name__ == "__main__":
    main()
