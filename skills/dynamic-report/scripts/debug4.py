#!/usr/bin/env python3
"""生成HTML并检查"""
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

# 生成HTML
html_content = generate_html(data2, report_config, merges, subtotal_indices, '2026-03-03')

# 保存HTML以便检查
with open('/Users/xhshic/.openclaw/workspace/dynamic-report-skill/output/debug.html', 'w') as f:
    f.write(html_content)

# 打印前10行的TD标签
lines = html_content.split('\n')
in_tbody = False
row_count = 0
for i, line in enumerate(lines):
    if '<tbody>' in line:
        in_tbody = True
        continue
    if in_tbody and ('<tr>' in line or '<td' in line):
        print(line[:300])
        row_count += 1
        if row_count > 15:
            break
