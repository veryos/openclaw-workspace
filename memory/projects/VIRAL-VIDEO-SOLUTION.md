# 爆款营销视频解决方案

> 撰写：小开 🦎 | 参考：子专家研究（超时，人工补充）| 日期：2026-03-31

---

## 一、现状真实能力评估

### gen-studio（生成工坊）

**优势：**
- `workflow.py` 是核心，支持多段并行提交 + 链式首尾帧接力
- 内置本地 HTTP 服务（自动检测公网 IP），解决首尾帧 URL 问题——**本地帧文件不需要手动上传**
- xfade 拼接、BGM 混音（5种风格）、字幕叠加、LOGO 叠加、压缩，全流程完整
- edge-tts 配音已内置（云希/云音/云健/云皓）
- Whisper 本地自动字幕（base 模型已够用）
- 断点续跑：已有 .mp4 则跳过该段

**局限：**
- 首尾帧 URL 问题：依赖公网 IP 检测，`chain_from_previous` 模式串行等待，有一段失败则整链断
- 视频时长上限 12s（Seedance 模型限制），多段拼接后才能达到 30s+ 成品
- `generate_audio` 仅 Seedance 1.5 支持，且与 `--no-watermark` 不能同时用

### viral-video-script（脚本生成）

**优势：**
- 25 个广告行业分类（FMCG/电子/服饰/家居/健康等）
- 4 段式结构：Hook(0-3s) → Product(3-8s) → Benefit(8-12s) → CTA(12-15s)，与短视频算法逻辑完全对齐
- 合规检查内置（广告法违禁词自动标红）
- 5 大通用脚本结构（PREP/对比/FIRE/RIDE/强化IP）覆盖非广告场景
- 输出 `image_gen` + `video_gen` 两套提示词，可直接喂给 gen_studio

**局限：**
- **脚本 → storyboard.json 中间缺一环**：输出的 YAML 场景描述不是直接可用的 storyboard JSON，需要人工映射
- 没有自动将"场景时间戳"映射为"分镜 segment"
- 行业模板中 `{产品类型}` 等占位符需要人工填充

### atlas-cloud-ai-api（统一 API）

**优势：**
- Kling v3.0 / Seedance 1.5 Pro 均有 15% 价格优惠
- Kling v3.0 I2V Fast（首尾帧）低至 $0.018/次，远低于 Seedance
- 单一 API Key 管理所有模型

**局限：**
- gen-studio 目前 hardcode 火山引擎 Ark 端点，不支持 Atlas Cloud
- 替换需要修改 gen_studio.py 底层调用逻辑

### 其他技能

| 技能 | 用途 | 评价 |
|------|------|------|
| openai-whisper | 本地字幕 | ✅ 已装，base 模型够用 |
| image-generate | 独立图生 | 与 gen-studio 重复，保留 gen-studio 即可 |
| video-generate | 独立视频生成 | 与 gen-studio 重复，保留 gen-studio 即可 |
| marketing-skills | 23营销模块 | ✅ social-content、paid-ads、copywriting 可辅助脚本优化 |

---

## 二、核心缺失：脚本→分镜自动转换

### 问题

viral-video-script 输出：
```yaml
scenes:
  - timestamp: "0-3s"
    type: "hook"
    visual: "问题呈现..."
    camera: "建立场景..."
  - timestamp: "3-8s"
    type: "product"
    ...
```

gen-studio 需要：
```json
{
  "segments": [
    {"name": "hook", "prompt": "文生图提示词", "duration": 3},
    {"name": "product", "prompt": "...", "duration": 5},
    ...
  ]
}
```

**两者之间没有自动桥梁。** 这是最大断点。

### 解决方案

写一个 `script_to_storyboard.py` 转换器：

```python
# 输入：viral-video-script 输出的 YAML/JSON 脚本
# 输出：gen-studio workflow.py 可用的 storyboard.json

"""
核心映射逻辑：
1. timestamp → duration（end - start）
2. visual + camera + lighting → 拼接成 Seedance prompt（9维度结构）
3. audio → 记录到 segment 元数据（后续 edge-tts 配音用）
4. type → segment name（hook/product/benefit/cta）
5. ratio → 从 meta.ratio 继承或默认 9:16（抖音标准）
6. 5s 默认时长（可覆盖 timestamp 计算值）
"""
```

**这个脚本应该在 viral-video-script skill 目录下创建，作为 reference-to-storyboard 的官方转换工具。**

---

## 三、完整流水线设计

```
输入：产品/主题 + 行业分类
  ↓
[Step 1] viral-video-script
  生成 YAML 场景脚本（Hook/Product/Benefit/CTA）
  输入：产品信息 → 输出：fmcg_15s_v1.yaml
  ↓
[Step 2] script_to_storyboard.py（新写）
  YAML → storyboard.json 自动转换
  填充 Seedance prompt 模板
  ↓
[Step 3] gen-studio workflow.py
  读取 storyboard.json
  ① 文生图（首帧/分镜图）
  ② 首尾帧接力生成视频
  ③ xfade 拼接 + BGM
  ④ edge-tts 配音（如有旁白文案）
  ⑤ Whisper 自动字幕
  ⑥ LOGO 叠加
  ↓
输出：成片 mp4 + 字幕 srt
```

