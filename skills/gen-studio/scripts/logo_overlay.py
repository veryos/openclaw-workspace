#!/usr/bin/env python3
"""
Gen Studio Logo Overlay — 在视频指定位置、指定时间段叠加图片（LOGO/品牌标识）

独立可用，不依赖 workflow.py。

用法:
  python logo_overlay.py -i video.mp4 -o output.mp4 --logo logo.png
  python logo_overlay.py -i video.mp4 -o output.mp4 --logo logo.png --position top-right --scale 80
  python logo_overlay.py -i video.mp4 -o output.mp4 --logo logo.png --start 3 --end 10
  python logo_overlay.py -i video.mp4 -o output.mp4 --logo logo.png --position bottom-left --padding 20

支持透明 PNG，自动缩放，支持时间区间显示/隐藏。
"""

import argparse
import subprocess
import sys
from pathlib import Path


def eprint(*args, **kwargs):
    print(*args, file=sys.stderr, **kwargs)


# Position presets: (x_expr, y_expr) using ffmpeg overlay filter expressions
POSITIONS = {
    "top-left": ("10", "10"),
    "top-right": "main_w-overlay_w-10",
    "bottom-left": "10",
    "bottom-right": ("main_w-overlay_w-10", "main_h-overlay_h-10"),
    "center": ("(main_w-overlay_w)/2", "(main_h-overlay_h)/2"),
}


def build_overlay_filter(logo_path, position, scale, padding, start, end):
    """Build the ffmpeg overlay filter string."""
    pos = POSITIONS.get(position, POSITIONS["top-left"])

    # Resolve position coordinates
    if isinstance(pos, tuple):
        x, y = pos
    else:
        # Single value means x only, y is inferred
        x, y = pos, "10"

    # Replace hardcoded margin with padding value
    x = str(x).replace("10", str(padding))
    y = str(y).replace("10", str(padding))

    # Scale logo
    if scale > 0:
        # scale is percentage of video width
        # Using eval for scale based on video width
        vf_in = f"[1:v]scale=iw*{scale}/100:-1[logo]"
        overlay_expr = f"[0:v][logo]overlay=x='{x}':y='{y}'"
    else:
        vf_in = ""
        overlay_expr = f"[0:v][1:v]overlay=x='{x}':y='{y}'"

    # Time enable
    if start is not None or end is not None:
        s = start if start is not None else 0
        e = end if end is not None else 99999
        overlay_expr += f":enable='between(t,{s},{e})'"

    if vf_in:
        return f"{vf_in};{overlay_expr}"
    return overlay_expr


def overlay_logo(input_path, output_path, logo_path, position="top-left",
                 scale=0, padding=10, start=None, end=None):
    """Overlay a logo image onto a video."""
    inp = Path(input_path)
    logo = Path(logo_path)
    out = Path(output_path)

    if not inp.exists():
        return {"ok": False, "error": f"输入视频不存在: {input_path}"}
    if not logo.exists():
        return {"ok": False, "error": f"LOGO 文件不存在: {logo_path}"}

    out.parent.mkdir(parents=True, exist_ok=True)

    vf = build_overlay_filter(logo_path, position, scale, padding, start, end)

    cmd = [
        "ffmpeg", "-y",
        "-i", str(inp),
        "-i", str(logo),
        "-filter_complex", vf,
        "-c:v", "libx264", "-crf", "18",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(out),
    ]

    eprint(f"🖼️  叠加 LOGO: {logo_path} → 位置={position}, 缩放={scale}%")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        eprint(f"❌ LOGO 叠加失败:\n{result.stderr[-500:]}")
        return {"ok": False, "error": result.stderr[-300:]}

    size_mb = out.stat().st_size / 1024 / 1024
    eprint(f"✅ 完成! 输出: {out} ({size_mb:.1f} MB)")
    return {"ok": True, "output": str(out), "size_mb": round(size_mb, 1)}


def main():
    parser = argparse.ArgumentParser(
        description="Gen Studio Logo Overlay — 视频叠加 LOGO/品牌标识",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
位置选项:
  top-left     左上角（默认）
  top-right    右上角
  bottom-left  左下角
  bottom-right 右下角
  center       居中

示例:
  # 基本用法：左上角叠加 LOGO
  python logo_overlay.py -i video.mp4 -o output.mp4 --logo logo.png

  # 右下角，缩放为视频宽度的 8%
  python logo_overlay.py -i video.mp4 -o output.mp4 --logo logo.png --position bottom-right --scale 8

  # 仅在第 3-10 秒显示 LOGO
  python logo_overlay.py -i video.mp4 -o output.mp4 --logo logo.png --start 3 --end 10

  # 自定义边距
  python logo_overlay.py -i video.mp4 -o output.mp4 --logo logo.png --padding 30
        """,
    )
    parser.add_argument("-i", "--input", required=True, help="输入视频文件")
    parser.add_argument("-o", "--output", required=True, help="输出视频文件")
    parser.add_argument("--logo", required=True, help="LOGO 图片路径（支持透明 PNG）")
    parser.add_argument("--position", default="top-left",
                        choices=["top-left", "top-right", "bottom-left", "bottom-right", "center"],
                        help="LOGO 位置（默认 top-left）")
    parser.add_argument("--scale", type=int, default=0,
                        help="LOGO 缩放比例，占视频宽度的百分比（如 8 表示 8%%，0=原始尺寸）")
    parser.add_argument("--padding", type=int, default=10,
                        help="边距像素（默认 10）")
    parser.add_argument("--start", type=float, default=None,
                        help="LOGO 出现时间（秒），不指定则从头开始")
    parser.add_argument("--end", type=float, default=None,
                        help="LOGO 消失时间（秒），不指定则到视频结尾")

    args = parser.parse_args()

    result = overlay_logo(
        input_path=args.input,
        output_path=args.output,
        logo_path=args.logo,
        position=args.position,
        scale=args.scale,
        padding=args.padding,
        start=args.start,
        end=args.end,
    )

    import json
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()
