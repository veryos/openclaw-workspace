---
name: gen-studio
description: "🎨 生成工坊 | 生成图片和视频的统一技能。文生图、文生视频、图生视频、首尾帧生视频、参考图生视频。Seedream + Seedance 模型。触发：生成图片/视频/画图/绘图/生成图像/video/image"
---

# Gen Studio — 生成工坊

统一的图像与视频生成技能，基于字节跳动 Seedream（图像）和 Seedance（视频）模型。

## 能力总览

| 模式 | 说明 | 模型 |
|------|------|------|
| 文生图 (text-to-image) | 纯文本生成图片 | Seedream 4.5 |
| 文生视频 (text-to-video) | 纯文本生成视频 | Seedance 1.5 |
| 图生视频 (image-to-video) | 首帧图片 + 文本 → 视频 | Seedance 1.5 |
| 首尾帧生视频 (head-tail-to-video) | 首帧 + 尾帧 + 文本 → 视频 | Seedance 1.5 |
| 参考生视频 (reference-to-video) | 参考图/视频 + 文本 → 视频 | Seedance 1.5 |

---

## 📐 Prompt 工程规范（必读）

### 通用 Prompt 结构公式

```
[主体描述] + [动作/行为] + [场景/环境] + [镜头类型] + [运镜方式] + [光线/时间] + [色彩风格] + [氛围/情绪] + [画质/技术参数]
```

**每个 prompt 必须覆盖前 5 个维度，后 4 个按需补充。**

### 各维度详解与关键词库

#### 1. 主体描述 (Subject) — 必填
具体描述谁/什么在画面中，包含外貌、服装、姿态、位置。

| 要素 | 关键词示例 |
|------|-----------|
| 人物 | 年轻女性/中年侠客/穿黄色美团制服的外卖骑手 |
| 服装 | tailored charcoal suit / 白衣长裙 / 黄色冲锋衣 |
| 姿态 | 双手插兜站立 / 跪地祈祷 / 跨坐在摩托上 |
| 表情 | 微笑 / 面带惊讶 / 目光坚定 / 眼中闪过怨念 |
| 特征 | 银发束起 / 胡子拉碴 / 戴墨镜 / 背着外卖箱 |

#### 2. 动作/行为 (Action) — 必填
**动词 + 运动轨迹 + 速度/节奏 + 次要运动。**

| 类型 | 关键词示例 |
|------|-----------|
| 基础动作 | striding forward / 缓慢走向 / 猛然回头 / 跌倒在地 |
| 运动轨迹 | from left to right / 朝着镜头走来 / 绕圈旋转 |
| 速度 | slow motion / 120fps 慢动作 / 快速冲撞 / normal speed, fluid motion |
| 次要运动 | 头发飘动 / 衣摆翻飞 / 尘土飞扬 / 火花飞溅 |

**⚠️ 环境运动同样重要：** `leaves drifting` `clouds moving overhead` `waves crashing` `steam rising`

#### 3. 场景/环境 (Scene) — 必填
位置、时间、天气、前景/背景关系。

| 要素 | 关键词示例 |
|------|-----------|
| 地点 | rain-soaked Tokyo alley / 古风竹林茅庐 / 雪山小木屋 |
| 时间 | dusk / 黄昏 / 深夜 / 清晨 / golden hour / blue hour |
| 天气 | 暴风雪 / light rain / 雾气弥漫 / 晴空万里 |
| 空间层次 | 前景是XX，中景是XX，背景是XX / shallow depth of field / deep focus |

#### 4. 镜头类型 (Shot Type) — 必填

| 类型 | 英文术语 | 效果 |
|------|---------|------|
| 极远景 | extreme wide shot (EWS) | 展示全貌，建立镜头 |
| 全景 | wide shot (WS) | 人物全身+环境 |
| 中景 | medium shot (MS) | 人物腰部以上 |
| 近景 | medium close-up (MCU) | 胸部以上 |
| 特写 | close-up (CU) | 面部/细节 |
| 大特写 | extreme close-up (ECU) | 眼睛/手指等微距 |
| 过肩 | over-the-shoulder (OTS) | 对话场景 |
| 第一人称 | point-of-view (POV) | 沉浸感 |
| 鸟瞰 | bird's eye view / overhead | 上帝视角 |
| 低角度 | low angle / worm's eye | 威慑/力量感 |
| 倾斜 | Dutch angle (canted) | 不安/紧张感 |

#### 5. 运镜方式 (Camera Movement) — 必填
**用摄影专业术语，不要用"zoom in"这种模糊词。**

| 类型 | 英文术语 | 效果 |
|------|---------|------|
| 推 | slow dolly forward / steady push-in | 靠近主体 |
| 拉 | dolly out / slow zoom out | 远离主体 |
| 横移 | tracking shot / lateral dolly | 跟随/横移 |
| 环绕 | orbiting around subject | 环绕主体 |
| 升降 | crane shot ascending / pedestal down | 垂直运动 |
| 甩镜 | whip pan | 快速转场 |
| 手持 | handheld camera, slight shake | 纪实/紧张 |
| 斯坦尼康 | steadicam following | 平滑跟拍 |
| 无人机 | FPV drone / aerial drone shot | 空中视角 |
| 摇臂 | boom shot / jib | 复合运动 |

**⚡ 顺序影响时机：** 把运镜放在 prompt 前部 → 模型更早启动运动；放在后部 → 运动出现更晚。

#### 6. 光线/时间 (Lighting) — 推荐填

