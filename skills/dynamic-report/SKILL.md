---
name: dynamic-report-skill
description: |
  动态数据库报表生成并发送截图。支持多级分组、自动单元格合并、小计行汇总。
  用于飞书场景中用户说"发送消耗日报"、"生成昨日报表"、"发送报表 {report_id}"等指令时，
  自动查询数据库并生成格式化的报表图片发送给用户。
  支持树形结构报表（部门→业务形态→类型），自动计算分组合并和小计行高亮。
---

# Dynamic Report Skill

## 功能

从数据库查询数据，生成带多级分组、单元格合并、小计行的 HTML 表格，并截图通过飞书发送。

## 核心特性

- **多级分组合并**：支持 N 级分组，自动计算 rowspan
- **跨小计行合并**：第一级分组列跨小计行合并，其他列小计行打断合并
- **自动小计计算**：按指定分组列自动插入小计行，数值列自动求和
- **动态样式**：小计行高亮显示，数值右对齐，边框清晰

## 报表配置

报表配置文件位于 `references/reports_config.json`：

```json
{
  "report_id": {
    "name": "报表名称",
    "title": "{date} 报表标题",
    "database": "数据库名",
    "sql_file": "sql文件名.sql",
    "group_columns": ["业务部门", "业务形态"],
    "data_columns": ["类型", "昨日消耗", "前日消耗", "日均环比", "当月总消耗"],
    "subtotal_config": {
      "group_by": "业务形态",
      "label_column": "类型",
      "label_template": "{value}小计",
      "highlight_color": "#E8F4FD",
      "font_weight": "bold"
    },
    "number_format": {
      "昨日消耗": "{:.2f}",
      "日均环比": "{:.2f}"
    },
    "column_widths": {
      "业务部门": 100,
      "业务形态": 100
    }
  }
}
```

### 配置说明

| 字段 | 说明 |
|------|------|
| `group_columns` | 分组列，按顺序从左到右显示，支持自动合并 |
| `data_columns` | 数据列，包含分组列和所有数值列 |
| `subtotal_config.group_by` | 按此列分组插入小计行 |
| `subtotal_config.label_column` | 小计标签显示在哪一列 |
| `number_format` | 数值格式化，如 `"{:.2f}"` 保留两位小数 |

## SQL 要求

### 1. 必须按分组列排序

确保相同分组的数据连续，才能实现正确的单元格合并：

```sql
SELECT 
    dept_name AS `业务部门`,
    biz_type AS `业务形态`,
    task_type AS `类型`,
    SUM(cost) AS `消耗`
FROM table
WHERE ...
GROUP BY dept_name, biz_type, task_type
-- 必须按 group_columns 顺序排序
ORDER BY `业务部门`, `业务形态`, `类型`
```

### 2. ByteHouse 兼容性注意事项

**问题**：ByteHouse 中 `CASE WHEN '商业 B 组' THEN 1` 可能返回 NULL，导致排序失效。

**解决方案**：使用 `LIKE` 模糊匹配：

```sql
-- ❌ 不推荐（ByteHouse 可能不工作）
ORDER BY CASE `业务部门` WHEN '商业 B 组' THEN 1 END

-- ✅ 推荐（兼容 ByteHouse）
ORDER BY CASE 
    WHEN `业务部门` LIKE '%A%' THEN 1 
    WHEN `业务部门` LIKE '%B%' THEN 2 
    WHEN `业务部门` LIKE '%C%' THEN 3 
    ELSE 4 
END ASC, `业务部门` ASC, `消耗` DESC
```

### 3. 脏数据过滤

建议在 SQL 中过滤非 BD 名称的脏数据：

```sql
WHERE bd_name IS NOT NULL
  AND bd_name NOT IN ('业务一部', '业务二部', '业务三部', 
                      '素材授权', '超 s 机构', '历史数据')
```

## 报表结构说明

| 报表 ID | 名称 | 分组结构 | 用途 |
|---------|------|----------|------|
| `daily_consume` | 部门消耗日报 | 业务部门 → 业务形态 → 类型 | 按部门维度查看消耗明细 |
| `company_overview` | 公司消耗总览 | 公司 → 业务形态 → 类型 | 按公司维度查看消耗汇总 |

**重要区分**：
- `daily_consume` 的第一级分组是**业务部门**（如商业A组、商业B组）
- `company_overview` 的第一级分组是**公司**（如芦鸣）

## 使用方式

### 1. 生成报表图片

```bash
cd scripts
python generate_report.py --report daily_consume
```

输出：`output/daily_consume_YYYYMMDD.png`

### 2. 指定日期

```bash
python generate_report.py --report daily_consume --date 2026-03-01
```

### 3. 发送到飞书

```bash
# 发送给用户
python send_report.py --report daily_consume --user user:ou_xxx

# 发送到群聊
python send_report.py --report daily_consume --chat chat:oc_xxx
```

## 实现细节

### 单元格合并规则

1. **第一级分组列**（如业务部门）：跨小计行合并
   - 小计行保留第一级分组列的值
   - rowspan 包含小计行

2. **其他分组列**（如业务形态）：小计行打断合并
   - 小计行其他分组列置空
   - rowspan 只到下一行数据

### 小计行生成逻辑

```python
# 按 subtotal_config.group_by 分组
# 每组数据后插入小计行
# 小计行：第一级分组保留原值，其他分组置空
# 数值列：自动求和（跳过非数值列如环比）
```

### 数据流向

```
SQL 查询
    ↓
按分组列排序的数据
    ↓
插入小计行（保留第一级分组值）
    ↓
计算合并规则（第一级跨小计，其他不跨）
    ↓
生成 HTML 表格（带 rowspan）
    ↓
Playwright 截图
    ↓
飞书发送
```

## 添加新报表

1. 创建 SQL 文件 `references/xxx.sql`
2. 确保 `ORDER BY` 与 `group_columns` 顺序一致
3. 在 `reports_config.json` 添加配置
4. 测试运行

## 文件结构

```
dynamic-report-skill/
├── SKILL.md                    # 本文档
├── scripts/
│   ├── generate_report.py      # 主生成脚本
│   ├── send_report.py          # 飞书发送脚本
│   └── requirements.txt        # Python依赖
├── references/
│   ├── reports_config.json     # 报表配置中心
│   ├── daily_consume.sql       # SQL模板
│   └── ...                     # 其他报表SQL
└── output/                     # 生成图片输出
```

## 依赖安装

```bash
cd scripts
pip install -r requirements.txt
python -m playwright install chromium
```

## 技术栈

- **PyMySQL**：数据库连接
- **Jinja2**：HTML 模板渲染
- **Playwright**：HTML 截图
- **Chromium**：无头浏览器渲染

---

## 更新日志

### 2026-03-09 - BD 报表修复

**问题**：
1. 业务部门单元格未正确合并（被打断成多个小块）
2. ByteHouse CASE WHEN 表达式返回 NULL，排序失效
3. 脏数据混入（业务一部/二部/三部、素材授权等）

**修复**：
1. SQL 添加脏数据过滤条件
2. 使用 LIKE 替代 CASE WHEN 实现 ByteHouse 兼容排序
3. 排序逻辑改为：商业 A 组 → 商业 B 组 → 商业 C 组，部门内按消耗降序

**影响文件**：
- `references/bd_consume.sql`
- `references/bd_consume_dynamic.sql`
