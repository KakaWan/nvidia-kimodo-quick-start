"""Detect GPU VRAM and print recommended TEXT_ENCODER_DEVICE (cuda or cpu)."""

from __future__ import annotations

import sys


def main() -> int:
    try:
        import torch

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            vram_gb = props.total_memory / (1024**3)
            # Full GPU text encoder + diffusion requires ~17GB VRAM
            if vram_gb >= 18.0:
                print(f"cuda|{props.name}|{vram_gb:.1f}")
            else:
                print(f"cpu|{props.name}|{vram_gb:.1f}")
            return 0
    except Exception:
        pass
    print("cpu|No CUDA GPU|0.0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