| 类型 | 关键词 |
|------|--------|
| 自然光 | golden hour / blue hour / overcast diffused light / dappled forest light / rim lighting |
| 人造光 | neon-lit / high-contrast chiaroscuro / soft studio key light / harsh overhead |
| 方向 | backlit silhouette / side lighting / 顶光 / volumetric light through fog |
| 电影光 | Rembrandt lighting / butterfly lighting / three-point lighting / practical lights |
| 时间暗示 | warm amber film grain / cool blue moonlight |

#### 7. 色彩风格 (Color Grade) — 推荐填

| 风格 | 关键词 |
|------|--------|
| 好莱坞 | teal and orange / desaturated muted tones |
| 赛博朋克 | hyper-saturated cyberpunk neon / 冷蓝+品红 |
| 复古 | warm vintage tones, lifted blacks / 35mm film grain / 8mm home video |
| 暗黑 | noir, high contrast shadows / monochrome with selective red |
| 温馨 | warm amber / pastel color palette / 暖黄色调 |
| 清新 | cool tones, HDR / desaturated teal and orange |

#### 8. 氛围/情绪 (Mood) — 按需填

| 情绪 | 关键词 |
|------|--------|
| 紧张 | tense, dramatic / unsettling / 不安感 |
| 温馨 | warm, cozy / dreamy / 宁静 |
| 史诗 | epic, grand / awe-inspiring / 宏大 |
| 幽默 | whimsical / playful / 荒诞 |
| 悬疑 | mysterious / eerie / foggy |
| 忧郁 | melancholic / nostalgic / wistful |

#### 9. 画质/技术参数 (Technical) — 按需填

| 参数 | 关键词 |
|------|--------|
| 画质 | 4K, hyper-realistic / 8K / cinematic quality / photorealistic |
| 格式 | 35mm film grain / anamorphic widescreen / IMAX |
| 镜头效果 | shallow depth of field / rack focus / anamorphic lens flare / bokeh / tilt-shift |
| 后期 | skin retouching / subtle motion blur / denoise |

---

### Prompt 黄金法则

1. **2-4 句，≤200 词**：超过会被模型忽略后半段
2. **前置最重要的信息**：主体+运镜放前面
3. **1-2 个主体**：超过 2 个角色效果急剧下降
4. **不要冲突的风格**："写实+卡通" = 模型困惑
5. **视频时长与复杂度反比**：
   - 5s → 复杂场景多元素
   - 8-10s → 中等复杂，一个核心动作
   - 15s+ → 简化聚焦，一个叙事弧线
6. **指定运动方向**："walking from left to right" 比 "walking" 好 10 倍
7. **环境运动是灵魂**：静物场景也加风吹/光影变化
8. **用摄影语言**：模型训练数据里大量摄影术语，专业词 > 口语

### 完整 Prompt 示例

**好的 prompt（覆盖全部维度）：**
> Slow dolly forward through a cozy artisan coffee shop, camera gliding past wooden tables as steam rises from ceramic cups in the foreground. A barista in soft focus reaches for an espresso cup in the background. Morning sunlight streaming through vintage windows casting long golden shadows. Shallow depth of field rack focus from cup to barista. Cinematic 24fps, warm amber color palette, 35mm film grain, ambient cafe atmosphere.

**坏的 prompt（太模糊）：**
> 咖啡店里有人在喝咖啡，看起来很好喝。

**中间态（能用但不够好）：**
> A barista making coffee in a nice cafe with warm lighting.

### 模型特殊提示

- **Seedance**：善用参考图系统，文本 prompt 可以更短更聚焦；beat-sync 模式描述能量/节奏而非具体剪辑
- **Kling**：人物场景多花笔墨描述面部表情和肢体语言
- **Sora**：先建物理环境再引入角色，叙事语言效果好
- **Veo**：明确提到音频元素（"ambient rain"）可引导原生音频生成

---

### 🚫 文字规避规则（重要）

AI 视频模型生成的文字（LOGO、招牌、标签、手机屏幕等）几乎都是乱码/无意义的形状，无法精确控制。**不要在 prompt 中描述任何具体文字内容。**

#### 禁止 ❌

| 场景 | 错误写法 |
|------|---------|
| 品牌 LOGO | "美团外卖的 LOGO"、"可口可乐标志" |
| 招牌文字 | "招牌写着'醉仙楼'"、"店名'STARBUCKS'" |
| 商品标签 | "包装上印着'农夫山泉'" |
| 手机/屏幕 | "屏幕上显示'微信'" |
| 书籍/报纸 | "报纸标题是..." |

#### 正确 ✅ — 用视觉特征替代文字描述

| 场景 | 正确写法 |
|------|---------|
| 品牌 LOGO | "黄色外卖袋上有品牌色块图案"、"红白配色的经典饮料罐" |
| 招牌 | "暖色灯箱招牌，霓虹灯装饰"、"古朴木质牌匾" |
| 商品标签 | "透明塑料瓶装矿泉水，蓝色标签"、"白色外卖袋印有彩色图案" |
| 手机/屏幕 | "手机屏幕发出柔和蓝光"、"数字设备显示抽象数据图表" |
| 书籍/报纸 | "泛黄的旧报纸"、"厚重的精装书" |

#### Prompt 后缀建议

在 prompt 末尾追加（可选，强化效果）：

```
no text, no readable characters, no typography, no logos with text, no signs with words
```

#### 后期文字覆盖方案

如需在视频中添加品牌 LOGO 或文字，使用后期叠加而非依赖模型生成：

```bash
# 叠加 LOGO（右下角，缩放 8%）
python scripts/logo_overlay.py -i video.mp4 -o output.mp4 \
  --logo brand_logo.png --position bottom-right --scale 8

# 在 workflow 中自动叠加
python scripts/workflow.py run -s storyboard.json --logo brand_logo.png
```

