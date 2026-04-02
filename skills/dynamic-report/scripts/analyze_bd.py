#!/usr/bin/env python3
"""分析 xyhy_item_reoprt_base_data 表结构"""

import pymysql
import json

# 数据库配置（从环境变量读取，fallback 到默认值）
import os
db_config = {
    'host': os.getenv('BD_DB_HOST', '115.190.240.168'),
    'port': int(os.getenv('BD_DB_PORT', '3306')),
    'user': os.getenv('BD_DB_USER', '2111038224::pbi_select'),
    'password': os.getenv('BD_DB_PASS', 'Luming@321'),
    'database': os.getenv('BD_DB_NAME', 'xyhy'),
    'charset': 'utf8mb4'
}

conn = pymysql.connect(**db_config)

try:
    with conn.cursor() as cursor:
        # 1. 表结构
        print("=" * 60)
        print("【表结构】xyhy_item_reoprt_base_data")
        print("=" * 60)
        cursor.execute("DESCRIBE xyhy_item_reoprt_base_data")
        columns = cursor.fetchall()
        for col in columns:
            print(f"{col[0]:30} {col[1]:20} {col[2]:10} {col[4]}")
        
        # 2. 数据样例（前 5 行）
        print("\n" + "=" * 60)
        print("【数据样例】前 5 行")
        print("=" * 60)
        cursor.execute("SELECT * FROM xyhy_item_reoprt_base_data LIMIT 5")
        rows = cursor.fetchall()
        if rows:
            print(json.dumps(rows[0], indent=2, ensure_ascii=False, default=str))
        
        # 3. BD 字段分析 - 查找可能的 BD 相关字段
        print("\n" + "=" * 60)
        print("【BD 相关字段】")
        print("=" * 60)
        bd_keywords = ['bd', 'business', 'dept', 'department', '部门', '业务']
        bd_columns = [col[0] for col in columns if any(kw in col[0].lower() for kw in bd_keywords)]
        print(f"可能的 BD 字段：{bd_columns}")
        
        # 4. 如果有 b_dept_name，统计 distinct 值
        if 'b_dept_name' in bd_columns:
            print("\n" + "=" * 60)
            print("【业务部门 (b_dept_name) 分布】")
            print("=" * 60)
            cursor.execute("""
                SELECT b_dept_name, COUNT(*) as cnt 
                FROM xyhy_item_reoprt_base_data 
                GROUP BY b_dept_name 
                ORDER BY cnt DESC 
                LIMIT 20
            """)
            for row in cursor.fetchall():
                print(f"{str(row[0] or 'NULL'):30} {row[1]}")
        
        # 5. 总记录数
        print("\n" + "=" * 60)
        print("【数据统计】")
        print("=" * 60)
        cursor.execute("SELECT COUNT(*) FROM xyhy_item_reoprt_base_data")
        print(f"总记录数：{cursor.fetchone()[0]}")
        
        # 6. 星广相关字段（star_type, task_type 等）
        star_columns = [col[0] for col in columns if 'star' in col[0].lower() or 'task' in col[0].lower()]
        if star_columns:
            print(f"\n星广相关字段：{star_columns}")
            if 'star_type' in star_columns:
                cursor.execute("SELECT DISTINCT star_type FROM xyhy_item_reoprt_base_data LIMIT 10")
                print(f"star_type 枚举值：{[r[0] for r in cursor.fetchall()]}")
            if 'task_type' in star_columns:
                cursor.execute("SELECT DISTINCT task_type FROM xyhy_item_reoprt_base_data LIMIT 10")
                print(f"task_type 枚举值：{[r[0] for r in cursor.fetchall()]}")
        
        # 7. 查询昨日 BD 消耗
        print("\n" + "=" * 60)
        print("【昨日 BD 消耗】(按 bd_name 分组)")
        print("=" * 60)
        cursor.execute("""
            SELECT 
                xtd.bd_name,
                xtd.b_dept_name,
                ROUND(
                    (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000
                ,2) as yesterday_cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id 
                AND start_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY)
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd 
                ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
            GROUP BY xtd.bd_name, xtd.b_dept_name
            ORDER BY yesterday_cost DESC
            LIMIT 30
        """)
        print(f"{'BD 名称':20} {'业务部门':15} {'昨日消耗 (万元)':>15}")
        print("-" * 55)
        for row in cursor.fetchall():
            bd = str(row[0] or '未分配')[:18]
            dept = str(row[1] or '未分配')[:13]
            try:
                cost = float(row[2]) if row[2] else 0.0
            except:
                cost = 0.0
            print(f"{bd:20} {dept:15} {cost:>15.2f}")
        
        # 8. 按 BD 汇总
        print("\n" + "=" * 60)
        print("【昨日 BD 消耗汇总】(仅按 bd_name)")
        print("=" * 60)
        cursor.execute("""
            SELECT 
                xtd.bd_name,
                ROUND(
                    (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000
                ,2) as yesterday_cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id 
                AND start_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY)
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd 
                ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
            GROUP BY xtd.bd_name
            ORDER BY yesterday_cost DESC
        """)
        print(f"{'BD 名称':25} {'昨日消耗 (万元)':>15}")
        print("-" * 45)
        total = 0.0
        for row in cursor.fetchall():
            bd = str(row[0] or '未分配')[:23]
            try:
                cost = float(row[1]) if row[1] else 0.0
            except:
                cost = 0.0
            total += cost
            print(f"{bd:25} {cost:>15.2f}")
        print("-" * 45)
        print(f"{'总计':25} {total:>15.2f}")

finally:
    conn.close()
