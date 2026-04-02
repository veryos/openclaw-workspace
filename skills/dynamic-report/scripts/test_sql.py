#!/usr/bin/env python3
"""测试 SQL 查询结果"""
import pymysql
import json
from pathlib import Path

# 加载配置
config_path = Path(__file__).parent.parent / "references" / "reports_config.json"
with open(config_path, 'r', encoding='utf-8') as f:
    config = json.load(f)

db_config = config['database']['chengdu']

# 读取 SQL
sql_path = Path(__file__).parent.parent / "references" / "juliang_tt_customer_daily.sql"
with open(sql_path, 'r', encoding='utf-8') as f:
    sql = f.read()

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
        cursor.execute(sql)
        rows = cursor.fetchall()
        
        print(f"总行数: {len(rows)}")
        if rows:
            print(f"\n列名: {list(rows[0].keys())}")
            print(f"\n前3行数据:")
            for i, row in enumerate(rows[:3]):
                print(f"\n行 {i+1}:")
                for k, v in row.items():
                    print(f"  {k}: {v}")
            
            # 查找合计行
            print(f"\n\n查找合计行:")
            for row in rows:
                if '合计' in str(row.get('客户名称', '')) or '合计' in str(row.get('customer_of_company_name', '')):
                    print(f"找到合计行: {row}")
                    break
            else:
                print("没有找到合计行")
finally:
    conn.close()
