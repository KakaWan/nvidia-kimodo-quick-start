"""Download NVIDIA Kimodo models & Llama-3-8B text encoder using models_config.json.

Features:
- Multi-mirror automatic fallback: tries endpoints/sources in order (mirrors first, then official).
- Optional hf_token in models_config.json: if an endpoint returns 401/403 (gated repo),
  prompts the user to fill "hf_token" in models_config.json.
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

import requests
from huggingface_hub import HfApi, snapshot_download

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "models_config.json"
CHECKPOINT_DIR = ROOT / "checkpoints"
HF_CACHE_DIR = ROOT / "hf_cache"
TEXT_ENCODERS_DIR = ROOT / "text_encoders"

DEFAULT_CONFIG = {
    "hf_endpoints": ["https://hf-mirror.com", "https://huggingface.co"],
    "hf_token": "",
    "download_threads": 12,
    "llama_text_encoder": {
        "local_dir": "Meta-Llama-3-8B-Instruct",
        "ignore_patterns": ["original/*", "*.pth"],
        "sources": [
            {"type": "modelscope", "repo_id": "LLM-Research/Meta-Llama-3-8B-Instruct"},
            {"type": "huggingface", "repo_id": "meta-llama/Meta-Llama-3-8B-Instruct"},
        ],
    },
    "kimodo_models": [
        {"repo_id": "nvidia/Kimodo-SOMA-RP-v1.2", "folder_name": "Kimodo-SOMA-RP-v1.2", "enabled": True},
        {"repo_id": "nvidia/Kimodo-SOMA-RP-ArdyRep-v1.2", "folder_name": "Kimodo-SOMA-RP-ArdyRep-v1.2", "enabled": True},
        {"repo_id": "nvidia/Kimodo-G1-RP-v1", "folder_name": "Kimodo-G1-RP-v1", "enabled": True},
    ],
    "text_encoder_adapters": [
        {"repo_id": "McGill-NLP/LLM2Vec-Meta-Llama-3-8B-Instruct-mntp"},
        {"repo_id": "McGill-NLP/LLM2Vec-Meta-Llama-3-8B-Instruct-mntp-supervised"},
    ],
}

CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB per range request


def load_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return DEFAULT_CONFIG


def get_hf_endpoints(cfg: dict) -> list[str]:
    eps = cfg.get("hf_endpoints")
    if isinstance(eps, list) and eps:
        return [str(e).rstrip("/") for e in eps if str(e).strip()]
    single = cfg.get("hf_endpoint")
    if single:
        return [str(single).rstrip("/"), "https://huggingface.co"]
    return ["https://hf-mirror.com", "https://huggingface.co"]


def get_hf_token(cfg: dict) -> str | None:
    tok = (cfg.get("hf_token") or os.environ.get("HF_TOKEN") or "").strip()
    return tok or None


def is_auth_error(err: Exception) -> bool:
    msg = str(err).lower()
    return any(k in msg for k in ("401", "403", "gated", "unauthorized", "forbidden", "access to model"))


def print_token_hint(repo_id: str) -> None:
    print("\n" + "!" * 64, flush=True)
    print(f"[需要 Token 授权] 仓库 {repo_id} 返回 401/403 权限拒绝。", flush=True)
    print(f"请打开配置文件：{CONFIG_PATH}", flush=True)
    print('将你的 Hugging Face Read Token 填入 "hf_token": "hf_你的令牌" 后保存，', flush=True)
    print("然后重新双击启动脚本即可自动继续下载。", flush=True)
    print("!" * 64 + "\n", flush=True)


def get_llama_dir(cfg: dict) -> Path:
    local_dir_name = cfg.get("llama_text_encoder", {}).get("local_dir", "Meta-Llama-3-8B-Instruct")
    return TEXT_ENCODERS_DIR / local_dir_name


def get_enabled_kimodo_models(cfg: dict) -> list[tuple[str, str]]:
    models = []
    for item in cfg.get("kimodo_models", []):
        if item.get("enabled", True):
            models.append((item["repo_id"], item["folder_name"]))
    return models


def get_adapter_repos(cfg: dict) -> list[str]:
    result = []
    for item in cfg.get("text_encoder_adapters", []):
        result.append(item["repo_id"] if isinstance(item, dict) else str(item))
    return result


def download_file_parallel(
    url: str,
    dest: Path,
    expected_size: int | None = None,
    num_threads: int = 12,
    token: str | None = None,
) -> None:
    """Download a large file using parallel HTTP Range requests with retries."""
    if dest.exists() and expected_size and dest.stat().st_size == expected_size:
        print(f"  [Skip] {dest.name} 已存在且完整 ({expected_size / 1e6:.1f} MB)", flush=True)
        return

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    auth_headers = {"Authorization": f"Bearer {token}"} if token else {}

    session = requests.Session()
    head = session.head(url, headers=auth_headers, allow_redirects=True, timeout=30)
    head.raise_for_status()
    final_url = head.url
    total_size = int(head.headers.get("Content-Length", expected_size or 0))
    accept_ranges = head.headers.get("Accept-Ranges", "").lower() == "bytes"

    if total_size <= 0 or not accept_ranges or total_size < CHUNK_SIZE * 2:
        with session.get(final_url, headers=auth_headers, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(tmp_path, "wb") as f:
                for block in r.iter_content(chunk_size=1024 * 1024):
                    if block:
                        f.write(block)
        tmp_path.replace(dest)
        return

    with open(tmp_path, "wb") as f:
        f.truncate(total_size)

    ranges: list[tuple[int, int]] = []
    for start in range(0, total_size, CHUNK_SIZE):
        end = min(start + CHUNK_SIZE - 1, total_size - 1)
        ranges.append((start, end))

    lock = threading.Lock()
    downloaded = [0]
    t0 = time.time()
    last_print = [0.0]

    def fetch_chunk(byte_range: tuple[int, int]) -> None:
        start, end = byte_range
        expected_len = end - start + 1
        for attempt in range(1, 5):
            try:
                headers = {"Range": f"bytes={start}-{end}", **auth_headers}
                target_url = final_url if attempt <= 2 else url
                with requests.get(target_url, headers=headers, stream=True, timeout=60, allow_redirects=True) as r:
                    r.raise_for_status()
                    data = bytearray()
                    for block in r.iter_content(chunk_size=256 * 1024):
                        if block:
                            data.extend(block)
                if len(data) != expected_len:
                    raise IOError(f"Short read: got {len(data)}, expected {expected_len}")
                with lock:
                    with open(tmp_path, "r+b") as f:
                        f.seek(start)
                        f.write(data)
                    downloaded[0] += expected_len
                    now = time.time()
                    if now - last_print[0] >= 3.0 or downloaded[0] >= total_size:
                        pct = downloaded[0] * 100.0 / total_size
                        speed = downloaded[0] / max(now - t0, 0.1) / (1024 * 1024)
                        print(
                            f"  {dest.name}: {downloaded[0] / 1e6:.1f}/{total_size / 1e6:.1f} MB "
                            f"({pct:.1f}%) @ {speed:.2f} MB/s",
                            flush=True,
                        )
                        last_print[0] = now
                return
            except Exception as e:
                if attempt == 4:
                    raise RuntimeError(f"Failed chunk {start}-{end} after 4 attempts: {e}") from e
                time.sleep(attempt * 1.5)

    with concurrent.futures.ThreadPoolExecutor(max_workers=num_threads) as ex:
        list(ex.map(fetch_chunk, ranges))

    tmp_path.replace(dest)
    elapsed = time.time() - t0
    print(f"  [Done] {dest.name} ({total_size / 1e6:.1f} MB in {elapsed:.1f}s)", flush=True)


def is_llama_ready(cfg: dict) -> bool:
    llama_dir = get_llama_dir(cfg)
    if not (llama_dir / "config.json").exists():
        return False
    shards = list(llama_dir.glob("model-*.safetensors"))
    return len(shards) >= 4


def sync_text_encoder_paths(cfg: dict) -> None:
    """Ensure LLM2Vec adapters are in text_encoders/ and point base_model_name_or_path to local Llama-3."""
    llama_path_str = str(get_llama_dir(cfg).resolve())
    for repo_id in get_adapter_repos(cfg):
        dest_dir = TEXT_ENCODERS_DIR / repo_id
        if not (dest_dir / "adapter_config.json").exists():
            cache_repo = HF_CACHE_DIR / "hub" / f"models--{repo_id.replace('/', '--')}" / "snapshots"
            if cache_repo.exists():
                snaps = [p for p in cache_repo.iterdir() if p.is_dir()]
                if snaps:
                    dest_dir.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(snaps[0], dest_dir, dirs_exist_ok=True)

        adapter_cfg = dest_dir / "adapter_config.json"
        if adapter_cfg.exists():
            data = json.loads(adapter_cfg.read_text(encoding="utf-8"))
            if data.get("base_model_name_or_path") != llama_path_str:
                data["base_model_name_or_path"] = llama_path_str
                adapter_cfg.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def download_hf_repo_with_fallback(
    repo_id: str,
    target_dir: Path,
    endpoints: list[str],
    token: str | None,
    num_threads: int,
    parallel_large_files: bool = True,
    ignore_patterns: list[str] | None = None,
) -> None:
    """Try each HF endpoint in order (mirrors first, then official) until download succeeds."""
    last_err: Exception | None = None
    saw_auth_err = False

    for idx, ep in enumerate(endpoints, 1):
        print(f"  [源 {idx}/{len(endpoints)}] 尝试 {ep}/{repo_id} ...", flush=True)
        try:
            os.environ["HF_ENDPOINT"] = ep
            if parallel_large_files:
                base_ignore = list(ignore_patterns or []) + ["*.safetensors", "*.bin", "*.pt", "*.ckpt"]
                snapshot_download(
                    repo_id=repo_id,
                    local_dir=str(target_dir),
                    ignore_patterns=base_ignore,
                    endpoint=ep,
                    token=token,
                )
                api = HfApi(endpoint=ep, token=token)
                info = api.model_info(repo_id, files_metadata=True)
                for sib in info.siblings:
                    if sib.rfilename.endswith((".safetensors", ".bin", ".pt", ".ckpt")):
                        if ignore_patterns and any(
                            Path(sib.rfilename).match(pat) for pat in ignore_patterns
                        ):
                            continue
                        file_url = f"{ep}/{repo_id}/resolve/main/{sib.rfilename}"
                        download_file_parallel(
                            file_url,
                            target_dir / sib.rfilename,
                            expected_size=sib.size,
                            num_threads=num_threads,
                            token=token,
                        )
            else:
                snapshot_download(
                    repo_id=repo_id,
                    local_dir=str(target_dir),
                    ignore_patterns=ignore_patterns,
                    endpoint=ep,
                    token=token,
                )
            return
        except Exception as e:
            last_err = e
            if is_auth_error(e):
                saw_auth_err = True
            print(f"  [切换] {ep} 下载失败 ({type(e).__name__}: {e})，尝试下一个源...", flush=True)

    if saw_auth_err:
        print_token_hint(repo_id)
    raise RuntimeError(f"所有镜像与官方源均下载失败 ({repo_id}): {last_err}")


def download_llama(cfg: dict, endpoints: list[str], token: str | None, num_threads: int) -> None:
    llama_cfg = cfg.get("llama_text_encoder", {})
    llama_dir = get_llama_dir(cfg)
    ignore_patterns = llama_cfg.get("ignore_patterns", ["original/*", "*.pth"])

    if is_llama_ready(cfg):
        print(f"  [OK] 本地已存在文本编码器底座: {llama_dir}", flush=True)
        return

    sources = llama_cfg.get("sources")
    if not sources:
        # Backward compatibility with single source config
        sources = [
            {
                "type": llama_cfg.get("source", "modelscope"),
                "repo_id": llama_cfg.get("repo_id", "LLM-Research/Meta-Llama-3-8B-Instruct"),
            }
        ]

    print("\n" + "=" * 64, flush=True)
    print(f"正在下载文本编码器底座 -> {llama_dir}", flush=True)
    print("（约 16 GB，按 models_config.json 顺序优先镜像、失败自动切换备用源）", flush=True)
    print("=" * 64, flush=True)

    llama_dir.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None
    saw_auth_err = False

    for idx, src in enumerate(sources, 1):
        src_type = str(src.get("type", "modelscope")).lower()
        repo_id = str(src.get("repo_id", ""))
        print(f"\n[底座源 {idx}/{len(sources)}] {src_type}: {repo_id}", flush=True)
        try:
            if src_type == "modelscope":
                from modelscope.hub.snapshot_download import snapshot_download as ms_snapshot_download

                ms_snapshot_download(
                    model_id=repo_id,
                    local_dir=str(llama_dir),
                    ignore_patterns=ignore_patterns,
                )
            else:
                download_hf_repo_with_fallback(
                    repo_id=repo_id,
                    target_dir=llama_dir,
                    endpoints=endpoints,
                    token=token,
                    num_threads=num_threads,
                    parallel_large_files=True,
                    ignore_patterns=ignore_patterns,
                )
            if is_llama_ready(cfg):
                print(f"[OK] 文本编码器底座下载完成 ({repo_id})！", flush=True)
                return
        except Exception as e:
            last_err = e
            if is_auth_error(e):
                saw_auth_err = True
            print(f"  [切换] {src_type}:{repo_id} 失败 ({e})，自动尝试下一个源...", flush=True)

    if saw_auth_err:
        print_token_hint("meta-llama/Meta-Llama-3-8B-Instruct")
    raise RuntimeError(f"所有文本编码器下载源均失败: {last_err}")


def main() -> int:
    cfg = load_config()
    endpoints = get_hf_endpoints(cfg)
    token = get_hf_token(cfg)
    num_threads = int(cfg.get("download_threads", 12))

    os.environ["HF_ENDPOINT"] = endpoints[0]
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    os.environ.setdefault("HF_HOME", str(HF_CACHE_DIR))
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(HF_CACHE_DIR / "hub"))
    if token:
        os.environ["HF_TOKEN"] = token

    if "--sync-only" in sys.argv:
        sync_text_encoder_paths(cfg)
        return 0

    if "--check" in sys.argv:
        sync_text_encoder_paths(cfg)
        kimodo_models = get_enabled_kimodo_models(cfg)
        models_ok = all((CHECKPOINT_DIR / folder / "model.safetensors").exists() for _, folder in kimodo_models)
        adapters_ok = all((TEXT_ENCODERS_DIR / r / "adapter_config.json").exists() for r in get_adapter_repos(cfg))
        return 0 if (models_ok and adapters_ok and is_llama_ready(cfg)) else 1

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    HF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    TEXT_ENCODERS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Kimodo diffusion models (multi-mirror fallback)
    for repo_id, folder_name in get_enabled_kimodo_models(cfg):
        target_dir = CHECKPOINT_DIR / folder_name
        if (target_dir / "model.safetensors").exists() and (target_dir / "config.yaml").exists():
            print(f"[OK] 已存在本地模型: {folder_name}", flush=True)
            continue
        print(f"\n[模型] 正在下载 {repo_id} -> {target_dir}", flush=True)
        download_hf_repo_with_fallback(
            repo_id=repo_id,
            target_dir=target_dir,
            endpoints=endpoints,
            token=token,
            num_threads=num_threads,
            parallel_large_files=True,
        )
        print(f"[OK] {folder_name}", flush=True)

    # 2. LLM2Vec adapters (multi-mirror fallback)
    sync_text_encoder_paths(cfg)
    for repo_id in get_adapter_repos(cfg):
        dest_dir = TEXT_ENCODERS_DIR / repo_id
        if (dest_dir / "adapter_model.safetensors").exists() and (dest_dir / "adapter_config.json").exists():
            print(f"[OK] 已存在文本编码器适配器: {repo_id}", flush=True)
            continue
        print(f"\n[适配器] 正在下载 {repo_id}", flush=True)
        download_hf_repo_with_fallback(
            repo_id=repo_id,
            target_dir=dest_dir,
            endpoints=endpoints,
            token=token,
            num_threads=num_threads,
            parallel_large_files=False,
        )
        print(f"[OK] {repo_id}", flush=True)

    # 3. Meta-Llama-3-8B-Instruct (ModelScope -> HF mirrors -> official)
    download_llama(cfg, endpoints, token, num_threads)

    # 4. Sync local paths
    sync_text_encoder_paths(cfg)
    print("\n全部模型已就绪（离线可用，下载源与 Token 均可在 models_config.json 中配置）！", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
