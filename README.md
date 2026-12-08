# NVIDIA Kimodo Quick Start

**English** | [中文](README_zh.md)

Windows local deployment package for [NVIDIA Kimodo](https://github.com/nv-tlabs/kimodo). Bundles environment setup, multi-mirror model downloading, low-VRAM support, and a bilingual Web UI into a single launcher script.

## Synced Upstream Versions

| Component | Repository | Synced Version / Commit | Date |
| :--- | :--- | :--- | :--- |
| Kimodo | [nv-tlabs/kimodo](https://github.com/nv-tlabs/kimodo) | `v1.0.0` (`e1c219c`, v1.2 models) | 2026-10-15 |
| Kimodo-Viser | [nv-tlabs/kimodo-viser](https://github.com/nv-tlabs/kimodo-viser) | `v1.0.16` (`7c82ad8`) | 2026-07-06 |
| SOMA-X | [NVlabs/SOMA-X](https://github.com/NVlabs/SOMA-X) | `v0.3.6` (`01ab5b5`) | 2026-11-06 |

Default models configured in `models_config.json`: `Kimodo-SOMA-RP-v1.2`, `Kimodo-SOMA-RP-ArdyRep-v1.2`, `Kimodo-G1-RP-v1`, and `Meta-Llama-3-8B-Instruct` (text encoder).

## Changes from Upstream

- **Isolated virtual environment (no Python required)**: Creates a self-contained Python 3.11 environment in `./env` (uses Conda or local Python 3.10–3.12 if present, otherwise auto-bootstraps portable `uv` + Python 3.11 inside `./.tools` without touching your system).
- **Multi-mirror download with fallback**: Model sources are defined in `models_config.json`. Tries mirrors first (ModelScope / `hf-mirror.com`) and falls back to official Hugging Face endpoints automatically; prompts you to set `hf_token` if a gated repo returns `401/403`.
- **Low-VRAM mode option**: Defaults to running the Llama-3 text encoder on CPU (`< 3 GB` VRAM, usable on 8 GB GPUs). Cards with `>= 18 GB` VRAM can switch to full GPU mode during startup.
- **Prebuilt Viser frontend**: Ships with the compiled `kimodo-viser` web build (no Node.js required) and fixes the Windows `npm.cmd` autobuild issue.
- **Bilingual Web UI**: Adds Chinese localization and a live `Switch to English / 切换为中文` toggle button at the top of the control panel.

## Usage

Requirements: Windows 10/11, NVIDIA GPU (6 GB+ VRAM), ~25 GB free disk space (Python/Conda optional; auto-bootstrapped if missing).

1. Download or clone this repository.
2. Double-click `StartServer.bat` and follow the 4-step prompt:
   - Step 1: Creates `./env` and installs dependencies (skips the optional C++ `MotionCorrection` extension automatically if no C++ compiler is found).
   - Step 2: Downloads configured models (resumable; existing models are skipped).
   - Step 3: Choose VRAM mode (press Enter for Low-VRAM mode).
   - Step 4: Launch the 3D Web UI or CLI generator (press Enter for Web UI).
3. Your browser opens `http://127.0.0.1:7860` automatically once the server is ready (initial text-encoder load takes ~20–60s; full camera, timeline, and constraint controls are documented in the built-in **Instructions** tab).

Example prompts (English prompts recommended):
- `A person walks forward and waves their right hand.`
- `A person jumps up happily and raises both hands in celebration.`
- `A person jogs forward, stops, and bends down to tie their shoes.`
- `A person turns to the left and performs a high kick with the right leg.`

## Download Configuration (`models_config.json`)

```json
{
  "hf_endpoints": [
    "https://hf-mirror.com",
    "https://huggingface.co"
  ],
  "hf_token": "",
  "download_threads": 12,
  "llama_text_encoder": {
    "local_dir": "Meta-Llama-3-8B-Instruct",
    "ignore_patterns": ["original/*", "*.pth"],
    "sources": [
      { "type": "modelscope", "repo_id": "LLM-Research/Meta-Llama-3-8B-Instruct" },
      { "type": "huggingface", "repo_id": "meta-llama/Meta-Llama-3-8B-Instruct" }
    ]
  },
  "kimodo_models": [
    { "repo_id": "nvidia/Kimodo-SOMA-RP-v1.2", "folder_name": "Kimodo-SOMA-RP-v1.2", "enabled": true },
    { "repo_id": "nvidia/Kimodo-SOMA-RP-ArdyRep-v1.2", "folder_name": "Kimodo-SOMA-RP-ArdyRep-v1.2", "enabled": true },
    { "repo_id": "nvidia/Kimodo-G1-RP-v1", "folder_name": "Kimodo-G1-RP-v1", "enabled": true }
  ]
}
```

- `hf_endpoints` and `sources` are tried in order; reorder or edit them as needed.
- If a gated repo returns `401/403`, paste your Hugging Face Read Token into `hf_token` and re-run the launcher.
- Set `"enabled": false` on any model you don't want to download.

## License

Source code follows upstream licenses (Apache-2.0 for Kimodo). Model weights are governed by the NVIDIA Open Model License and Meta Llama 3 Community License.
