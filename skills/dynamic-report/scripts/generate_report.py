#!/usr/bin/env python3
"""
动态报表生成器 - 支持多级分组、单元格合并、小计行、动态 BD 过滤
"""

import json
import os
import sys
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Tuple
import pymysql
from jinja2 import Template

# 路径配置
SCRIPT_DIR = Path(__file__).parent
REPORT_DIR = SCRIPT_DIR.parent / "references"
OUTPUT_DIR = SCRIPT_DIR.parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def load_config() -> Dict:
    """加载报表配置"""
    config_path = REPORT_DIR / "reports_config.json"
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_sql(report_id: str, sql_file: str = None) -> str:
    """加载 SQL 文件"""
    if sql_file:
        sql_path = REPORT_DIR / sql_file
    else:
        sql_path = REPORT_DIR / f"{report_id}.sql"
    with open(sql_path, 'r', encoding='utf-8') as f:
        return f.read()


def query_database(db_config: Dict, sql: str) -> List[Dict]:
    """执行数据库查询"""
    conn = pymysql.connect(
        host=db_config['host'],
        port=db_config['port'],
        user=db_config['user'],
        password=db_config['password'],
        database=db_config['database'],
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql)
            return cursor.fetchall()
    finally:
        conn.close()


def calculate_merges_with_subtotals(data: List[Dict], group_columns: List[str], 
                                     subtotal_indices: List[int]) -> Dict[Tuple[int, int], Dict]:
    """
    计算单元格合并规则
    - 第一级分组列：跨小计行合并
    - 其他分组列：小计行打断合并
    """
    merges = {}
    subtotal_set = set(subtotal_indices)
    
    # 检查每个分组列是否有多个不同值
    unique_values = {}
    for col_idx, col_name in enumerate(group_columns):
        unique_values[col_idx] = set(row.get(col_name) for row in data)
    
    for col_idx, col_name in enumerate(group_columns):
        current_row = 0
        # 跳过只有一个值的分组列（不合并）
        if len(unique_values[col_idx]) <= 1:
            continue
        while current_row < len(data):
            # 跳过小计行（但第一级分组列不跳过）
            if current_row in subtotal_set and col_idx > 0:
                current_row += 1
                continue
            
            current_value = data[current_row].get(col_name)
            span_count = 1
            
            for i in range(current_row + 1, len(data)):
                # 第一级分组列：只有值不唯一时才合并，且限制最大跨度
                if col_idx == 0:
                    if data[i].get(col_name) == current_value and span_count < 20:
                        span_count += 1
                    else:
                        break
                else:
                    # 其他分组列：遇到小计行或值变化就停止
                    if i in subtotal_set:
                        break
                    
                    is_same_group = True
                    for prev_col in group_columns[:col_idx + 1]:
                        if data[i].get(prev_col) != data[current_row].get(prev_col):
                            is_same_group = False
                            break
                    
                    if is_same_group:
                        span_count += 1
                    else:
                        break
            
            if span_count > 1:
                merges[(current_row, col_idx)] = {'rowspan': span_count, 'colspan': 1}
            
            current_row += span_count
    
    return merges


def insert_subtotals(data: List[Dict], group_columns: List[str], 
                     subtotal_config: Dict, data_columns: List[str]) -> Tuple[List[Dict], List[int]]:
    """
    插入小计行
    返回：(新数据列表，小计行的索引列表)
    """
    if not subtotal_config:
        return data, []
    
    group_by = subtotal_config['group_by']
    label_template = subtotal_config.get('label_template', '{value}小计')
    label_column = subtotal_config.get('label_column', group_columns[-1])
    
    new_data = []
    subtotal_indices = []
    
    i = 0
    while i < len(data):
        current_group = data[i].get(group_by)
        group_start = i
        group_values = []
        
        # 收集同组数据
        while i < len(data) and data[i].get(group_by) == current_group:
            # 检查是否是同一组（前面的分组列也要相同）
            is_same_group = True
            for col in group_columns:
                if col != group_by and data[i].get(col) != data[group_start].get(col):
                    is_same_group = False
                    break
            
            if not is_same_group:
                break
                
            group_values.append(data[i])
            i += 1
        
        # 添加组内数据
        new_data.extend(group_values)
        
        # 添加小计行
        if len(group_values) > 1:  # 只有多行才需要小计
            subtotal_row = {}
            
            # 小计行：保留第一级分组列的值，其他分组列置空
            for idx, col in enumerate(group_columns):
                if idx == 0:  # 第一级分组列保留（如业务部门）
                    subtotal_row[col] = data[group_start].get(col)
                elif col != label_column:
                    subtotal_row[col] = ''
            
            # 小计标签列
            subtotal_row[label_column] = label_template.format(value=current_group)
            
            # 数值列求和（跳过环比等非数值列）
            for col in data_columns:
                if col not in group_columns and col != label_column:
                    values = []
                    for row in group_values:
                        val = row.get(col, 0) or 0
                        if isinstance(val, (int, float)):
                            values.append(val)
                        elif isinstance(val, str):
                            try:
                                values.append(float(val))
                            except:
                                pass
                    if values:
                        subtotal_row[col] = sum(values)
                    else:
                        subtotal_row[col] = ''
            
            subtotal_indices.append(len(new_data))
            new_data.append(subtotal_row)
    
    return new_data, subtotal_indices


