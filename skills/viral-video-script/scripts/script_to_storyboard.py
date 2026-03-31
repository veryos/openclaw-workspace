#!/usr/bin/env python3
"""
viral-video-script → gen-studio storyboard.json 转换器

用法:
  # 方式1: 直接传参生成 storyboard
  python script_to_storyboard.py \
    --product "酱香拿铁咖啡" \
    --category "fmcg" \
    --subcategory "beverage" \
    --brand "瑞幸" \
    --style "高级感" \
    --target "都市白领" \
    --ratio "9:16" \
    --duration 15 \
    --output storyboard.json

  # 方式2: 从预填的 YAML/JSON 脚本转换
  python script_to_storyboard.py \
    --input script_filled.yaml \
    --output storyboard.json

  # 然后跑 gen-studio workflow
  python -m gen_studio.scripts.workflow run -s storyboard.json --bgm cinematic --auto-subtitle base
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

# ── 行业默认场景词库 ──────────────────────────────────────────────────────────

CAMERA_SHOTS = {
    "hook": ["wide shot", "establishing shot", "slow push-in"],
    "product": ["medium close-up", "product close-up", "tracking shot", "slow dolly toward product"],
    "benefit": ["medium shot", "before-after split", "tracking shot following user", "reaction shot"],
    "cta": ["steady push-in", "wide shot", "product still shot", "brand reveal"],
    "default": ["medium shot", "slow pan"],
}

LIGHTING_STYLES = {
    "hook": ["dramatic rim light", "low-key chiaroscuro", "blue hour ambient"],
    "product": ["professional product lighting", "clean studio key light", "high-key soft box"],
    "benefit": ["warm ambient light", "lifestyle natural light", "golden hour glow"],
    "cta": ["brand-color temperature lighting", "clean white backdrop", "warm celebratory light"],
    "default": ["cinematic three-point lighting", "soft diffused light"],
}

COLOR_GRADES = {
    "高级感": "teal and orange, desaturated muted tones, cinematic 35mm film grain",
    "活力": "vibrant saturated colors, warm highlights, energetic contrast",
    "清新": "cool pastel tones, lifted whites, fresh airy mood",
    "质感": "Rembrandt lighting, desaturated shadows, film grain, premium texture",
    "复古": "warm amber vintage tones, lifted blacks, 8mm film grain, nostalgic",
    "科技感": "hyper-saturated cyberpunk neon, cool blue and magenta, sharp contrast",
    "default": "cinematic teal and orange, 35mm film grain, professional color grading",
}


def _build_scene_prompt(scene: dict, scene_type: str, style: str, product_name: str,
                        brand: str, target: str) -> str:
    """从场景描述构建 Seedance 视频 prompt。"""
    visual = scene.get("visual", "")
    camera = scene.get("camera", "")
    lighting = scene.get("lighting", "")

    # 相机
    shots = CAMERA_SHOTS.get(scene_type, CAMERA_SHOTS["default"])
    camera_kw = camera or shots[0]

    # 光线
    lights = LIGHTING_STYLES.get(scene_type, LIGHTING_STYLES["default"])
    lighting_kw = lighting or lights[0]

    # 色彩
    grade = COLOR_GRADES.get(style, COLOR_GRADES["default"])

    parts = []

    # 运镜放前面（模型更早启动运动）
    parts.append(camera_kw)

    # 主体动作/场景
    if visual:
        parts.append(f"{visual}，{target}，{product_name}")
    else:
        parts.append(f"{product_name}，{target}，{scene_type} scene")

    # 氛围/光线
    parts.append(lighting_kw)

    # 色彩风格
    parts.append(grade)

    # 品牌暗示（不出文字）
    if brand:
        parts.append(f"brand color: implied {brand} identity through color palette")

    # 禁止文字
    parts.append("no text, no readable characters, no typography, no logos with text")

    return ". ".join(parts)


def _build_image_prompt(scene: dict, scene_type: str, style: str,
                         product_name: str, brand: str, target: str, ratio: str) -> str:
    """构建图片生成 prompt（用于首帧）。"""
    visual = scene.get("visual", "")
    lighting = scene.get("lighting", LIGHTING_STYLES.get(scene_type, LIGHTING_STYLES["default"])[0])
    grade = COLOR_GRADES.get(style, COLOR_GRADES["default"])

    ratio_desc = "9:16 vertical mobile" if ratio == "9:16" else "16:9 horizontal widescreen"

    parts = []
    if visual:
        parts.append(f"{visual}")
    parts.append(f"{product_name}，{target}")
    parts.append(f"{lighting}")
    parts.append(f"{grade}")
    parts.append(f"advertising photography, professional quality, {ratio_desc}")
    parts.append("no text, no readable characters")

    return "，".join(parts)


def _parse_duration(timestamp: str) -> tuple[float, float]:
    """解析 '0-3s' 返回 (start, end)。"""
    m = re.match(r"(\d+)s?-(\d+)s?", timestamp.strip())
    if m:
        return float(m.group(1)), float(m.group(2))
    return 0.0, 5.0


def _timestamp_to_narration_start(timestamp: str) -> float:
    """取 timestamp 的起始秒作为 narration start。"""
    start, _ = _parse_duration(timestamp)
    return start


# ── 核心转换逻辑 ──────────────────────────────────────────────────────────────

def convert_filled_script(script_data: dict, style: str, ratio: str,
                          product_name: str, brand: str, target: str,
                          duration: int, bgm: str = "cinematic") -> dict:
    """
    从预填的 viral-video-script 脚本 JSON 转换。

    script_data 结构：
    {
      "script": {
        "meta": {"category": "...", "subcategory": "..."},
        "scenes": [{"timestamp": "0-3s", "type": "hook", "visual": "...", ...}],
        "prompts": {"video_gen": "...", "image_gen": "..."}
      }
    }
    """
    meta = script_data.get("script", {}).get("meta", {})
    scenes = script_data.get("script", {}).get("scenes", [])
    category = meta.get("category", "general")
    subcategory = meta.get("subcategory", "")

    # 如果没传 ratio/meta里有，取默认值
    ratio = ratio or meta.get("ratio", "9:16")
    if "|" in str(ratio):
        ratio = str(ratio).split("|")[0]

    segments = []
    narrations = []

    for idx, scene in enumerate(scenes):
        ts = scene.get("timestamp", "")
        scene_type = scene.get("type", "default")
        audio = scene.get("audio", "")

        start_s, end_s = _parse_duration(ts)
        dur = end_s - start_s if end_s > start_s else 5.0

        # 唯一名字
        name = f"seg{idx+1}_{scene_type}"

        # video prompt
        prompt = _build_scene_prompt(scene, scene_type, style, product_name, brand, target)

        # image prompt（首帧）
        img_prompt = _build_image_prompt(scene, scene_type, style, product_name, brand, target, ratio)

        # narration（从 audio 字段提取，跳过占位符）
        if audio and audio.strip() and "placeholder" not in audio.lower():
            narration_start = _timestamp_to_narration_start(ts)
            narrations.append({
                "text": audio.strip(),
                "voice": "zh-CN-YunxiNeural",
                "start": narration_start,
                "end": narration_start + dur - 0.5,
            })

        seg = {
            "name": name,
            "prompt": prompt,
            "image_prompt": img_prompt,
            "use_first_frame": True,
            "duration": int(dur),
            "ratio": ratio,
            "resolution": "720p",
            "generate_audio": False,
            "image_size": "2560x1440",
        }

        # 首尾帧接力（从第2段开始）
        if idx > 0:
            seg["chain_from_previous"] = True

        segments.append(seg)

    storyboard = {
        "title": f"{brand}{product_name}" if brand else product_name,
        "output": f"{product_name}.mp4",
        "fade": 0.3,
        "bgm": bgm,
        "compress": {"crf": 28, "scale": "1280x720"},
        "segments": segments,
    }

    if narrations:
        storyboard["narration"] = narrations

    return storyboard


# ── 交互式引导生成 ────────────────────────────────────────────────────────────

SCENE_TEMPLATES = {
    "hook": {
        "visual": "{target}在{problem_scene}，{emotion}，{product_category}引发共鸣开场",
        "camera": "wide establishing shot, slow dolly forward",
        "lighting": "natural ambient light, {style} atmosphere",
    },
    "product": {
        "visual": "{product_name}完整展示，{feature}，{usage_scenario}",
        "camera": "medium close-up, product tracking shot, slow push-in",
        "lighting": "professional studio product lighting, clean background",
    },
    "benefit": {
        "visual": "{product_name}使用效果，{benefit}，{target}满意表情，{mood}",
        "camera": "medium shot, before-after split, reaction shot",
        "lighting": "warm golden hour lifestyle lighting",
    },
    "cta": {
        "visual": "{brand}品牌展示，{product_name}，{action}，{urgency}",
        "camera": "steady push-in, product hero shot, wide brand reveal",
        "lighting": "brand color temperature lighting, clean white",
    },
}


def interactive_build_script(args: argparse.Namespace) -> dict:
    """通过参数构建脚本 dict（模拟 viral-video-script 输出格式）。"""

    # 替换场景模板中的占位符
    replacements = {
        "{product_name}": args.product,
        "{brand}": args.brand or "",
        "{target}": args.target or "目标用户",
        "{style}": args.style or "cinematic",
        "{product_category}": args.category or "product",
        "{problem_scene}": getattr(args, "problem_scene", "日常场景") or "日常场景",
        "{emotion}": getattr(args, "emotion", "渴望改变") or "渴望改变",
        "{feature}": getattr(args, "feature", "核心功能展示") or "核心功能展示",
        "{usage_scenario}": getattr(args, "usage_scenario", "使用过程演示") or "使用过程演示",
        "{benefit}": getattr(args, "benefit", "使用效果显著") or "使用效果显著",
        "{mood}": getattr(args, "mood", "满足愉悦") or "满足愉悦",
        "{action}": getattr(args, "action", "立即购买") or "立即购买",
        "{urgency}": getattr(args, "urgency", "限时优惠") or "限时优惠",
    }

    def fill(template: str) -> str:
        """先做 f-string 替换，再清理任何剩余 {{placeholder}} 双 brace 格式占位符。"""
        import re
        t = template
        for k, v in replacements.items():
            t = t.replace(k, v)
        # 清理 {{xxx}} 格式占位符（双 brace 包裹）
        t = re.sub(r"\{\{[^}]+\}\}", "", t)
        # 清理单层 {xxx} 残留（不应存在，但保险起见）
        t = re.sub(r"\{[^}]+\}", "", t)
        return t.strip()

    scene_types = ["hook", "product", "benefit", "cta"]

    # 默认 15s: hook 0-3, product 3-8, benefit 8-12, cta 12-15
    timestamps = ["0-3s", "3-8s", "8-12s", "12-15s"]
    if args.duration == 9:
        timestamps = ["0-3s", "3-6s", "6-9s"]
        scene_types = ["hook", "product", "cta"]
    elif args.duration == 12:
        timestamps = ["0-3s", "3-7s", "7-12s"]
        scene_types = ["hook", "product", "benefit"]
    elif args.duration == 30:
        timestamps = ["0-3s", "3-10s", "10-20s", "20-30s"]
        scene_types = ["hook", "product", "benefit", "cta"]

    scenes = []
    for i, stype in enumerate(scene_types):
        tmpl = SCENE_TEMPLATES[stype]
        scenes.append({
            "timestamp": timestamps[i],
            "type": stype,
            "visual": fill(tmpl["visual"]),
            "camera": fill(tmpl["camera"]),
            "lighting": fill(tmpl["lighting"]),
            "audio": "",
        })

    script_data = {
        "script": {
            "meta": {
                "category": args.category or "fmcg",
                "subcategory": args.subcategory or "",
                "duration": f"{args.duration}秒",
                "ratio": args.ratio,
                "compliance_checked": False,
                "version": "v1",
            },
            "scenes": scenes,
            "prompts": {}
        }
    }
    return script_data


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="viral-video-script → gen-studio storyboard.json 转换器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", "-i", help="从预填的 YAML/JSON 脚本文件转换")
    mode.add_argument("--product", "-p", help="直接传入产品参数（互斥）")

    parser.add_argument("--output", "-o", default="storyboard.json", help="输出 storyboard.json 路径")
    parser.add_argument("--category", default="fmcg", help="行业分类 (fmcg/elec/fashion/health/home/auto/maternity/pet/realestate/service)")
    parser.add_argument("--subcategory", default="", help="子分类")
    parser.add_argument("--brand", default="", help="品牌名（不出文字，用于配色）")
    parser.add_argument("--style", default="高级感",
                        help="视觉风格 (高级感/活力/清新/质感/复古/科技感)")
    parser.add_argument("--target", default="目标用户", help="目标人群描述")
    parser.add_argument("--ratio", default="9:16", help="画面比例 (9:16/16:9/1:1)")
    parser.add_argument("--duration", type=int, default=15, help="视频总时长 (9/12/15/30秒)")
    parser.add_argument("--bgm", default="cinematic",
                        help="BGM 风格 (cinematic/energetic/chill/ambient/piano)")

    # 高级占位符填充（当用 --product 模式时）
    parser.add_argument("--problem-scene", dest="problem_scene", default="", help="痛点场景描述")
    parser.add_argument("--emotion", default="", help="开场情绪")
    parser.add_argument("--feature", default="", help="核心功能")
    parser.add_argument("--usage-scenario", dest="usage_scenario", default="", help="使用场景")
    parser.add_argument("--benefit", default="", help="用户利益点")
    parser.add_argument("--mood", default="", help="Benefit 阶段情绪")
    parser.add_argument("--action", default="", help="CTA 行动描述")
    parser.add_argument("--urgency", default="", help="CTA 紧迫感")

    args = parser.parse_args()

    # 读取输入
    if args.input:
        input_path = Path(args.input)
        if not input_path.exists():
            print(f"❌ 文件不存在: {args.input}", file=sys.stderr)
            sys.exit(1)
        with open(input_path, "r", encoding="utf-8") as f:
            content = f.read()
        # 支持 YAML 或 JSON
        try:
            script_data = json.loads(content)
        except json.JSONDecodeError:
            try:
                import yaml
                script_data = yaml.safe_load(content)
            except ImportError:
                print("❌ 需要 pyyaml: pip install pyyaml", file=sys.stderr)
                sys.exit(1)
    else:
        # 交互式构建
        script_data = interactive_build_script(args)

    # 转换
    storyboard = convert_filled_script(
        script_data,
        style=args.style,
        ratio=args.ratio,
        product_name=args.product or args.input or "产品",
        brand=args.brand,
        target=args.target,
        duration=args.duration,
        bgm=args.bgm,
    )

    # 写出
    output_path = Path(args.output)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(storyboard, f, ensure_ascii=False, indent=2)

    print(f"✅ storyboard.json 已生成: {output_path}")
    print(f"   段落数: {len(storyboard['segments'])}")
    print(f"   预计时长: {sum(s['duration'] for s in storyboard['segments'])}s")
    print(f"   比例: {args.ratio} | BGM: {args.bgm} | 风格: {args.style}")

    # 打印 segments 概览
    print("\n📋 分镜预览:")
    for seg in storyboard["segments"]:
        chain = " 🔗" if seg.get("chain_from_previous") else ""
        print(f"  [{seg['duration']}s] {seg['name']}{chain}")

    print(f"\n🚀 下一步:")
    print(f"  cd /root/.openclaw/workspace/skills/gen-studio")
    print(f"  python scripts/workflow.py run -s {output_path.resolve()} --bgm {args.bgm} --auto-subtitle base")


if __name__ == "__main__":
    main()
