#!/usr/bin/env python3
"""
Character Designer — 角色定妆照生成工具

根据角色描述批量生成多角度定妆照，用于视频生成时保持角色一致性。
调用 gen_studio.py image 子命令生成图片，不直接调用 API。
"""

import os
import sys
import json
import argparse
import subprocess
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.resolve()
GEN_STUDIO = SCRIPT_DIR / "gen_studio.py"
DEFAULT_OUTPUT_DIR = SCRIPT_DIR.parent / "characters"

# 定妆照拍摄规格
SHOT_SPECS = [
    {
        "suffix": "front",
        "label": "正面半身",
        "angle": "front view, medium shot",
        "prompt_prefix": "Character design sheet, front view, medium shot. ",
    },
    {
        "suffix": "side",
        "label": "侧面动态",
        "angle": "side view, action pose",
        "prompt_prefix": "Character design sheet, side view, dynamic action pose. ",
    },
    {
        "suffix": "closeup",
        "label": "面部特写",
        "angle": "close-up face",
        "prompt_prefix": "Character design sheet, extreme close-up on face, detailed facial features. ",
    },
]

# 定妆照统一后缀
STYLE_SUFFIX = "Clean white background, concept art style, highly detailed, 8K, consistent character design"


def build_prompt(description, shot_spec, style=None):
    """构建定妆照 prompt"""
    parts = [shot_spec["prompt_prefix"], description.strip()]
    if style:
        parts.append(style.strip())
    parts.append(STYLE_SUFFIX)
    return " ".join(parts)


def generate_one(description, output_path, shot_spec, style=None, width=1024, height=1024):
    """调用 gen_studio.py 生成单张定妆照"""
    prompt = build_prompt(description, shot_spec, style)
    cmd = [
        sys.executable, str(GEN_STUDIO), "image",
        "-p", prompt,
        "-W", str(width),
        "-H", str(height),
        "-o", str(output_path),
    ]
    print(f"  📸 [{shot_spec['label']}] {output_path.name}", file=sys.stderr)
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  ❌ 失败: {result.stderr.strip()}", file=sys.stderr)
        return False
    try:
        data = json.loads(result.stdout)
        if data.get("ok"):
            print(f"  ✅ 完成: {data.get('local_path', output_path)}", file=sys.stderr)
            return True
        else:
            print(f"  ❌ 失败: {data.get('error', 'unknown')}", file=sys.stderr)
            return False
    except json.JSONDecodeError:
        print(f"  ❌ 解析失败: {result.stdout[:200]}", file=sys.stderr)
        return False


def generate_character_packs(character_configs, output_dir=None, style=None,
                              dry_run=False, width=1024, height=1024):
    """
    为每个角色生成一套定妆照。

    character_configs 格式：
    {
      "角色名": {
        "description": "ancient Chinese swordsman, dark blue fur-lined robe...",
        "style": "Shaw Brothers wuxia, 35mm film grain"  # 可选，覆盖全局 style
      }
    }

    返回：{
      "角色名": {
        "front": "path/to/front.png",
        "side": "path/to/side.png",
        "closeup": "path/to/closeup.png"
      }
    }
    """
    if output_dir is None:
        output_dir = DEFAULT_OUTPUT_DIR

    output_dir = Path(output_dir).resolve()
    results = {}

    for name, config in character_configs.items():
        if isinstance(config, str):
            description = config
            char_style = style
        elif isinstance(config, dict):
            description = config.get("description", "")
            char_style = config.get("style") or style
        else:
            print(f"⚠️  跳过无效配置: {name}", file=sys.stderr)
            continue

        if not description:
            print(f"⚠️  跳过无描述角色: {name}", file=sys.stderr)
            continue

        char_dir = output_dir / _safe_name(name)
        char_dir.mkdir(parents=True, exist_ok=True)
        results[name] = {}

        print(f"\n🎭 角色: {name}", file=sys.stderr)

        for spec in SHOT_SPECS:
            out_path = char_dir / f"{_safe_name(name)}_{spec['suffix']}.png"
            prompt = build_prompt(description, spec, char_style)

            if dry_run:
                print(f"  📋 [DRY-RUN] {spec['label']}", file=sys.stderr)
                print(f"     输出: {out_path}")
                print(f"     Prompt: {prompt}")
                results[name][spec["suffix"]] = str(out_path)
            else:
                if out_path.exists():
                    print(f"  ⏭️  [{spec['label']}] 已存在，跳过", file=sys.stderr)
                    results[name][spec["suffix"]] = str(out_path)
                else:
                    ok = generate_one(description, out_path, spec, char_style, width, height)
                    results[name][spec["suffix"]] = str(out_path) if ok else None

    return results


def _safe_name(name):
    """文件名安全化"""
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in name)


def main():
    parser = argparse.ArgumentParser(
        description="角色定妆照生成工具 — 为视频角色生成多角度参考图",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从 JSON 文件生成
  python character_designer.py -c characters.json -o ./characters

  # 内联 JSON
  python character_designer.py -c '{"侠客": {"description": "ancient Chinese swordsman..."}}'

  # 仅预览 prompt（不生成）
  python character_designer.py -c characters.json --dry-run

  # 指定全局风格
  python character_designer.py -c characters.json --style "Shaw Brothers wuxia, 35mm film grain"

  # 指定尺寸
  python character_designer.py -c characters.json -W 1024 -H 1024

JSON 格式:
  {
    "角色名": {
      "description": "角色外貌描述（英文，逗号分隔）",
      "style": "可选风格覆盖"
    }
  }
        """,
    )
    parser.add_argument("-c", "--config", required=True,
                        help="角色配置 JSON 文件路径或内联 JSON 字符串")
    parser.add_argument("-o", "--output-dir", default=None,
                        help=f"输出目录（默认: {DEFAULT_OUTPUT_DIR}）")
    parser.add_argument("--style", default=None,
                        help="全局风格描述，所有角色共享")
    parser.add_argument("--dry-run", action="store_true",
                        help="仅输出 prompt，不实际生成")
    parser.add_argument("-W", "--width", type=int, default=1024, help="图片宽度（默认 1024）")
    parser.add_argument("-H", "--height", type=int, default=1024, help="图片高度（默认 1024）")

    args = parser.parse_args()

    # 解析配置
    config_str = args.config
    config_path = Path(config_str)
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            character_configs = json.load(f)
    else:
        try:
            character_configs = json.loads(config_str)
        except json.JSONDecodeError as e:
            print(json.dumps({"ok": False, "error": f"JSON 解析失败: {e}"}))
            sys.exit(1)

    if not isinstance(character_configs, dict) or not character_configs:
        print(json.dumps({"ok": False, "error": "配置必须是非空 JSON 对象"}))
        sys.exit(1)

    print(f"🎭 角色定妆照生成: {len(character_configs)} 个角色", file=sys.stderr)
    if args.dry_run:
        print("📋 DRY-RUN 模式，仅输出 prompt", file=sys.stderr)

    results = generate_character_packs(
        character_configs,
        output_dir=args.output_dir,
        style=args.style,
        dry_run=args.dry_run,
        width=args.width,
        height=args.height,
    )

    # 统计
    total = sum(len(v) for v in results.values())
    success = sum(1 for v in results.values() for p in v.values() if p)

    output = {
        "ok": True,
        "type": "character_packs",
        "total_roles": len(results),
        "total_shots": total,
        "successful": success,
        "characters": results,
    }

    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
