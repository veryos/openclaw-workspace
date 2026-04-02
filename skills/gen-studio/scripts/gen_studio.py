#!/usr/bin/env python3
"""
Gen Studio — 统一图像/视频生成脚本
Seedream (图像) + Seedance (视频)
"""

import os
import sys
import json
import time
import argparse
import urllib.request
import urllib.parse
import tempfile
import subprocess
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.resolve()
SKILL_DIR = SCRIPT_DIR.parent
OUTPUT_DIR = SKILL_DIR

# === Image Generation (Seedream via volcengine SDK) ===

def handle_image(args):
    try:
        from volcenginesdkarkruntime import Ark
    except ImportError:
        return _err("缺少 volcenginesdkarkruntime，请运行: pip install volcenginesdkarkruntime")

    api_key = os.getenv("MODEL_IMAGE_API_KEY") or os.getenv("ARK_API_KEY")
    if not api_key:
        return _err("需要 MODEL_IMAGE_API_KEY 或 ARK_API_KEY 环境变量")

    model = args.model or os.getenv("MODEL_IMAGE_NAME", "doubao-seedream-4-5-251128")
    prompt = args.prompt
    width = getattr(args, 'width', 1024)
    height = getattr(args, 'height', 1024)
    output = getattr(args, 'output', None)

    client = Ark(api_key=api_key)

    try:
        # Use generate with size parameter if width/height specified
        kwargs = {"model": model, "prompt": prompt, "size": f"{width}x{height}"}
        response = client.images.generate(**kwargs)
    except TypeError:
        # Fallback for older SDK versions
        try:
            response = client.images.generate(model=model, prompt=prompt)
        except Exception as e:
            return _err(f"图像生成失败: {e}")
    except Exception as e:
        return _err(f"图像生成失败: {e}")

    if not response.data:
        return _err("未返回图像数据")

    image_info = response.data[0]
    image_url = getattr(image_info, 'url', None) or getattr(image_info, 'b64_json', None)

    if not image_url:
        return _err("图像 URL 为空")

    # Download image
    if output:
        filepath = Path(output).expanduser().resolve()
        filepath.parent.mkdir(parents=True, exist_ok=True)
    else:
        timestamp = int(time.time())
        filepath = Path(OUTPUT_DIR) / f"generated_image_{timestamp}.png"

    if image_url.startswith("http"):
        try:
            urllib.request.urlretrieve(image_url, str(filepath))
        except Exception as e:
            return _err(f"下载失败: {e}")
        local_path = str(filepath)
        result_url = image_url
    else:
        # b64_json
        import base64
        local_path = str(filepath)
        with open(filepath, 'wb') as f:
            f.write(base64.b64decode(image_url))
        result_url = f"file://{local_path}"

    return {"ok": True, "type": "image", "url": result_url, "local_path": local_path}


# === Video Generation (Seedance via REST API) ===

VIDEO_API_BASE = "https://ark.cn-beijing.volces.com/api/v3"

def _video_headers():
    api_key = os.getenv("MODEL_VIDEO_API_KEY") or os.getenv("ARK_API_KEY")
    if not api_key:
        return None
    return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}


def _upload_image(url_or_path):
    """Upload image and return upload_id or original URL if already uploaded."""
    if url_or_path.startswith(("http://", "https://")):
        return url_or_path
    # Upload local file (would need actual upload endpoint)
    return url_or_path


def video_create_task(prompt, model="doubao-seedance-1-5-pro-251215",
                      duration=5, ratio="16:9", resolution="720p",
                      first_frame=None, last_frame=None,
                      ref_images=None, ref_videos=None, ref_audios=None,
                      generate_audio=True, no_watermark=False, seed=None):
    headers = _video_headers()
    if not headers:
        return {"ok": False, "error": "需要 MODEL_VIDEO_API_KEY 或 ARK_API_KEY"}

    url = f"{VIDEO_API_BASE}/contents/generations/tasks"
    content = [{"type": "text", "text": prompt}]

    if first_frame:
        content.append({"type": "image_url", "image_url": {"url": first_frame}})
    if last_frame:
        content.append({"type": "image_url", "image_url": {"url": last_frame}})
    if ref_images:
        for img in ref_images:
            content.append({"type": "image_url", "image_url": {"url": img}})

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

    import requests
    resp = requests.post(url, headers=headers, json=data, timeout=30)
    return resp.json()


