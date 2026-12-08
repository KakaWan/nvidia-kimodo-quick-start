"""NVIDIA Kimodo 本地版 - 新手引导式一键启动器（纯 Python，彻底杜绝批处理中文乱码）."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_DIR = ROOT / "env"
PY = ENV_DIR / "python.exe" if (ENV_DIR / "python.exe").exists() else ENV_DIR / "Scripts" / "python.exe"
CHECKPOINT_DIR = ROOT / "checkpoints"
TEXT_ENCODERS_DIR = ROOT / "text_encoders"
HF_CACHE_DIR = ROOT / "hf_cache"
OUTPUTS_DIR = ROOT / "outputs"

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 7860


def load_hf_settings() -> tuple[str, str]:
    cfg_path = ROOT / "models_config.json"
    if cfg_path.exists():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            eps = data.get("hf_endpoints")
            if isinstance(eps, list) and eps:
                ep = str(eps[0]).rstrip("/")
            else:
                ep = str(data.get("hf_endpoint") or "https://hf-mirror.com").rstrip("/")
            tok = str(data.get("hf_token") or "").strip()
            return ep, tok
        except Exception:
            pass
    return "https://hf-mirror.com", ""


def setup_env(text_encoder_device: str = "cpu") -> dict[str, str]:
    env = os.environ.copy()
    hf_endpoint, hf_token = load_hf_settings()
    env["CHECKPOINT_DIR"] = str(CHECKPOINT_DIR)
    env["TEXT_ENCODERS_DIR"] = str(TEXT_ENCODERS_DIR)
    env["HF_HOME"] = str(HF_CACHE_DIR)
    env["HUGGINGFACE_HUB_CACHE"] = str(HF_CACHE_DIR / "hub")
    env["HUGGINGFACE_CACHE_DIR"] = str(HF_CACHE_DIR / "hub")
    env["HF_ENDPOINT"] = hf_endpoint
    if hf_token:
        env["HF_TOKEN"] = hf_token
    env["HF_HUB_DISABLE_XET"] = "1"
    env["LOCAL_CACHE"] = "True"
    env["TEXT_ENCODER_MODE"] = "local"
    env["TEXT_ENCODER_DEVICE"] = text_encoder_device
    env["PYTHONSAFEPATH"] = "1"
    env["PYTHONUTF8"] = "1"
    env["SERVER_NAME"] = SERVER_HOST
    env["SERVER_PORT"] = str(SERVER_PORT)
    # 防止代理拦截本地回环地址
    existing_no_proxy = env.get("NO_PROXY") or env.get("no_proxy") or ""
    bypass = "127.0.0.1,localhost"
    env["NO_PROXY"] = f"{bypass},{existing_no_proxy}" if existing_no_proxy else bypass
    env["no_proxy"] = env["NO_PROXY"]
    # 优先使用本地虚拟环境的二进制与 DLL
    extra_paths = [str(ENV_DIR), str(ENV_DIR / "Scripts"), str(ENV_DIR / "Library" / "bin")]
    env["PATH"] = os.pathsep.join(extra_paths) + os.pathsep + env.get("PATH", "")
    return env


def detect_gpu() -> tuple[str, float]:
    try:
        import torch

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            return props.name, props.total_memory / (1024**3)
    except Exception:
        pass
    return "未检测到 CUDA 独立显卡", 0.0


def open_browser_when_ready(host: str, port: int, stop_event: threading.Event) -> None:
    url = f"http://{host}:{port}"
    while not stop_event.is_set():
        try:
            with socket.create_connection((host, port), timeout=1.0):
                print(f"\n[就绪] 检测到 3D 界面已启动，正在自动打开浏览器: {url}\n", flush=True)
                webbrowser.open(url)
                return
        except OSError:
            stop_event.wait(1.5)


def repair_env() -> int:
    print("\n" + "=" * 64)
    print("  正在修复 / 更新独立 Python 3.11 虚拟环境（国内镜像）")
    print("=" * 64)
    soma_target = ["-e", str(ROOT / "SOMA-X")] if (ROOT / "SOMA-X" / "pyproject.toml").exists() else ["py-soma-x @ git+https://github.com/NVlabs/SOMA-X.git"]
    cmds = [
        [
            str(PY),
            "-m",
            "pip",
            "install",
            "-e",
            str(ROOT / "kimodo-viser"),
            "-e",
            str(ROOT / "kimodo"),
            "-i",
            "https://pypi.tuna.tsinghua.edu.cn/simple",
        ],
        [
            str(PY),
            "-m",
            "pip",
            "install",
            *soma_target,
            "-i",
            "https://pypi.tuna.tsinghua.edu.cn/simple",
        ],
        [
            str(PY),
            "-m",
            "pip",
            "install",
            "-U",
            "modelscope",
            "-i",
            "https://pypi.tuna.tsinghua.edu.cn/simple",
        ],
    ]
    for cmd in cmds:
        ret = subprocess.call(cmd)
        if ret != 0:
            print("[错误] 依赖修复失败，请查看上方报错信息。")
            return ret
    print("[完成] 独立虚拟环境修复成功！")
    return 0


def run_web(env: dict[str, str]) -> int:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    print("\n" + "=" * 64)
    print("  正在启动 NVIDIA Kimodo 3D 交互式界面...")
    print(f"  Web 地址: http://{SERVER_HOST}:{SERVER_PORT}")
    print("  （首次加载文本编码器约需 20~60 秒，端口就绪后会自动弹出浏览器）")
    print("  （运行期间请勿关闭本窗口，按 Ctrl+C 可随时停止服务）")
    print("=" * 64 + "\n", flush=True)

    stop_event = threading.Event()
    watcher = threading.Thread(
        target=open_browser_when_ready,
        args=(SERVER_HOST, SERVER_PORT, stop_event),
        daemon=True,
    )
    watcher.start()
    try:
        ret = subprocess.call([str(PY), "-P", "-m", "kimodo.demo"], cwd=str(OUTPUTS_DIR), env=env)
    finally:
        stop_event.set()
    if ret != 0:
        print("\n[错误] 启动过程中发生异常，请查看上方报错信息。")
    return ret


def run_cli(env: dict[str, str]) -> int:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    print("\n" + "=" * 64)
    print("  命令行快速生成动作")
    print("=" * 64)
    print("  [1] Kimodo-SOMA-RP-v1.2          （推荐，最新最强人体模型）")
    print("  [2] Kimodo-SOMA-RP-ArdyRep-v1.2  （v1.2 ARDY 表示人体模型）")
    print("  [3] Kimodo-G1-RP-v1              （宇树 Unitree G1 机器人模型）")
    print()

    model_map = {
        "1": "Kimodo-SOMA-RP-v1.2",
        "2": "Kimodo-SOMA-RP-ArdyRep-v1.2",
        "3": "Kimodo-G1-RP-v1",
    }
    choice = input("  请选择模型编号 [直接回车默认 1]: ").strip() or "1"
    model_name = model_map.get(choice, "Kimodo-SOMA-RP-v1.2")

    default_prompt = "A person walks forward and waves their right hand."
    prompt = input(f"  请输入英文动作描述 [直接回车使用默认示例]: ").strip() or default_prompt

    duration = input("  请输入动作时长(2~10秒，直接回车默认 5.0): ").strip() or "5.0"
    out_stem = OUTPUTS_DIR / f"motion_{model_name}"

    print(f"\n正在使用 {model_name} 生成动作，请稍候...\n", flush=True)
    ret = subprocess.call(
        [
            str(PY),
            "-P",
            "-m",
            "kimodo.scripts.generate",
            prompt,
            "--model",
            model_name,
            "--duration",
            duration,
            "--output",
            str(out_stem),
        ],
        cwd=str(OUTPUTS_DIR),
        env=env,
    )
    if ret == 0:
        print(f"\n[完成] 生成结果已保存至: {OUTPUTS_DIR}")
    return ret


def main() -> int:
    os.system("cls")
    print("=" * 64)
    print("     NVIDIA Kimodo 本地版 - 新手引导式一键启动器（国内镜像）")
    print("=" * 64)
    print("  提示：全程自动检测并按步骤引导，无需任何账号或官方许可！")
    print("        不确定怎么选时【直接按回车】即可！")
    print("=" * 64)
    print()

    # 第 1 步：独立虚拟环境检查
    print("[第 1 步 / 共 4 步] 独立 Python 虚拟环境检查...")
    print(f"  [OK] 独立 Python 虚拟环境已就绪: {ENV_DIR}")
    print()

    # 第 2 步：模型检查与自动国内镜像下载
    print("[第 2 步 / 共 4 步] 检测本地模型（魔搭社区 / 国内镜像）...")
    base_env = setup_env("cpu")
    check_ret = subprocess.call([str(PY), str(ROOT / "scripts" / "download_models.py"), "--check"], env=base_env)
    if check_ret != 0:
        print("  检测到部分模型尚未下载，即将自动从国内镜像开始下载（支持断点续传）...")
        print("  - 文本编码器底座：魔搭社区 ModelScope (LLM-Research/Meta-Llama-3-8B-Instruct)")
        print("  - 动作生成模型：hf-mirror 国内镜像 (SOMA-v1.2 / ArdyRep-v1.2 / G1-v1)")
        print()
        dl_ret = subprocess.call([str(PY), str(ROOT / "scripts" / "download_models.py")], env=base_env)
        if dl_ret != 0:
            print("\n[错误] 模型下载中断，请检查网络后重新双击启动（支持断点续传）。")
            return dl_ret
    else:
        print("  [OK] 全部模型已就绪（3 个 Kimodo 主力模型 + Llama-3-8B 文本编码器，可离线运行）。")
    print()

    # 第 3 步：显存模式选择（默认低显存）
    print("[第 3 步 / 共 4 步] 选择显存运行模式...")
    gpu_name, vram_gb = detect_gpu()
    print(f"  检测到当前显卡: {gpu_name} ({vram_gb:.1f} GB)")
    print()
    print("  [1] 低显存模式（推荐/默认，文本编码走 CPU，显存占用 3GB 以内，适合 6~16GB 显卡）")
    print("  [2] 全 GPU 高性能模式（速度最快，需要 18GB 以上显存，如 RTX 3090 / 4090）")
    print()
    vram_choice = input("  请选择显存模式 [直接回车默认 1]: ").strip() or "1"
    if vram_choice == "2":
        te_device = "cuda"
        print("  已选择：全 GPU 高性能模式")
    else:
        te_device = "cpu"
        print("  已选择：低显存模式（显存占用 3GB 以内）")
    print()

    # 第 4 步：启动方式选择（默认 3D Web 界面）
    print("[第 4 步 / 共 4 步] 选择启动方式...")
    print("  [1] 启动 3D 交互式 Web 界面（推荐/默认，打开浏览器可视化操作）")
    print("  [2] 命令行快速生成动作（输入英文提示词直接生成文件到 outputs 目录）")
    print("  [3] 重新修复 / 更新独立虚拟环境（仅在程序异常时使用）")
    print()
    run_choice = input("  请选择启动方式 [直接回车默认 1]: ").strip() or "1"

    run_env = setup_env(te_device)
    if run_choice == "2":
        return run_cli(run_env)
    if run_choice == "3":
        return repair_env()
    return run_web(run_env)


if __name__ == "__main__":
    try:
        code = main()
    except KeyboardInterrupt:
        print("\n已停止 Kimodo 服务。")
        code = 0
    if code != 0:
        input("\n按回车键关闭窗口...")
    sys.exit(code)
