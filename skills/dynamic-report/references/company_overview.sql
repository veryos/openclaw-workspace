-- 公司消耗总览（竞价 + 星广 + 自孵化）
-- 星广 = 自孵化 + 非自孵化（整体）
-- 自孵化 = 单独统计
SELECT 
    '芦鸣' AS `公司`,
    `业务形态`,
    `类型`,
    ROUND(SUM(`昨日消耗`), 2) AS `昨日消耗(万元)`,
    ROUND(SUM(`前日消耗`), 2) AS `前日消耗(万元)`,
    CASE 
        WHEN SUM(`前日消耗`) = 0 THEN 0
        ELSE ROUND(((SUM(`昨日消耗`) - SUM(`前日消耗`)) / SUM(`前日消耗`)) * 100, 2)
    END AS `日均环比(%)`,
    ROUND(SUM(`当月消耗`), 2) AS `当月累计(万元)`
FROM (
    -- 星广数据（整体 = 自孵化 + 非自孵化）
    SELECT 
        '星广' AS `业务形态`,
        `类型`,
        SUM(`昨日消耗汇总（万元）`) AS `昨日消耗`,
        SUM(`前日消耗汇总（万元）`) AS `前日消耗`,
        SUM(`当月总消耗（万元）`) AS `当月消耗`
    FROM (
        WITH xyhy_yesterday_consumption AS (
            SELECT 
                xtd.b_dept_name,
                xtd.star_type,
                xtd.task_type,
                ROUND((SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000, 2) AS cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id AND start_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY)
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
                AND xtd.star_type IN ('自孵化', '非自孵化')  -- 星广包含全部
            GROUP BY xtd.b_dept_name, xtd.task_type, xtd.star_type
        ),
        xyhy_day_before_yesterday_consumption AS (
            SELECT 
                xtd.b_dept_name,
                xtd.star_type,
                xtd.task_type,
                ROUND((SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000, 2) AS cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id AND start_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 3 DAY)
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY)
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
                AND xtd.star_type IN ('自孵化', '非自孵化')
            GROUP BY xtd.b_dept_name, xtd.task_type, xtd.star_type
        ),
        xyhy_monthly_consumption AS (
            SELECT 
                xtd.b_dept_name,
                xtd.star_type,
                xtd.task_type,
                ROUND((SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000, 2) AS cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id AND start_data.settlement_date = DATE_FORMAT(DATE_SUB(DATE_FORMAT(CURDATE(),'%Y-%m-01'), INTERVAL 1 DAY), '%Y-%m-%d')
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
                AND xtd.star_type IN ('自孵化', '非自孵化')
            GROUP BY xtd.b_dept_name, xtd.task_type, xtd.star_type
        ),
        xyhy_b_dept_data AS (
            SELECT 
                DATE_SUB(CURDATE(), INTERVAL 1 DAY) AS `日期`,
                xyc.b_dept_name AS `业务部门`,
                xyc.star_type AS `业务形态`,
                xyc.task_type AS `类型`,
                COALESCE(xyc.cost, 0) AS `昨日消耗汇总（万元）`,
                COALESCE(xbyc.cost, 0) AS `前日消耗汇总（万元）`,
                CASE WHEN xyc.cost IS NULL OR xbyc.cost = 0 THEN 0
                    ELSE ROUND(((xyc.cost - xbyc.cost) / xbyc.cost) * 100, 2)
                END AS `日均环比（%）`,
                COALESCE(xmc.cost, 0) AS `当月总消耗（万元）`
            FROM xyhy_yesterday_consumption xyc
            LEFT JOIN xyhy_day_before_yesterday_consumption xbyc 
                ON xyc.b_dept_name = xbyc.b_dept_name AND xyc.task_type = xbyc.task_type AND xyc.star_type = xbyc.star_type
            LEFT JOIN xyhy_monthly_consumption xmc 
                ON xyc.b_dept_name = xmc.b_dept_name AND xyc.task_type = xmc.task_type AND xyc.star_type = xmc.star_type
            WHERE xmc.cost > 0
        )
        SELECT 
            CASE 
                WHEN `类型` LIKE '%游戏授权%' THEN '游戏授权'
                WHEN `类型` LIKE '%游戏%' THEN '游戏'
                WHEN `类型` LIKE '%阿里%' THEN '阿里'
                WHEN `类型` LIKE '%社交%' THEN '社交'
                WHEN `类型` LIKE '%工具%' THEN '工具'
                WHEN `类型` LIKE '%内广%' THEN '内广'
                ELSE `类型`
            END AS `类型`,
            `昨日消耗汇总（万元）`,
            `前日消耗汇总（万元）`,
            `当月总消耗（万元）`
        FROM xyhy_b_dept_data
    ) t
    GROUP BY `类型`

    UNION ALL

    -- 自孵化数据（只统计自孵化）
    SELECT 
        '自孵化' AS `业务形态`,
        `类型`,
        SUM(`昨日消耗汇总（万元）`) AS `昨日消耗`,
        SUM(`前日消耗汇总（万元）`) AS `前日消耗`,
        SUM(`当月总消耗（万元）`) AS `当月消耗`
    FROM (
        WITH xyhy_yesterday_consumption AS (
            SELECT 
                xtd.b_dept_name,
                xtd.star_type,
                xtd.task_type,
                ROUND((SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000, 2) AS cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id AND start_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY)
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
                AND xtd.star_type = '自孵化'  -- 只查自孵化
            GROUP BY xtd.b_dept_name, xtd.task_type, xtd.star_type
        ),
        xyhy_day_before_yesterday_consumption AS (
            SELECT 
                xtd.b_dept_name,
                xtd.star_type,
                xtd.task_type,
                ROUND((SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000, 2) AS cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id AND start_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 3 DAY)
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY)
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
                AND xtd.star_type = '自孵化'
            GROUP BY xtd.b_dept_name, xtd.task_type, xtd.star_type
        ),
        xyhy_monthly_consumption AS (
            SELECT 
                xtd.b_dept_name,
                xtd.star_type,
                xtd.task_type,
                ROUND((SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000, 2) AS cost
            FROM xyhy.settlement_item_per_day end_data
            LEFT JOIN xyhy.settlement_item_per_day start_data 
                ON end_data.item_id = start_data.item_id AND start_data.settlement_date = DATE_FORMAT(DATE_SUB(DATE_FORMAT(CURDATE(),'%Y-%m-01'), INTERVAL 1 DAY), '%Y-%m-%d')
            LEFT JOIN xyhy.xyhy_item_reoprt_base_data xtd ON end_data.item_id = xtd.item_id
            WHERE end_data.settlement_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY)
                AND (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0
                AND xtd.star_type = '自孵化'
            GROUP BY xtd.b_dept_name, xtd.task_type, xtd.star_type
        ),
        xyhy_b_dept_data AS (
            SELECT 
                DATE_SUB(CURDATE(), INTERVAL 1 DAY) AS `日期`,
                xyc.b_dept_name AS `业务部门`,
                xyc.star_type AS `业务形态`,
                xyc.task_type AS `类型`,
                COALESCE(xyc.cost, 0) AS `昨日消耗汇总（万元）`,
                COALESCE(xbyc.cost, 0) AS `前日消耗汇总（万元）`,
                CASE WHEN xyc.cost IS NULL OR xbyc.cost = 0 THEN 0
                    ELSE ROUND(((xyc.cost - xbyc.cost) / xbyc.cost) * 100, 2)
                END AS `日均环比（%）`,
                COALESCE(xmc.cost, 0) AS `当月总消耗（万元）`
            FROM xyhy_yesterday_consumption xyc
            LEFT JOIN xyhy_day_before_yesterday_consumption xbyc 
                ON xyc.b_dept_name = xbyc.b_dept_name AND xyc.task_type = xbyc.task_type AND xyc.star_type = xbyc.star_type
            LEFT JOIN xyhy_monthly_consumption xmc 
                ON xyc.b_dept_name = xmc.b_dept_name AND xyc.task_type = xmc.task_type AND xyc.star_type = xmc.star_type
            WHERE xmc.cost > 0
        )
        SELECT 
            CASE 
                WHEN `类型` LIKE '%游戏授权%' THEN '游戏授权'
                WHEN `类型` LIKE '%游戏%' THEN '游戏'
                WHEN `类型` LIKE '%阿里%' THEN '阿里'
                WHEN `类型` LIKE '%社交%' THEN '社交'
                WHEN `类型` LIKE '%工具%' THEN '工具'
                WHEN `类型` LIKE '%内广%' THEN '内广'
                ELSE `类型`
            END AS `类型`,
            `昨日消耗汇总（万元）`,
            `前日消耗汇总（万元）`,
            `当月总消耗（万元）`
        FROM xyhy_b_dept_data
    ) t
    GROUP BY `类型`

    UNION ALL

    -- 竞价数据（不变）
    SELECT 
        '竞价' AS `业务形态`,
        CASE 
            WHEN industry_model IS NULL THEN '未绑定'
            WHEN industry_model = 'Substitute' THEN '自运营'
            WHEN industry_model IN ('Self', 'Service') THEN '非自运营'
            ELSE industry_model
        END AS `类型`,
        SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY) THEN CAST(cost AS DECIMAL(12,2)) ELSE 0 END) / 10000 AS `昨日消耗`,
        SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY) THEN CAST(cost AS DECIMAL(12,2)) ELSE 0 END) / 10000 AS `前日消耗`,
        SUM(CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND stat_date < CURDATE() THEN CAST(cost AS DECIMAL(12,2)) ELSE 0 END) / 10000 AS `当月消耗`
    FROM chengdu.report_daily_all
    WHERE stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01')
        AND stat_date < CURDATE()
        AND cost > 0
    GROUP BY `类型`
) combined
GROUP BY `业务形态`, `类型`
ORDER BY 
    CASE `业务形态`
        WHEN '竞价' THEN 1
        WHEN '星广' THEN 2
        WHEN '自孵化' THEN 3
        ELSE 4
    END,
    CASE `类型`
        WHEN '自运营' THEN 1
        WHEN '非自运营' THEN 2
        WHEN '未绑定' THEN 3
        WHEN '游戏授权' THEN 4
        WHEN '游戏' THEN 5
        WHEN '阿里' THEN 6
        WHEN '社交' THEN 7
        WHEN '工具' THEN 8
        WHEN '内广' THEN 9
        ELSE 10
    END