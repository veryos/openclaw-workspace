#!/usr/bin/env python3
"""调试HTML生成"""
import sys
sys.path.insert(0, '/Users/xhshic/.openclaw/workspace/dynamic-report-skill/scripts')
from generate_report import *

config_all = load_config()
report_config = config_all['reports']['daily_consume']
db_config = config_all['database']['xyhy']

sql = load_sql('daily_consume')
data = query_database(db_config, sql)

group_cols = report_config['group_columns']
data_cols = report_config['data_columns']
data2, subtotal_indices = insert_subtotals(data, group_cols, report_config['subtotal_config'], data_cols)

merges = calculate_merges_with_subtotals(data2, group_cols, subtotal_indices)

# 计算合并单元格
merged_cells = set()
for (row, col), span_info in merges.items():
    for r in range(row + 1, row + span_info['rowspan']):
        merged_cells.add((r, col))

print("合并规则（前5个）:")
for (row, col), span in sorted(merges.items())[:5]:
    print(f"  ({row}, {col}): rowspan={span['rowspan']}")

print("\n被合并的单元格（前10个）:")
print(sorted(merged_cells)[:10])

print("\n检查行1-5的部门列:")
for i in range(1, 6):
    is_merged = (i, 0) in merged_cells
    is_subtotal = i in subtotal_indices
    dept = data2[i].get('业务部门', '')
    print(f"行{i}: 部门='{dept}', 被合并={is_merged}, 小计={is_subtotal}")
