#!/usr/bin/env python3
"""
Gen Studio Workflow — 多段视频生成 + 拼接工作流
基于 Seedance API，支持首尾帧接力、xfade 拼接、可选压缩

v2 新增:
  - 并行提交：独立段并行生成，chain 段自动串行等待依赖
  - 断点续跑：启动时检查已有 .mp4 文件，跳过已完成段
  - 异步模式：--async 仅提交任务打印 task_id；--resume 恢复并拼接
"""

import os
import sys
import json
import time
import argparse
import subprocess
import threading
import http.server
import tempfile
import shutil
import urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

SCRIPT_DIR = Path(__file__).parent.resolve()
SKILL_DIR = SCRIPT_DIR.parent
ASSETS_DIR = SKILL_DIR / "assets"
BGM_DIR = ASSETS_DIR / "bgm"
SFX_DIR = ASSETS_DIR / "sfx"

# edge-tts 中文声音映射
TTS_VOICES = {
    "yunxi": "zh-CN-YunxiNeural",
    "xiaoyi": "zh-CN-XiaoyiNeural",
    "yunjian": "zh-CN-YunjianNeural",
    "xiaoxuan": "zh-CN-XiaoxuanNeural",
}

VIDEO_API_BASE = "https://ark.cn-beijing.volces.com/api/v3"
DEFAULT_MODEL = "doubao-seedance-1-5-pro-251215"
DEFAULT_IMAGE_MODEL = "doubao-seedream-4-5-251128"
DEFAULT_IMAGE_SIZE = "2560x1440"  # Seedream requires >= 3,686,400 pixels

# H.264 compatible encoding params (飞书/微信 web player 不支持 High profile / yuv444p)
X264_COMPAT = [
    "-c:v",
    "libx264",
    "-crf",
    "18",
    "-preset",
    "fast",
    "-profile:v",
    "baseline",
    "-level",
    "3.1",
    "-pix_fmt",
    "yuv420p",
    "-movflags",
    "+faststart",
]

# ── 状态持久化文件名（异步模式用）──
_STATE_FILE = "workflow_state.json"

# Chinese font path (fallback chain)
_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
]
_FONT_PATH = None
for _f in _FONT_CANDIDATES:
    if os.path.isfile(_f):
        _FONT_PATH = _f
        break
if _FONT_PATH is None:
    # Try fc-list as last resort
    try:
        _r = subprocess.run(
            ["fc-list", ":lang=zh", "-f", "%{file}\n"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        for line in _r.stdout.strip().splitlines():
            if line and os.path.isfile(line):
                _FONT_PATH = line
                break
    except Exception:
        pass


# ── Helpers ──────────────────────────────────────────────────────────────────


def eprint(*args, **kwargs):
    """带时间戳的 stderr 输出"""
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}]", *args, file=sys.stderr, **kwargs)


class StepTimer:
    """统一耗时统计 + 错误处理的上下文管理器。"""

    def __init__(self, step_name):
        self.step_name = step_name
        self.elapsed = 0.0
        self.error = None

    def __enter__(self):
        self._start = time.time()
        eprint(f"⏱️  开始: {self.step_name}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.elapsed = time.time() - self._start
        if exc_type is not None:
            self.error = str(exc_val)
            eprint(f"❌ {self.step_name} 失败 ({self.elapsed:.1f}s): {self.error}")
            return True
        eprint(f"✅ {self.step_name} 完成 ({self.elapsed:.1f}s)")
        return True


def _headers():
    api_key = os.getenv("MODEL_VIDEO_API_KEY") or os.getenv("ARK_API_KEY")
    if not api_key:
        return None
    return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}


def _get_public_ip():
    """Try multiple methods to get a public-facing IP."""
    # 1. Check environment variables
    for var in ("PUBLIC_IP", "HOST_IP", "SERVER_IP"):
        val = os.getenv(var)
        if val and val != "127.0.0.1":
            return val

    # 2. Try /etc/environment
    try:
        env_file = Path("/etc/environment")
        if env_file.exists():
            for line in env_file.read_text().splitlines():
                line = line.strip()
                if line.startswith("PUBLIC_IP=") or line.startswith("HOST_IP="):
                    val = line.split("=", 1)[1].strip().strip('"').strip("'")
                    if val:
                        return val
    except Exception:
        pass

    # 3. Try hostname -I and filter for non-127.x
    try:
        result = subprocess.run(
            ["hostname", "-I"], capture_output=True, text=True, timeout=5
        )
        for ip in result.stdout.strip().split():
            if not ip.startswith("127.") and not ip.startswith("::"):
                return ip
    except Exception:
        pass

    # 4. Fallback to external service
    try:
        resp = urllib.request.urlopen("https://ifconfig.me", timeout=5)
        return resp.read().decode().strip()
    except Exception:
        pass

    return None


QUALITY_PRESETS = {
    "high": {"crf": 18, "preset": "slow"},
    "medium": {"crf": 23, "preset": "medium"},
    "low": {"crf": 28, "preset": "fast"},
}


def _resolve_crf(quality, compress_cfg):
    """
    从 quality preset 或 compress_cfg 解析最终 CRF 值。
    quality preset 优先于 compress_cfg.crf。
    """
    if quality and quality in QUALITY_PRESETS:
        return QUALITY_PRESETS[quality]["crf"]
    if compress_cfg and isinstance(compress_cfg, dict):
        return compress_cfg.get("crf", 28)
    return 28


def _resolve_preset(quality):
    """从 quality preset 获取 ffmpeg preset。"""
    if quality and quality in QUALITY_PRESETS:
        return QUALITY_PRESETS[quality].get("preset", "medium")
    return "medium"


# ── Temp HTTP Server ────────────────────────────────────────────────────────

_temp_server = None
_temp_server_lock = threading.Lock()


def _ensure_temp_server(directory):
    """Start a temp HTTP server if not already running. Return base URL."""
    global _temp_server
    with _temp_server_lock:
        if _temp_server is not None:
            return _temp_server["url"]

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **kw):
                super().__init__(*a, directory=str(directory), **kw)

            def log_message(self, format, *args):
                pass  # suppress logs

        server = http.server.HTTPServer(("0.0.0.0", 0), Handler)
        actual_port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        public_ip = _get_public_ip()
        if public_ip:
            host = public_ip
        else:
            eprint("⚠️  无法获取公网 IP，使用 0.0.0.0（外部 API 可能无法访问）")
            host = "0.0.0.0"

        url = f"http://{host}:{actual_port}"
        _temp_server = {"url": url, "server": server, "thread": thread}
        eprint(f"📡 临时 HTTP 服务: {url}  (目录: {directory})")
        return url


def _file_url(local_path):
    """Expose a local file via the temp HTTP server, return URL."""
    directory = Path(local_path).parent
    filename = Path(local_path).name
    base = _ensure_temp_server(directory)
    return f"{base}/{filename}"


# ── Frame Extraction ────────────────────────────────────────────────────────


