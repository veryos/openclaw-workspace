-- 部门消耗日报（临时版本 3：使用 LIKE 兼容 ByteHouse 排序）
SELECT * FROM (
    -- 第一部分：星广 + 自孵化
    SELECT * FROM (
        WITH xyhy_yesterday_consumption AS (
            select 
                xtd.b_dept_name ,
                xtd.star_type ,
                xtd.task_type ,
                ROUND(
                (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000
                ,2) as cost         
            from  
            xyhy.settlement_item_per_day end_data
            left join  xyhy.settlement_item_per_day start_data on end_data.item_id  = start_data.item_id  and start_data.settlement_date = date_sub(today(), INTERVAL 2 DAY)
            left join xyhy.xyhy_item_reoprt_base_data xtd on  end_data.item_id  = xtd.item_id
            WHERE end_data.settlement_date = date_sub(today(), INTERVAL 1 DAY)   
            and (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0 
            group by xtd.b_dept_name ,xtd.task_type, xtd.star_type 
        ),
        xyhy_day_before_yesterday_consumption AS (
            select
                xtd.b_dept_name ,
                xtd.star_type ,
                xtd.task_type ,
                ROUND(
                (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000
                ,2) as cost  
            from  
            xyhy.settlement_item_per_day end_data
            left join  xyhy.settlement_item_per_day start_data on end_data.item_id  = start_data.item_id  and start_data.settlement_date = date_sub(today(), INTERVAL 3 DAY)
            left join xyhy.xyhy_item_reoprt_base_data xtd on  end_data.item_id  = xtd.item_id
            WHERE end_data.settlement_date = date_sub(today(), INTERVAL 2 DAY) 
            and (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0  
            group by xtd.b_dept_name ,xtd.task_type, xtd.star_type 
        ),
        xyhy_monthly_consumption AS (
            select
                xtd.b_dept_name ,
                xtd.star_type ,
                xtd.task_type ,
                ROUND(
                (SUM(end_data.est_real_time_total_cost) - IFNULL(SUM(start_data.est_real_time_total_cost),0))/1000/10000
                ,2) as cost 
            from  
            xyhy.settlement_item_per_day end_data
            left join  xyhy.settlement_item_per_day start_data on end_data.item_id  = start_data.item_id  and start_data.settlement_date =  DATE_FORMAT(date_sub(DATE_FORMAT(today(),'%Y-%m-01'), INTERVAL 1 DAY) ,'%Y-%m-%d')
            left join xyhy.xyhy_item_reoprt_base_data xtd on  end_data.item_id  = xtd.item_id
            WHERE end_data.settlement_date = date_sub(today(), INTERVAL 1 DAY) 
            and (end_data.est_real_time_total_cost - IFNULL(start_data.est_real_time_total_cost,0)) > 0 
            group by  xtd.b_dept_name ,xtd.task_type, xtd.star_type 
        ),
        xyhy_b_dept_data AS (
            select 
                date_sub(today(), INTERVAL 1 DAY) AS `日期`,
                xyc.b_dept_name AS `业务部门`,
                xyc.star_type as `业务形态`,
                xyc.task_type AS `类型`,
                COALESCE(xyc.cost, 0) AS `昨日消耗汇总（万元）`,
                COALESCE(xbyc.cost, 0) AS `前日消耗汇总（万元）`,
                CASE 
                    WHEN xyc.cost IS NULL OR xbyc.cost = 0 THEN 0
                    ELSE ROUND(((xyc.cost - xbyc.cost) / xbyc.cost) * 100, 2)
                END AS `日均环比（%）`,
                COALESCE(xmc.cost, 0) AS `当月总消耗（万元）`
            from  xyhy_yesterday_consumption as xyc 
            left join xyhy_day_before_yesterday_consumption as xbyc on xyc.b_dept_name = xbyc.b_dept_name and xyc.task_type = xbyc.task_type and xyc.star_type = xbyc.star_type
            left join xyhy_monthly_consumption as xmc on xyc.b_dept_name = xmc.b_dept_name and xyc.task_type = xmc.task_type and xyc.star_type = xmc.star_type 
            where xmc.cost > 0
            ORDER BY xyc.b_dept_name, xyc.task_type desc
        )
        -- 星广数据（按业务部门和类型聚合）
        select 
            t2.`日期`,
            t2.`业务部门`,
            '星广' as `业务形态`,
            t2.`类型`,
            sum(t2.`昨日消耗汇总（万元）`) as `昨日消耗汇总（万元）`,
            sum(t2.`前日消耗汇总（万元）`) as `前日消耗汇总（万元）`,
            CASE 
                WHEN sum(t2.`前日消耗汇总（万元）`) = 0 THEN 0
                ELSE ROUND(((sum(t2.`昨日消耗汇总（万元）`) - sum(t2.`前日消耗汇总（万元）`)) / sum(t2.`前日消耗汇总（万元）`)) * 100, 2) 
            END AS `日均环比（%）`,
            sum(t2.`当月总消耗（万元）`) as `当月总消耗（万元）`
        from xyhy_b_dept_data t2 
        group by t2.`日期`, t2.`业务部门`, t2.`类型`
        
        UNION ALL
        
        -- 自孵化数据（明细）
        select 
            t1.`日期`,
            t1.`业务部门`,
            t1.`业务形态`,
            t1.`类型`,
            t1.`昨日消耗汇总（万元）`,
            t1.`前日消耗汇总（万元）`,
            t1.`日均环比（%）`,
            t1.`当月总消耗（万元）`
        from xyhy_b_dept_data t1 
        where t1.`业务形态` = '自孵化'
    ) t_xh
    
    UNION ALL
    
    -- 第二部分：竞价数据
    SELECT 
        (today() - toIntervalDay(1)) AS `日期`,
        `业务部门`,
        `业务形态`,
        `类型`,
        sum(yesterday_cost) AS `昨日消耗汇总（万元）`,
        sum(day_before_cost) AS `前日消耗汇总（万元）`,
        CASE 
            WHEN sum(day_before_cost) = 0 THEN 0
            ELSE ROUND(((sum(yesterday_cost) - sum(day_before_cost)) / sum(day_before_cost)) * 100, 2)
        END AS `日均环比（%）`,
        sum(month_cost) AS `当月总消耗（万元）`
    FROM (
        SELECT 
            ifnull(business_dept,'未绑定') as `业务部门`,
            '竞价' AS `业务形态`,		
            CASE 
                WHEN industry_model IS NULL THEN '未绑定'
                WHEN industry_model = 'Substitute' THEN '自运营'
                WHEN industry_model = 'Self' or industry_model ='Service' THEN '非自运营'
                ELSE industry_model
            END AS `类型`,		
            round(sum(CASE WHEN stat_date = (today() - toIntervalDay(1)) THEN cast(cost as decimal(12,2)) ELSE 0 END) / 10000, 2) as yesterday_cost,
            round(sum(CASE WHEN stat_date = (today() - toIntervalDay(2)) THEN cast(cost as decimal(12,2)) ELSE 0 END) / 10000, 2) as day_before_cost,   
            round(sum(CASE WHEN stat_date >= toStartOfMonth(today()) AND stat_date < today() THEN cast(cost as decimal(12,2)) ELSE 0 END) / 10000, 2) as month_cost
        FROM chengdu.report_daily_all 
        WHERE stat_date >= toStartOfMonth(today()) AND stat_date < today() and cost > 0
        GROUP BY ifnull(business_dept,'未绑定'), ifnull(industry_model,'未绑定')
    ) t_jj
    GROUP BY `业务部门`, `类型`
) AS combined
ORDER BY 
    -- 第一级：业务部门排序（使用 LIKE 兼容 ByteHouse）
    CASE 
        WHEN `业务部门` LIKE '商业 A 组%' THEN 1
        WHEN `业务部门` LIKE '商业 B 组%' THEN 2
        WHEN `业务部门` LIKE '商业 C 组%' THEN 3
        WHEN `业务部门` LIKE '商业 D 组%' THEN 4
        WHEN `业务部门` LIKE '商业 E 组%' THEN 5
        WHEN `业务部门` LIKE '媒介部%' THEN 6
        ELSE 7
    END,
    `业务部门`,
    -- 第二级：业务形态排序（竞价→星广→自孵化，使用 LIKE）
    CASE 
        WHEN `业务形态` LIKE '竞价%' THEN 1
        WHEN `业务形态` LIKE '星广%' THEN 2
        WHEN `业务形态` LIKE '自孵化%' THEN 3
        ELSE 4
    END,
    -- 第三级：类型排序
    `类型`
