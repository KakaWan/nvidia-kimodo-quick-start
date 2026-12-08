# NVIDIA Kimodo Quick Start

[English](README.md) | **中文**

[NVIDIA Kimodo](https://github.com/nv-tlabs/kimodo) 的 Windows 本地部署包。把环境配置、模型多镜像下载、低显存选项和中文 Web 界面打包成单入口脚本，双击即可运行。

## 同步的上游版本

| 组件 | 仓库 | 同步版本 / Commit | 日期 |
| :--- | :--- | :--- | :--- |
| Kimodo | [nv-tlabs/kimodo](https://github.com/nv-tlabs/kimodo) | `v1.0.0` (`e1c219c`，支持 v1.2 模型) | 2026-10-15 |
| Kimodo-Viser | [nv-tlabs/kimodo-viser](https://github.com/nv-tlabs/kimodo-viser) | `v1.0.16` (`7c82ad8`) | 2026-07-06 |
| SOMA-X | [NVlabs/SOMA-X](https://github.com/NVlabs/SOMA-X) | `v0.3.6` (`01ab5b5`) | 2026-11-06 |

默认配置的模型：`Kimodo-SOMA-RP-v1.2`、`Kimodo-SOMA-RP-ArdyRep-v1.2`、`Kimodo-G1-RP-v1` 及 `Meta-Llama-3-8B-Instruct` 文本编码器。

## 相比官方仓库的改动

- **独立虚拟环境（免装 Python）**：会在当前目录 `env/` 下创建隔离的 Python 3.11 环境（优先用本机 Conda 或 Python 3.10–3.12；若本机没装 Python 或版本不兼容，会自动在 `.tools/` 下拉取便携 `uv` + Python 3.11），不改动系统环境。
- **多镜像轮询下载**：模型地址统一放在 `models_config.json`，优先走魔搭社区与 `hf-mirror.com`，失败自动切回官方源；遇到需要权限的仓库会提示填写 `hf_token`。
- **低显存模式选项**：启动时默认把 Llama-3 文本编码器放到 CPU（显存占用 `< 3GB`，8GB 显卡可跑），18GB 以上显存可在启动步骤中选全 GPU 模式。
- **预构建前端**：已包含编译好的 `kimodo-viser` 网页静态文件，不需要本机装 Node.js；修复了 Windows 下 `npm.cmd` 调用问题。
- **界面汉化与切换**：Web 界面已汉化，控制面板顶部有 `Switch to English / 切换为中文` 按钮，可随时无刷新切换。

## 使用方法

前置条件：Windows 10/11、NVIDIA 显卡（6GB+ 显存）、预留约 25GB 磁盘空间（无需提前安装 Python 或 Conda，缺失时会自动下载便携版）。

1. 下载本仓库到本地目录。
2. 双击 `StartServer.bat`，按提示依次确认：
   - 第 1 步：自动创建虚拟环境并安装依赖（无 C++ 编译器时会自动跳过可选的 `MotionCorrection` 扩展）。
   - 第 2 步：自动下载模型（支持断点续传，已存在的模型会跳过）。
   - 第 3 步：选择显存模式（直接回车默认低显存）。
   - 第 4 步：选择启动 3D Web 界面或命令行模式（直接回车启动 Web 界面）。
3. 模型加载完成后会自动打开 `http://127.0.0.1:7860`（首次加载文本编码器约需 20–60 秒；界面内的“使用说明”标签页包含完整的视角、时间轴与约束操作说明）。

示例提示词（模型仅支持英文提示词）：
- `A person walks forward and waves their right hand.`
- `A person jumps up happily and raises both hands in celebration.`
- `A person jogs forward, stops, and bends down to tie their shoes.`
- `A person turns to the left and performs a high kick with the right leg.`

## 修改下载源（`models_config.json`）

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

- `hf_endpoints` 与 `sources` 按顺序尝试，可自行增删或调整优先级。
- 若下载受限仓库触发 `401/403`，把 Hugging Face Read Token 填入 `hf_token` 后重新启动即可。
- 不需要的模型把 `enabled` 改为 `false` 即可跳过。

## 许可说明

代码沿用上游开源协议（Kimodo 为 Apache-2.0），模型权重分别遵循 NVIDIA Open Model License 与 Meta Llama 3 Community License。