---

## 📈 营销短视频爆量公式

当用户要求生成营销/品牌/广告类短视频时，必须结合以下爆量方法论设计分镜和 prompt。

### 核心公式

```
爆款视频 = 3秒钩子(Hook) + 主体价值(Story) + 结尾CTA(行动召唤)
```

**黄金时间分配（以 30s 视频为例）：**
| 阶段 | 时长 | 目标 | 算法影响 |
|------|------|------|---------|
| 钩子 | 0-3s | 停住手指，防止划走 | 决定是否进入下一流量池 |
| 沉浸 | 3-18s | 传递价值，留住用户 | 完播率权重最高 |
| 引爆 | 18-23s | 情绪高潮/反转 | 互动率（评论/转发） |
| CTA | 23-30s | 引导行动 | 转化率 |

**长视频节奏扩展（40-60s）：**
- 每 3-5 秒必须有画面变化或信息刺激
- 每 8-10 秒设置一个小钩子/悬念点
- 在 60-70% 位置安排情绪反转点

### 6 大钩子类型（Hook）

| 类型 | 公式 | AI 视频 prompt 落地方式 |
|------|------|----------------------|
| **悬念反转型** | 反常识结论 + 隐藏过程 | 开场画面制造认知冲突（如美食物出黑暗料理） |
| **视觉冲击型** | 超高速运动/强对比色彩 | 第一帧用夸张画面、高饱和对比色、动感运镜 |
| **痛点共情型** | 场景化痛点 + 夸张演绎 | 展现用户痛点场景（加班/堵车/手忙脚乱） |
| **数据冲击型** | 惊人数字 + 产品关联 | 画面叠加数字特效、进度条可视化 |
| **热梗借用型** | 热门 BGM/挑战 + 产品结合 | prompt 中指定"结合 XX 热梗风格" |
| **身份代入型** | "你"字句 + 精准人群 | POV 镜头，让观众感觉"就是自己" |

### FABV 卖点拆解法

营销视频的主体部分用 FABV 结构组织每段 prompt：

| 维度 | 含义 | 视频呈现 | prompt 关键词 |
|------|------|---------|-------------|
| **F** Feature | 产品特征 | 特写产品细节 | extreme close-up on detail, macro shot |
| **A** Advantage | 场景优势 | 使用前后对比 | before/after transition, split-screen |
| **B** Benefit | 用户利益 | 用户微笑/舒适场景 | warm satisfied expression, relaxed mood |
| **V** Value | 品牌价值 | LOGO + 金句浮现 | brand logo reveal, golden text overlay |

### CTA 结尾设计

结尾 ≤2 个行动指令，三选一：
1. **互动型**："你觉得呢？评论区告诉我" → 画面定格在人物看向镜头
2. **转化型**："点击链接/扫码领取" → 画面推向产品+CTA文字
3. **悬念型**："下集更精彩..." → 画面 cliffhanger，留白

### APIC 心理响应链

每个营销视频应触发完整的心理链路：

```
A (Attention) → P (Psychology) → I (Interest) → C (Conversion)
  吸引注意       植入心理         激发兴趣          引导转化
```

| 阶段 | 心理学原理 | 对应视频手法 |
|------|-----------|-------------|
| A | 模式中断 + 视觉突出 | 高对比开场 / 反常规画面 |
| P | 好奇心缺口 + 损失规避 | 悬念 / "不看就亏了" |
| I | 社会认同 + 情感共鸣 | 场景代入 / 情绪高潮 |
| C | 互惠原则 + 紧迫感 | 利益交换 / 限时引导 |

### 营销视频分镜 Checklist

- [ ] **3 秒钩子设计**：选用哪种钩子类型？
- [ ] **品牌露出时机**：自然植入 vs 结尾露出
- [ ] **情感弧线**：痛点→解决方案→满足感
- [ ] **每 3-5 秒变化**：画面/字幕/运镜至少一个变化
- [ ] **互动埋点**：第 5 秒/中间/结尾各一个
- [ ] **CTA 明确**：≤2 个行动指令
- [ ] **字幕规划**：关键信息文字叠加（很多用户静音观看）
- [ ] **色彩统一**：品牌色贯穿全片

### 营销短视频完整 Prompt 模板

```
## 段1 [0-3s] Hook — {钩子类型}
运镜：{如 whip pan / fast zoom in}
动作：{如 产品从天而降 / 人物惊讶回头}
画面：{高对比/强视觉冲击}
prompt：{按 Prompt 工程规范写}

## 段2 [3-10s] F — 产品特征展示
运镜：slow dolly toward product
动作：产品细节特写/功能演示
prompt：{产品描述 + 运镜 + 光线}

## 段3 [10-18s] A+B — 使用场景 + 用户利益
运镜：tracking shot following user
动作：用户使用产品的满足感
prompt：{场景 + 情绪 + 色彩}

## 段4 [18-25s] V — 品牌价值/情绪高潮
运镜：crane shot ascending / slow pull back
动作：品牌露出 / 金句浮现
prompt：{品牌色 + 氛围 + 升华}

## 段5 [25-30s] CTA — 行动召唤
运镜：steady push-in to CTA
动作：人物指向/产品定格/文字出现
prompt：{CTA画面 + 干净背景 + 品牌色}
```

---

## 环境变量

