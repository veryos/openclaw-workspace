-- BD 消耗日报 (按 BD 负责人汇总)
-- 修复说明：
-- 1. 添加脏数据过滤（排除业务一部/二部/三部、素材授权、超 s 机构、历史数据等）
-- 2. 使用 LIKE 替代 CASE WHEN（ByteHouse 兼容性）
-- 3. 排序：商业 A 组 → 商业 B 组 → 商业 C 组，部门内按消耗降序
SELECT * FROM (
    SELECT 
        xtd.b_dept_name as `业务部门`,
        COALESCE(xtd.bd_name, '未分配') as `BD 名称`,
        ROUND(
            (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000
        ,2) as `昨日消耗`,
        ROUND(
            (SUM(start_data.est_real_time_total_cost) - IFNULL(SUM(prev_data.est_real_time_total_cost),0))/1000/10000
        ,2) as `前日消耗`,
        ROUND(
            CASE 
                WHEN (SUM(start_data.est_real_time_total_cost) - IFNULL(SUM(prev_data.est_real_time_total_cost),0)) > 0 
                THEN (
                    (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0)) - 
                    (SUM(start_data.est_real_time_total_cost) - IFNULL(SUM(prev_data.est_real_time_total_cost),0))
                ) / (SUM(start_data.est_real_time_total_cost) - IFNULL(SUM(prev_data.est_real_time_total_cost),0)) * 100
                ELSE 0 
            END
        ,2) as `日均环比`,
        ROUND(
            (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(month_start.est_real_time_total_cost),0))/1000/10000
        ,2) as `当月总消耗`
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
        AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
        AND xtd.bd_name IS NOT NULL
        AND xtd.bd_name NOT IN ('业务一部', '业务二部', '业务三部', '业务四部', '业务五部', '素材授权', '超 s 机构', '历史数据')
    GROUP BY xtd.b_dept_name, xtd.bd_name
) t
ORDER BY 
    CASE 
        WHEN `业务部门` LIKE '%A%' THEN 1 
        WHEN `业务部门` LIKE '%B%' THEN 2 
        WHEN `业务部门` LIKE '%C%' THEN 3 
        ELSE 4 
    END ASC,
    `业务部门` ASC,
    `昨日消耗` DESC;
