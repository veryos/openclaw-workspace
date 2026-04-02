#!/usr/bin/env python3
"""
auto_subtitle.py — 用 OpenAI Whisper 从音频/视频文件自动生成 SRT 字幕。

用法:
  python auto_subtitle.py -i video.mp4 -o subs.srt
  python auto_subtitle.py -i audio.mp3 -o subs.srt --model small --language zh
  python auto_subtitle.py -i video.mp4 --output-dir ./subs/

支持:
  - 直接从音频文件识别
  - 从视频提取音频后识别（ffmpeg）
  - 指定 Whisper 模型大小
  - 指定语言代码
  - 首次运行自动下载模型（需联网）
"""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def check_whisper_installed():
    """检查 whisper 是否可用。"""
    try:
        r = subprocess.run(["whisper", "--help"], capture_output=True, timeout=10)
        return r.returncode == 0
    except FileNotFoundError:
        return False
    except Exception:
        return False


def extract_audio(video_path, output_audio):
    """用 ffmpeg 从视频提取音频为 WAV。"""
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-vn",                    # 去掉视频
        "-acodec", "pcm_s16le",   # WAV 格式
        "-ar", "16000",           # 16kHz，whisper 推荐
        "-ac", "1",               # 单声道
        str(output_audio),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg 提取音频失败:\n{result.stderr[-500:]}")
    return output_audio


def generate_subtitles(media_path, output_srt_path, model_size="base", language="zh"):
    """
    用 Whisper 从媒体文件生成 SRT 字幕。

    Args:
        media_path: 音频或视频文件路径
        output_srt_path: 输出 SRT 文件路径
        model_size: whisper 模型大小 (tiny/base/small/medium/large)
        language: 语言代码 (zh/en/ja/...)

    Returns:
        dict: {"ok": True, "srt_path": ..., "model": ...} 或 {"ok": False, "error": ...}
    """
    media_path = Path(media_path)
    if not media_path.exists():
        return {"ok": False, "error": f"文件不存在: {media_path}"}

    output_srt_path = Path(output_srt_path)
    output_srt_path.parent.mkdir(parents=True, exist_ok=True)

    # 判断是否是视频文件（需要先提取音频）
    video_exts = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv", ".wmv", ".m4v"}
    is_video = media_path.suffix.lower() in video_exts

    audio_for_whisper = None
    temp_dir = None

    try:
        if is_video:
            # 从视频提取音频
            print(f"🎬 检测到视频文件，提取音频中...", file=sys.stderr)
            temp_dir = tempfile.mkdtemp(prefix="whisper_audio_")
            audio_for_whisper = Path(temp_dir) / "extracted_audio.wav"
            extract_audio(media_path, audio_for_whisper)
            input_for_whisper = str(audio_for_whisper)
        else:
            input_for_whisper = str(media_path)

        # 检查是否是首次运行（模型缓存）
        model_cache_dir = Path.home() / ".cache" / "whisper"
        model_cached = model_cache_dir.exists() and any(model_cache_dir.glob(f"{model_size}*"))

        if not model_cached:
            size_map = {'tiny': '75MB', 'base': '150MB', 'small': '500MB',
                        'medium': '1.5GB', 'large': '3GB'}
            est = size_map.get(model_size, '?')
            print(
                f"⬇️  首次使用 {model_size} 模型，需要下载（约 {est}），请耐心等待...",
                file=sys.stderr,
            )

        # 运行 whisper CLI
        output_dir = output_srt_path.parent
        print(
            f"🎙️  Whisper 识别中 (model={model_size}, lang={language})...",
            file=sys.stderr,
        )
        cmd = [
            "whisper",
            str(input_for_whisper),
            "--model", model_size,
            "--language", language,
            "--output_format", "srt",
            "--output_dir", str(output_dir),
            "--verbose", "False",  # 减少输出
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        if result.returncode != 0:
            return {"ok": False, "error": f"Whisper 识别失败:\n{result.stderr[-500:]}"}

        # whisper 输出文件名 = 输入文件名（不含后缀）.srt
        # 对于提取的音频，输出名是 extracted_audio.srt
        if is_video:
            whisper_output = output_dir / "extracted_audio.srt"
        else:
            whisper_output = output_dir / (media_path.stem + ".srt")

        if not whisper_output.exists():
            # 尝试找任何 srt 文件
            srt_files = list(output_dir.glob("*.srt"))
            if srt_files:
                whisper_output = srt_files[-1]  # 取最新的
            else:
                return {"ok": False, "error": "Whisper 未生成 SRT 文件"}

        # 移动/重命名为目标路径
        if whisper_output != output_srt_path:
            import shutil
            shutil.move(str(whisper_output), str(output_srt_path))

        # 清理 whisper 生成的其他格式（txt, vtt 等）
        if is_video:
            stem = "extracted_audio"
        else:
            stem = media_path.stem
        for ext in [".txt", ".vtt", ".tsv", ".json"]:
            extra = output_dir / f"{stem}{ext}"
            if extra.exists() and extra != output_srt_path:
                extra.unlink()

        return {
            "ok": True,
            "srt_path": str(output_srt_path),
            "model": model_size,
            "language": language,
        }

    finally:
        # 清理临时音频
        if temp_dir:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)