| 变量 | 必需 | 说明 |
|------|------|------|
| `ARK_API_KEY` | ✅ | 火山引擎 API Key |
| `MODEL_IMAGE_API_KEY` | 可选 | 图像专用 Key（优先于 ARK_API_KEY） |
| `MODEL_VIDEO_API_KEY` | 可选 | 视频专用 Key（优先于 ARK_API_KEY） |
| `MODEL_IMAGE_NAME` | 可选 | 图像模型名（默认 Seedream 4.5） |
| `MODEL_VIDEO_NAME` | 可选 | 视频模型名（默认 Seedance 1.5 Pro） |

## 使用方式

通过 `gen_studio.py` 统一脚本调用，子命令区分模式：

### 图像生成

```bash
# 文生图
python scripts/gen_studio.py image -p "一只可爱的柯基在草地上奔跑" -o ./output.png

# 指定尺寸
python scripts/gen_studio.py image -p "赛博朋克城市" -W 1024 -H 768 -o ./cyber.png
```

### 视频生成

```bash
# 文生视频
python scripts/gen_studio.py video -p "小猫骑着滑板穿过公园" -r 16:9 -d 5

# 图生视频（首帧，需 URL）
python scripts/gen_studio.py video -p "小猫跳起来" --first-frame "https://example.com/cat.png"

# 首尾帧生视频（需 URL）
python scripts/gen_studio.py video -p "平滑过渡动画" \
    --first-frame "https://example.com/start.png" \
    --last-frame "https://example.com/end.png" \
    -d 6

# 参考图生视频
python scripts/gen_studio.py video -p "[图1]戴眼镜的男生和[图2]柯基坐在草坪上" \
    --ref-images "https://example.com/boy.png" "https://example.com/dog.png"

# 查询任务状态
python scripts/gen_studio.py video --query "cgt-20260222165751-xxx"
```

### 多段视频工作流 (Workflow)

一键多段视频生成 + 首尾帧接力 + xfade 拼接 + BGM 配乐 + 字幕叠加 + 可选压缩。

```bash
# 基本用法
python scripts/workflow.py run -s storyboard.json

# 添加 BGM 配乐
python scripts/workflow.py run -s storyboard.json --bgm cinematic

# 添加字幕（文件或内联 JSON）
python scripts/workflow.py run -s storyboard.json --subtitles subs.json
python scripts/workflow.py run -s storyboard.json --subtitles '[{"start":0,"end":3,"text":"你好"}]'

# 组合：BGM + 字幕
python scripts/workflow.py run -s storyboard.json --bgm chill --subtitles subs.json

# 跳过压缩
python scripts/workflow.py run -s storyboard.json --no-compress

# 自定义超时（每段默认 1200s）
python scripts/workflow.py run -s storyboard.json --timeout 1800

# 单独提取尾帧
python scripts/workflow.py extract-frame -i clip1.mp4 -o last_frame.jpg
```

#### 分镜 JSON 格式 (`storyboard.json`)

```json
{
  "title": "项目名",
  "output": "final_video.mp4",
  "fade": 0.5,
  "compress": {"crf": 28, "scale": "1280x720"},
  "segments": [
    {
      "name": "clip1_opening",
      "prompt": "Slow dolly forward through snowstorm...",
      "ratio": "16:9",
      "duration": 8,
      "resolution": "720p",
      "generate_audio": true
    },
    {
      "name": "clip2_action",
      "prompt": "Swordsman draws blade, tracking shot...",
      "chain_from_previous": true
    }
  ]
}
```

#### 分镜顶层字段

| 字段 | 必填 | 说明 |
|------|------|------|
| `title` | 否 | 项目标题（用于临时目录命名） |
| `output` | 否 | 输出文件名（默认 `{title}.mp4`） |
| `fade` | 否 | xfade 转场时长秒（默认 0.5） |
| `compress` | 否 | 压缩配置 `{"crf": 28, "scale": "1280x720"}`，null 或省略则不压缩 |
| `segments` | ✅ | 段落数组 |

#### segment 字段

| 字段 | 必填 | 说明 |
|------|------|------|
| `name` | 否 | 段落标识名 |
| `prompt` | ✅ | 提示词 |
| `model` | 否 | 模型名（默认同 gen_studio.py） |
| `duration` | 否 | 时长秒（默认 5） |
| `ratio` | 否 | 比例（默认 16:9） |
| `resolution` | 否 | 分辨率（默认 720p） |
| `generate_audio` | 否 | 生成音频（默认 false） |
| `first_frame` | 否 | 首帧图片 URL |
| `last_frame` | 否 | 尾帧图片 URL |
| `chain_from_previous` | 否 | true 则自动从上一段提取尾帧作为首帧 |
| `ref_images` | 否 | 参考图 URL 数组 |
| `seed` | 否 | 随机种子 |

#### `--bgm` 背景配乐

内置 5 种风格的无版权 BGM（合成音，60s 循环）：

| 风格 | 特点 | 适用场景 |
|------|------|---------|
| `ambient` | 低频柔和 Drone | 文艺、自然、安静叙事 |
| `cinematic` | 深沉低音震感 | 史诗、武侠、品牌大片 |
| `energetic` | 高频律动 + 颤音 | 快节奏、运动、搞笑 |
| `chill` | 温暖中频和弦 | 日常、美食、生活 Vlog |
| `piano` | 明亮高音旋律 | 抒情、浪漫、结尾升华 |

BGM 自动裁剪至视频长度，音量降至 -18dB (volume=0.12)，带 1s 淡入和 2s 淡出。
如需替换为自定义 BGM，将 mp3 文件放入 `assets/bgm/` 目录，文件名对应风格名即可。

#### `--subtitles` 字幕叠加

