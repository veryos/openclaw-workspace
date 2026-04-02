#!/bin/bash
# 每日消耗报表发送脚本
# 用法：./send_daily_reports.sh
# 说明：从 reports_config.json 读取接收者列表，自动发送到配置的用户和群聊

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "📊 生成并发送昨日消耗报表..."
echo ""

# 生成公司概览
echo "1️⃣ 生成公司消耗概览..."
python3 "$SCRIPT_DIR/generate_report.py" --report company_overview

# 生成部门日报
echo "2️⃣ 生成部门消耗日报..."
python3 "$SCRIPT_DIR/generate_report.py" --report daily_consume

echo ""

# 发送公司概览（从配置读取接收者）
echo "3️⃣ 发送公司概览到飞书..."
python3 "$SCRIPT_DIR/send_report.py" --report company_overview --use-config

# 发送部门日报（从配置读取接收者）
echo "4️⃣ 发送部门日报到飞书..."
python3 "$SCRIPT_DIR/send_report.py" --report daily_consume --use-config

echo ""
echo "✅ 完成！"
