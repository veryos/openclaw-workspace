# 音效库 (SFX Library)

共 **56 个**合成音效，按场景分类。所有音效由 ffmpeg 合成，无需网络。

## 目录结构

```
sfx/
├── transition/   转场音效 (11个)
├── impact/       冲击/强调 (11个)
├── rise/         上升/紧张 (9个)
├── ui/           UI/提示 (11个)
├── nature/       自然/环境 (8个)
└── music/        音乐片段 (6个)
```

## transition/ — 转场音效

| 文件 | 时长 | 说明 |
|------|------|------|
| `whoosh.mp3` | ~1s | 通用呼啸转场 |
| `whoosh_fast.mp3` | ~0.3s | 快速呼啸 |
| `whoosh_slow.mp3` | ~1.2s | 缓慢呼啸 |
| `whoosh_medium.mp3` | ~0.6s | 中速呼啸 |
| `swoosh_down.mp3` | ~0.8s | 下坠呼啸 |
| `sweep_left.mp3` | ~0.6s | 左声道扫过 |
| `sweep_right.mp3` | ~0.6s | 右声道扫过 |
| `zoom_in.mp3` | ~0.5s | 拉近效果 |
| `zoom_out.mp3` | ~0.5s | 推远效果 |
| `glitch.mp3` | ~0.5s | 数字故障 |
| `flash.mp3` | ~0.3s | 闪光效果 |
| `reveal.mp3` | ~1s | 揭示/展示 |

**适用场景**: 视频转场、画面切换、元素出入场

## impact/ — 冲击/强调音效

| 文件 | 时长 | 说明 |
|------|------|------|
| `impact.mp3` | ~1s | 通用冲击 |
| `bass_drop.mp3` | ~1s | 低音坠落 |
| `hit_hard.mp3` | ~0.2s | 重击 |
| `hit_soft.mp3` | ~0.3s | 轻击 |
| `slam.mp3` | ~0.5s | 猛击/砸 |
| `punch.mp3` | ~0.15s | 拳击 |
| `thud.mp3` | ~0.4s | 闷响 |
| `crash.mp3` | ~1s | 碎裂/碰撞 |
| `explosion.mp3` | ~1.5s | 爆炸 |
| `pop.mp3` | ~0.1s | 气泡/弹出 |
| `snap.mp3` | ~0.1s | 弹指/清脆 |

**适用场景**: 强调重点、标题出现、卡点节奏、动作反馈

## rise/ — 上升/紧张音效

| 文件 | 时长 | 说明 |
|------|------|------|
| `rise.mp3` | ~1s | 通用上升 |
| `tension_build.mp3` | ~2s | 紧张感递增 |
| `suspense.mp3` | ~2s | 悬疑氛围 |
| `heartbeat.mp3` | ~1.5s | 心跳 |
| `riser_fast.mp3` | ~0.8s | 快速上升 |
| `riser_slow.mp3` | ~2s | 缓慢上升 |
| `drum_roll.mp3` | ~1.5s | 鼓点滚奏 |
| `countdown.mp3` | ~1.5s | 倒计时 |
| `alert.mp3` | ~1s | 警报/警告 |

**适用场景**: 反转前铺垫、悬念制造、倒计时、预告片

## ui/ — UI/提示音效

| 文件 | 时长 | 说明 |
|------|------|------|
| `tone.mp3` | ~1s | 通用提示音 |
| `click.mp3` | ~0.05s | 点击 |
| `success.mp3` | ~0.65s | 成功（三音上行） |
| `error.mp3` | ~0.3s | 错误/失败 |
| `notification.mp3` | ~0.3s | 通知 |
| `coin.mp3` | ~0.2s | 金币/收集 |
| `level_up.mp3` | ~0.4s | 升级 |
| `power_up.mp3` | ~0.5s | 能量增强 |
| `unlock.mp3` | ~0.3s | 解锁 |
| `message.mp3` | ~0.15s | 消息提示 |
| `swipe.mp3` | ~0.15s | 滑动 |

**适用场景**: App/游戏交互、通知提示、按钮反馈、直播特效

## nature/ — 自然/环境音效

| 文件 | 时长 | 说明 |
|------|------|------|
| `wind.mp3` | ~2s | 风 |
| `rain.mp3` | ~2s | 雨 |
| `thunder.mp3` | ~2s | 雷 |
| `fire_crackle.mp3` | ~2s | 火焰噼啪 |
| `birds.mp3` | ~2s | 鸟鸣 |
| `water_drop.mp3` | ~0.3s | 水滴 |
| `ocean_waves.mp3` | ~2s | 海浪 |
| `forest.mp3` | ~2s | 森林环境 |

**适用场景**: 背景氛围、Vlog、ASMR、冥想、播客

## music/ — 音乐片段

| 文件 | 时长 | 说明 |
|------|------|------|
| `intro_short.mp3` | ~1.5s | 片头音乐 |
| `outro_short.mp3` | ~2s | 片尾音乐 |
| `victory.mp3` | ~1s | 胜利/凯旋 |
| `sad.mp3` | ~2s | 忧伤/忧郁 |
| `funny.mp3` | ~0.8s | 搞笑/滑稽 |
| `dramatic.mp3` | ~2s | 戏剧性 |

**适用场景**: 短视频片头片尾、情绪渲染、转场音乐

## 技术说明

- **格式**: MP3 (libmp3lame)
- **采样率**: 44100 Hz
- **合成工具**: ffmpeg `lavfi` 音频源 + 滤镜链
- **文件大小**: 每个 ≤ 17KB，总计 ~624KB
- **授权**: 合成音效，无版权限制

## 重新生成

所有音效可随时用 ffmpeg 重新合成，无需网络：

```bash
# 示例：重新生成 click
ffmpeg -y -f lavfi -i "sine=frequency=1200:duration=0.05" \
  -af "volume=1.5,afade=t=out:st=0.02:d=0.03" \
  ui/click.mp3
```
