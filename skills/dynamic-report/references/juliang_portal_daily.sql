-- 巨量广告+千川端口客户消耗日报
-- 包含顶部汇总统计和分端口明细
-- 数据来源: chengdu.report_daily_all

-- 顶部汇总数据
SELECT 
    '汇总' AS `类型`,
    '' AS `端口`,
    '' AS `客户名称`,
    NULL AS `序号`,
    20000 AS `月目标任务`,
    ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND channel = 'TT' AND (agent_company != '上海商策信息科技有限公司' OR agent_company IS NULL), cost, 0)) / 10000, 2) AS `端口当月消耗合计`,
    ROUND(SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d') AND channel = 'TT', cost, 0)) / 10000, 2) AS `端口当日消耗合计`,
    NULL AS `日环比`,
    NULL AS `当月累计消耗`,
    NULL AS `有消耗日均同比`,
    0 AS `排序组`,
    0 AS `排序端口`,
    0 AS `排序客户`
FROM report_daily_all
WHERE channel = 'TT'
    AND (stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') OR stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'))
    AND (agent_company IN ('上海芦鸣网络科技有限公司', '上海圣达际网络科技有限公司', '上海洽尔网络科技有限公司', '嘉兴芦剧网络科技有限公司', '上海商策信息科技有限公司') OR agent_company IS NULL)

UNION ALL

-- 巨量广告 - 各端口客户明细
SELECT 
    '巨量广告' AS `类型`,
    CASE 
        WHEN agent_company = '上海芦鸣网络科技有限公司' THEN '芦鸣端口'
        WHEN agent_company IS NULL THEN '客户授权端口'
        WHEN agent_company = '上海洽尔网络科技有限公司' THEN '恰尔端口'
        WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN '芦剧端口'
        WHEN agent_company = '上海圣达际网络科技有限公司' THEN '圣达际端口'
        ELSE '其他端口'
    END AS `端口`,
    IFNULL(customer_of_company_name, company) AS `客户名称`,
    ROW_NUMBER() OVER (PARTITION BY agent_company ORDER BY SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) DESC) AS `序号`,
    NULL AS `月目标任务`,
    NULL AS `端口当月消耗合计`,
    ROUND(SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) / 10000, 2) AS `端口当日消耗合计`,
    ROUND(CASE WHEN SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) > 0 
        THEN (SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) - SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0))) / SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) * 100 
        ELSE 0 END, 2) AS `日环比`,
    ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 2) AS `当月累计消耗`,
    ROUND(CASE WHEN SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) > 0 
        AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
        AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
        THEN (SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) / (SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) * 100 
        ELSE 0 END, 2) AS `有消耗日均同比`,
    1 AS `排序组`,
    CASE 
        WHEN agent_company = '上海芦鸣网络科技有限公司' THEN 1
        WHEN agent_company IS NULL THEN 2
        WHEN agent_company = '上海洽尔网络科技有限公司' THEN 3
        WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN 4
        WHEN agent_company = '上海圣达际网络科技有限公司' THEN 5
        ELSE 6
    END AS `排序端口`,
    1 AS `排序客户`
FROM report_daily_all
WHERE channel = 'TT'
    AND (agent_company IN ('上海芦鸣网络科技有限公司', '上海圣达际网络科技有限公司', '上海洽尔网络科技有限公司', '嘉兴芦剧网络科技有限公司', '上海商策信息科技有限公司') OR agent_company IS NULL)
    AND (stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') OR stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'))
GROUP BY agent_company, IFNULL(customer_of_company_name, company)
HAVING ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 2) > 0

UNION ALL

-- 巨量广告 - 各端口合计行
SELECT 
    '巨量广告' AS `类型`,
    CASE 
        WHEN agent_company = '上海芦鸣网络科技有限公司' THEN '芦鸣端口'
        WHEN agent_company IS NULL THEN '客户授权端口'
        WHEN agent_company = '上海洽尔网络科技有限公司' THEN '恰尔端口'
        WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN '芦剧端口'
        WHEN agent_company = '上海圣达际网络科技有限公司' THEN '圣达际端口'
        ELSE '其他端口'
    END AS `端口`,
    '合计' AS `客户名称`,
    NULL AS `序号`,
    NULL AS `月目标任务`,
    NULL AS `端口当月消耗合计`,
    ROUND(SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) / 10000, 2) AS `端口当日消耗合计`,
    ROUND(CASE WHEN SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) > 0 
        THEN (SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) - SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0))) / SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) * 100 
        ELSE 0 END, 2) AS `日环比`,
    ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 2) AS `当月累计消耗`,
    ROUND(CASE WHEN SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) > 0 
        AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
        AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
        THEN (SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) / (SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) * 100 
        ELSE 0 END, 2) AS `有消耗日均同比`,
    1 AS `排序组`,
    CASE 
        WHEN agent_company = '上海芦鸣网络科技有限公司' THEN 1
        WHEN agent_company IS NULL THEN 2
        WHEN agent_company = '上海洽尔网络科技有限公司' THEN 3
        WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN 4
        WHEN agent_company = '上海圣达际网络科技有限公司' THEN 5
        ELSE 6
    END AS `排序端口`,
    0 AS `排序客户`
