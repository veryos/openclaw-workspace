-- 巨量引擎 合计目标查询
-- 数据来源: chengdu.report_daily_all
-- 渠道: TT (巨量引擎)
-- 月目标任务: 20000 万元

SELECT
    20000 AS "月目标任务（万元）",
    ROUND(t.current_month_cost / 10000, 3) AS "端口当月合计（万元）",
    ROUND(t.current_month_cost / 200000000 * 100, 2) AS "任务进度（%）",
    ROUND((200000000 - t.current_month_cost) / t.remaining_days / 10000, 3) AS "日均剩余（万元）",
    ROUND(((200000000 - t.current_month_cost) / t.remaining_days - t.current_month_cost / t.elapsed_days) / 10000, 3) AS "日均GAP（万元）",
    ROUND(t.yesterday_cost / 10000, 3) AS "端口当日合计（万元）",
    ROUND(CASE WHEN t.day_before_yesterday_cost > 0 THEN (t.yesterday_cost - t.day_before_yesterday_cost) / t.day_before_yesterday_cost * 100 ELSE 0 END, 2) AS "当日端口环比（%）",
    ROUND(CASE WHEN t.last_month_cost > 0 AND t.last_month_active_days > 0 AND t.current_month_active_days > 0 THEN (t.current_month_cost / t.current_month_active_days) / (t.last_month_cost / t.last_month_active_days) * 100 ELSE 0 END, 2) AS "有消耗日均同比（%）"
FROM (
    SELECT
        SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 DAY), '%Y-%m-%d') AND agent_company != '上海商策信息科技有限公司', cost, 0)) AS yesterday_cost,
        SUM(IF(stat_date = DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d') AND agent_company != '上海商策信息科技有限公司', cost, 0)) AS day_before_yesterday_cost,
        SUM(IF(stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND agent_company != '上海商策信息科技有限公司', cost, 0)) AS current_month_cost,
        COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 AND agent_company != '上海商策信息科技有限公司' THEN stat_date END) AS current_month_active_days,
        SUM(IF(stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND agent_company != '上海商策信息科技有限公司', cost, 0)) AS last_month_cost,
        COUNT(DISTINCT CASE WHEN stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') AND stat_date < DATE_FORMAT(CURDATE(), '%Y-%m-01') AND cost > 0 AND agent_company != '上海商策信息科技有限公司' THEN stat_date END) AS last_month_active_days,
        DATEDIFF(CURDATE(), DATE_FORMAT(CURDATE(), '%Y-%m-01')) + 1 AS elapsed_days,
        DATEDIFF(DATE_FORMAT(DATE_ADD(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01'), CURDATE()) AS remaining_days
    FROM report_daily_all
    WHERE channel = 'TT'
        AND (stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 1 MONTH), '%Y-%m-01') OR stat_date >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 2 DAY), '%Y-%m-%d'))
        AND (agent_company IN ('上海芦鸣网络科技有限公司', '上海圣达际网络科技有限公司', '上海洽尔网络科技有限公司', '嘉兴芦剧网络科技有限公司', '上海商策信息科技有限公司') OR agent_company IS NULL)
) t;