**关键：Step 2 是缺失环节，Step 3 的 gen-studio 已完整。**

---

## 四、技术细节

### 本地帧文件 → URL（gen-studio 已解决）

`workflow.py` 启动时自动：
1. 检测公网 IP（环境变量 / 多个 fallback）
2. 启动临时 HTTP server 暴露 `temp/` 目录
3. 自动拼装 `http://<公网IP>:<端口>/frame.jpg`

**不需要手动上传，这是 gen-studio 的内置能力。**

### 多段首尾帧接力流程

```
段1（文生视频）→ 提取尾帧 → 段2首帧
段2（首帧引导）→ 提取尾帧 → 段3首帧
...
xfade 拼接：ffmpeg filter_complex xfade（可配置 dissolve/fade/slide）
```

`chain_from_previous: true` 时，workflow.py 自动完成此链条。

### Atlas Cloud 替换评估

**结论：当前不改。**

理由：
1. gen-studio 已 hardcode Ark 端点，改动成本高
2. 套餐内额度（MiniMax Max-极速版）图片 200 张/天，视频 3 部/天
3. Atlas Cloud 适合多模型轮换场景，当前固定 Seedance 够用
4. 如未来需要 Kling/Vidu，再考虑集成

---

## 五、改进建议

### 优先级 P0：script_to_storyboard.py（必须补）

**位置**：`/root/.openclaw/workspace/skills/viral-video-script/scripts/script_to_storyboard.py`

**输入**：viral-video-script 输出的 YAML 结构（或直接接受用户输入的产品信息）

**输出**：gen-studio `workflow.py -s` 可用的 storyboard.json

**关键逻辑**：
```
scene.visual + scene.camera + scene.lighting
→ Seedance 9维度 prompt 构建
→ segment.prompt

scene.timestamp → segment.duration
scene.type → segment.name

meta.ratio → storyboard.global ratio（或 per-segment 覆盖）
```

### 优先级 P1：viral-video-script 直接输出 storyboard.json

在 Step 1 的基础上，让 viral-video-script 支持 `--format storyboard` 直接输出 JSON，减少中间转换。

### 优先级 P2：Atlas Cloud 多模型支持

如果未来需要切换 Kling/vidu v3，在 gen_studio.py 中把 API 端点参数化，支持 `--api-base` 覆盖。

---

## 六、推荐架构

### 工具栈（最终推荐）

| 环节 | 工具 | 理由 |
|------|------|------|
| 脚本生成 | viral-video-script | 25行业分类 + 合规 + 爆款结构 |
| 脚本→分镜 | script_to_storyboard.py（新） | 自动映射 YAML → storyboard.json |
| 图片生成 | gen-studio（Seedream） | 已有 workflow 支持 |
| 视频生成 | gen-studio（Seedance） | 首尾帧接力 + xfade 拼接 |
| 配音 | edge-tts（gen-studio 内置） | 云希声音，支持中文 |
| 字幕 | Whisper base（gen-studio 内置） | 本地运行，无需 API |
| LOGO | logo_overlay.py（gen-studio 内置） | 后期叠加 |
| BGM | gen-studio 5种风格 | 合成音，免费无版权 |

**不需要额外安装 Atlas Cloud / 视频API / 配音API，当前工具链已完整。**

---

## 七、实施步骤

### 步骤 1（立即可做）
写 `script_to_storyboard.py`，实现 viral-video-script YAML → storyboard.json 转换，运行测试。

### 步骤 2（验证流程）
用真实产品走通全流程：
1. 选定一个 FMCG 产品（如饮料）
2. viral-video-script 生成脚本
3. script_to_storyboard 转换
4. gen-studio workflow.py 生成视频
5. 检查输出质量

### 步骤 3（优化 prompt）
根据步骤 2 输出质量，调整 Seedance prompt 模板（参考 gen-studio SKILL.md 的 9 维度规范）。

### 步骤 4（抖音 cookie）
等老段配置好抖音 cookie（阻塞点），接入视频素材采集环节，打通"参考爆款视频 → 克隆画面风格"的全链路。

---

## 八、总结

**现有技能已经够用，缺的是一个转换器。**

- gen-studio 比我原来以为的要强：本地 HTTP 暴露帧文件、断点续跑、edge-tts 配音均已内置
- viral-video-script 的广告模块结构完整，Hook/Product/Benefit/CTA 与算法逻辑对齐
- 主要 gap 是脚本输出的 YAML 不能直接喂给 workflow，需要一个 `script_to_storyboard.py`
- Atlas Cloud 当前不需要，套餐内额度够用

### Demo 实测已验证 ✅（2026-03-31）

- 2 段全部生成成功：Hook(5s) + Product(5s) → 拼接 → 7.8s 成品
- 首尾帧接力正常：段1尾帧 → 段2首帧 ✅
- BGM 混合正常 ✅
- 发现并修复的 bug：
  1. `DEFAULT_IMAGE_SIZE: 1344x768` → `2560x1440`（Seedream 要求≥3,686,400像素）
  2. 无音轨视频 BGM `amix` 报错 → 加了 `has_audio_stream()` 检测，走 stream-copy 路径
  3. 音频拼接失败时 xfade 无音频模式正常降级 ✅

**下一步行动：写 `script_to_storyboard.py`，然后跑通第一个完整 Demo。**
