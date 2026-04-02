#!/usr/bin/env python3
"""
巨量广告_巨量千川 合并日报生成脚本
支持顶部汇总 + 分渠道分端口展示的复杂格式
颜色规则按需求规格实现
"""

import sys
import os
import json
import pymysql
from datetime import datetime, timedelta
from pathlib import Path

# 路径配置
SCRIPT_DIR = Path(__file__).parent
REPORT_DIR = SCRIPT_DIR.parent / "references"
OUTPUT_DIR = SCRIPT_DIR.parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def load_config() -> dict:
    """加载报表配置"""
    config_path = REPORT_DIR / "reports_config.json"
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_sql(report_id: str) -> str:
    """加载 SQL 文件"""
    if not report_id.endswith('.sql'):
        report_id = f"{report_id}.sql"
    sql_path = REPORT_DIR / report_id
    with open(sql_path, 'r', encoding='utf-8') as f:
        return f.read()


def get_time_progress():
    """计算时间进度（已过天数/当月总天数）"""
    today = datetime.now()
    first_day = today.replace(day=1)
    last_day = (first_day + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    
    elapsed_days = (today - first_day).days + 1
    total_days = (last_day - first_day).days + 1
    
    return elapsed_days, total_days, (elapsed_days / total_days * 100)


def generate_combined_html(tt_summary_data, tt_detail_data, qc_detail_data, report_date):
    """生成合并报表的HTML"""
    
    # 获取汇总数据
    summary = tt_summary_data[0] if tt_summary_data else {}
    
    # 计算时间进度
    elapsed_days, total_days, time_progress = get_time_progress()
    
    # 计算任务进度颜色（<=时间进度绿色，>时间进度红色）
    task_progress = summary.get('任务进度（%）', 0)
    task_progress_class = 'negative' if task_progress > time_progress else 'positive'
    
    # 计算日均GAP颜色（负数红色，正数绿色）
    daily_gap = summary.get('日均GAP（万元）', 0)
    daily_gap_class = 'positive' if daily_gap >= 0 else 'negative'
    
    # 当日端口环比颜色（>0红色，<=0绿色）
    daily_ratio = summary.get('当日端口环比（%）', 0)
    daily_ratio_class = 'negative' if daily_ratio > 0 else 'positive'
    
    # 有消耗日均同比颜色（>1红色，<1绿色）
    yoy = summary.get('有消耗日均同比（%）', 0)
    yoy_class = 'negative' if yoy > 100 else 'positive'
    
    html = f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ 
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
            font-size: 12px;
            line-height: 1.4;
            color: #333;
            background: #f5f5f5;
            padding: 20px;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        .title {{
            text-align: center;
            padding: 15px;
            background: #E8F4FD;
            color: #333;
            font-size: 18px;
            font-weight: bold;
            border-bottom: 2px solid #1890ff;
        }}
        .summary-section {{
            padding: 15px;
            background: #f8f9fa;
            border-bottom: 1px solid #e8e8e8;
        }}
        .summary-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 10px;
        }}
        .summary-item {{
            display: flex;
            justify-content: space-between;
            padding: 8px 12px;
            background: white;
            border-radius: 4px;
            border: 1px solid #e8e8e8;
        }}
        .summary-label {{
            color: #666;
            font-size: 11px;
        }}
        .summary-value {{
            font-weight: bold;
            color: #333;
            font-size: 12px;
        }}
        .section-title {{
            background: #E8F4FD;
            color: #333;
            padding: 10px 15px;
            font-weight: bold;
            font-size: 14px;
            border-bottom: 1px solid #d9d9d9;
            text-align: center;
        }}
        .port-header {{
            background: #E8F4FD;
            padding: 8px 15px;
            font-weight: bold;
            color: #333;
            border-bottom: 1px solid #d9d9d9;
            font-size: 12px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 11px;
        }}
        th {{
            background: #f5f5f5;
            padding: 8px;
            text-align: center;
            border-bottom: 1px solid #d9d9d9;
            font-weight: bold;
            color: #666;
        }}
        td {{
            padding: 6px 8px;
            border-bottom: 1px solid #f0f0f0;
            text-align: center;
        }}
        td:first-child {{ text-align: center; width: 40px; }}
        td:nth-child(2) {{ text-align: left; }}
        .subtotal-row {{
            background: #f0f5ff;
            font-weight: bold;
        }}
        .subtotal-row td {{
            border-top: 1px solid #d9d9d9;
            border-bottom: 1px solid #d9d9d9;
        }}
        .positive {{ color: #52c41a; }}
        .negative {{ color: #f5222d; }}
        .number {{ font-family: "SF Mono", Monaco, monospace; }}
        .new-campaign {{
            color: #f5222d;
            font-size: 10px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="title">巨量广告_{report_date}</div>
        
        <div class="summary-section">
            <div class="summary-grid">
                <div class="summary-item">
                    <span class="summary-label">月目标任务</span>
                    <span class="summary-value number">{summary.get('月目标任务（万元）', 20000):,.0f}</span>
                </div>
                <div class="summary-item">
                    <span class="summary-label">任务进度</span>
                    <span class="summary-value number {task_progress_class}">{task_progress:.2f}%</span>
                </div>
                <div class="summary-item">
                    <span class="summary-label">剩余日均</span>
                    <span class="summary-value number">{summary.get('日均剩余（万元）', 0):.3f}</span>
                </div>
                <div class="summary-item">
                    <span class="summary-label">日均GAP</span>
                    <span class="summary-value number {daily_gap_class}">{daily_gap:.3f}</span>
                </div>
                <div class="summary-item">
                    <span class="summary-label">端口当日合计</span>
                    <span class="summary-value number">{summary.get('端口当日合计（万元）', 0):.3f}</span>
                </div>
                <div class="summary-item">
                    <span class="summary-label">当日端口环比</span>
                    <span class="summary-value number {daily_ratio_class}">{daily_ratio:.2f}%</span>
                </div>
                <div class="summary-item">
                    <span class="summary-label">端口当月合计</span>
                    <span class="summary-value number">{summary.get('端口当月合计（万元）', 0):.3f}</span>
                </div>
                <div class="summary-item">
                    <span class="summary-label">有消耗日均同比</span>
                    <span class="summary-value number {yoy_class}">{yoy:.2f}%</span>
                </div>
            </div>
        </div>
'''
    
    # 处理巨量广告明细
    html += generate_port_section(tt_detail_data, "巨量广告")
    
    # 处理巨量千川明细
    html += f'''
        <div class="section-title">巨量千川_{report_date}</div>
'''
    html += generate_port_section(qc_detail_data, "巨量千川")
    
    html += '''
    </div>
</body>
</html>
'''
    
    return html


def generate_port_section(data, channel_name):
    """生成端口分组的表格HTML"""
    if not data:
        return '<div style="padding: 20px; text-align: center; color: #999;">暂无数据</div>'
    
    # 按端口分组
    ports = {}
    for row in data:
        port = row.get('端口', '其他')
        if port not in ports:
            ports[port] = []
        ports[port].append(row)
    
    # 端口排序：芦鸣(1)、客户授权(2)、洽尔(3)、芦剧(4)、圣达际(5)、商策(6)
    port_order = {
        '芦鸣端口': 1,
        '客户授权端口': 2,
        '洽尔端口': 3,
        '芦剧端口': 4,
        '圣达际端口': 5,
        '商策端口': 6
    }
    
    # 按端口排序顺序遍历
    html = ''
    for port_name in sorted(ports.keys(), key=lambda x: port_order.get(x, 99)):
        rows = ports[port_name]
        if not rows:
            continue
            
        # 分离客户明细和合计行
        total_rows = [r for r in rows if r.get('is_total') == 1]
        detail_rows = [r for r in rows if r.get('is_total') == 0]
        total_row = total_rows[0] if total_rows else None
            
        html += f'''
        <div class="port-header">{port_name}</div>
        <table>
            <thead>
                <tr>
                    <th>排名</th>
                    <th style="text-align: left; width: 40%;">客户名称</th>
                    <th>总消耗</th>
                    <th>日环比</th>
                    <th>当月累计消耗</th>
                    <th>有消耗日均同比</th>
                </tr>
            </thead>
            <tbody>
'''
        
        # 先显示合计行（第一行）
        if total_row:
            total = total_row.get('客户昨日消耗', 0)
            ratio = total_row.get('日环比', 0)
            month_total = total_row.get('当月总消耗', 0)
            yoy = total_row.get('有消耗日均同比', 0)
            last_month = total_row.get('上月总消耗', 0)
            
            # 日环比：>0红色，<=0绿色
            ratio_class = 'negative' if ratio > 0 else 'positive'
            
            # 有消耗日均同比：>1(100%)红色，<1绿色
            yoy_class = 'negative' if yoy > 100 else 'positive'
            
            html += f'''                <tr class="subtotal-row">
                    <td></td>
                    <td style="text-align: center; font-weight: bold;">端口合计</td>
                    <td class="number">{total:.2f}万</td>
                    <td class="number {ratio_class}">{ratio:.2f}%</td>
                    <td class="number">{month_total:.2f}万</td>
                    <td class="number {yoy_class}">{yoy:.2f}%</td>
                </tr>
'''
        
        # 再显示客户明细行
        for i, row in enumerate(detail_rows, 1):
            customer = row.get('客户名称', '')
            if not customer or customer == '端口合计':
                continue
                
            total = row.get('客户昨日消耗', 0)
            ratio = row.get('日环比', 0)
            month_total = row.get('当月总消耗', 0)
            yoy = row.get('有消耗日均同比', 0)
            last_month = row.get('上月总消耗', 0)
            
            # 日环比：>0红色，<=0绿色
            ratio_class = 'negative' if ratio > 0 else 'positive'
            
            # 有消耗日均同比处理
            if last_month == 0 or last_month is None:
                # 上月消耗为0，显示"当月新投放"
                yoy_html = '<span class="new-campaign">当月新投放</span>'
            else:
                # >1(100%)红色，<1绿色
                yoy_class = 'negative' if yoy > 100 else 'positive'
                yoy_html = f'<span class="number {yoy_class}">{yoy:.2f}%</span>'
            
            html += f'''                <tr>
                    <td>{i}</td>
                    <td style="text-align: left;">{customer}</td>
                    <td class="number">{total:.2f}万</td>
                    <td class="number {ratio_class}">{ratio:.2f}%</td>
                    <td class="number">{month_total:.2f}万</td>
                    <td>{yoy_html}</td>
                </tr>
'''
        
        html += '''            </tbody>
        </table>
'''
    
    return html


def main():
    """主函数"""
    # 加载配置
    config = load_config()
    
    # 数据库连接
    db_config = config['database']['chengdu']
    conn = pymysql.connect(
        host=db_config['host'],
        port=db_config['port'],
        user=db_config['user'],
        password=db_config['password'],
        database=db_config['database'],
        cursorclass=pymysql.cursors.DictCursor
    )
    
    try:
        with conn.cursor() as cursor:
            # 查询巨量引擎合计
            sql_summary = load_sql('juliang_tt_summary.sql')
            cursor.execute(sql_summary)
            tt_summary = cursor.fetchall()
            
            # 查询巨量引擎明细
            sql_tt = load_sql('juliang_tt_customer_daily.sql')
            cursor.execute(sql_tt)
            tt_detail = cursor.fetchall()
            
            # 查询巨量千川明细
            sql_qc = load_sql('juliang_qc_customer_daily.sql')
            cursor.execute(sql_qc)
            qc_detail = cursor.fetchall()
        
        # 生成HTML
        yesterday = (datetime.now() - timedelta(days=1)).strftime('%m月%d日')
        html_content = generate_combined_html(tt_summary, tt_detail, qc_detail, yesterday)
        
        # 保存HTML
        output_dir = Path(__file__).parent.parent / 'output'
        output_dir.mkdir(exist_ok=True)
        html_path = output_dir / f'juliang_combined_{datetime.now().strftime("%Y%m%d")}.html'
        
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"HTML已保存: {html_path}")
        
        # 截图
        from playwright.sync_api import sync_playwright
        
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={'width': 1400, 'height': 3000})
            page.goto(f'file://{html_path}')
            page.wait_for_timeout(1000)
            
            # 获取实际高度
            height = page.evaluate('document.body.scrollHeight')
            page.set_viewport_size({'width': 1400, 'height': height})
            page.wait_for_timeout(500)
            
            # 截图
            png_path = output_dir / f'juliang_combined_{datetime.now().strftime("%Y%m%d")}.png'
            page.screenshot(path=str(png_path), full_page=True)
            browser.close()
        
        print(f"截图已保存: {png_path}")
        
    finally:
        conn.close()


if __name__ == '__main__':
    main()
