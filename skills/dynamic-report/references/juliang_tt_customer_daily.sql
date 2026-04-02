-- 巨量引擎渠道报表（按需求规格）
-- 端口排序：芦鸣(1)、客户授权(2)、洽尔(3)、芦剧(4)、圣达际(5)、商策(6)
-- 端口内按客户昨日消耗降序

SELECT * FROM (
    -- 端口合计行
    SELECT
        CASE WHEN channel = 'TT' THEN '巨量引擎' WHEN channel = 'QC' THEN '千川' ELSE channel END AS `渠道`,
        CASE 
            WHEN agent_company = '上海芦鸣网络科技有限公司' THEN '芦鸣端口'
            WHEN agent_company IS NULL THEN '客户授权端口'
            WHEN agent_company = '上海洽尔网络科技有限公司' THEN '洽尔端口'
            WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN '芦剧端口'
            WHEN agent_company = '上海圣达际网络科技有限公司' THEN '圣达际端口'
            WHEN agent_company = '上海商策信息科技有限公司' THEN '商策端口'
            ELSE '其他端口'
        END AS `端口`,
        '端口合计' AS `客户名称`,
        ROUND(SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) / 10000, 3) AS `客户昨日消耗`,
        ROUND(SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) / 10000, 3) AS `前日消耗`,
        ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 3) AS `当月总消耗`,
        COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) AS `当月有消耗天数`,
        ROUND(SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 3) AS `上月总消耗`,
        COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) AS `上月有消耗天数`,
        ROUND(CASE WHEN SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) > 0 
            THEN (SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) - SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0))) / SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) * 100 
            ELSE 0 END, 2) AS `日环比`,
        ROUND(CASE WHEN SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) > 0 
            AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
            AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
            THEN (SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) / (SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) * 100 
            ELSE 0 END, 2) AS `有消耗日均同比`,
        1 AS `is_total`,
        CASE 
            WHEN agent_company = '上海芦鸣网络科技有限公司' THEN 1
            WHEN agent_company IS NULL THEN 2
            WHEN agent_company = '上海洽尔网络科技有限公司' THEN 3
            WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN 4
            WHEN agent_company = '上海圣达际网络科技有限公司' THEN 5
            WHEN agent_company = '上海商策信息科技有限公司' THEN 6
            ELSE 7
        END AS `端口排序`
    FROM report_daily_all
    WHERE channel IN ('TT')
        AND (agent_company IN ('上海芦鸣网络科技有限公司', '上海圣达际网络科技有限公司', '上海洽尔网络科技有限公司', '嘉兴芦剧网络科技有限公司', '上海商策信息科技有限公司')
             OR agent_company IS NULL)
        AND (stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') OR stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'))
    GROUP BY channel, agent_company
    HAVING ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 3) > 0
    
    UNION ALL
    
    -- 客户明细
    SELECT
        CASE WHEN channel = 'TT' THEN '巨量引擎' WHEN channel = 'QC' THEN '千川' ELSE channel END AS `渠道`,
        CASE 
            WHEN agent_company = '上海芦鸣网络科技有限公司' THEN '芦鸣端口'
            WHEN agent_company IS NULL THEN '客户授权端口'
            WHEN agent_company = '上海洽尔网络科技有限公司' THEN '洽尔端口'
            WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN '芦剧端口'
            WHEN agent_company = '上海圣达际网络科技有限公司' THEN '圣达际端口'
            WHEN agent_company = '上海商策信息科技有限公司' THEN '商策端口'
            ELSE '其他端口'
        END AS `端口`,
        IFNULL(customer_of_company_name, company) AS `客户名称`,
        ROUND(SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) / 10000, 3) AS `客户昨日消耗`,
        ROUND(SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) / 10000, 3) AS `前日消耗`,
        ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 3) AS `当月总消耗`,
        COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) AS `当月有消耗天数`,
        ROUND(SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 3) AS `上月总消耗`,
        COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) AS `上月有消耗天数`,
        ROUND(CASE WHEN SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) > 0 
            THEN (SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) - SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0))) / SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) * 100 
            ELSE 0 END, 2) AS `日环比`,
        ROUND(CASE WHEN SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) > 0 
            AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
            AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
            THEN (SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) / (SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) * 100 
            ELSE 0 END, 2) AS `有消耗日均同比`,
        0 AS `is_total`,
        CASE 
            WHEN agent_company = '上海芦鸣网络科技有限公司' THEN 1
            WHEN agent_company IS NULL THEN 2
            WHEN agent_company = '上海洽尔网络科技有限公司' THEN 3
            WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN 4
            WHEN agent_company = '上海圣达际网络科技有限公司' THEN 5
            WHEN agent_company = '上海商策信息科技有限公司' THEN 6
            ELSE 7
        END AS `端口排序`
    FROM report_daily_all
    WHERE channel IN ('TT')
        AND (agent_company IN ('上海芦鸣网络科技有限公司', '上海圣达际网络科技有限公司', '上海洽尔网络科技有限公司', '嘉兴芦剧网络科技有限公司', '上海商策信息科技有限公司')
             OR agent_company IS NULL)
        AND (stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') OR stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'))
    GROUP BY channel, agent_company, IFNULL(customer_of_company_name, company)
    HAVING ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 3) > 0
) AS combined
ORDER BY `端口排序`, `is_total` DESC, `客户昨日消耗` DESC;