def video_query_task(task_id):
    headers = _video_headers()
    if not headers:
        return {"ok": False, "error": "需要 API Key"}

    import requests
    url = f"{VIDEO_API_BASE}/contents/generations/tasks/{task_id}"
    resp = requests.get(url, headers=headers, timeout=30)
    return resp.json()


def video_wait(task_id, timeout=1200):
    import requests
    start = time.time()
    while time.time() - start < timeout:
        result = video_query_task(task_id)
        status = result.get("status")
        print(f"状态: {status}...", file=sys.stderr)
        if status == "succeeded":
            return result
        elif status == "failed":
            print(f"失败: {json.dumps(result, ensure_ascii=False)}", file=sys.stderr)
            return result
        time.sleep(5)
    print("轮询超时，任务仍在处理中", file=sys.stderr)
    return {"ok": True, "type": "video", "task_id": task_id, "status": "pending"}


def _download_video(url, name="video"):
    """Download video and return local path."""
    timestamp = int(time.time())
    filepath = Path(OUTPUT_DIR) / f"{name}_{timestamp}.mp4"
    try:
        urllib.request.urlretrieve(url, str(filepath))
        return str(filepath)
    except Exception as e:
        print(f"视频下载失败: {e}", file=sys.stderr)
        return None


def handle_video(args):
    if args.query:
        return _handle_video_query(args.query)

    model = args.model or os.getenv("MODEL_VIDEO_NAME", "doubao-seedance-1-5-pro-251215")
    prompt = args.prompt
    duration = getattr(args, 'duration', 5)
    ratio = getattr(args, 'ratio', '16:9')
    resolution = getattr(args, 'resolution', '720p')
    first_frame = getattr(args, 'first_frame', None)
    last_frame = getattr(args, 'last_frame', None)
    ref_images = getattr(args, 'ref_images', None) or []
    ref_videos = getattr(args, 'ref_videos', None) or []
    ref_audios = getattr(args, 'ref_audios', None) or []
    generate_audio = getattr(args, 'generate_audio', False)
    no_watermark = getattr(args, 'no_watermark', False)
    seed = getattr(args, 'seed', None)
    timeout = getattr(args, 'timeout', 1200)

    print(f"创建视频任务: {prompt}", file=sys.stderr)
    result = video_create_task(
        prompt=prompt, model=model, duration=duration, ratio=ratio,
        resolution=resolution, first_frame=first_frame, last_frame=last_frame,
        ref_images=ref_images, ref_videos=ref_videos, ref_audios=ref_audios,
        generate_audio=generate_audio, no_watermark=no_watermark, seed=seed
    )

    if "id" not in result:
        error_msg = json.dumps(result, ensure_ascii=False)
        return _err(f"任务创建失败: {error_msg}")

    task_id = result["id"]
    print(f"任务 ID: {task_id}", file=sys.stderr)

    final = video_wait(task_id, timeout)

    if final.get("status") == "succeeded":
        # Extract video URL from response
        video_url = None
        content = final.get("content", {})
        if isinstance(content, dict):
            video_url = content.get("video_url") or content.get("url")
        elif isinstance(content, list):
            for item in content:
                if item.get("type") == "video_url":
                    video_url = item.get("video_url") or item.get("url")
                    break

        if not video_url:
            # Try to find URL anywhere in response
            result_str = json.dumps(final)
            print(f"完整响应: {result_str}", file=sys.stderr)
            return _err("任务成功但未找到视频 URL，请用 --query 查询")

        # Download video
        local_path = _download_video(video_url, args.name if hasattr(args, 'name') else "video")

        out = {"ok": True, "type": "video", "task_id": task_id, "status": "succeeded", "video_url": video_url}
        if local_path:
            out["local_path"] = local_path
        return out

    elif final.get("status") == "failed":
        return {"ok": False, "type": "video", "task_id": task_id, "status": "failed", "error": final}

    # Pending (timeout)
    return {"ok": True, "type": "video", "task_id": task_id, "status": "pending"}


