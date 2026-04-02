#!/bin/bash
# 每日消耗日报自动发送脚本

cd ~/.openclaw/workspace/dynamic-report-skill

# 生成报表
python3 scripts/generate_report.py --report daily_consume

# 检查是否生成成功
if [ -f "output/daily_consume_$(date +%Y%m%d).png" ]; then
    echo "报表生成成功: output/daily_consume_$(date +%Y%m%d).png"
    # 这里可以添加发送到飞书的逻辑
fi