def generate_html(data: List[Dict], config: Dict, merges: Dict, 
                  subtotal_indices: List[int], report_date: str) -> str:
    """生成 HTML 表格
    
    支持两种渲染模式：
    1. is_total 模式：端口合计行作为分组标题 + 客户明细 Top N
    2. subtotal_indices 模式：传统分组列合并 + 小计行
    """
    
    group_columns = config['group_columns']
    data_columns = config['data_columns']
    number_format = config.get('number_format', {})
    column_widths = config.get('column_widths', {})
    
    # 内部字段（不显示）
    internal_fields = {'is_total', '端口排序', '前日消耗', '上月总消耗', '当月有消耗天数', '上月有消耗天数'}
    
    # 确定哪些列是数值列
    numeric_columns = set(number_format.keys())
    
    # 列标题映射
    display_names = config.get('display_names', {})
    if not display_names:
        display_names = {}
        for col in data_columns:
            if col == '客户昨日消耗':
                display_names[col] = '昨日消耗(万)'
            elif col == '当月总消耗':
                display_names[col] = '当月消耗(万)'
            elif col == '日环比':
                display_names[col] = '日环比(%)'
            elif col == '有消耗日均同比':
                display_names[col] = '日均同比(%)'
    
    def col_display(col):
        return display_names.get(col, col)
    
    def fmt_value(col_name, value):
        """格式化数值"""
        if col_name in number_format and isinstance(value, (int, float)):
            try:
                return number_format[col_name].format(value)
            except:
                pass
        return str(value) if value is not None else ''
    
    # ========== 检测 is_total 模式 ==========
    has_is_total = any(row.get('is_total') == 1 for row in data)
    
    if has_is_total:
        # ====== is_total 模式：端口分组标题 + 客户明细 Top N ======
        return _render_is_total_mode(data, config, group_columns, data_columns,
                                     number_format, column_widths, numeric_columns,
                                     display_names, col_display, fmt_value, report_date)
    else:
        # ====== 传统模式：分组列合并 + 小计行 ======
        return _render_legacy_mode(data, config, group_columns, data_columns,
                                   number_format, column_widths, numeric_columns,
                                   display_names, col_display, fmt_value, report_date,
                                   merges, subtotal_indices)


