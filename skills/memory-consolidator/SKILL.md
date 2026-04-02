# Memory Consolidator - 记忆整理技能

> 按项目结构自动整理每日记忆，提炼关键决策，更新到 MEMORY.md 和项目级记忆文件。

## 触发场景
- 心跳执行（每 30 分钟检查一次）
- 用户说"整理记忆"、" consolidation"、"记忆整理"
- cron 定时触发（每日 23:00 UTC+8）

## 工作目录
`/root/.openclaw/workspace/memory/`

## 项目结构（当前）

| 项目 | 路径 | 状态 |
|------|------|------|
| openclaw-management | 内核级 | 🟢 活跃 |
| titan | memory/projects/titan/ | 🟢 活跃 |
| stock-analysis | memory/projects/stock-analysis/ | 🟢 活跃 |
| stock-quant | memory/projects/stock-quant/ | 🟡 进行中 |
| viral-video-clone | memory/projects/viral-video-clone/ | 🟡 阻塞 |
| vless-proxy | memory/projects/vless-proxy/ | 🟢 活跃 |

## 整理规则

### 层级结构
```
MEMORY.md                    # 全局长期记忆（核心决策、系统架构）
memory/
├── YYYY-MM-DD.md           # 每日日志（原始记录）
├── projects/
│   ├── titan/
│   │   └── README.md      # titan 项目独立记忆
│   ├── stock-analysis/
│   │   └── README.md      # 股票分析项目记忆
│   └── ...
└── infrastructure/          # 基础设施记录
```

### 决策分类规则
1. **系统架构变更** → MEMORY.md 系统架构节
2. **项目决策** → projects/{project}/README.md
3. **待办事项** → workspace/TODO.md
4. **基础设施** → memory/infrastructure/
5. **通用洞察/教训** → MEMORY.md 最近变更节

### 每日整理阈值
- 同一项目每日超过 3 条记录 → 提炼到项目 README
- 涉及架构/渠道/插件变更 → 更新 MEMORY.md
- 涉及人员/联系信息 → 更新 MEMORY.md
- 阻塞问题解决 → 更新 STATUS-DASHBOARD.md

## 执行方式
- 子 agent 执行（sessions_spawn mode=run）
- 主 agent 不阻塞

## 输出
- 更新后的文件列表（不打印内容）
- 异常时告警，不静默失败
