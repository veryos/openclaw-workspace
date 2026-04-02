#!/usr/bin/env python3
"""查询指定 BD 的消耗数据"""

import pymysql
import json
from datetime import datetime, timedelta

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

# 目标 BD 列表
target_bds = ['火花', '怡蕾', '米芽', '安柠', '大华']

conn = pymysql.connect(**db_config)

try:
    with conn.cursor() as cursor:
        # 查询昨日消耗
        print("=" * 80)
        print(f"【BD 消耗查询】日期：{datetime.now().strftime('%Y-%m-%d')}")
        print("=" * 80)
        
        cursor.execute("""
            SELECT 
                xtd.bd_name,
                xtd.b_dept_name,
                ROUND(
                    (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000
                ,2) as yesterday_cost,
                ROUND(
                    (SUM(start_data.est_real_time_total_cost) - IFNULL(SUM(prev_data.est_real_time_total_cost),0))/1000/10000
                ,2) as day_before_cost,
                ROUND(
                    CASE 
                        WHEN (SUM(start_data.est_real_time_total_cost) - IFNULL(SUM(prev_data.est_real_time_total_cost),0)) > 0 
                        THEN (
                            (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0)) - 
                            (SUM(start_data.est_real_time_total_cost) - IFNULL(SUM(prev_data.est_real_time_total_cost),0))
                        ) / (SUM(start_data.est_real_time_total_cost) - IFNULL(SUM(prev_data.est_real_time_total_cost),0)) * 100
                        ELSE 0 
                    END
                ,2) as daily_change_pct,
                ROUND(
                    (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(month_start.est_real_time_total_cost),0))/1000/10000
                ,2) as month_cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id 
                AND start_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY)
            LEFT JOIN xyhy.settlement_item_per_day prev_data 
                ON end_data.item_id = prev_data.item_id 
                AND prev_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 3 DAY)
            LEFT JOIN xyhy.settlement_item_per_day month_start 
                ON end_data.item_id = month_start.item_id 
                AND month_start.settlement_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-01')
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd 
                ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                AND xtd.bd_name IN ('火花', '怡蕾', '米芽', '安柠', '大华')
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
            GROUP BY xtd.bd_name, xtd.b_dept_name
            ORDER BY yesterday_cost DESC
        """)
        
        rows = cursor.fetchall()
        
        print(f"\n{'BD 名称':10} {'业务部门':12} {'昨日消耗':>12} {'前日消耗':>12} {'环比':>10} {'当月累计':>12}")
        print("-" * 80)
        
        total_yesterday = 0
        total_month = 0
        
        for row in rows:
            bd = row[0] or '未分配'
            dept = row[1] or '未分配'
            yesterday = float(row[2]) if row[2] else 0
            day_before = float(row[3]) if row[3] else 0
            change_pct = float(row[4]) if row[4] else 0
            month = float(row[5]) if row[5] else 0
            
            total_yesterday += yesterday
            total_month += month
            
            change_str = f"{change_pct:+.2f}%" if change_pct else "N/A"
            print(f"{bd:10} {dept:12} {yesterday:>12.2f} {day_before:>12.2f} {change_str:>10} {month:>12.2f}")
        
        print("-" * 80)
        print(f"{'合计':22} {total_yesterday:>12.2f} {'':12} {'':10} {total_month:>12.2f}")
        
        # 汇总数据（按 BD）
        print("\n" + "=" * 80)
        print("【按 BD 汇总】")
        print("=" * 80)
        
        cursor.execute("""
            SELECT 
                xtd.bd_name,
                ROUND(
                    (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000
                ,2) as yesterday_cost,
                ROUND(
                    (SUM(start_data.est_real_time_total_cost) - IFNULL(SUM(prev_data.est_real_time_total_cost),0))/1000/10000
                ,2) as day_before_cost,
                ROUND(
                    (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(month_start.est_real_time_total_cost),0))/1000/10000
                ,2) as month_cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id 
                AND start_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY)
            LEFT JOIN xyhy.settlement_item_per_day prev_data 
                ON end_data.item_id = prev_data.item_id 
                AND prev_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 3 DAY)
            LEFT JOIN xyhy.settlement_item_per_day month_start 
                ON end_data.item_id = month_start.item_id 
                AND month_start.settlement_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-01')
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd 
                ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                AND xtd.bd_name IN ('火花', '怡蕾', '米芽', '安柠', '大华')
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
            GROUP BY xtd.bd_name
            ORDER BY yesterday_cost DESC
        """)
        
        rows = cursor.fetchall()
        
        print(f"\n{'BD 名称':10} {'昨日消耗':>12} {'前日消耗':>12} {'当月累计':>12}")
        print("-" * 50)
        
        total_yesterday = 0
        total_month = 0
        
        for row in rows:
            bd = row[0] or '未分配'
            yesterday = float(row[1]) if row[1] else 0
            day_before = float(row[2]) if row[2] else 0
            month = float(row[3]) if row[3] else 0
            
            total_yesterday += yesterday
            total_month += month
            
            print(f"{bd:10} {yesterday:>12.2f} {day_before:>12.2f} {month:>12.2f}")
        
        print("-" * 50)
        print(f"{'总计':10} {total_yesterday:>12.2f} {'':12} {total_month:>12.2f}")

finally:
    conn.close()