接受 JSON 文件路径或内联 JSON 数组：

```json
[
  {"start": 0, "end": 3, "text": "你可曾在雪山救过一只狐狸？"},
  {"start": 15, "end": 18, "text": "不，我是那只被你抛弃的酱板鸭！"}
]
```

| 字段 | 说明 |
|------|------|
| `start` | 字幕出现时间（秒） |
| `end` | 字幕消失时间（秒） |
| `text` | 字幕文本（支持中文） |

样式：白字黑边，36pt，水平居中偏下 (80% 高度)，自动匹配系统中文字体（优先 wqy-zenhei）。

#### `--auto-subtitle` 自动字幕（Whisper 语音识别）

用 OpenAI Whisper 本地语音识别自动生成字幕，无需手动编写字幕文件。

```bash
# 自动生成字幕（默认 base 模型，中文）
python scripts/workflow.py run -s storyboard.json --auto-subtitle base

# 指定模型大小和语言
python scripts/workflow.py run -s storyboard.json --auto-subtitle small --auto-subtitle-lang en

# 自动字幕 + 手动字幕合并（手动优先，自动补充空白区域）
python scripts/workflow.py run -s storyboard.json \
  --auto-subtitle base \
  --subtitles '[{"start":0,"end":3,"text":"手动开头语"}]'
```

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--auto-subtitle MODEL_SIZE` | Whisper 模型大小：tiny/base/small/medium/large | 关闭 |
| `--auto-subtitle-lang CODE` | 语言代码：zh/en/ja/... | zh |

**模型大小选择：**

| 模型 | 大小 | 速度 | 精度 | 适用场景 |
|------|------|------|------|---------|
| tiny | ~75MB | 极快 | 低 | 快速预览 |
| base | ~150MB | 快 | 中（中文够用） | **默认推荐** |
| small | ~500MB | 中 | 高 | 短视频正式输出 |
| medium | ~1.5GB | 慢 | 很高 | 长视频、专业场景 |
| large | ~3GB | 很慢 | 最高 | 需要高精度时 |

**注意事项：**
- 首次运行需下载模型（按模型大小 75MB~3GB），请耐心等待
- 自动字幕和手动字幕可共存：时间重叠时手动字幕优先，自动字幕补充空白区域
- 处理位置：旁白之后、手动字幕之前（此时音频已包含旁白+BGM）
- 需要安装 `openai-whisper`：`pip install openai-whisper`

**独立使用（不依赖 workflow）：**
```bash
# 从视频生成 SRT 文件
python scripts/auto_subtitle.py -i video.mp4 -o subs.srt

# 输出 JSON 格式（可直接用于 --subtitles 参数）
python scripts/auto_subtitle.py -i video.mp4 --json

# 从音频文件生成
python scripts/auto_subtitle.py -i audio.mp3 -o subs.srt --model small --language en
```

#### 工作原理

1. 脚本自动启动临时 HTTP server 暴露本地帧文件（自动获取公网 IP）
2. `chain_from_previous: true` 时自动提取上一段尾帧并传递给下一段
3. 所有段生成完毕后用 ffmpeg xfade 拼接（带交叉淡入淡出）
4. 可选压缩（默认 CRF 28, 1280×720）
5. 可选 BGM 混入（amix，BGM 降音量至 0.12）
6. 可选字幕叠加（drawtext 滤镜）
7. 处理流水线：拼接 → 压缩 → BGM → 旁白 → 自动字幕 → 字幕 → 音效 → LOGO
8. 段落失败不影响已成功的段，最终会报告成功/失败统计

#### 输出 JSON

```json
{
  "ok": true,
  "title": "项目名",
  "segments": 3,
  "successful": 3,
  "total_duration": 24.5,
  "output": "/path/to/final_video.mp4",
  "size_mb": 12.3,
  "bgm": "cinematic",
  "subtitles": 2,
  "segment_results": [
    {"name": "clip1_opening", "ok": true, "task_id": "cgt-xxx", "duration": 8.2, "local_path": "..."}
  ]
}
```

#### 完整示例

```bash
# 一键生成 3 段武侠短片 + 电影配乐 + 字幕
python scripts/workflow.py run -s wuxia.json \
  --bgm cinematic \
  --subtitles '[{"start":0,"end":3,"text":"大雪纷飞，一位侠客独自行走在雪山之中"},{"start":8,"end":11,"text":"突然，一只受伤的白狐出现在路中央"}]'