def _render_is_total_mode(data: List[Dict], config: Dict, group_columns: List[str],
                          data_columns: List[str], number_format: Dict, column_widths: Dict,
                          numeric_columns: set, display_names: Dict, col_display, fmt_value,
                          report_date: str) -> str:
    """is_total 模式：端口合计行作为分组标题，客户明细 Top N"""
    
    TOP_N = 15  # 每个端口最多显示的客户数
    
    # 分离合计行和明细行
    total_rows_data = [r for r in data if r.get('is_total') == 1]
    detail_rows_data = [r for r in data if r.get('is_total') != 1]
    
    # 确定最后一个分组列（端口），用于分组
    # 找出渠道列是否只有一个值
    channel_col = group_columns[0] if len(group_columns) > 1 else None
    port_col = group_columns[-1]
    
    # 如果渠道列只有一个值，从显示列中移除
    drop_channel = False
    if channel_col:
        unique_channels = set(r.get(channel_col) for r in total_rows_data + detail_rows_data)
        if len(unique_channels) <= 1:
            drop_channel = True
    
    # 按端口分组明细行
    port_groups = {}
    for row in detail_rows_data:
        port = row.get(port_col, '')
        port_groups.setdefault(port, []).append(row)
    
    # 构建端口合计 map
    total_map = {}
    for row in total_rows_data:
        port = row.get(port_col, '')
        total_map[port] = row
    
    # 明细列（去掉 group_columns 中的列，只保留数据列）
    detail_cols = [c for c in data_columns if c not in group_columns]
    # 如果有渠道列，也要从 group_columns 中去掉
    display_group_cols = [c for c in group_columns if not (drop_channel and c == channel_col)]
    
    # 显示列顺序：去掉渠道后，数据列去掉端口/渠道
    all_display_cols = detail_cols
    
    # 构建分组标题行和明细行 HTML
    rows_html = []
    total_customers = 0
    total_ports = len(port_groups)
    
    for port_name, customers in port_groups.items():
        total_info = total_map.get(port_name, {})
        customer_count = len(customers)
        total_customers += customer_count
        
        # 按昨日消耗降序
        yesterday_col = '客户昨日消耗'
        customers.sort(key=lambda x: x.get(yesterday_col, 0) or 0, reverse=True)
        
        # 分组标题信息
        yesterday_total = total_info.get(yesterday_col, 0) or 0
        month_col = '当月总消耗'
        month_total = total_info.get(month_col, 0) or 0
        
        # 分组标题行
        title_text = f'{port_name}  ·  共 {customer_count} 家客户  ·  昨日 ¥{fmt_value(yesterday_col, yesterday_total)}万  ·  当月 ¥{fmt_value(month_col, month_total)}万'
        rows_html.append(f'<tr class="group-header"><td colspan="{len(all_display_cols)}">{title_text}</td></tr>')
        
        # 明细行（Top N）
        show_customers = customers[:TOP_N]
        for idx, customer in enumerate(show_customers):
            cells = []
            for col_name in all_display_cols:
                value = customer.get(col_name, '')
                
                if col_name in numeric_columns:
                    formatted = fmt_value(col_name, value)
                    # 日环比：正数绿色，负数红色
                    if col_name == '日环比':
                        try:
                            num_val = float(value)
                            if num_val > 0:
                                formatted = f'+{formatted}'
                                color_cls = ' class="num-cell positive"'
                            elif num_val < 0:
                                color_cls = ' class="num-cell negative"'
                            else:
                                color_cls = ' class="num-cell"'
                        except:
                            color_cls = ' class="num-cell"'
                    else:
                        color_cls = ' class="num-cell"'
                    cells.append(f'<td{color_cls}>{formatted}</td>')
                elif col_name == '客户名称':
                    cells.append(f'<td class="name-cell">{value}</td>')
                else:
                    cells.append(f'<td>{value}</td>')
            
            row_class = ''
            rows_html.append(f'<tr{row_class}>{"".join(cells)}</tr>')
        
        # 超出 Top N 提示
        if customer_count > TOP_N:
            rows_html.append(f'<tr class="more-row"><td colspan="{len(all_display_cols)}">… 共 {customer_count} 家客户，已显示 Top {TOP_N}</td></tr>')
    
    # 表头
    headers = []
    for col in all_display_cols:
        width = column_widths.get(col, 'auto')
        width_attr = f' style="width: {width}px;"' if width != 'auto' else ''
        if col in numeric_columns:
            headers.append(f'<th{width_attr} class="th-num">{col_display(col)}</th>')
        else:
            headers.append(f'<th{width_attr}>{col_display(col)}</th>')
    
    html_template = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
            padding: 20px;
            background: #08080d;
            line-height: 1.45;
        }
        .report-container {
            max-width: 1080px;
            margin: 0 auto;
            background: linear-gradient(160deg, #10101a 0%, #161625 50%, #12121e 100%);
            border-radius: 12px;
            overflow: hidden;
            box-shadow: 0 16px 48px rgba(0,0,0,0.6), 0 0 0 1px rgba(102,126,234,0.08);
        }
        .report-header {
            padding: 28px 28px 18px;
            border-bottom: 1px solid rgba(102,126,234,0.12);
        }
        .report-title {
            font-size: 20px;
            font-weight: 700;
            text-align: center;
            background: linear-gradient(135deg, #818cf8 0%, #a78bfa 50%, #c084fc 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 6px;
            letter-spacing: 1px;
        }
        .report-subtitle {
            text-align: center;
            font-size: 11px;
            color: #555;
            letter-spacing: 3px;
        }
        .report-stats {
            display: flex;
            justify-content: center;
            gap: 24px;
            margin-top: 12px;
            font-size: 11px;
            color: #666;
        }
        .report-stats span {
            background: rgba(102,126,234,0.08);
            padding: 3px 10px;
            border-radius: 4px;
        }
        .table-wrapper {
            padding: 0 16px;
        }
        table {
            border-collapse: separate;
            border-spacing: 0;
            width: 100%;
            font-size: 12px;
            table-layout: auto;
        }
        thead th {
            position: sticky;
            top: 0;
            z-index: 2;
            color: #9ca0b3;
            font-weight: 600;
            text-align: center;
            padding: 9px 12px;
            background: #13131f;
            border-bottom: 1px solid rgba(102,126,234,0.2);
            font-size: 11px;
            letter-spacing: 0.5px;
            white-space: nowrap;
        }
        thead th.th-num {
            text-align: right;
        }
        /* 普通单元格 */
        td {
            padding: 8px 12px;
            vertical-align: middle;
            border-bottom: 1px solid rgba(255,255,255,0.03);
            color: #d1d5db;
            line-height: 1.5;
        }
        /* 数值列 */
        td.num-cell {
            text-align: right;
            font-family: "SF Mono", "JetBrains Mono", "Fira Code", "Consolas", monospace;
            font-size: 12px;
            font-variant-numeric: tabular-nums;
            color: #e5e7eb;
            letter-spacing: 0;
            white-space: nowrap;
        }
        td.num-cell.positive { color: #34d399; }
        td.num-cell.negative { color: #f87171; }
        /* 客户名称列 */
        td.name-cell {
            padding-left: 20px;
            color: #d1d5db;
            font-size: 12px;
            max-width: 260px;
            word-break: break-all;
            white-space: normal;
        }
        /* 交替行 */
        tbody tr:nth-child(even) td {
            background: rgba(255,255,255,0.012);
        }
        tbody tr:hover td {
            background: rgba(102,126,234,0.04);
        }
        /* ====== 端口分组标题行 ====== */
        tr.group-header td {
            background: rgba(124, 58, 237, 0.15);
            border-top: 2px solid rgba(139, 92, 246, 0.5);
            border-bottom: 1px solid rgba(139, 92, 246, 0.2);
            color: #e9d5ff;
            font-weight: 700;
            font-size: 14px;
            padding: 13px 12px;
            letter-spacing: 0.5px;
            line-height: 1.5;
        }
        tr.group-header td:first-child {
            border-left: 4px solid rgba(139, 92, 246, 0.8);
            padding-left: 16px;
        }
        /* 分组标题后紧跟的行不要上边框 */
        tr.group-header + tr td {
            border-top: 1px solid rgba(255,255,255,0.05);
        }
        /* ====== 超出提示行 ====== */
        tr.more-row td {
            background: rgba(255,255,255,0.02);
            color: #8b8fa3;
            font-size: 11px;
            font-style: italic;
            padding: 6px 12px 10px 20px;
            text-align: center;
            border-bottom: 8px solid rgba(255,255,255,0.03);
        }
        /* 端口组之间的间距 */
        tr.more-row + tr.group-header td {
            border-top: 2px solid rgba(139, 92, 246, 0.5);
        }
        /* 页脚 */
        .footer {
            text-align: center;
            padding: 16px 28px;
            font-size: 11px;
            color: #4a4a5a;
            letter-spacing: 0.5px;
        }
    </style>
</head>
<body>
    <div class="report-container">
        <div class="report-header">
            <div class="report-title">{{ title }}</div>
            <div class="report-subtitle">上海芦鸣网络科技有限公司</div>
            <div class="report-stats">
                <span>端口 {{ port_count }} 个</span>
                <span>客户 {{ customer_count }} 家</span>
            </div>
        </div>
        <div class="table-wrapper">
            <table>
                <thead>
                    <tr>{{ headers }}</tr>
                </thead>
                <tbody>
                    {{ rows }}
                </tbody>
            </table>
        </div>
        <div class="footer">ByteHouse + 小开 🦎 自动生成</div>
    </div>
</body>
</html>'''
    
    template = Template(html_template)
    return template.render(
        title=config['title'].format(date=report_date),
        headers=''.join(headers),
        rows='\n'.join(rows_html),
        port_count=total_ports,
        customer_count=total_customers,
    )


def _render_legacy_mode(data: List[Dict], config: Dict, group_columns: List[str],
                        data_columns: List[str], number_format: Dict, column_widths: Dict,
                        numeric_columns: set, display_names: Dict, col_display, fmt_value,
                        report_date: str, merges: Dict, subtotal_indices: List[int]) -> str:
    """传统模式：分组列合并 + 小计行（兼容无 is_total 的报表）"""
    
    all_columns = group_columns + [c for c in data_columns if c not in group_columns]
    
    # 计算合并范围（标记哪些单元格被合并掉了）
    merged_cells = set()
    for (row, col), span_info in merges.items():
        for r in range(row + 1, row + span_info['rowspan']):
            merged_cells.add((r, col))
    
    # 构建表格行
    rows_html = []
    for row_idx, row_data in enumerate(data):
        is_subtotal = row_idx in subtotal_indices
        
        if is_subtotal:
            tr_class = ' class="subtotal-row"'
        else:
            tr_class = ''
        
        cells = []
        for col_idx, col_name in enumerate(all_columns):
            if (row_idx, col_idx) in merged_cells:
                continue
            
            value = row_data.get(col_name, '')
            formatted = fmt_value(col_name, value)
            
            # 确定 rowspan
            rowspan_attr = ''
            if (row_idx, col_idx) in merges:
                span = merges[(row_idx, col_idx)]['rowspan']
                if span > 1:
                    rowspan_attr = f' rowspan="{span}"'
            
            if col_name in numeric_columns:
                td_class = ' class="num-cell"'
            elif is_subtotal:
                td_class = ' class="subtotal-cell"'
            else:
                td_class = ''
            
            cells.append(f'<td{rowspan_attr}{td_class}>{formatted}</td>')
        
        rows_html.append(f'<tr{tr_class}>{"".join(cells)}</tr>')
    
    # 表头
    headers = []
    for col in all_columns:
        width = column_widths.get(col, 'auto')
        width_attr = f' style="width: {width}px;"' if width != 'auto' else ''
        if col in numeric_columns:
            headers.append(f'<th{width_attr} class="th-num">{col_display(col)}</th>')
        else:
            headers.append(f'<th{width_attr}>{col_display(col)}</th>')
    
    # 统计信息
    total_rows = len(data)
    subtotal_rows = len(subtotal_indices)
    detail_rows = total_rows - subtotal_rows
    
    html_template = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
            padding: 20px;
            background: #08080d;
            line-height: 1.45;
        }
        .report-container {
            max-width: 1080px;
            margin: 0 auto;
            background: linear-gradient(160deg, #10101a 0%, #161625 50%, #12121e 100%);
            border-radius: 12px;
            overflow: hidden;
            box-shadow: 0 16px 48px rgba(0,0,0,0.6), 0 0 0 1px rgba(102,126,234,0.08);
        }
        .report-header {
            padding: 28px 28px 18px;
            border-bottom: 1px solid rgba(102,126,234,0.12);
        }
        .report-title {
            font-size: 20px;
            font-weight: 700;
            text-align: center;
            background: linear-gradient(135deg, #818cf8 0%, #a78bfa 50%, #c084fc 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 6px;
            letter-spacing: 1px;
        }
        .report-subtitle {
            text-align: center;
            font-size: 11px;
            color: #555;
            letter-spacing: 3px;
        }
        .report-stats {
            display: flex;
            justify-content: center;
            gap: 24px;
            margin-top: 12px;
            font-size: 11px;
            color: #666;
        }
        .report-stats span {
            background: rgba(102,126,234,0.08);
            padding: 3px 10px;
            border-radius: 4px;
        }
        .table-wrapper {
            padding: 0 16px;
        }
        table {
            border-collapse: separate;
            border-spacing: 0;
            width: 100%;
            font-size: 12px;
            table-layout: auto;
        }
        thead th {
            position: sticky;
            top: 0;
            z-index: 2;
            color: #9ca0b3;
            font-weight: 600;
            text-align: center;
            padding: 9px 12px;
            background: #13131f;
            border-bottom: 1px solid rgba(102,126,234,0.2);
            font-size: 11px;
            letter-spacing: 0.5px;
            white-space: nowrap;
        }
        thead th.th-num {
            text-align: right;
        }
        td {
            padding: 8px 12px;
            vertical-align: middle;
            border-bottom: 1px solid rgba(255,255,255,0.03);
            color: #d1d5db;
            line-height: 1.5;
        }
        td.num-cell {
            text-align: right;
            font-family: "SF Mono", "JetBrains Mono", "Fira Code", "Consolas", monospace;
            font-size: 12px;
            font-variant-numeric: tabular-nums;
            color: #e5e7eb;
            letter-spacing: 0;
            white-space: nowrap;
        }
        td:nth-child(1), td:nth-child(2) {
            font-weight: 500;
            color: #e5e7eb;
        }
        tbody tr:nth-child(even) td {
            background: rgba(255,255,255,0.012);
        }
        tbody tr:hover td {
            background: rgba(102,126,234,0.04);
        }
        tr.subtotal-row td {
            background: rgba(99, 102, 241, 0.07);
            border-top: 1px solid rgba(99, 102, 241, 0.12);
            border-bottom: 1px solid rgba(99, 102, 241, 0.12);
            color: #c4b5fd;
            font-weight: 700;
            padding: 9px 12px;
        }
        tr.subtotal-row td.subtotal-cell {
            color: #a78bfa;
            font-weight: 800;
            letter-spacing: 0.5px;
        }
        tr.subtotal-row td.num-cell {
            color: #c4b5fd;
            font-weight: 700;
        }
        tr.subtotal-row td:first-child {
            border-left: 3px solid rgba(139, 92, 246, 0.7);
            padding-left: 9px;
        }
        tr.subtotal-row:hover td {
            background: rgba(99, 102, 241, 0.1);
        }
        tr.subtotal-row + tr:not(.subtotal-row) td {
            border-top: 1px solid rgba(255,255,255,0.05);
        }
        .footer {
            text-align: center;
            padding: 16px 28px;
            font-size: 11px;
            color: #4a4a5a;
            letter-spacing: 0.5px;
        }
    </style>
</head>
<body>
    <div class="report-container">
        <div class="report-header">
            <div class="report-title">{{ title }}</div>
            <div class="report-subtitle">上海芦鸣网络科技有限公司</div>
            <div class="report-stats">
                <span>小计 {{ subtotal_count }} 行</span>
                <span>明细 {{ detail_count }} 行</span>
                <span>共 {{ total_count }} 行</span>
            </div>
        </div>
        <div class="table-wrapper">
            <table>
                <thead>
                    <tr>{{ headers }}</tr>
                </thead>
                <tbody>
                    {{ rows }}
                </tbody>
            </table>
        </div>
        <div class="footer">ByteHouse + 小开 🦎 自动生成</div>
    </div>
</body>
</html>'''
    
    template = Template(html_template)
    return template.render(
        title=config['title'].format(date=report_date),
        headers=''.join(headers),
        rows='\n'.join(rows_html),
        total_count=total_rows,
        subtotal_count=subtotal_rows,
        detail_count=detail_rows,
    )


def screenshot_html(html_content: str, output_path: Path) -> Path:
    """使用 puppeteer (node) 截图，统一截图方案"""
    import subprocess
    import tempfile
    
    # 写入临时 HTML 文件
    with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
        f.write(html_content)
        tmp_html = f.name
    
    try:
        screenshot_js = Path(__file__).parent.parent.parent.parent / 'workspace' / 'scripts' / 'screenshot.js'
        if not screenshot_js.exists():
            # fallback paths
            screenshot_js = Path('/root/.openclaw/workspace/scripts/screenshot.js')
        
        result = subprocess.run(
            ['node', str(screenshot_js), tmp_html, str(output_path), '--width', '1080', '--full-page', 'true'],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, 'NODE_PATH': '/usr/lib/node_modules'}
        )
        
        if result.returncode != 0:
            raise RuntimeError(f"Screenshot failed: {result.stderr}")
    finally:
        os.unlink(tmp_html)
    
    return output_path


def main():
    parser = argparse.ArgumentParser(description='生成报表图片')
    parser.add_argument('--report', required=True, help='报表 ID')
    parser.add_argument('--date', help='报表日期 (YYYY-MM-DD)，默认昨天')
    parser.add_argument('--bds', help='BD 列表，逗号分隔，如：火花，怡蕾，米芽')
    args = parser.parse_args()
    
    # 确定日期
    if args.date:
        report_date = args.date
    else:
        report_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    
    print(f"生成报表：{args.report}, 日期：{report_date}")
    
    # 加载配置
    config_all = load_config()
    report_config = config_all['reports'].get(args.report)
    
    if not report_config:
        print(f"错误：报表 '{args.report}' 不存在")
        sys.exit(1)
    
    # 连接数据库并查询
    db_name = report_config.get('database', 'xyhy')
    db_config = config_all['database'][db_name]
    
    print("查询数据库...")
    sql_file = report_config.get('sql_file', f"{args.report}.sql")
    sql = load_sql(args.report, sql_file)
    
    # 处理动态 BD 列表（支持中英文逗号）
    if args.bds and '--BD_FILTER--' in sql:
        # 中文逗号 (\uff0c) → 英文逗号
        bd_list = [bd.strip() for bd in args.bds.replace('\uff0c', ',').split(',')]
        bd_filter = " AND xtd.bd_name IN ('" + "', '".join(bd_list) + "') "
        sql = sql.replace('--BD_FILTER--', bd_filter)
        print(f"BD 过滤：{bd_list}")
    elif args.bds:
        print("警告：当前报表不支持 BD 过滤")
    
    data = query_database(db_config, sql)
    
    if not data:
        print("警告：没有查询到数据")
        sys.exit(0)
    
    print(f"获取 {len(data)} 行数据")
    
    # 计算合并规则
    group_columns = report_config['group_columns']
    data_columns = report_config['data_columns']
    
    # 应用自定义排序顺序
    # 策略：保持 SQL 原有的部门顺序，只在每组内按自定义顺序排序子项
    sort_order = report_config.get('sort_order', {})
    if sort_order and len(group_columns) >= 2:
        # 获取需要自定义排序的列（通常是第二级及以后）
        subgroup_order = sort_order.get(group_columns[1])  # 如"业务形态"
        
        if subgroup_order:
            print(f"应用子组排序规则：{group_columns[1]} = {subgroup_order}")
            sort_map = {val: idx for idx, val in enumerate(subgroup_order)}
            max_idx = len(subgroup_order)
            
            # 1. 先记录每个部门的原始顺序（按第一次出现的位置）
            dept_order = {}
            for idx, row in enumerate(data):
                dept = row.get(group_columns[0], '')
                if dept not in dept_order:
                    dept_order[dept] = len(dept_order)
            
            # 2. 按 (部门原始顺序, 业务形态自定义顺序) 排序
            def sort_key(row):
                dept = row.get(group_columns[0], '')
                subgroup = row.get(group_columns[1], '')
                return (dept_order.get(dept, 999), sort_map.get(subgroup, max_idx))
            
            data.sort(key=sort_key)
            print(f"组内排序完成")
    
    # 插入小计行
    subtotal_config = report_config.get('subtotal_config')
    if subtotal_config:
        data, subtotal_indices = insert_subtotals(data, group_columns, subtotal_config, data_columns)
        print(f"插入 {len(subtotal_indices)} 个小计行")
    else:
        subtotal_indices = []
    
    merges = calculate_merges_with_subtotals(data, group_columns, subtotal_indices)
    print(f"计算 {len(merges)} 个合并单元格")
    
    # 生成 HTML
    print("生成 HTML...")
    html_content = generate_html(data, report_config, merges, subtotal_indices, report_date)
    
    # 截图
    output_file = OUTPUT_DIR / f"{args.report}_{report_date.replace('-', '')}.png"
    print(f"截图保存到：{output_file}")
    screenshot_html(html_content, output_file)
    
    print("完成!")
    return output_file


if __name__ == '__main__':
    main()