def parse_srt_to_json(srt_path):
    """
    将 SRT 文件解析为 workflow 字幕 JSON 格式。

    Returns:
        list: [{"start": 0.0, "end": 3.5, "text": "..."}]
    """
    subs = []
    srt_path = Path(srt_path)
    if not srt_path.exists():
        return subs

    content = srt_path.read_text(encoding="utf-8")
    blocks = content.strip().split("\n\n")

    for block in blocks:
        lines = block.strip().split("\n")
        if len(lines) < 3:
            continue

        # 解析时间轴 (行 1 是序号, 行 2 是时间)
        time_line = lines[1]
        try:
            time_parts = time_line.split(" --> ")
            start_str = time_parts[0].strip().replace(",", ".")
            end_str = time_parts[1].strip().replace(",", ".")
            start = _parse_timestamp(start_str)
            end = _parse_timestamp(end_str)
        except (ValueError, IndexError):
            continue

        # 解析文本（可能有空行分隔的多行文本）
        text = "\n".join(lines[2:]).strip()
        # 移除 HTML 标签（whisper 有时会输出）
        text = _strip_html(text)

        if text:
            subs.append({"start": start, "end": end, "text": text})

    return subs


def _parse_timestamp(ts):
    """解析 SRT 时间戳 '00:01:23.456' -> 秒数 float"""
    parts = ts.split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    elif len(parts) == 2:
        m, s = parts
        return int(m) * 60 + float(s)
    return float(ts)


def _strip_html(text):
    """移除简单 HTML 标签。"""
    import re
    return re.sub(r"<[^>]+>", "", text)


def main():
    parser = argparse.ArgumentParser(
        description="用 Whisper 自动生成 SRT 字幕",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从视频生成字幕
  python auto_subtitle.py -i video.mp4 -o subs.srt

  # 指定模型和语言
  python auto_subtitle.py -i audio.mp3 -o subs.srt --model small --language en

  # 仅提取音频后识别（自动检测）
  python auto_subtitle.py -i clip.mp4 --output-dir ./subs/

模型大小说明:
  tiny   ~75MB   最快，精度最低（英文基本可用）
  base   ~150MB  中文够用（默认）
  small  ~500MB  中等精度
  medium ~1.5GB  高精度
  large  ~3GB    最高精度（需要大量内存）
        """,
    )
    parser.add_argument("-i", "--input", required=True, help="输入音频/视频文件路径")
    parser.add_argument("-o", "--output", help="输出 SRT 文件路径（默认与输入同名 .srt）")
    parser.add_argument("--output-dir", help="输出目录（与 --output 互斥）")
    parser.add_argument("--model", choices=["tiny", "base", "small", "medium", "large"],
                        default="base", help="Whisper 模型大小 (默认: base)")
    parser.add_argument("--language", default="zh", help="语言代码 (默认: zh)")
    parser.add_argument("--json", action="store_true",
                        help="输出 JSON 格式字幕（适用于 workflow --subtitles 参数）")

    args = parser.parse_args()

    if not check_whisper_installed():
        print("❌ whisper 未安装。请运行: pip install openai-whisper", file=sys.stderr)
        sys.exit(1)

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"❌ 文件不存在: {input_path}", file=sys.stderr)
        sys.exit(1)

    # 确定输出路径
    if args.output:
        output_srt = Path(args.output)
    elif args.output_dir:
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_srt = output_dir / (input_path.stem + ".srt")
    else:
        output_srt = input_path.parent / (input_path.stem + ".srt")

    result = generate_subtitles(
        media_path=str(input_path),
        output_srt_path=str(output_srt),
        model_size=args.model,
        language=args.language,
    )

    if not result["ok"]:
        print(f"❌ {result['error']}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        # 输出 JSON 格式
        subs = parse_srt_to_json(result["srt_path"])
        print(json.dumps(subs, ensure_ascii=False, indent=2))
    else:
        # 输出 SRT 文件内容
        srt_content = Path(result["srt_path"]).read_text(encoding="utf-8")
        print(srt_content)
        print(f"\n✅ 字幕已生成: {result['srt_path']}", file=sys.stderr)

    sys.exit(0)


if __name__ == "__main__":
    main()
