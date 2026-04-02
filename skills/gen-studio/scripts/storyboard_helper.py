#!/usr/bin/env python3
"""
Storyboard Helper — 从角色配置自动生成分镜模板

自动将角色定妆照路径填入 segment 的 ref_images，生成完整的可运行 storyboard JSON。
"""

import os
import sys
import json
import argparse
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.resolve()
SKILL_DIR = SCRIPT_DIR.parent
DEFAULT_CHARACTERS_DIR = SKILL_DIR / "characters"


def find_character_images(char_name, characters_dir):
    """在 characters 目录中查找角色的定妆照文件"""
    char_dir = characters_dir / char_name
    if not char_dir.is_dir():
        # 尝试安全名称匹配
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in char_name)
        char_dir = characters_dir / safe

    if not char_dir.is_dir():
        return []

    images = []
    # 优先 front（作为主参考图）
    for suffix in ["front", "side", "closeup"]:
        for ext in [".png", ".jpg", ".jpeg", ".webp"]:
            for pattern in [f"{char_name}_{suffix}{ext}", f"{safe}_{suffix}{ext}"]:
                p = char_dir / pattern
                if p.exists():
                    images.append(str(p))
                    break
            else:
                continue
            break

    # 如果没找到精确匹配，扫描目录
    if not images and char_dir.is_dir():
        for f in sorted(char_dir.iterdir()):
            if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                images.append(str(f))

    return images


def generate_storyboard_template(title, characters, scenes, characters_dir=None,
                                  global_style=None, output_path=None):
    """
    生成分镜 JSON 模板，自动填充 characters 和 ref-images。

    characters 格式（与 character_designer.py 一致）:
    {
      "角色名": {
        "description": "...",
        "style": "..."  # 可选
      }
    }

    scenes 格式:
    [
      {"name": "clip1", "prompt": "场景描述", "characters": ["角色名"], "duration": 8}
    ]

    返回完整 storyboard JSON。
    """
    if characters_dir is None:
        characters_dir = DEFAULT_CHARACTERS_DIR
    characters_dir = Path(characters_dir)

    # 构建 characters 字段（用于 workflow.py）
    sb_characters = {}
    for name, config in characters.items():
        if isinstance(config, str):
            desc = config
        else:
            desc = config.get("description", "")
        sb_characters[name] = {"description": desc}

        # 查找定妆照
        imgs = find_character_images(name, characters_dir)
        if imgs:
            sb_characters[name]["ref"] = imgs[0]  # 主参考图（front）
            sb_characters[name]["all_refs"] = imgs

    # 构建 segments
    segments = []
    for scene in scenes:
        seg = {
            "name": scene.get("name", f"clip{len(segments) + 1}"),
            "prompt": scene.get("prompt", ""),
        }

        # 时长
        if scene.get("duration"):
            seg["duration"] = scene["duration"]
        if scene.get("ratio"):
            seg["ratio"] = scene["ratio"]
        if scene.get("resolution"):
            seg["resolution"] = scene["resolution"]

        # 角色：注入 ref_images
        scene_chars = scene.get("characters", [])
        if scene_chars:
            seg["characters"] = scene_chars
            ref_imgs = []
            for char_name in scene_chars:
                char_info = sb_characters.get(char_name, {})
                char_ref = char_info.get("ref")
                if char_ref:
                    ref_imgs.append(char_ref)
                # 也添加其他角度的参考图
                all_refs = char_info.get("all_refs", [])
                for r in all_refs:
                    if r not in ref_imgs:
                        ref_imgs.append(r)
            if ref_imgs:
                seg["ref_images"] = ref_imgs

        segments.append(seg)

    # 组装 storyboard
    storyboard = {
        "title": title,
        "characters": {k: {"description": v["description"]} for k, v in sb_characters.items()},
        "segments": segments,
    }

    if global_style:
        storyboard["style"] = global_style

    # 输出
    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(storyboard, f, ensure_ascii=False, indent=2)

    return storyboard


def main():
    parser = argparse.ArgumentParser(
        description="从角色配置自动生成分镜模板",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从配置文件生成分镜
  python storyboard_helper.py -t "武侠短片" -c chars.json -s scenes.json -o wuxia.json

  # 指定角色图目录
  python storyboard_helper.py -t "短片" -c chars.json -s scenes.json \
    --characters-dir ./my_characters -o out.json

  # 内联配置
  python storyboard_helper.py -t "短片" \
    -c '{"侠客": "ancient Chinese swordsman..."}' \
    -s '[{"name": "clip1", "prompt": "侠客走在雪中", "characters": ["侠客"], "duration": 8}]' \
    -o out.json

scenes JSON 格式:
  [
    {
      "name": "clip1",
      "prompt": "场景描述",
      "characters": ["角色名"],
      "duration": 8,
      "ratio": "16:9"
    }
  ]
        """,
    )
    parser.add_argument("-t", "--title", required=True, help="项目标题")
    parser.add_argument("-c", "--characters", required=True,
                        help="角色配置 JSON 文件或内联 JSON")
    parser.add_argument("-s", "--scenes", required=True,
                        help="场景列表 JSON 文件或内联 JSON")
    parser.add_argument("-o", "--output", required=True, help="输出 storyboard JSON 路径")
    parser.add_argument("--characters-dir", default=None,
                        help=f"角色定妆照目录（默认: {DEFAULT_CHARACTERS_DIR}）")
    parser.add_argument("--style", default=None, help="全局风格描述")

    args = parser.parse_args()

    # 解析 characters
    def load_json(path_or_str):
        p = Path(path_or_str)
        if p.exists():
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        return json.loads(path_or_str)

    try:
        characters = load_json(args.characters)
        scenes = load_json(args.scenes)
    except (json.JSONDecodeError, FileNotFoundError) as e:
        print(json.dumps({"ok": False, "error": f"JSON 加载失败: {e}"}))
        sys.exit(1)

    storyboard = generate_storyboard_template(
        title=args.title,
        characters=characters,
        scenes=scenes,
        characters_dir=args.characters_dir,
        global_style=args.style,
        output_path=args.output,
    )

    # 统计
    total_segs = len(storyboard["segments"])
    segs_with_refs = sum(1 for s in storyboard["segments"] if s.get("ref_images"))
    total_chars = len(storyboard.get("characters", {}))

    print(json.dumps({
        "ok": True,
        "type": "storyboard_template",
        "title": args.title,
        "characters": total_chars,
        "segments": total_segs,
        "segments_with_ref_images": segs_with_refs,
        "output": str(Path(args.output).resolve()),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