```

#### 环境变量

额外支持 `PUBLIC_IP` / `HOST_IP` 指定公网 IP（否则自动检测）。
设置 `GENSTUDIO_KEEP_TEMP=1` 可保留临时文件用于调试。

### 通用参数

| 参数 | 子命令 | 说明 |
|------|--------|------|
| `-p, --prompt` | 全部 | 提示词（必填） |
| `-m, --model` | 全部 | 指定模型名 |
| `-o, --output` | image | 输出文件路径 |
| `-W, --width` | image | 图片宽度（默认 1024） |
| `-H, --height` | image | 图片高度（默认 1024） |
| `-r, --ratio` | video | 画面比例（默认 16:9） |
| `-d, --duration` | video | 视频时长秒（默认 5） |
| `--resolution` | video | 分辨率（480p/720p/1080p） |
| `--first-frame` | video | 首帧图片 URL |
| `--last-frame` | video | 尾帧图片 URL |
| `--ref-images` | video | 参考图 URL（可多个，空格分隔） |
| `--ref-videos` | video | 参考视频 URL（可多个） |
| `--ref-audios` | video | 参考音频 URL（可多个） |
| `--generate-audio` | video | 生成音频（仅 Seedance 1.5） |
| `--no-watermark` | video | 去水印 |
| `--seed` | video | 随机种子 |
| `-t, --timeout` | video | 轮询超时秒（默认 1200） |
| `--query` | video | 查询任务 ID 状态 |

## 输出格式

所有命令 stdout 输出一行 JSON：

**图像成功：**
```json
{"ok": true, "type": "image", "url": "https://...", "local_path": "/path/to/file.png"}
```

**视频成功：**
```json
{"ok": true, "type": "video", "task_id": "cgt-xxx", "status": "succeeded", "video_url": "https://...", "local_path": "/path/to/file.mp4"}
```

**失败：**
```json
{"ok": false, "error": "错误信息"}
```

## 返回给用户

生成成功后，必须以两种方式返回：

1. **文件路径**：`/root/.openclaw/workspace/skills/gen-studio/xxx.png`（图像）或 `.mp4`（视频）
2. **可预览链接**（Markdown）：
   - 图像：`![描述](url)`
   - 视频：`<video src="url" width="640" controls>描述</video>`

如需发送文件给用户，使用 `MEDIA:` 指令（参考 wecom-send-media 技能）。

## 🎬 多段连续叙事规范（首尾帧延续）

当需要生成多段视频拼接成完整短片时，人物和场景一致性是核心挑战。

### 一致性保障三层策略

按优先级从高到低：

| 策略 | 原理 | 适用场景 |
|------|------|---------|
| **① 首尾帧接力** | 上段尾帧 → 下段首帧，物理级连贯 | 场景转换、动作衔接 |
| **② 参考图锚定** | 同一角色的参考图贯穿所有段落 | 角色外貌一致 |
| **③ 文本描述锁定** | 角色描述词逐段完全一致 | 风格/色彩统一 |

### 策略 ①：首尾帧接力流程

```
段1: 生成自由视频 → 提取尾帧（上传获取 URL）
段2: 尾帧 URL 作为 first-frame → 提取尾帧 URL
段3: 段2尾帧 URL 作为 first-frame → ...
最终: ffmpeg xfade 拼接，交叉淡入淡出
```

#### 提取尾帧
```bash
# 取视频末尾 0.5 秒的帧
ffmpeg -y -sseof -0.5 -i clip1.mp4 -frames:v 1 -q:v 2 clip1_last_frame.jpg
```

#### 上传本地帧为 URL
Seedance API 的 first-frame 仅接受 URL。解决方案：

```bash
# 方案 A：上传到对象存储获取公网 URL（推荐）
# 方案 B：临时起一个 HTTP 服务
cd /path/to/frames && python3 -m http.server 8888 &
# 然后使用 http://<server-ip>:8888/clip1_last_frame.jpg
```

#### 交叉淡入淡出拼接
```bash
FADE=0.5
ffmpeg -y \
  -i clip1.mp4 -i clip2.mp4 -i clip3.mp4 \
  -filter_complex "
    [0:v][1:v]xfade=transition=fade:duration=${FADE}:offset=7.55[v01];
    [v01][2:v]xfade=transition=fade:duration=${FADE}:offset=15.1[outv];
    [0:a][1:a]acrossfade=d=${FADE}[a01];
    [a01][2:a]acrossfade=d=${FADE}[outa]
  " \
  -map "[outv]" -map "[outa]" \
  -c:v libx264 -crf 20 -c:a aac \
  final.mp4
```

**offset 计算**：`offset = N × (clip_duration - fade_duration)`，N 从 0 开始递增。

**可选转场效果**：`fade` / `dissolve` / `slideleft` / `slideright` / `wiperight` / `circleopen`

### 策略 ②：参考图锚定角色

1. **先生成角色定妆照**（文生图），获得角色参考图 URL
2. **每段视频都用 `--ref-images` 传入同一角色参考图**
3. **prompt 中角色描述保持完全一致的用词**

```
# 第一步：生成角色定妆照
python scripts/gen_studio.py image \
  -p "A tall swordsman in dark blue robes, silver hair tied back, scar on left cheek, warm amber eyes, standing in snowy mountain" \
  -o ./characters/swordsman.png

# 第二步：每段视频都带同一参考图
python scripts/gen_studio.py video \
  -p "slow dolly forward, [图1] 发现白狐..." \
  --ref-images "https://xxx/swordsman.png" \
  -r 16:9 -d 8
```

### 策略 ③：文本描述锁定

**所有段落共享的角色/场景描述块必须逐字一致：**

```
# 定义描述块（在生成前确定，贯穿全片）
CHARACTER_HERO = "a tall swordsman in dark blue robes with silver hair tied back and a scar on his left cheek"
SETTING_MOUNTAIN = "snow-covered mountain path with ancient pine trees, heavy snowfall"
COLOR_GRADE = "cool blue and warm amber contrast, 35mm film grain, 邵氏武侠复古美学"

# 每段 prompt 都使用完全相同的描述块 + 不同的动作/运镜
```

### 多段生成 Checklist

生成多段短片前，按此清单准备：

- [ ] **角色定妆**：生成主要角色参考图（文生图）
- [ ] **描述锁定**：写出角色/场景/风格描述块，全片共用
- [ ] **分镜脚本**：每段标注运镜、动作、时长、情绪节奏
- [ ] **首尾帧计划**：哪些段之间需要首尾帧接力
- [ ] **色彩统一**：所有段使用相同的 color grade 关键词
- [ ] **转场方案**：确定 xfade 转场类型和时长
- [ ] **音频策略**：generate-audio 开关、最终是否需要配乐

### 分镜脚本模板

```
# 片名：XXX
# 总时长：~XXs（X 段 × Xs）
# 色彩：{COLOR_GRADE}
# 角色：{CHARACTER_DESC}