def extract_last_frame(video_path, output_path):
    """Extract the last ~0.5s frame from a video."""
    result = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-sseof",
            "-0.5",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(output_path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        eprint(f"⚠️  提取尾帧失败: {result.stderr[-200:]}")
        return False
    return True


def get_video_duration(video_path):
    """Get video duration in seconds via ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ],
        capture_output=True,
        text=True,
    )
    try:
        return float(result.stdout.strip())
    except (ValueError, TypeError):
        eprint(f"⚠️  无法获取视频时长: {video_path}")
        return 5.0  # fallback


# ── Seedance API ────────────────────────────────────────────────────────────


def create_video_task(
    prompt,
    model=DEFAULT_MODEL,
    duration=5,
    ratio="16:9",
    resolution="720p",
    first_frame=None,
    last_frame=None,
    ref_images=None,
    generate_audio=True,
    no_watermark=False,
    seed=None,
):
    headers = _headers()
    if not headers:
        return {"ok": False, "error": "需要 MODEL_VIDEO_API_KEY 或 ARK_API_KEY"}

    url = f"{VIDEO_API_BASE}/contents/generations/tasks"
    content = [{"type": "text", "text": prompt}]

    if first_frame:
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": first_frame},
                "role": "first_frame",
            }
        )
    if last_frame:
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": last_frame},
                "role": "last_frame",
            }
        )
    if ref_images:
        for img in ref_images:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": img},
                }
            )

    data = {
        "model": model,
        "content": content,
        "duration": duration,
        "ratio": ratio,
        "resolution": resolution,
        "generate_audio": generate_audio,
    }
    if no_watermark:
        data["watermark"] = False
    if seed is not None:
        data["seed"] = seed

    try:
        resp = requests.post(url, headers=headers, json=data, timeout=60)
        return resp.json()
    except Exception as e:
        return {"ok": False, "error": f"API 请求失败: {e}"}


def query_task(task_id):
    headers = _headers()
    if not headers:
        return {"ok": False, "error": "需要 API Key"}
    try:
        resp = requests.get(
            f"{VIDEO_API_BASE}/contents/generations/tasks/{task_id}",
            headers=headers,
            timeout=30,
        )
        return resp.json()
    except Exception as e:
        return {"ok": False, "error": f"查询失败: {e}"}


def wait_task(task_id, timeout=1200, label=""):
    """轮询等待任务完成，返回最终结果。"""
    start = time.time()
    while time.time() - start < timeout:
        result = query_task(task_id)
        status = result.get("status", "unknown")
        elapsed = int(time.time() - start)
        eprint(f"  ⏳ [{label}] {elapsed}s — 状态: {status}")
        if status == "succeeded":
            return result
        elif status == "failed":
            eprint(
                f"  ❌ [{label}] 失败: {json.dumps(result, ensure_ascii=False)[:300]}"
            )
            return result
        time.sleep(5)
    eprint(f"  ⏰ [{label}] 轮询超时 ({timeout}s)")
    return {"status": "timeout", "task_id": task_id}


def extract_video_url(result):
    """Extract video URL from API response."""
    content = result.get("content", {})
    if isinstance(content, dict):
        url = content.get("video_url") or content.get("url")
        if url:
            return url
    elif isinstance(content, list):
        for item in content:
            if item.get("type") == "video_url":
                url = item.get("video_url") or item.get("url")
                if url:
                    return url
    # Fallback: search for .mp4 URL in response
    text = json.dumps(result)
    import re

    match = re.search(r'https?://[^\s"\'\\]+\.(?:mp4|mov)', text)
    if match:
        return match.group(0)
    return None


def download_video(url, output_path):
    """下载视频到本地。"""
    try:
        urllib.request.urlretrieve(url, str(output_path))
        return True
    except Exception as e:
        eprint(f"  ❌ 下载失败: {e}")
        return False


# ── 分镜图生成 (Seedream) ───────────────────────────────────────────────────


def generate_storyboard_image(
    prompt, width=1344, height=768, output_path=None, model=None, label=""
):
    """
    调用 Seedream API 生成分镜图，返回云端 URL + 本地路径。

    参数:
        prompt: 图像描述
        width/height: 图片尺寸
        output_path: 本地保存路径（可选）
        model: 模型名（默认从环境变量读取）
        label: 日志标签

    返回:
        {"ok": True, "url": "https://...", "local_path": "..."}
        或 {"ok": False, "error": "..."}
    """
    try:
        from volcenginesdkarkruntime import Ark
    except ImportError:
        return {
            "ok": False,
            "error": "缺少 volcenginesdkarkruntime，请运行: pip install volcenginesdkarkruntime",
        }

    api_key = os.getenv("MODEL_IMAGE_API_KEY") or os.getenv("ARK_API_KEY")
    if not api_key:
        return {
            "ok": False,
            "error": "需要 MODEL_IMAGE_API_KEY 或 ARK_API_KEY 环境变量",
        }

    model = model or os.getenv("MODEL_IMAGE_NAME", DEFAULT_IMAGE_MODEL)
    client = Ark(api_key=api_key)

    eprint(f"🖼️  [{label}] 生成中... (model={model}, {width}x{height})")

    try:
        kwargs = {"model": model, "prompt": prompt, "size": f"{width}x{height}"}
        response = client.images.generate(**kwargs)
    except TypeError:
        # Fallback for older SDK versions
        try:
            response = client.images.generate(model=model, prompt=prompt)
        except Exception as e:
            return {"ok": False, "error": f"图像生成失败: {e}"}
    except Exception as e:
        return {"ok": False, "error": f"图像生成失败: {e}"}

    if not response.data:
        return {"ok": False, "error": "未返回图像数据"}

    image_info = response.data[0]
    image_url = getattr(image_info, "url", None) or getattr(
        image_info, "b64_json", None
    )

    if not image_url:
        return {"ok": False, "error": "图像 URL 为空"}

    # 下载到本地（方便断点续跑和调试）
    local_path = None
    if output_path:
        filepath = Path(output_path).expanduser().resolve()
    else:
        filepath = None

    if filepath:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        if image_url.startswith("http"):
            try:
                urllib.request.urlretrieve(image_url, str(filepath))
                local_path = str(filepath)
            except Exception as e:
                eprint(f"🖼️  [{label}] ⚠️ 下载到本地失败: {e}（云端 URL 仍可用）")
        else:
            import base64

            with open(filepath, "wb") as f:
                f.write(base64.b64decode(image_url))
            local_path = str(filepath)
            image_url = f"file://{local_path}"

    eprint(f"🖼️  [{label}] ✅ 分镜图已生成 → {image_url[:80]}...")
    return {"ok": True, "url": image_url, "local_path": local_path}


def _generate_images_parallel(
    segments, tmpdir, image_size, image_model, workers, total
):
    """
    并行生成所有需要 first_frame 的分镜图。

    参数:
        segments: 段列表（仅 use_first_frame=True 的段）
        tmpdir: 临时目录
        image_size: "WIDTHxHEIGHT" 字符串
        image_model: 模型名
        workers: 并行线程数
        total: 总段数（用于日志编号）

    返回:
        dict: name -> {"ok": True/False, "url": ..., "local_path": ..., "error": ...}
    """
    width, height = [int(x) for x in image_size.split("x")]
    img_dir = tmpdir / "storyboard_images"
    img_dir.mkdir(parents=True, exist_ok=True)

    results = {}

    def _gen_one(seg):
        name = seg["name"]
        idx = seg["idx"]
        prompt = seg.get("image_prompt") or seg.get("prompt", "")
        label = f"{idx}/{total}"
        output = img_dir / f"{name}.png"
        return name, generate_storyboard_image(
            prompt=prompt,
            width=seg.get("image_width", width),
            height=seg.get("image_height", height),
            output_path=output,
            model=image_model,
            label=label,
        )

    # 并行执行
    with ThreadPoolExecutor(max_workers=min(workers, len(segments))) as executor:
        future_map = {executor.submit(_gen_one, seg): seg["name"] for seg in segments}
        for future in as_completed(future_map):
            name, result = future.result()
            results[name] = result

    # 汇总
    ok_count = sum(1 for r in results.values() if r.get("ok"))
    fail_count = len(results) - ok_count
    if fail_count > 0:
        eprint(f"🖼️  分镜图生成完成: ✅ {ok_count} 成功, ❌ {fail_count} 失败")
    else:
        eprint(f"🖼️  分镜图生成完成: ✅ {ok_count}/{ok_count} 全部成功")

    return results


# ── 并行生成引擎 ────────────────────────────────────────────────────────────


def _generate_single_segment_with_retry(seg_info, tmpdir, timeout, max_retries=2):
    """带重试的单段生成。API 超时或网络错误时自动重试。"""
    for attempt in range(max_retries + 1):
        result = _generate_single_segment(seg_info, tmpdir, timeout)
        if result["ok"]:
            return result
        if attempt < max_retries:
            import time as _t

            eprint(
                f"   🔄 重试 {attempt + 1}/{max_retries}: {result.get('error', '')[:60]}"
            )
            _t.sleep(5)
    return result  # 返回最后一次失败结果


def _generate_single_segment(seg_info, tmpdir, timeout):
    """
    生成单个视频段（被线程池调用）。
    返回 dict: {name, ok, clip_path, task_id, error, duration}
    """
    idx = seg_info["idx"]
    name = seg_info["name"]
    prompt = seg_info["prompt"]
    model = seg_info["model"]
    duration = seg_info["duration"]
    ratio = seg_info["ratio"]
    resolution = seg_info["resolution"]
    generate_audio = seg_info["generate_audio"]
    first_frame = seg_info["first_frame"]
    last_frame = seg_info["last_frame"]
    seed = seg_info["seed"]
    ref_images = seg_info["ref_images"]

    label = f"seg{idx}:{name}"
    eprint(f"📹 [{idx}] 🚀 开始生成: {name}")

    # 创建 API 任务
    result = create_video_task(
        prompt=prompt,
        model=model,
        duration=duration,
        ratio=ratio,
        resolution=resolution,
        first_frame=first_frame,
        last_frame=last_frame,
        ref_images=ref_images or None,
        generate_audio=generate_audio,
        seed=seed,
    )

    if "id" not in result:
        err_msg = result.get("error", json.dumps(result, ensure_ascii=False)[:300])
        eprint(f"📹 [{label}] ❌ 任务创建失败: {err_msg}")
        return {
            "name": name,
            "idx": idx,
            "ok": False,
            "error": f"任务创建失败: {err_msg}",
        }

    task_id = result["id"]
    eprint(f"📹 [{label}] 📋 任务 ID: {task_id}")

    # 等待完成
    final = wait_task(task_id, timeout=timeout, label=label)

    if final.get("status") != "succeeded":
        err_msg = final.get("error", {})
        if not isinstance(err_msg, str):
            err_msg = json.dumps(err_msg, ensure_ascii=False)[:300]
        eprint(f"📹 [{label}] ❌ 生成失败: {err_msg}")
        return {
            "name": name,
            "idx": idx,
            "ok": False,
            "task_id": task_id,
            "error": err_msg,
        }

    # 下载视频
    video_url = extract_video_url(final)
    if not video_url:
        eprint(f"📹 [{label}] ❌ 未找到视频 URL")
        return {
            "name": name,
            "idx": idx,
            "ok": False,
            "task_id": task_id,
            "error": "未找到视频 URL",
        }

    clip_path = tmpdir / f"{name}.mp4"
    eprint(f"📹 [{label}] ⬇️  下载视频...")
    if not download_video(video_url, clip_path):
        return {
            "name": name,
            "idx": idx,
            "ok": False,
            "task_id": task_id,
            "error": "下载失败",
        }

    clip_duration = get_video_duration(clip_path)
    eprint(f"📹 [{label}] ✅ 完成! 时长: {clip_duration:.1f}s → {clip_path.name}")

    return {
        "name": name,
        "idx": idx,
        "ok": True,
        "task_id": task_id,
        "duration": round(clip_duration, 1),
        "clip_path": str(clip_path),
    }


def _build_generation_groups(segments):
    """
    将段分为并行组。
    - chain_from_previous 的段需要依赖前一段的完成
    - 独立段可以并行
    返回: list[list[int]]  (每组是段的索引列表，组间串行，组内并行)
    """
    groups = []
    current_group = []

    for idx, seg in enumerate(segments):
        if seg.get("chain_from_previous", False):
            # 链式段必须单独成组（因为它依赖上一段）
            if current_group:
                groups.append(current_group)
                current_group = []
            groups.append([idx])
        else:
            current_group.append(idx)

    if current_group:
        groups.append(current_group)

    return groups


# ── 状态持久化（异步模式用）────────────────────────────────────────────────


def save_workflow_state(tmpdir, state):
    """将工作流状态保存到 tmpdir，用于 --resume 恢复。"""
    state_path = Path(tmpdir) / _STATE_FILE
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def load_workflow_state(tmpdir):
    """从 tmpdir 加载工作流状态。"""
    state_path = Path(tmpdir) / _STATE_FILE
    if not state_path.exists():
        return None
    with open(state_path, "r", encoding="utf-8") as f:
        return json.load(f)


# ── Audio Normalization ─────────────────────────────────────────────────────


def _normalize_clip_audio(clip_path, output_path):
    """
    统一重采样音频为 48000Hz stereo AAC，解决 Seedance 片段音频流格式不一致问题。
    视频流直接 copy 不重新编码。
    """
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(clip_path),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        eprint(f"⚠️  音频标准化失败: {result.stderr[-200:]}")
        return False
    return True


def _normalize_clips_audio(clip_paths, tmpdir):
    """
    批量标准化所有片段音频，返回标准化后的路径列表。
    无音频的片段直接保留原路径。
    """
    normalized = []
    changed = False
    for p in clip_paths:
        if not has_audio_stream(p):
            normalized.append(p)
            continue
        norm_path = Path(p).parent / f"{Path(p).stem}_norm{Path(p).suffix}"
        if _normalize_clip_audio(p, norm_path):
            normalized.append(norm_path)
            changed = True
        else:
            normalized.append(p)
    if changed:
        eprint("🎵 音频标准化完成: 所有片段 → 48kHz stereo AAC")
    return normalized


# ── Merge Videos ────────────────────────────────────────────────────────────


def merge_videos(clip_paths, output_path, fade_duration=0.5):
    """Merge video clips using ffmpeg xfade transition."""
    n = len(clip_paths)
    if n == 1:
        shutil.copy2(clip_paths[0], output_path)
        return True

    # Get durations
    durations = [get_video_duration(p) for p in clip_paths]

    # Build ffmpeg command
    inputs = []
    for p in clip_paths:
        inputs.extend(["-i", str(p)])

    # Build filter_complex
    filter_parts = []
    audio_parts = []

    for i in range(n - 1):
        offset = sum(durations[: i + 1]) - fade_duration
        if i == 0:
            prev_v = "0:v"
            prev_a = "0:a"
        else:
            prev_v = f"v{i}"
            prev_a = f"a{i}"

        next_v = f"{i + 1}:v"
        next_a = f"{i + 1}:a"

        if i == n - 2:
            out_v = "outv"
            out_a = "outa"
        else:
            out_v = f"v{i + 1}"
            out_a = f"a{i + 1}"

        filter_parts.append(
            f"[{prev_v}][{next_v}]xfade=transition=fade:"
            f"duration={fade_duration}:offset={offset:.3f}[{out_v}]"
        )
        audio_parts.append(
            f"[{prev_a}][{next_a}]acrossfade=d={fade_duration}:c1=tri:c2=tri[{out_a}]"
        )

    filter_complex = ";".join(filter_parts + audio_parts)

    cmd = [
        "ffmpeg",
        "-y",
        *inputs,
        "-filter_complex",
        filter_complex,
        "-map",
        "[outv]",
        "-map",
        "[outa]",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-profile:v",
        "baseline",
        "-level",
        "3.1",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(output_path),
    ]

    eprint(f"🎬 拼接 {n} 段视频 (fade={fade_duration}s)...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        # Audio-less fallback (some clips may not have audio)
        eprint("⚠️  音频拼接失败，尝试无音频模式...")
        # Rebuild without audio
        filter_parts = []
        for i in range(n - 1):
            offset = sum(durations[: i + 1]) - fade_duration
            prev_v = "0:v" if i == 0 else f"v{i}"
            next_v = f"{i + 1}:v"
            out_v = "outv" if i == n - 2 else f"v{i + 1}"
            filter_parts.append(
                f"[{prev_v}][{next_v}]xfade=transition=fade:"
                f"duration={fade_duration}:offset={offset:.3f}[{out_v}]"
            )

        filter_complex = ";".join(filter_parts)
        cmd_audio = [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            "[outv]",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-profile:v",
            "baseline",
            "-level",
            "3.1",
            "-pix_fmt",
            "yuv420p",
            "-an",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
        result = subprocess.run(cmd_audio, capture_output=True, text=True)
        if result.returncode != 0:
            eprint(f"❌ 视频拼接失败:\n{result.stderr[-500:]}")
            return False
    return True


def compress_video(input_path, output_path, crf=28, scale=None):
    """Compress video with optional scaling."""
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-c:v",
        "libx264",
        "-crf",
        str(crf),
        "-profile:v",
        "baseline",
        "-level",
        "3.1",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "medium",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-movflags",
        "+faststart",
    ]
    if scale:
        cmd.extend(
            [
                "-vf",
                f"scale={scale}:force_original_aspect_ratio=decrease,pad=ceil(iw/2)*2:ceil(ih/2)*2",
            ]
        )
    cmd.append(str(output_path))

    eprint(f"📦 压缩视频 (crf={crf}" + (f", scale={scale})" if scale else ")") + "...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        eprint(f"⚠️  压缩失败:\n{result.stderr[-300:]}")
        return False
    return True


# ── BGM Mix ──────────────────────────────────────────────────────────────────

BGM_STYLES = ("none", "ambient", "energetic", "cinematic", "chill", "piano")


def has_audio_stream(video_path):
    """Check if video has an audio stream."""
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-show_streams",
        "-select_streams",
        "a",
        "-of",
        "json",
        str(video_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        data = json.loads(result.stdout)
        return len(data.get("streams", [])) > 0
    except Exception:
        return True  # assume has audio on error


def _get_mean_volume(video_path):
    """
    用 ffmpeg volumedetect 检测视频音频的平均音量(dB)。
    返回 float (dB) 或 None（无音频或检测失败）。
    """
    if not has_audio_stream(video_path):
        return None
    cmd = [
        "ffmpeg",
        "-i",
        str(video_path),
        "-af",
        "volumedetect",
        "-f",
        "null",
        "-",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        for line in result.stderr.splitlines():
            if "mean_volume" in line:
                parts = line.split("mean_volume:")
                if len(parts) == 2:
                    return float(parts[1].strip().split()[0])
    except Exception:
        pass
    return None


def _calc_bgm_volume(source_path, target_bgm_db=-30.0, default_volume=0.12):
    """
    根据源视频音量动态计算 BGM 音量系数。
    目标：BGM 比 source 低约 18dB。
    volume = 10^((target_bgm_db - source_mean_db) / 20)
    """
    mean_db = _get_mean_volume(source_path)
    if mean_db is None:
        return default_volume
    delta = target_bgm_db - mean_db
    volume = max(0.02, min(0.5, 10 ** (delta / 20.0)))
    eprint(
        f"🎵 源音量: {mean_db:.1f}dB, BGM 目标: {target_bgm_db:.1f}dB → volume={volume:.3f}"
    )
    return volume


def add_bgm(video_path, output_path, style="ambient"):
    """Mix background music into video at -20dB."""
    if style == "none":
        shutil.copy2(str(video_path), str(output_path))
        return True

    bgm_file = BGM_DIR / f"{style}.mp3"
    if not bgm_file.exists():
        eprint(f"⚠️  BGM 文件不存在: {bgm_file}")
        shutil.copy2(str(video_path), str(output_path))
        return False

    video_dur = get_video_duration(video_path)
    trim_end = video_dur
    fade_out_start = max(video_dur - 2, 0)

    # Check if source video has audio stream
    video_has_audio = has_audio_stream(video_path)

    # 动态计算 BGM 音量
    if video_has_audio:
        bgm_volume = _calc_bgm_volume(video_path)
    else:
        bgm_volume = 0.15

    if not video_has_audio:
        # No audio track: just attach BGM as the audio track
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-stream_loop",
            "-1",
            "-i",
            str(bgm_file),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:v",
            "copy",
            "-t",
            str(video_dur),
            "-af",
            f"atrim=0:{trim_end:.2f},afade=t=in:d=1,afade=t=out:st={fade_out_start:.2f},volume={bgm_volume:.4f}",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    else:
        # Has audio: mix with BGM using amix
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-stream_loop",
            "-1",
            "-i",
            str(bgm_file),
            "-filter_complex",
            (
                f"[1:a]atrim=0:{trim_end:.2f},"
                f"afade=t=in:d=1,afade=t=out:st={fade_out_start:.2f},"
                f"volume={bgm_volume:.4f}[bgm];"
                f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            ),
            "-map",
            "0:v",
            "-map",
            "[aout]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(output_path),
        ]

    eprint(f"🎵 添加 BGM: {style} (时长 {video_dur:.1f}s, audio={video_has_audio})")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        eprint(f"⚠️  BGM 混合失败:\n{result.stderr[-400:]}")
        shutil.copy2(str(video_path), str(output_path))
        return False
    return True


# ── Subtitle Overlay ────────────────────────────────────────────────────────


_DEFAULT_SUBTITLE_STYLE = {
    "fontsize": 36,
    "fontcolor": "white",
    "borderw": 2,
    "bordercolor": "black",
    "y_position": "h*0.8-text_h",
    "x_position": "(w-text_w)/2",
}


def add_subtitles(video_path, output_path, subs, style=None):
    """Burn subtitles into video using drawtext filter."""
    if not subs or len(subs) == 0:
        shutil.copy2(str(video_path), str(output_path))
        return True

    s = {**_DEFAULT_SUBTITLE_STYLE}
    if style and isinstance(style, dict):
        s.update(style)

    font_path = s.get("font", _FONT_PATH)
    if font_path and os.path.isfile(font_path):
        fontfile = font_path.replace("'", "'\\''")
        font_opt = f"fontfile='{fontfile}'"
    elif _FONT_PATH:
        fontfile = _FONT_PATH.replace("'", "'\\''")
        font_opt = f"fontfile='{fontfile}'"
    else:
        eprint("⚠️  未找到中文字体，使用默认字体（中文可能显示异常）")
        font_opt = ""

    drawtext_parts = []
    for sub in subs:
        start = sub.get("start", 0)
        end = sub.get("end", start + 3)
        text = sub.get("text", "").replace("'", "\u2019").replace(":", "\\:")
        text = text.replace("%", "%%")

        style_str = (
            f":fontsize={s['fontsize']}"
            f":fontcolor={s['fontcolor']}"
            f":borderw={s['borderw']}"
            f":bordercolor={s['bordercolor']}"
            f":x={s['x_position']}"
            f":y={s['y_position']}"
        )

        if font_opt:
            dt = (
                f"drawtext={font_opt}:text='{text}'"
                f"{style_str}"
                f":enable='between(t\\,{start:.2f}\\,{end:.2f})'"
            )
        else:
            dt = (
                f"drawtext=text='{text}'"
                f"{style_str}"
                f":enable='between(t\\,{start:.2f}\\,{end:.2f})'"
            )
        drawtext_parts.append(dt)

    filter_str = ",".join(drawtext_parts)

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vf",
        filter_str,
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-profile:v",
        "baseline",
        "-level",
        "3.1",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(output_path),
    ]

    eprint(f"📝 叠加 {len(subs)} 条字幕...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        eprint(f"❌ 字幕叠加失败:\n{result.stderr[-400:]}")
        return False
    return True


# ── Narration (TTS) ─────────────────────────────────────────────────────────


def add_narration(video_path, output_path, narration_cfg):
    """
    用 edge-tts 生成旁白并混入视频，自动压低 BGM。

    narration_cfg 格式:
      {
        "segments": [
          {"text": "旁白文字", "start": 2.0, "voice": "yunxi"},
          ...
        ]
      }
    或者简写:
      [{"text": "文字", "start": 1.0}]
    """
    segments = narration_cfg
    if isinstance(narration_cfg, dict):
        segments = narration_cfg.get("segments", [])
    if not segments:
        shutil.copy2(str(video_path), str(output_path))
        return True

    tmpdir = Path(video_path).parent / "narration_tmp"
    tmpdir.mkdir(parents=True, exist_ok=True)

    try:
        # 生成每个旁白段
        narr_clips = []
        for i, seg in enumerate(segments):
            text = seg.get("text", "")
            if not text:
                continue
            voice_key = seg.get("voice", "yunxi")
            # 支持完整 voice ID（zh-CN-YunxiNeural）或简写（yunxi）
            if voice_key.startswith("zh-CN-") or voice_key.startswith("zh-TW-"):
                voice_id = voice_key
            else:
                voice_id = TTS_VOICES.get(
                    voice_key, f"zh-CN-{voice_key.capitalize()}Neural"
                )
            out_mp3 = tmpdir / f"narr_{i}.mp3"

            cmd = [
                "edge-tts",
                "--text",
                text,
                "--voice",
                voice_id,
                "--write-media",
                str(out_mp3),
            ]
            eprint(f"🎙️  生成旁白 [{i}]: {text[:30]}... ({voice_key})")
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0 or not out_mp3.exists():
                eprint(f"⚠️  edge-tts 失败: {r.stderr[-200:]}")
                continue

            delay_ms = int(seg.get("start", 0) * 1000)
            narr_clips.append((str(out_mp3), delay_ms))

        if not narr_clips:
            shutil.copy2(str(video_path), str(output_path))
            return False

        # 构建 ffmpeg filter：adelay 定位 + sidechaincompress 压低原始音频 + amix
        # 音频流: [0:a] 原始（含 BGM）, [1:a] 旁白1, [2:a] 旁白2, ...
        inputs = ["-i", str(video_path)]
        for clip_path, _ in narr_clips:
            inputs.extend(["-i", clip_path])

        n = len(narr_clips)
        # 方案：先用 adelay 定位每个旁白，amix 合并，最后和原始音频混合
        # 旁白期间用 volume filter 简单压低原始音量
        filter_parts = []
        # 每个旁白: delay
        for i, (clip_path, delay_ms) in enumerate(narr_clips):
            filter_parts.append(f"[{i + 1}:a]adelay={delay_ms}|{delay_ms}[narr_{i}]")

        # 合并所有旁白
        narr_labels = "".join(f"[narr_{i}]" for i in range(n))
        if n == 1:
            filter_parts.append(f"[narr_0]volume=1.5[all_narr]")
        else:
            filter_parts.append(
                f"{narr_labels}amix=inputs={n}:duration=longest:dropout_transition=2,volume=1.5[all_narr]"
            )

        # 混合原始音频 + 旁白（旁白音量放大1.5x确保清晰）
        filter_parts.append(
            f"[0:a][all_narr]amix=inputs=2:duration=first:dropout_transition=3[aout]"
        )

        filter_str = ";".join(filter_parts)
        cmd = [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            filter_str,
            "-map",
            "0:v",
            "-map",
            "[aout]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(output_path),
        ]

        eprint(f"🎙️  混合 {n} 段旁白...")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            eprint(f"⚠️  旁白混合失败:\n{result.stderr[-400:]}")
            shutil.copy2(str(video_path), str(output_path))
            return False
        return True
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ── Sound Effects ───────────────────────────────────────────────────────────


def add_sfx(video_path, output_path, sfx_cfg):
    """
    混合音效到视频。用 ffmpeg adelay 精确定位 + amix 混合。

    sfx_cfg 格式:
      [
        {"file": "whoosh.mp3", "start": 1.5},
        {"file": "impact.mp3", "start": 3.0, "volume": 0.8},
        ...
      ]
    """
    if not sfx_cfg or not isinstance(sfx_cfg, list) or len(sfx_cfg) == 0:
        shutil.copy2(str(video_path), str(output_path))
        return True

    tmpdir = Path(video_path).parent / "sfx_tmp"
    tmpdir.mkdir(parents=True, exist_ok=True)

    try:
        inputs = ["-i", str(video_path)]
        filter_parts = []
        valid_clips = 0

        for i, sfx in enumerate(sfx_cfg):
            sfx_file = sfx.get("file", "")
            start = float(sfx.get("start", 0))
            volume = float(sfx.get("volume", 1.0))

            # 查找音效文件
            sfx_path = None
            for candidate in [Path(sfx_file), SFX_DIR / sfx_file]:
                if candidate.exists():
                    sfx_path = candidate
                    break
            if not sfx_path:
                eprint(f"⚠️  音效文件未找到: {sfx_file}")
                continue

            inputs.extend(["-i", str(sfx_path)])
            delay_ms = int(start * 1000)
            vol_str = f",volume={volume}" if volume != 1.0 else ""
            filter_parts.append(
                f"[{i + 1}:a]adelay={delay_ms}|{delay_ms}{vol_str}[sfx_{i}]"
            )
            valid_clips += 1

        if valid_clips == 0:
            shutil.copy2(str(video_path), str(output_path))
            return False

        # 混合所有音效
        sfx_labels = "".join(f"[sfx_{i}]" for i in range(valid_clips))
        if valid_clips == 1:
            filter_parts.append(
                f"[sfx_0][0:a]amix=inputs=2:duration=first:dropout_transition=1[aout]"
            )
        else:
            filter_parts.append(
                f"{sfx_labels}amix=inputs={valid_clips}:duration=longest:dropout_transition=1[all_sfx]"
            )
            filter_parts.append(
                f"[all_sfx][0:a]amix=inputs=2:duration=first:dropout_transition=1[aout]"
            )

        filter_str = ";".join(filter_parts)
        cmd = [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            filter_str,
            "-map",
            "0:v",
            "-map",
            "[aout]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(output_path),
        ]

        eprint(f"🔊 混合 {valid_clips} 个音效...")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            eprint(f"⚠️  音效混合失败:\n{result.stderr[-400:]}")
            shutil.copy2(str(video_path), str(output_path))
            return False
        return True
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ── LOGO Overlay ────────────────────────────────────────────────────────────


def add_logo_overlay(video_path, output_path, logo_cfg):
    """
    在视频上叠加 LOGO，调用 logo_overlay.py。
    logo_cfg: str(路径) or dict{"path", "position", "scale", "padding", "start", "end"}
    """
    cfg = logo_cfg
    if isinstance(cfg, str):
        cfg = {"path": cfg}

    logo_path = cfg.get("path", "")
    if not logo_path:
        shutil.copy2(str(video_path), str(output_path))
        return True

    # 调用 logo_overlay.overlay_logo
    try:
        sys.path.insert(0, str(SCRIPT_DIR))
        from logo_overlay import overlay_logo
    except ImportError:
        eprint("⚠️  无法导入 logo_overlay 模块")
        shutil.copy2(str(video_path), str(output_path))
        return False

    result = overlay_logo(
        input_path=str(video_path),
        output_path=str(output_path),
        logo_path=logo_path,
        position=cfg.get("position", "top-left"),
        scale=int(cfg.get("scale", 0)),
        padding=int(cfg.get("padding", 10)),
        start=cfg.get("start"),
        end=cfg.get("end"),
    )
    return result.get("ok", False)


# ── 后处理管线（拼接 → 压缩 → BGM → 字幕 → 旁白 → 音效 → LOGO）──────────────


def _auto_generate_subtitles(video_path, model_size="base", language="zh"):
    """
    从视频文件自动生成字幕（SRT → JSON 格式）。
    先尝试从旁白音频生成（如有），否则从视频提取音频。

    Returns:
        list: [{"start": ..., "end": ..., "text": ...}] 或 None（失败时）
    """
    try:
        sys.path.insert(0, str(SCRIPT_DIR))
        from auto_subtitle import generate_subtitles, parse_srt_to_json
    except ImportError as e:
        eprint(f"⚠️  无法导入 auto_subtitle 模块: {e}")
        return None

    # 临时 SRT 文件
    tmpdir = Path(video_path).parent / "auto_subtitle_tmp"
    tmpdir.mkdir(parents=True, exist_ok=True)
    srt_path = tmpdir / "auto_generated.srt"

    try:
        result = generate_subtitles(
            media_path=str(video_path),
            output_srt_path=str(srt_path),
            model_size=model_size,
            language=language,
        )
        if not result["ok"]:
            eprint(f"⚠️  自动字幕生成失败: {result['error']}")
            return None

        subs = parse_srt_to_json(result["srt_path"])
        if not subs:
            eprint("⚠️  自动字幕生成成功但内容为空")
            return None

        eprint(f"✅ 自动字幕生成成功: {len(subs)} 条 (model={model_size})")
        return subs
    except Exception as e:
        eprint(f"⚠️  自动字幕生成异常: {e}")
        return None
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def _merge_subtitles(auto_subs, manual_subs):
    """
    合并自动字幕和手动字幕。手动字幕优先（时间重叠时以手动为准）。

    Args:
        auto_subs: 自动生成的字幕列表
        manual_subs: 手动提供的字幕列表

    Returns:
        list: 合并后的字幕列表（按 start 排序）
    """
    if not auto_subs:
        return manual_subs
    if not manual_subs:
        return auto_subs

    # 标记手动字幕的时间范围
    manual_ranges = []
    for sub in manual_subs:
        manual_ranges.append((sub["start"], sub["end"]))

    # 过滤掉与手动字幕时间重叠的自动字幕
    filtered_auto = []
    for sub in auto_subs:
        overlap = False
        for m_start, m_end in manual_ranges:
            if sub["start"] < m_end and sub["end"] > m_start:
                overlap = True
                break
        if not overlap:
            filtered_auto.append(sub)

    # 合并并按 start 排序
    merged = manual_subs + filtered_auto
    merged.sort(key=lambda x: x["start"])
    return merged


def _post_process(
    clip_paths,
    output_path,
    fade,
    no_compress,
    compress_cfg,
    bgm,
    subtitles,
    narration=None,
    sfx=None,
    logo=None,
    auto_subtitle_model=None,
    auto_subtitle_lang="zh",
    quality=None,
    subtitle_style=None,
):
    """
    对已完成的 clip 执行后处理：合并、压缩、BGM、旁白、自动字幕、字幕、音效、LOGO。
    返回最终结果 dict。
    """
    successful = [p for p in clip_paths if p is not None]
    if not successful:
        return {"ok": False, "error": "所有段落均失败"}

    # 音频标准化：统一重采样为 48kHz stereo AAC，提高 acrossfade 成功率
    eprint(
        f"📋 _post_process: 收到 {len(successful)} 段 clip,期望 {len(clip_paths)} 段 segments"
    )
    normalized = _normalize_clips_audio(successful, Path(successful[0]).parent)

    # 拼接
    with StepTimer("视频拼接") as st:
        merged_path = Path(successful[0]).parent / "merged.mp4"
        if not merge_videos(normalized, merged_path, fade_duration=fade):
            return {"ok": False, "error": "视频拼接失败", "successful": len(successful)}

    # 压缩
    current_path = merged_path.parent / "post_merge.mp4"
    if not no_compress and compress_cfg:
        crf = _resolve_crf(quality, compress_cfg)
        scale = compress_cfg.get("scale")
        compressed_path = merged_path.parent / "compressed.mp4"
        with StepTimer(f"压缩 (crf={crf})") as st:
            if compress_video(merged_path, compressed_path, crf=crf, scale=scale):
                current_path = compressed_path
            else:
                eprint("⚠️  压缩失败，使用未压缩版本")
                current_path = merged_path
    else:
        current_path = merged_path

    # BGM
    if bgm != "none":
        bgm_path = current_path.parent / "with_bgm.mp4"
        with StepTimer(f"BGM 混合 ({bgm})") as st:
            if add_bgm(current_path, bgm_path, style=bgm):
                current_path = bgm_path

    # 字幕
    if subtitles and len(subtitles) > 0:
        subs_path = current_path.parent / "with_subs.mp4"
        with StepTimer(f"字幕叠加 ({len(subtitles)} 条)") as st:
            if add_subtitles(current_path, subs_path, subtitles, style=subtitle_style):
                current_path = subs_path

    # 旁白（TTS，自动压低 BGM）
    if narration:
        narr_path = current_path.parent / "with_narration.mp4"
        with StepTimer("旁白混合") as st:
            if add_narration(current_path, narr_path, narration):
                current_path = narr_path

    # 自动字幕（Whisper 语音识别）
    if auto_subtitle_model:
        with StepTimer(f"自动字幕 (model={auto_subtitle_model})") as st:
            auto_subs = _auto_generate_subtitles(
                current_path, auto_subtitle_model, auto_subtitle_lang
            )
            if auto_subs:
                effective_final_subs = (
                    _merge_subtitles(auto_subs, subtitles) if subtitles else auto_subs
                )
                subs_path = current_path.parent / "with_auto_subs.mp4"
                if add_subtitles(
                    current_path, subs_path, effective_final_subs, style=subtitle_style
                ):
                    current_path = subs_path
                    eprint(
                        f"✅ 自动字幕已叠加 ({len(effective_final_subs)} 条，其中自动 {len(auto_subs)} 条)"
                    )
                    subtitles = None
            else:
                eprint("⚠️  自动字幕生成失败，继续使用手动字幕")

    # 字幕（手动）
    if subtitles and len(subtitles) > 0:
        subs_path = current_path.parent / "with_subs.mp4"
        with StepTimer("字幕叠加") as st:
            if add_subtitles(current_path, subs_path, subtitles, style=subtitle_style):
                current_path = subs_path

    # 音效
    if sfx:
        sfx_path = current_path.parent / "with_sfx.mp4"
        with StepTimer("音效混合") as st:
            if add_sfx(current_path, sfx_path, sfx):
                current_path = sfx_path

    # LOGO 叠加
    if logo:
        logo_path = current_path.parent / "with_logo.mp4"
        with StepTimer("LOGO 叠加") as st:
            if add_logo_overlay(current_path, logo_path, logo):
                current_path = logo_path

    # 输出最终文件
    shutil.move(str(current_path), str(output_path))

    final_size = output_path.stat().st_size
    final_duration = get_video_duration(output_path)

    eprint(f"\n{'=' * 50}")
    eprint(f"🎉 后处理完成!")
    eprint(f"   输出: {output_path}")
    eprint(f"   时长: {final_duration:.1f}s")
    eprint(f"   大小: {final_size / 1024 / 1024:.1f} MB")

    return {
        "ok": True,
        "output": str(output_path),
        "total_duration": round(final_duration, 1),
        "size_mb": round(final_size / 1024 / 1024, 1),
    }


def run_workflow(
    storyboard_path,
    no_compress=False,
    timeout=1200,
    bgm="none",
    subtitles=None,
    resume_tmpdir=None,
    workers=4,
    narration=None,
    sfx=None,
    logo=None,
    auto_subtitle_model=None,
    auto_subtitle_lang="zh",
    img2vid=False,
    image_size=None,
    quality=None,
    subtitle_style=None,
    progress_callback=None,
):
    """
    主工作流引擎 v2：支持并行生成 + 断点续跑 + 图生视频。

    参数:
        storyboard_path: 分镜 JSON 路径
        no_compress: 跳过压缩
        timeout: 每段生成超时（秒）
        bgm: BGM 风格
        subtitles: 字幕列表
        resume_tmpdir: 断点续跑时指定之前使用的 tmpdir
        workers: 并行线程数
        narration: 旁白配置
        sfx: 音效配置
        logo: LOGO 配置
        auto_subtitle_model: Whisper 模型大小（None 则不自动生成字幕）
        auto_subtitle_lang: 自动字幕语言代码
        img2vid: 启用 image→video 模式（默认所有段都先生成图）
        image_size: 分镜图尺寸 "WIDTHxHEIGHT"（默认 1344x768）
        quality: 压缩质量 preset (high/medium/low)
        subtitle_style: 字幕样式 dict
        progress_callback: 可选回调函数 callback(step, progress_pct, message)
    """

    def _progress(step, pct, msg=""):
        if progress_callback:
            try:
                progress_callback(step, pct, msg)
            except Exception:
                pass

    # 加载分镜
    sb_path = Path(storyboard_path)
    if not sb_path.exists():
        return {"ok": False, "error": f"分镜文件不存在: {storyboard_path}"}

    with open(sb_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    title = sb.get("title", "untitled")
    output_name = sb.get("output", f"{title}.mp4")
    fade = sb.get("fade", 0.5)
    compress_cfg = sb.get("compress", {"crf": 28, "scale": "1280x720"})
    segments = sb.get("segments", [])

    if not segments:
        return {"ok": False, "error": "分镜中无 segments"}

    # ── 角色描述注入 ──
    characters = sb.get("characters", {})
    if characters and isinstance(characters, dict):
        # 预解析角色配置：统一为 {name: {"description": ..., "ref": ...}} 格式
        parsed_chars = {}
        for role, val in characters.items():
            if isinstance(val, str):
                parsed_chars[role] = {"description": val}
            elif isinstance(val, dict):
                parsed_chars[role] = val

        # 为每个 segment 注入角色描述到 prompt 末尾 + 自动填充 ref_images
        chars_with_refs = {r: v for r, v in parsed_chars.items() if v.get("ref")}
        for seg in segments:
            # 1) 描述注入
            prompt = seg.get("prompt", "")
            seg_roles = seg.get("characters")
            char_desc = []
            for role, info in parsed_chars.items():
                # 如果 segment 指定了 characters 列表，只注入对应角色
                if seg_roles and isinstance(seg_roles, list) and role not in seg_roles:
                    continue
                desc = info.get("description", "")
                if desc.strip():
                    char_desc.append(f"{role}: {desc.strip()}")
            if char_desc:
                suffix = "\n\n角色设定:\n" + "\n".join(char_desc)
                seg["prompt"] = prompt.rstrip() + suffix if prompt else suffix

            # 2) 自动填充 ref_images（仅当 segment 尚未手动指定 ref_images 时）
            if (
                not seg.get("ref_images")
                and seg_roles
                and isinstance(seg_roles, list)
                and chars_with_refs
            ):
                ref_imgs = []
                for role in seg_roles:
                    info = chars_with_refs.get(role, {})
                    ref = info.get("ref")
                    if ref:
                        ref_imgs.append(ref)
                    all_refs = info.get("all_refs", [])
                    for r in all_refs:
                        if r not in ref_imgs:
                            ref_imgs.append(r)
                if ref_imgs:
                    seg["ref_images"] = ref_imgs

        eprint(
            f"🎭 角色系统: {len(parsed_chars)} 个角色, {len(chars_with_refs)} 个有参考图"
        )

    # ── 解析 storyboard 级字段（CLI 优先） ──
    sb_narration = narration if narration is not None else sb.get("narration")
    sb_sfx = sfx if sfx is not None else sb.get("sfx")
    sb_logo = logo if logo is not None else sb.get("logo")
    if bgm == "none" and sb.get("bgm"):
        effective_bgm = sb["bgm"]
    else:
        effective_bgm = bgm
    effective_subs = subtitles if subtitles is not None else sb.get("subtitles")
    effective_subtitle_style = (
        subtitle_style if subtitle_style is not None else sb.get("subtitle_style")
    )

    # 解析输出路径
    if not Path(output_name).is_absolute():
        output_path = SKILL_DIR / output_name
    else:
        output_path = Path(output_name)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 临时目录：续跑时复用，否则新建
    if resume_tmpdir and Path(resume_tmpdir).is_dir():
        tmpdir = Path(resume_tmpdir)
        eprint(f"📁 断点续跑，复用临时目录: {tmpdir}")
    else:
        tmpdir = Path(tempfile.mkdtemp(prefix=f"genstudio_{title}_"))

    eprint(f"🎬 开始工作流 v2: {title}")
    _progress("init", 0, f"开始工作流: {title}")
    eprint(f"   段数: {len(segments)}, 淡入淡出: {fade}s, 并行线程: {workers}")
    eprint(f"   BGM: {effective_bgm}")
    if effective_subs:
        eprint(f"   字幕: {len(effective_subs)} 条")
    if sb_narration:
        narr_segs = (
            sb_narration
            if isinstance(sb_narration, list)
            else sb_narration.get("segments", [])
        )
        eprint(f"   旁白: {len(narr_segs)} 段")
    if sb_sfx:
        eprint(f"   音效: {len(sb_sfx)} 个")
    if sb_logo:
        eprint(
            f"   LOGO: {sb_logo.get('path', sb_logo) if isinstance(sb_logo, dict) else sb_logo}"
        )
    eprint(f"   输出: {output_path}")
    eprint(f"   临时目录: {tmpdir}")
    eprint(f"{'=' * 50}")

    # ── 断点检查：扫描已有的 .mp4 文件 ──
    existing_clips = {}  # name -> clip_path
    for seg in segments:
        name = seg.get("name", f"seg{segments.index(seg) + 1}")
        clip = tmpdir / f"{name}.mp4"
        if clip.exists() and clip.stat().st_size > 0:
            existing_clips[name] = clip

    if existing_clips:
        eprint(f"🔄 断点续跑: 发现 {len(existing_clips)} 段已有 .mp4，将跳过:")
        for name, path in existing_clips.items():
            dur = get_video_duration(path)
            eprint(f"   ✅ {name} ({dur:.1f}s) → {path.name}")
        eprint(f"{'─' * 50}")

    # ── Image→Video 模式：先生成分镜图 ──
    effective_image_size = image_size or DEFAULT_IMAGE_SIZE
    image_model = os.getenv("MODEL_IMAGE_NAME", DEFAULT_IMAGE_MODEL)

    # 确定哪些段需要先生成分镜图
    img2vid_segments = []
    img2vid_map = {}  # name -> image URL (for first_frame)

    for idx, seg in enumerate(segments):
        name = seg.get("name", f"seg{idx + 1}")
        # --img2vid 全局开关 或 单段 use_first_frame 标志
        needs_image = img2vid or seg.get("use_first_frame", False)
        # 已有断点的段跳过
        if needs_image and name not in existing_clips:
            # 检查是否已有分镜图缓存
            cached_img = tmpdir / "storyboard_images" / f"{name}.png"
            if cached_img.exists() and cached_img.stat().st_size > 0:
                # 断点续跑：复用已有分镜图（但云端 URL 已丢失，需要重新生成）
                # 为安全起见，重新生成（或用 _file_url 暴露本地文件）
                img2vid_segments.append(
                    {
                        "idx": idx + 1,
                        "name": name,
                        **seg,
                        "_cached_image": str(cached_img),
                    }
                )
            else:
                img2vid_segments.append(
                    {
                        "idx": idx + 1,
                        "name": name,
                        **seg,
                    }
                )

    if img2vid_segments:
        eprint(f"\n🖼️  图生视频模式: {len(img2vid_segments)} 段需要先生成分镜图")
        eprint(f"   图片尺寸: {effective_image_size}")
        eprint(f"{'─' * 50}")

        # 对有缓存的段，用本地文件 URL；对没缓存的段，调用 API
        to_generate = []
        cached_results = {}

        for seg in img2vid_segments:
            cached = seg.pop("_cached_image", None)
            if cached:
                # 检查是否有保存的 URL
                url_cache_path = Path(cached).with_suffix(".url")
                if url_cache_path.exists():
                    cloud_url = url_cache_path.read_text().strip()
                    eprint(
                        f"🖼️  [{seg['idx']}/{len(segments)}] 分镜图已缓存: {seg['name']}"
                    )
                    cached_results[seg["name"]] = {
                        "ok": True,
                        "url": cloud_url,
                        "local_path": cached,
                    }
                else:
                    # 没有云端 URL 缓存，需要重新生成
                    to_generate.append(seg)
            else:
                to_generate.append(seg)

        if to_generate:
            img_results = _generate_images_parallel(
                to_generate,
                tmpdir,
                effective_image_size,
                image_model,
                workers,
                total=len(segments),
            )
            cached_results.update(img_results)

        # 保存 URL 缓存 + 注入 first_frame 到 segment
        for seg in img2vid_segments:
            name = seg["name"]
            result = cached_results.get(name, {"ok": False, "error": "未知错误"})
            if result.get("ok"):
                img2vid_map[name] = result["url"]
                # 保存 URL 到 .url 文件（方便断点续跑）
                if result.get("local_path"):
                    url_cache_path = Path(result["local_path"]).with_suffix(".url")
                    url_cache_path.write_text(result["url"])
            else:
                eprint(f"🖼️  [{name}] ❌ 分镜图生成失败: {result.get('error', '未知')}")

        eprint(f"{'─' * 50}")

    # ── 构建并行组 ──
    groups = _build_generation_groups(segments)
    eprint(f"📊 并行分组: {len(groups)} 组")
    for gi, group in enumerate(groups):
        names = [segments[i].get("name", f"seg{i + 1}") for i in group]
        is_chain = len(group) == 1 and segments[group[0]].get(
            "chain_from_previous", False
        )
        mode = "链式（串行）" if is_chain else f"并行 x{len(group)}"
        eprint(f"   组{gi + 1} [{mode}]: {', '.join(names)}")
    eprint(f"{'─' * 50}")

    # ── 逐组执行 ──
    _progress("generate", 0.1, f"开始生成 {len(segments)} 段视频")
    # clip_paths 按段序保存，None 表示未完成
    clip_paths = [None] * len(segments)
    segment_results = []

    # 填入已有断点
    for idx, seg in enumerate(segments):
        name = seg.get("name", f"seg{idx + 1}")
        if name in existing_clips:
            clip = existing_clips[name]
            dur = get_video_duration(clip)
            clip_paths[idx] = clip
            segment_results.append(
                {
                    "name": name,
                    "ok": True,
                    "cached": True,
                    "duration": round(dur, 1),
                    "local_path": str(clip),
                }
            )

    try:
        prev_video_path = None

        # 确定之前已完成的段数，找到最后一个可用 prev_video
        for i, p in enumerate(clip_paths):
            if p is not None:
                prev_video_path = p

        for group_idx, group in enumerate(groups):
            # 确定本组需要生成的段（排除已有断点）
            to_generate = []
            for idx in group:
                seg = segments[idx]
                name = seg.get("name", f"seg{idx + 1}")
                if name not in existing_clips:
                    to_generate.append(idx)

            if not to_generate:
                eprint(f"\n📦 组{group_idx + 1}: 所有段已完成，跳过")
                # 更新 prev_video_path
                for idx in group:
                    if clip_paths[idx] is not None:
                        prev_video_path = clip_paths[idx]
                continue

            # 检查是否是链式段
            is_chain = len(group) == 1 and segments[group[0]].get(
                "chain_from_previous", False
            )

            if is_chain:
                # ── 链式段：需要前一段的尾帧 ──
                idx = group[0]
                seg = segments[idx]
                name = seg.get("name", f"seg{idx + 1}")

                # 准备 first_frame
                first_frame = seg.get("first_frame")
                # img2vid 模式优先使用分镜图
                if not first_frame and name in img2vid_map:
                    first_frame = img2vid_map[name]
                    eprint(f"\n🖼️→📹 [{name}] 使用分镜图作为首帧")
                if (
                    seg.get("chain_from_previous", False)
                    and prev_video_path
                    and not first_frame
                ):
                    frame_path = tmpdir / f"{name}_first_frame.jpg"
                    eprint(f"\n🔗 [{name}] 从上一段提取尾帧...")
                    if extract_last_frame(prev_video_path, frame_path):
                        first_frame = _file_url(frame_path)
                        eprint(f"   ✅ 首帧 URL: {first_frame}")
                    else:
                        segment_results.append(
                            {"name": name, "ok": False, "error": "提取尾帧失败"}
                        )
                        clip_paths[idx] = None
                        continue

                seg_info = {
                    "idx": idx + 1,
                    "name": name,
                    "prompt": seg.get("prompt", ""),
                    "model": seg.get("model")
                    or os.getenv("MODEL_VIDEO_NAME", DEFAULT_MODEL),
                    "duration": seg.get("duration", 5),
                    "ratio": seg.get("ratio", "16:9"),
                    "resolution": seg.get("resolution", "720p"),
                    "generate_audio": seg.get("generate_audio", False),
                    "first_frame": first_frame,
                    "last_frame": seg.get("last_frame"),
                    "seed": seg.get("seed"),
                    "ref_images": seg.get("ref_images", []),
                }

                eprint(f"\n🔗 组{group_idx + 1} [链式]: {name}")
                result = _generate_single_segment_with_retry(
                    seg_info, tmpdir, timeout, max_retries=2
                )

                if result["ok"]:
                    clip_paths[idx] = result["clip_path"]
                    prev_video_path = result["clip_path"]

                segment_results.append(result)

            else:
                # ── 并行组：同时提交所有段 ──
                eprint(
                    f"\n🚀 组{group_idx + 1} [并行 x{len(to_generate)}]: 开始提交..."
                )

                seg_infos = []
                for idx in to_generate:
                    seg = segments[idx]
                    name = seg.get("name", f"seg{idx + 1}")
                    # img2vid 模式：使用分镜图作为 first_frame
                    seg_first_frame = seg.get("first_frame")
                    if not seg_first_frame and name in img2vid_map:
                        seg_first_frame = img2vid_map[name]
                    seg_infos.append(
                        {
                            "idx": idx + 1,
                            "name": name,
                            "prompt": seg.get("prompt", ""),
                            "model": seg.get("model")
                            or os.getenv("MODEL_VIDEO_NAME", DEFAULT_MODEL),
                            "duration": seg.get("duration", 5),
                            "ratio": seg.get("ratio", "16:9"),
                            "resolution": seg.get("resolution", "720p"),
                            "generate_audio": seg.get("generate_audio", False),
                            "first_frame": seg_first_frame,
                            "last_frame": seg.get("last_frame"),
                            "seed": seg.get("seed"),
                            "ref_images": seg.get("ref_images", []),
                        }
                    )

                # 使用线程池并行执行
                with ThreadPoolExecutor(
                    max_workers=min(workers, len(seg_infos))
                ) as executor:
                    future_map = {
                        executor.submit(
                            _generate_single_segment_with_retry,
                            si,
                            tmpdir,
                            timeout,
                            max_retries=2,
                        ): si
                        for si in seg_infos
                    }

                    for future in as_completed(future_map):
                        result = future.result()
                        # 根据 name 找到原始 idx
                        orig_idx = None
                        for idx_in_group, idx_orig in enumerate(to_generate):
                            if (
                                segments[idx_orig].get("name", f"seg{idx_orig + 1}")
                                == result["name"]
                            ):
                                orig_idx = idx_orig
                                break

                        if result["ok"] and orig_idx is not None:
                            clip_paths[orig_idx] = result["clip_path"]

                        segment_results.append(result)

                # 更新 prev_video_path（取本组最后一个完成的段）
                for idx in group:
                    if clip_paths[idx] is not None:
                        prev_video_path = clip_paths[idx]

                eprint(f"✅ 组{group_idx + 1} 完成")

            # ── 保存状态（支持断点续跑）──
            state = {
                "title": title,
                "output_name": output_name,
                "fade": fade,
                "compress_cfg": compress_cfg,
                "bgm": bgm,
                "segments": segments,
                "clip_paths": [str(p) if p else None for p in clip_paths],
                "segment_results": segment_results,
            }
            save_workflow_state(tmpdir, state)

        # ── 检查结果 ──
        successful = [p for p in clip_paths if p is not None]
        if not successful:
            return {
                "ok": False,
                "title": title,
                "error": "所有段落均失败",
                "segments": len(segments),
                "segment_results": segment_results,
                "tmpdir": str(tmpdir),
            }

        if len(successful) < len(segments):
            eprint(f"\n⚠️  {len(successful)}/{len(segments)} 段成功，部分段落被跳过")

        # ── 后处理 ──
        _progress(
            "postprocess", 0.7, f"开始后处理 ({len(successful)}/{len(segments)} 段成功)"
        )
        post = _post_process(
            clip_paths,
            output_path,
            fade,
            no_compress,
            compress_cfg,
            effective_bgm,
            effective_subs,
            narration=sb_narration,
            sfx=sb_sfx,
            logo=sb_logo,
            auto_subtitle_model=auto_subtitle_model,
            auto_subtitle_lang=auto_subtitle_lang,
            quality=quality,
            subtitle_style=effective_subtitle_style,
        )

        if not post["ok"]:
            return {
                "ok": False,
                "title": title,
                "error": post["error"],
                "segments": len(segments),
                "successful": len(successful),
                "segment_results": segment_results,
                "tmpdir": str(tmpdir),
            }

        # 最终结果
        _progress("done", 1.0, f"工作流完成: {output_path}")
        eprint(f"\n{'=' * 50}")
        eprint(f"🎉 工作流 v2 完成!")
        eprint(f"   输出: {output_path}")
        eprint(f"   时长: {post['total_duration']:.1f}s")
        eprint(f"   大小: {post['size_mb']:.1f} MB")

        return {
            "ok": True,
            "title": title,
            "segments": len(segments),
            "successful": len(successful),
            "total_duration": post["total_duration"],
            "output": str(output_path),
            "size_mb": post["size_mb"],
            "bgm": effective_bgm if effective_bgm != "none" else None,
            "subtitles": len(effective_subs) if effective_subs else 0,
            "narration": sb_narration is not None,
            "sfx": sb_sfx is not None,
            "logo": sb_logo is not None,
            "segment_results": segment_results,
            "tmpdir": str(tmpdir),
        }

    except Exception as e:
        return {
            "ok": False,
            "title": title,
            "error": str(e),
            "segment_results": segment_results,
            "tmpdir": str(tmpdir),
        }
    finally:
        # 清理临时文件（设置 GENSTUDIO_KEEP_TEMP 可保留）
        if os.getenv("GENSTUDIO_KEEP_TEMP"):
            eprint(f"📁 临时文件保留: {tmpdir}")
        else:
            eprint(f"🧹 清理临时文件: {tmpdir}")
            try:
                shutil.rmtree(tmpdir, ignore_errors=True)
            except Exception:
                pass


# ── 异步模式：仅提交任务 ────────────────────────────────────────────────────


def run_async_submit(storyboard_path):
    """
    --async 模式：仅提交所有生成任务，打印 task_id 后退出。
    不等待完成，状态保存到 tmpdir 的 workflow_state.json。
    """
    sb_path = Path(storyboard_path)
    if not sb_path.exists():
        return {"ok": False, "error": f"分镜文件不存在: {storyboard_path}"}

    with open(sb_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    title = sb.get("title", "untitled")
    segments = sb.get("segments", [])

    if not segments:
        return {"ok": False, "error": "分镜中无 segments"}

    tmpdir = Path(tempfile.mkdtemp(prefix=f"genstudio_async_{title}_"))

    eprint(f"🚀 异步模式: 仅提交任务")
    eprint(f"   段数: {len(segments)}")
    eprint(f"   临时目录: {tmpdir}")

    # 检查断点
    existing_clips = {}
    for seg in segments:
        name = seg.get("name", f"seg{segments.index(seg) + 1}")
        clip = tmpdir / f"{name}.mp4"
        if clip.exists() and clip.stat().st_size > 0:
            existing_clips[name] = str(clip)

    task_ids = []
    task_details = []

    # 注意：异步模式下不支持 chain_from_previous（因为需要前段完成）
    for idx, seg in enumerate(segments, 1):
        name = seg.get("name", f"seg{idx}")
        prompt = seg.get("prompt", "")

        if name in existing_clips:
            eprint(f"   ⏭️  [{name}] 已存在，跳过")
            task_details.append(
                {"name": name, "status": "cached", "clip": existing_clips[name]}
            )
            continue

        if seg.get("chain_from_previous", False):
            eprint(f"   ⚠️  [{name}] chain_from_previous 在异步模式下不支持，跳过")
            task_details.append(
                {
                    "name": name,
                    "status": "skipped",
                    "error": "chain_from_previous 不支持异步",
                }
            )
            continue

        result = create_video_task(
            prompt=prompt,
            model=seg.get("model") or os.getenv("MODEL_VIDEO_NAME", DEFAULT_MODEL),
            duration=seg.get("duration", 5),
            ratio=seg.get("ratio", "16:9"),
            resolution=seg.get("resolution", "720p"),
            first_frame=seg.get("first_frame"),
            last_frame=seg.get("last_frame"),
            ref_images=seg.get("ref_images") or None,
            generate_audio=seg.get("generate_audio", False),
            seed=seg.get("seed"),
        )

        if "id" in result:
            task_id = result["id"]
            task_ids.append(task_id)
            eprint(f"   ✅ [{name}] 已提交: {task_id}")
            task_details.append(
                {"name": name, "status": "submitted", "task_id": task_id}
            )
        else:
            err = result.get("error", json.dumps(result, ensure_ascii=False)[:200])
            eprint(f"   ❌ [{name}] 提交失败: {err}")
            task_details.append({"name": name, "status": "failed", "error": err})

    # 保存状态
    state = {
        "title": title,
        "output_name": sb.get("output", f"{title}.mp4"),
        "fade": sb.get("fade", 0.5),
        "compress_cfg": sb.get("compress", {"crf": 28, "scale": "1280x720"}),
        "segments": segments,
        "task_details": task_details,
        "task_ids": task_ids,
    }
    save_workflow_state(tmpdir, state)

    eprint(f"\n📋 已提交 {len(task_ids)} 个任务")
    eprint(f"📁 状态目录: {tmpdir}")
    eprint(
        f"   恢复命令: python workflow.py run --resume {tmpdir} -s {storyboard_path}"
    )

    return {
        "ok": True,
        "mode": "async_submit",
        "tmpdir": str(tmpdir),
        "task_ids": task_ids,
        "task_details": task_details,
        "resume_command": f"python workflow.py run --resume {tmpdir} -s {storyboard_path}",
    }


# ── CLI ─────────────────────────────────────────────────────────────────────


def cmd_run(args):
    # Helper: parse JSON from file or inline string
    def _parse_json_arg(val):
        if val is None:
            return None
        p = Path(val)
        if p.exists():
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return None

    # Parse narration
    narration = _parse_json_arg(args.narration)

    # Parse sfx
    sfx = _parse_json_arg(args.sfx)

    # Parse logo (path string or JSON config)
    logo = None
    if args.logo:
        logo_path = Path(args.logo)
        if logo_path.exists() or not args.logo.startswith("{"):
            logo = args.logo  # treat as path
        else:
            try:
                logo = json.loads(args.logo)
            except json.JSONDecodeError:
                logo = args.logo  # fallback as path

    # Parse subtitles JSON if provided
    subs = None
    if args.subtitles:
        subs = _parse_json_arg(args.subtitles)
        if subs is None:
            eprint(f"❌ 字幕参数无效: {args.subtitles}")
            sys.exit(1)

    # --async 模式：仅提交
    if args.async_submit:
        result = run_async_submit(args.storyboard)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result.get("ok") else 1)

    # 正常模式（支持 --resume 断点续跑）
    result = run_workflow(
        storyboard_path=args.storyboard,
        no_compress=args.no_compress,
        timeout=args.timeout,
        bgm=args.bgm,
        subtitles=subs,
        resume_tmpdir=args.resume,
        workers=args.workers,
        narration=narration,
        sfx=sfx,
        logo=logo,
        auto_subtitle_model=args.auto_subtitle
        if hasattr(args, "auto_subtitle") and args.auto_subtitle
        else None,
        auto_subtitle_lang=getattr(args, "auto_subtitle_lang", "zh") or "zh",
        img2vid=args.img2vid,
        image_size=args.image_size,
        quality=getattr(args, "quality", None),
        subtitle_style=_parse_json_arg(getattr(args, "subtitle_style", None)),
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result.get("ok") else 1)


def cmd_extract_frame(args):
    input_path = Path(args.input)
    if not input_path.exists():
        print(
            json.dumps(
                {"ok": False, "error": f"文件不存在: {args.input}"}, ensure_ascii=False
            )
        )
        sys.exit(1)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if extract_last_frame(input_path, output_path):
        print(
            json.dumps(
                {"ok": True, "input": str(input_path), "output": str(output_path)},
                ensure_ascii=False,
            )
        )
    else:
        print(json.dumps({"ok": False, "error": "提取尾帧失败"}, ensure_ascii=False))
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Gen Studio Workflow v2 — 并行视频生成 + 拼接 + 断点续跑",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 基本运行
  python workflow.py run -s storyboard.json

  # 跳过压缩
  python workflow.py run -s storyboard.json --no-compress

  # 自定义超时和并行线程
  python workflow.py run -s storyboard.json --timeout 1800 --workers 8

  # BGM + 字幕
  python workflow.py run -s storyboard.json --bgm cinematic --subtitles subs.json

  # 断点续跑
  python workflow.py run -s storyboard.json --resume /tmp/genstudio_xxx

  # 异步模式：仅提交任务
  python workflow.py run -s storyboard.json --async

  # 提取尾帧
  python workflow.py extract-frame -i clip.mp4 -o frame.jpg
        """,
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # run subcommand
    run_parser = subparsers.add_parser("run", help="运行分镜工作流")
    run_parser.add_argument(
        "-s", "--storyboard", required=True, help="分镜 JSON 文件路径"
    )
    run_parser.add_argument("--no-compress", action="store_true", help="跳过压缩")
    run_parser.add_argument(
        "-t", "--timeout", type=int, default=1200, help="每段超时秒数 (默认 1200)"
    )
    run_parser.add_argument(
        "--bgm",
        choices=BGM_STYLES,
        default="none",
        help="背景音乐风格: none/ambient/energetic/cinematic/chill/piano (默认 none)",
    )
    run_parser.add_argument(
        "--subtitles", metavar="FILE_OR_JSON", help="字幕 JSON 文件路径或内联 JSON 数组"
    )
    run_parser.add_argument(
        "--narration",
        metavar="FILE_OR_JSON",
        help="旁白配置 JSON 文件或内联 JSON (含 segments 数组)",
    )
    run_parser.add_argument(
        "--sfx",
        metavar="FILE_OR_JSON",
        help="音效配置 JSON 文件或内联 JSON (含 file/start 字段)",
    )
    run_parser.add_argument(
        "--logo",
        metavar="PATH_OR_JSON",
        help="LOGO 图片路径或 JSON 配置 {path,position,scale}",
    )
    run_parser.add_argument(
        "--auto-subtitle",
        metavar="MODEL_SIZE",
        help="自动用 Whisper 生成字幕 (tiny/base/small/medium/large, 默认 base)",
    )
    run_parser.add_argument(
        "--auto-subtitle-lang", default="zh", help="自动字幕语言代码 (默认: zh)"
    )
    # v2 新增参数
    run_parser.add_argument(
        "--async",
        dest="async_submit",
        action="store_true",
        help="异步模式：仅提交所有生成任务，打印 task_id 后退出",
    )
    run_parser.add_argument(
        "--resume",
        metavar="TMPDIR",
        help="断点续跑：指定之前的临时目录路径，复用已生成的段",
    )
    run_parser.add_argument(
        "-w", "--workers", type=int, default=4, help="并行生成线程数 (默认 4)"
    )
    # img2vid 模式参数
    run_parser.add_argument(
        "--img2vid",
        action="store_true",
        help="启用图生视频模式：先生成分镜图，再用分镜图生成视频",
    )
    run_parser.add_argument(
        "--image-size",
        default=DEFAULT_IMAGE_SIZE,
        help=f"分镜图尺寸 WIDTHxHEIGHT (默认 {DEFAULT_IMAGE_SIZE})",
    )
    run_parser.add_argument(
        "--quality",
        choices=list(QUALITY_PRESETS.keys()),
        default=None,
        help="压缩质量档位: high(crf=18)/medium(crf=23)/low(crf=28)，覆盖 compress.crf",
    )
    run_parser.add_argument(
        "--subtitle-style",
        metavar="JSON",
        default=None,
        help='字幕样式 JSON，如 \'{"fontsize":48,"fontcolor":"yellow","y_position":"h*0.9-text_h"}\'',
    )

    # extract-frame subcommand
    ef_parser = subparsers.add_parser("extract-frame", help="提取视频尾帧")
    ef_parser.add_argument("-i", "--input", required=True, help="输入视频文件")
    ef_parser.add_argument("-o", "--output", required=True, help="输出帧图片路径")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "run":
        cmd_run(args)
    elif args.command == "extract-frame":
        cmd_extract_frame(args)


if __name__ == "__main__":
    main()
