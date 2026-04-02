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

print("合并规则:")
for (row, col), span in sorted(merges.items()):
    print(f"  ({row}, {col}): rowspan={span['rowspan']}")

print("\n前10行数据（部门/形态/类型）:")
all_cols = group_cols + [c for c in data_cols if c not in group_cols]
for i in range(min(10, len(data2))):
    is_sub = " [小计]" if i in subtotal_indices else ""
    row = data2[i]
    vals = [str(row.get(c, ''))[:8] for c in all_cols[:3]]
    print(f"行{i}: {vals}{is_sub}")

# 检查合并单元格集合
merged_cells = set()
for (row, col), span_info in merges.items():
    for r in range(row + 1, row + span_info['rowspan']):
        merged_cells.add((r, col))
        
print(f"\n被合并的单元格: {sorted(merged_cells)[:10]}...")