## 段1 [0-8s] — 交代场景
- 镜头：establishing wide shot, slow crane descending
- 动作：{具体动作}
- 情绪：{mood}
- 首帧：无 | 尾帧：→ 传给段2

## 段2 [8-16s] — 核心冲突
- 镜头：medium close-up, tracking shot
- 动作：{具体动作}
- 首帧：← 段1尾帧 | 尾帧：→ 传给段3
```

---

## 🎭 角色设计工作流

当视频涉及多个段落且需要角色一致性时，使用 **character_designer.py** + **storyboard_helper.py** + **workflow.py** 三件套完成从角色设计到最终视频的全流程。

### 工具链概览

```
character_designer.py → storyboard_helper.py → workflow.py run
     生成定妆照            组装分镜模板          批量生成+拼接
```

### 完整工作流（推荐）

#### 步骤 1：创建角色配置文件

创建 `characters.json`：

```json
{
  "swordsman": {
    "description": "A tall ancient Chinese swordsman in dark blue fur-lined robe, silver hair tied back with a leather cord, scar on left cheek, warm amber eyes, stern expression, muscular build",
    "style": "Shaw Brothers wuxia复古美学, 35mm film grain"
  },
  "fox": {
    "description": "A mystical white fox with glowing blue eyes, nine flowing tails, surrounded by faint blue spiritual aura, fluffy white fur"
  }
}
```

#### 步骤 2：批量生成定妆照

```bash
# 预览 prompt（不生成，推荐先执行）
python scripts/character_designer.py -c characters.json --dry-run

# 正式生成（每个角色 3 张：front / side / closeup）
python scripts/character_designer.py -c characters.json

# 指定输出目录和全局风格
python scripts/character_designer.py -c characters.json \
  --style "Shaw Brothers wuxia复古美学, 35mm film grain" \
  -o ./my_project/characters
```

输出目录结构：
```
characters/
├── swordsman/
│   ├── swordsman_front.png      ← 正面半身（主参考图）
│   ├── swordsman_side.png       ← 侧面/动态姿势
│   └── swordsman_closeup.png    ← 面部特写
└── fox/
    ├── fox_front.png
    ├── fox_side.png
    └── fox_closeup.png
```

#### 步骤 3：创建场景列表

创建 `scenes.json`：

```json
[
  {
    "name": "clip1_opening",
    "prompt": "Slow dolly forward through snowstorm, the swordsman walking alone on mountain path, heavy snowfall",
    "characters": ["swordsman"],
    "duration": 8
  },
  {
    "name": "clip2_encounter",
    "prompt": "Medium close-up, the swordsman discovers an injured white fox lying in the snow, reaches out hand",
    "characters": ["swordsman", "fox"],
    "duration": 6
  },
  {
    "name": "clip3_climax",
    "prompt": "Wide shot, the fox transforms into spiritual light, wrapping around the swordsman, magical aura",
    "characters": ["swordsman", "fox"],
    "duration": 8
  }
]
```

#### 步骤 4：生成分镜模板

```bash
python scripts/storyboard_helper.py \
  -t "雪狐侠缘" \
  -c characters.json \
  -s scenes.json \
  -o wuxia_storyboard.json
