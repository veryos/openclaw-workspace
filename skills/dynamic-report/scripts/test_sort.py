#!/usr/bin/env python3
"""生成排序正确的部门消耗日报"""
import sys
sys.path.insert(0, '.')
from generate_report import load_config, query_database, insert_subtotals, calculate_merges_with_subtotals, generate_html, screenshot_html
from pathlib import Path
from datetime import timedelta, datetime

config_all = load_config()
report_config = config_all['reports']['daily_consume']

sql_path = Path('../references/daily_consume.sql')
with open(sql_path, 'r', encoding='utf-8') as f:
    sql = f.read()

db_config = config_all['database']['xyhy']
data = query_database(db_config, sql)
print(f'获取 {len(data)} 行数据')

# 从数据中获取实际值
unique_depts = sorted(set(row.get('业务部门', '') for row in data))
print(f'数据中的部门值：{unique_depts}')

# 期望顺序（使用数据中的实际值）
# 从输出：['其他', '商业 A 组', '商业 B 组', '商业 C 组', '商业 D 组', '商业 E 组', '媒介部', '未绑定']
# 注意：'商业 A 组' 中 A 前后没有空格
expected_order = ['商业 A 组', '商业 B 组', '商业 C 组', '商业 D 组', '商业 E 组', '媒介部', '未绑定', '其他']

# 构建映射
dept_order = {}
for i, dept in enumerate(expected_order):
    # 在数据中查找匹配的部门（处理可能的空格差异）
    for actual_dept in unique_depts:
        if actual_dept.replace(' ', '') == dept.replace(' ', ''):
            dept_order[actual_dept] = i
            print(f'映射：[{repr(actual_dept)}] -> {i}')
            break

biz_order = {'竞价': 0, '星广': 1, '自孵化': 2}

print(f'\n最终 dept_order: {dept_order}')

# 验证
print('\n验证匹配:')
for row in data[:3]:
    dept = row.get('业务部门', '')
    dk = dept_order.get(dept, 99)
    print(f'  dept=[{repr(dept)}] -> {dk}')

# 排序
data.sort(key=lambda x: (
    dept_order.get(x.get('业务部门', ''), 99),
    biz_order.get(x.get('业务形态', ''), 99),
    x.get('类型', '')
))

print('\n排序后前 15 行:')
for i, row in enumerate(data[:15]):
    print(f'{i:2d}: {row.get("业务部门", ""):10s} | {row.get("业务形态", ""):6s} | {row.get("类型", "")}')

# 生成报表
group_columns = report_config['group_columns']
data_columns = report_config['data_columns']
subtotal_config = report_config.get('subtotal_config')
data, subtotal_indices = insert_subtotals(data, group_columns, subtotal_config, data_columns)
print(f'\n插入 {len(subtotal_indices)} 个小计行')

merges = calculate_merges_with_subtotals(data, group_columns, subtotal_indices)
print(f'计算 {len(merges)} 个合并单元格')

report_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
html_content = generate_html(data, report_config, merges, subtotal_indices, report_date)

output_file = Path('../output/daily_consume_final_sorted_20260310.png')
print(f'截图保存到：{output_file}')
screenshot_html(html_content, output_file)
print('完成!')