FROM report_daily_all
WHERE channel = 'TT'
    AND (agent_company IN ('上海芦鸣网络科技有限公司', '上海圣达际网络科技有限公司', '上海洽尔网络科技有限公司', '嘉兴芦剧网络科技有限公司', '上海商策信息科技有限公司') OR agent_company IS NULL)
    AND (stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') OR stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'))
GROUP BY agent_company
HAVING ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 2) > 0

UNION ALL

-- 巨量千川 - 各端口客户明细
SELECT 
    '巨量千川' AS `类型`,
    CASE 
        WHEN agent_company = '上海芦鸣网络科技有限公司' THEN '芦鸣端口'
        WHEN agent_company IS NULL THEN '客户授权端口'
        WHEN agent_company = '上海洽尔网络科技有限公司' THEN '恰尔端口'
        WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN '芦剧端口'
        WHEN agent_company = '上海圣达际网络科技有限公司' THEN '圣达际端口'
        ELSE '其他端口'
    END AS `端口`,
    IFNULL(customer_of_company_name, company) AS `客户名称`,
    ROW_NUMBER() OVER (PARTITION BY agent_company ORDER BY SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) DESC) AS `序号`,
    NULL AS `月目标任务`,
    NULL AS `端口当月消耗合计`,
    ROUND(SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) / 10000, 2) AS `端口当日消耗合计`,
    ROUND(CASE WHEN SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) > 0 
        THEN (SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) - SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0))) / SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) * 100 
        ELSE 0 END, 2) AS `日环比`,
    ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 2) AS `当月累计消耗`,
    ROUND(CASE WHEN SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) > 0 
        AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
        AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
        THEN (SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) / (SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) * 100 
        ELSE 0 END, 2) AS `有消耗日均同比`,
    2 AS `排序组`,
    CASE 
        WHEN agent_company = '上海芦鸣网络科技有限公司' THEN 1
        WHEN agent_company IS NULL THEN 2
        WHEN agent_company = '上海洽尔网络科技有限公司' THEN 3
        WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN 4
        WHEN agent_company = '上海圣达际网络科技有限公司' THEN 5
        ELSE 6
    END AS `排序端口`,
    1 AS `排序客户`
FROM report_daily_all
WHERE channel = 'QC'
    AND (stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') OR stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'))
GROUP BY agent_company, IFNULL(customer_of_company_name, company)
HAVING ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 2) > 0

UNION ALL

-- 巨量千川 - 各端口合计行
SELECT 
    '巨量千川' AS `类型`,
    CASE 
        WHEN agent_company = '上海芦鸣网络科技有限公司' THEN '芦鸣端口'
        WHEN agent_company IS NULL THEN '客户授权端口'
        WHEN agent_company = '上海洽尔网络科技有限公司' THEN '恰尔端口'
        WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN '芦剧端口'
        WHEN agent_company = '上海圣达际网络科技有限公司' THEN '圣达际端口'
        ELSE '其他端口'
    END AS `端口`,
    '合计' AS `客户名称`,
    NULL AS `序号`,
    NULL AS `月目标任务`,
    NULL AS `端口当月消耗合计`,
    ROUND(SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) / 10000, 2) AS `端口当日消耗合计`,
    ROUND(CASE WHEN SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) > 0 
        THEN (SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d'), cost, 0)) - SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0))) / SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'), cost, 0)) * 100 
        ELSE 0 END, 2) AS `日环比`,
    ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 2) AS `当月累计消耗`,
    ROUND(CASE WHEN SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) > 0 
        AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
        AND COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END) > 0 
        THEN (SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) / (SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 THEN stat_date END)) * 100 
        ELSE 0 END, 2) AS `有消耗日均同比`,
    2 AS `排序组`,
    CASE 
        WHEN agent_company = '上海芦鸣网络科技有限公司' THEN 1
        WHEN agent_company IS NULL THEN 2
        WHEN agent_company = '上海洽尔网络科技有限公司' THEN 3
        WHEN agent_company = '嘉兴芦剧网络科技有限公司' THEN 4
        WHEN agent_company = '上海圣达际网络科技有限公司' THEN 5
        ELSE 6
    END AS `排序端口`,
    0 AS `排序客户`
FROM report_daily_all
WHERE channel = 'QC'
    AND (stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') OR stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'))
GROUP BY agent_company
HAVING ROUND(SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01'), cost, 0)) / 10000, 2) > 0

ORDER BY `排序组`, `排序端口`, `排序客户`, `端口当日消耗合计` DESC;