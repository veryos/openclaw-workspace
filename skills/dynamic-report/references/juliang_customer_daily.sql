-- 竞价_巨量广告_巨量千川_客户消耗日报
-- 数据来源: chengdu.report_daily_all (竞价数据)
-- 巨量广告: channel = 'TT' | 巨量千川: channel = 'QC'
-- 日期: 昨日(动态)

SELECT 
    CASE 
        WHEN agent_company LIKE '%芦鸣%' THEN '芦鸣端口'
        WHEN agent_company LIKE '%恰尔%' THEN '恰尔端口'
        WHEN agent_company LIKE '%芦剧%' THEN '芦剧端口'
        WHEN agent_company LIKE '%圣达际%' THEN '圣达际端口'
        ELSE '其他端口'
    END AS `端口`,
    customer_of_company_name AS `客户名称`,

    -- 昨日消耗
    SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY) THEN cost ELSE 0 END) / 1000000 AS `昨日消耗(万元)`,

    -- 日环比 = (昨日 - 前日) / 前日
    CASE 
        WHEN SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY) THEN cost ELSE 0 END) = 0 THEN NULL
        ELSE ROUND(
            (SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY) THEN cost ELSE 0 END) - 
             SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY) THEN cost ELSE 0 END)) * 100.0 / 
            SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 2 DAY) THEN cost ELSE 0 END), 2
        )
    END AS `日环比(%)`,

    -- 当月累计消耗 (本月1日-昨日)
    SUM(CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') 
              AND stat_date < CURDATE() 
         THEN cost ELSE 0 END) / 1000000 AS `当月累计消耗(万元)`,

    -- 同比: 昨日 vs 去年昨日
    CASE 
        WHEN SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 1 YEAR) THEN cost ELSE 0 END) = 0 THEN NULL
        ELSE ROUND(
            SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY) THEN cost ELSE 0 END) * 100.0 / 
            SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 1 YEAR) THEN cost ELSE 0 END), 2
        )
    END AS `有消耗日均同比(%)`

FROM chengdu.report_daily_all
WHERE stat_date IN (
    DATE_SUB(CURDATE(), INTERVAL 1 DAY),      -- 昨日
    DATE_SUB(CURDATE(), INTERVAL 2 DAY),      -- 前日
    DATE_SUB(CURDATE(), INTERVAL 1 YEAR)      -- 去年昨日(同比)
)
  AND stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01')  -- 当月数据
  AND channel IN ('TT', 'QC')  -- TT=巨量广告, QC=巨量千川

GROUP BY 
    CASE 
        WHEN agent_company LIKE '%芦鸣%' THEN '芦鸣端口'
        WHEN agent_company LIKE '%恰尔%' THEN '恰尔端口'
        WHEN agent_company LIKE '%芦剧%' THEN '芦剧端口'
        WHEN agent_company LIKE '%圣达际%' THEN '圣达际端口'
        ELSE '其他端口'
    END,
    customer_of_company_name

HAVING SUM(CASE WHEN stat_date = DATE_SUB(CURDATE(), INTERVAL 1 DAY) THEN cost ELSE 0 END) > 0

ORDER BY `端口`, `昨日消耗(万元)` DESC;