def _handle_video_query(task_id):
    print(f"查询任务: {task_id}", file=sys.stderr)
    result = video_query_task(task_id)
    status = result.get("status", "unknown")

    if status == "succeeded":
        video_url = None
        content = result.get("content", {})
        if isinstance(content, dict):
            video_url = content.get("video_url") or content.get("url")
        elif isinstance(content, list):
            for item in content:
                if item.get("type") == "video_url":
                    video_url = item.get("video_url") or item.get("url")
                    break

        out = {"ok": True, "type": "video", "task_id": task_id, "status": "succeeded", "video_url": video_url}
        if video_url:
            local_path = _download_video(video_url, "video")
            if local_path:
                out["local_path"] = local_path
        return out
    else:
        return {"ok": True, "type": "video", "task_id": task_id, "status": status, "detail": result}


def _err(msg):
    return {"ok": False, "error": msg}


def main():
    parser = argparse.ArgumentParser(description="Gen Studio — 统一图像/视频生成工具")
    subparsers = parser.add_subparsers(dest="mode", help="生成模式")

    # Image subcommand
    img_parser = subparsers.add_parser("image", help="图像生成 (Seedream)")
    img_parser.add_argument("-p", "--prompt", required=True, help="提示词")
    img_parser.add_argument("-m", "--model", help="模型名")
    img_parser.add_argument("-o", "--output", help="输出文件路径")
    img_parser.add_argument("-W", "--width", type=int, default=1024, help="宽度")
    img_parser.add_argument("-H", "--height", type=int, default=1024, help="高度")

    # Video subcommand
    vid_parser = subparsers.add_parser("video", help="视频生成 (Seedance)")
    vid_parser.add_argument("-p", "--prompt", help="提示词")
    vid_parser.add_argument("-m", "--model", help="模型名")
    vid_parser.add_argument("-n", "--name", default="video", help="视频标识名")
    vid_parser.add_argument("-r", "--ratio", default="16:9", help="画面比例")
    vid_parser.add_argument("-d", "--duration", type=int, default=5, help="时长(秒)")
    vid_parser.add_argument("--resolution", default="720p", help="分辨率")
    vid_parser.add_argument("--first-frame", help="首帧图片 URL")
    vid_parser.add_argument("--last-frame", help="尾帧图片 URL")
    vid_parser.add_argument("--ref-images", nargs="*", help="参考图 URL")
    vid_parser.add_argument("--ref-videos", nargs="*", help="参考视频 URL")
    vid_parser.add_argument("--ref-audios", nargs="*", help="参考音频 URL")
    vid_parser.add_argument("--generate-audio", action="store_true", help="生成音频")
    vid_parser.add_argument("--no-watermark", action="store_true", help="去水印")
    vid_parser.add_argument("--seed", type=int, help="随机种子")
    vid_parser.add_argument("-t", "--timeout", type=int, default=1200, help="超时(秒)")
    vid_parser.add_argument("--query", help="查询任务 ID")

    args = parser.parse_args()

    if not args.mode:
        parser.print_help()
        sys.exit(1)

    if args.mode == "image":
        result = handle_image(args)
    elif args.mode == "video":
        if not args.prompt and not args.query:
            vid_parser.error("需要 -p/--prompt 或 --query")
        result = handle_video(args)
    else:
        parser.print_help()
        sys.exit(1)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()
