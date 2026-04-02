#!/usr/bin/env python3
"""调试脚本"""
import json
import sys
sys.path.insert(0, '/Users/xhshic/.openclaw/workspace/dynamic-report-skill/scripts')
from generate_report import load_config, load_sql, query_database, insert_subtotals, calculate_merges_with_subtotals

config_all = load_config()
report_config = config_all['reports']['daily_consume']
db_config = config_all['database']['xyhy']

sql = load_sql('daily_consume')
data = query_database(db_config, sql)

print(f"原始数据行数: {len(data)}")
print("\n前5行数据:")
for i, row in enumerate(data[:5]):
    print(f"{i}: 部门={row.get('业务部门')}, 形态={row.get('业务形态')}, 类型={row.get('类型')}")

# 插入小计
group_cols = report_config['group_columns']
data_cols = report_config['data_columns']
data2, subtotal_indices = insert_subtotals(data, group_cols, report_config['subtotal_config'], data_cols)

print(f"\n插入小计后行数: {len(data2)}")
print(f"小计行索引: {subtotal_indices}")

# 查看小计行
print("\n小计行内容:")
for idx in subtotal_indices[:3]:
    row = data2[idx]
    print(f"行{idx}: 部门={row.get('业务部门')}, 形态={row.get('业务形态')}, 类型={row.get('类型')}")

# 计算合并
merges = calculate_merges_with_subtotals(data2, group_cols, subtotal_indices)
print(f"\n合并规则 ({len(merges)} 个):")
for (row, col), span in sorted(merges.items())[:10]:
    col_name = group_cols[col]
    print(f"  行{row}, 列{col}({col_name}): rowspan={span['rowspan']}")