```

`storyboard_helper.py` 会自动：
- 将角色描述填入 `characters` 字段
- 查找 `characters/` 目录中的定妆照，填入每个 segment 的 `ref_images`
- 生成完整的可运行 storyboard JSON

#### 步骤 5：生成视频

```bash
python scripts/workflow.py run -s wuxia_storyboard.json --bgm cinematic
```

Workflow 会自动：
- 将角色描述注入每段 prompt
- 将 `ref_images` 传给视频生成 API（实现角色外观锚定）
- 首尾帧接力 + xfade 拼接 + BGM 配乐

### 手动方式（不使用 helper 脚本）

也可以手动编写 storyboard JSON，直接引用定妆照路径：

```json
{
  "title": "武侠短片",
  "characters": {
    "swordsman": {
      "ref": "characters/swordsman/swordsman_front.png",
      "description": "a tall ancient Chinese swordsman in dark blue fur-lined robe with silver hair tied back, scar on left cheek, warm amber eyes"
    },
    "fox": {
      "ref": "characters/fox/fox_front.png",
      "description": "a mystical white fox with glowing blue eyes and nine flowing tails"
    }
  },
  "segments": [
    {
      "name": "opening",
      "prompt": "Slow dolly forward through snowstorm, the swordsman walking alone",
      "characters": ["swordsman"],
      "duration": 8
    },
    {
      "name": "encounter",
      "prompt": "Medium close-up, swordsman discovers injured white fox",
      "characters": ["swordsman", "fox"],
      "duration": 6
    }
  ]
}
```

**注意**：`ref_images` 会由 workflow.py 自动从 `characters.{name}.ref` 填充到对应 segment，无需手动指定。

### 角色系统行为说明

| 字段 | 说明 |
|------|------|
| `characters`（顶层） | 角色定义字典 |
| `characters.{name}.ref` | 定妆照文件路径，自动填入 segment 的 `ref_images` |
| `characters.{name}.all_refs` | 所有角度参考图路径数组（可选） |
| `characters.{name}.description` | 角色外观描述，自动注入到 prompt |
| `segments[].characters` | 该段引用的角色名列表（可选，省略则注入全部角色） |

**自动注入规则：**
- 如果 segment 指定了 `characters` 列表，只注入对应角色的描述和 ref_images
- 如果 segment 未指定，注入所有已定义角色的描述（不注入 ref_images）
- 如果 segment 已手动指定 `ref_images`，不会覆盖
- 角色描述附加在 prompt 末尾

### 定妆照 Prompt 规范

`character_designer.py` 自动构建的 prompt 遵循以下规范：

- **前缀**：`Character design sheet, [angle] view`
- **主体**：完整的角色外貌描述（发型、服装、体型、表情、特征）
- **风格**：可选的全局或角色级风格描述
- **后缀**：`Clean white background, concept art style, highly detailed, 8K, consistent character design`

三个角度自动生成：
| 角度 | 文件后缀 | 用途 |
|------|---------|------|
| 正面半身 | `_front.png` | 主参考图，用于 `--ref-images` |
| 侧面/动态 | `_side.png` | 辅助参考，丰富角度 |
| 面部特写 | `_closeup.png` | 面部细节锚定 |

**核心原则**：不同角度的 prompt 中，角色描述部分**逐字完全一致**，仅修改视角词。这是角色一致性的基础。

### 角色一致性最佳实践

1. **定妆照先行**：先确定所有角色的完整描述，生成定妆照后再写分镜
2. **描述锁定**：角色外貌描述确定后全片共用，不要分段微调用词
3. **风格统一**：用 `--style` 参数统一所有角色的视觉风格
4. **角度丰富**：3 张定妆照比 1 张效果好，给模型更多视觉信息
5. **ref-images 锚定**：确保 `ref` 字段指向正确的定妆照路径
6. **首尾帧接力**：配合 `chain_from_previous` 实现场景间物理级连贯
7. **预览优先**：先用 `--dry-run` 检查 prompt，确认无误再生成

### 角色一致性 Checklist

- [ ] 为每个主要角色创建 `characters.json` 配置
- [ ] 使用 `character_designer.py --dry-run` 预览 prompt
- [ ] 使用 `character_designer.py` 生成 3 张/角色定妆照
- [ ] 检查生成的定妆照，确认角色外观符合预期
- [ ] 使用 `storyboard_helper.py` 生成分镜模板（自动填入 ref_images）
- [ ] 检查生成的 storyboard JSON，确认 ref_images 路径正确
- [ ] 角色描述在不同分镜中**逐字一致**
- [ ] 运行 `workflow.py run` 生成最终视频

---

## 🖼️ LOGO 叠加工具

AI 视频模型无法生成正确的文字/LOGO。使用 `logo_overlay.py` 在后期精确叠加品牌标识。

### 独立使用

```bash
# 基本用法
python scripts/logo_overlay.py -i video.mp4 -o output.mp4 --logo logo.png

# 右下角，缩放为视频宽度的 8%
python scripts/logo_overlay.py -i video.mp4 -o output.mp4 \
  --logo logo.png --position bottom-right --scale 8

# 仅在第 3-10 秒显示
python scripts/logo_overlay.py -i video.mp4 -o output.mp4 \
  --logo logo.png --start 3 --end 10

# 自定义边距
python scripts/logo_overlay.py -i video.mp4 -o output.mp4 \
  --logo logo.png --position top-left --padding 30
```

### 在 Workflow 中使用

**CLI 参数方式：**
```bash
# 简单路径
python scripts/workflow.py run -s storyboard.json --logo brand_logo.png

# 完整配置（JSON 字符串）
python scripts/workflow.py run -s storyboard.json \
  --logo '{"logo":"brand_logo.png","position":"bottom-right","scale":8}'
```

**分镜 JSON 方式：**
```json
{
  "title": "品牌宣传片",
  "logo": {
    "logo": "assets/logos/brand.png",
    "position": "top-left",
    "scale": 8,
    "padding": 15,
    "start": 2,
    "end": -1
  },
  "segments": [...]
}
```

### 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--logo` | LOGO 图片路径（支持透明 PNG）或 JSON 配置 | 必填 |
| `--position` | 位置：top-left / top-right / bottom-left / bottom-right / center | top-left |
| `--scale` | 缩放比例，占视频宽度的百分比（8 = 8%） | 0（原始尺寸） |
| `--padding` | 边距像素 | 10 |
| `--start` | 出现时间（秒） | 0（从头开始） |
| `--end` | 消失时间（秒） | -1（到结尾） |

### 处理流水线

LOGO 叠加是最后一步，在拼接 → 压缩 → BGM → 字幕之后执行：

```
拼接 → 压缩 → BGM → 旁白 → 自动字幕 → 字幕 → 音效 → LOGO 叠加 → 最终输出
```

视频模型出错时可降级：
- `doubao-seedance-1-5-pro-251215`（默认）
- `doubao-seedance-1-0-pro-250528`

## 注意事项

- Prompt 建议 2-4 句，≤200 词，遵循上述 9 维度结构
- **禁止在 prompt 中描述具体文字内容**（详见「文字规避规则」），用视觉特征替代
- 首尾帧/参考图仅支持 URL，不支持本地路径
- 首尾帧比例应与输出比例一致
- 参考图：1-4 张，支持 jpeg/png/webp/bmp/tiff/gif
- 参考视频：0-3 个，mp4/mov，总时长 ≤ 15s
- 参考音频：0-3 个，mp3/wav，总时长 ≤ 15s
- 音频生成仅 Seedance 1.5 Pro 支持
- 轮询超时后可用 `--query` 继续查询

## 模型回退

视频模型出错时可降级：
- `doubao-seedance-1-5-pro-251215`（默认）
- `doubao-seedance-1-0-pro-250528`
