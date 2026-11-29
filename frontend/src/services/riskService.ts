/**
 * 虫情风险预警服务。
 *
 * 对应后端 `/api/risk/*` 接口；对可选字段做归一化，保证后端在
 * “区域汇总/预警列表”字段命名上的差异不会直接导致页面崩溃。
 */
import api from './api'
import type {
    RegionPlotSummary,
    RegionSummary,
    RepeatAlert,
    RiskAlert,
    RiskAssessRequest,
    RiskAssessResponse,
    RiskLevel,
    RoleView,
} from '../types/risk'

/** 通用 JSON 对象 */
type JsonObject = Record<string, unknown>

const isObject = (value: unknown): value is JsonObject =>
    typeof value === 'object' && value !== null && !Array.isArray(value)

const toNumber = (value: unknown, fallback = 0): number => {
    if (typeof value === 'number' && Number.isFinite(value)) return value
    if (typeof value === 'string' && value.trim() !== '') {
        const parsed = Number(value)
        if (Number.isFinite(parsed)) return parsed
    }
    return fallback
}

const toStringValue = (value: unknown, fallback = ''): string =>
    typeof value === 'string' && value.trim() !== '' ? value : fallback

const pick = (source: JsonObject, keys: string[]): unknown => {
    for (const key of keys) {
        if (source[key] !== undefined && source[key] !== null) return source[key]
    }
    return undefined
}

const asArray = (value: unknown): unknown[] =>
    Array.isArray(value) ? value : []

const LEVEL_KEYS: Record<RiskLevel, string[]> = {
    low: ['low', '低风险', '低'],
    medium: ['medium', '中风险', '中'],
    high: ['high', '高风险', '高'],
    severe: ['severe', '严重', 'critical'],
}

const normalizeLevel = (value: unknown): RiskLevel => {
    const text = String(value ?? '').toLowerCase()
    if (['severe', '严重', 'critical'].includes(text)) return 'severe'
    if (['high', '高风险', '高'].includes(text)) return 'high'
    if (['medium', '中风险', '中'].includes(text)) return 'medium'
    return 'low'
}

const normalizeLevelDistribution = (
    value: unknown
): Record<RiskLevel, number> => {
    const result: Record<RiskLevel, number> = {
        low: 0,
        medium: 0,
        high: 0,
        severe: 0,
    }
    if (Array.isArray(value)) {
        value.forEach((item) => {
            if (!isObject(item)) return
            const level = normalizeLevel(
                pick(item, ['level', 'risk_level', 'name'])
            )
            result[level] += toNumber(pick(item, ['count', 'value', 'total']))
        })
        return result
    }
    if (!isObject(value)) return result
    ;(Object.keys(LEVEL_KEYS) as RiskLevel[]).forEach((level) => {
        LEVEL_KEYS[level].forEach((key) => {
            if (value[key] !== undefined) {
                result[level] += toNumber(value[key])
            }
        })
    })
    return result
}

const normalizePlots = (value: unknown): RegionPlotSummary[] =>
    asArray(value)
        .filter(isObject)
        .map((item) => {
            const highCount = toNumber(
                pick(item, ['high_risk_count', 'high_count'])
            )
            const alertCount = toNumber(
                pick(item, ['alert_count', 'count', 'total', 'alerts'])
            )
            const levelValue = pick(item, [
                'risk_level',
                'level',
                'max_level',
            ])
            const scoreValue = pick(item, [
                'max_score',
                'score',
                'risk_score',
            ])
            return {
                plot_id: toStringValue(
                    pick(item, ['plot_id', 'plot', 'name', 'id']),
                    '未知地块'
                ),
                alert_count: alertCount,
                risk_level:
                    typeof levelValue === 'string'
                        ? normalizeLevel(levelValue)
                        : undefined,
                max_score:
                    scoreValue === undefined
                        ? undefined
                        : toNumber(scoreValue),
                top_pest: toStringValue(
                    pick(item, ['top_pest', 'pest_name', 'main_pest'])
                ),
                high_risk_count: highCount,
            }
        })

const normalizeRepeatAlerts = (value: unknown): RepeatAlert[] =>
    asArray(value)
        .filter(isObject)
        .map((item) => ({
            plot_id: toStringValue(pick(item, ['plot_id', 'plot']), '未知地块'),
            pest_name: toStringValue(
                pick(item, ['pest_name', 'pest']),
                '未知害虫'
            ),
            count: toNumber(pick(item, ['count', 'times', 'alert_count']), 1),
        }))

const describeSuggestion = (value: unknown): string => {
    if (typeof value === 'string') return value
    if (!isObject(value)) return String(value ?? '')
    const text = pick(value, [
        'suggestion',
        'text',
        'description',
        'message',
        'title',
    ])
    if (typeof text === 'string' && text.trim() !== '') return text
    const parts = Object.entries(value)
        .filter(([, item]) => item !== null && item !== undefined)
        .map(([key, item]) =>
            isObject(item) || Array.isArray(item)
                ? `${key}: ${JSON.stringify(item)}`
                : `${key}: ${String(item)}`
        )
    return parts.join('；')
}

const normalizeSuggestions = (value: unknown): string[] => {
    if (typeof value === 'string') return value.trim() === '' ? [] : [value]
    return asArray(value).map(describeSuggestion).filter((item) => item !== '')
}

/**
 * 归一化区域风险汇总响应。
 * 兼容 `{...}`、`{summary: {...}}`、`{data: {...}}` 三种包装形式。
 */
const normalizeRegionSummary = (payload: unknown, days: number): RegionSummary => {
    let root: JsonObject = isObject(payload) ? payload : {}
    const wrapped = pick(root, ['summary', 'data', 'result'])
    if (isObject(wrapped)) {
        root = { ...root, ...wrapped }
    }

    const workOrderSource = pick(root, [
        'work_orders',
        'work_order_stats',
        'workorder_stats',
        'work_order',
        'stats',
    ])
    const workOrders = isObject(workOrderSource) ? workOrderSource : {}
    const effectivenessSource = pick(workOrders, [
        'effectiveness_distribution',
        'effectiveness',
        'effect_distribution',
    ])

    const levelDistribution = normalizeLevelDistribution(
        pick(root, [
            'level_distribution',
            'risk_levels',
            'levels',
            'level_counts',
        ])
    )
    const totalAlerts = toNumber(
        pick(root, ['total_alerts', 'alert_count', 'total']),
        Object.values(levelDistribution).reduce((sum, item) => sum + item, 0)
    )
    const suggestions = normalizeSuggestions(
        pick(root, [
            'resource_suggestions',
            'resource_scheduling',
            'suggestions',
        ])
    )

    return {
        days: toNumber(pick(root, ['days']), days),
        total_alerts: totalAlerts,
        level_distribution: levelDistribution,
        plots: normalizePlots(
            pick(root, [
                'plot_ranking',
                'plots',
                'plot_summaries',
                'regions',
                'plots_summary',
            ])
        ),
        work_orders: {
            total: toNumber(pick(workOrders, ['total', 'total_count'])),
            closed: toNumber(pick(workOrders, ['closed', 'closed_count'])),
            completion_rate: toNumber(
                pick(workOrders, [
                    'completion_rate',
                    'completion_rate_percent',
                    'close_rate',
                ])
            ),
            average_close_hours: toNumber(
                pick(workOrders, [
                    'average_close_hours',
                    'avg_close_hours',
                    'avg_close_time_hours',
                ])
            ),
            overdue: toNumber(
                pick(workOrders, ['overdue', 'overdue_count', 'overdue_total'])
            ),
            effectiveness_distribution: isObject(effectivenessSource)
                ? Object.fromEntries(
                      Object.entries(effectivenessSource).map(([key, value]) => [
                          key,
                          toNumber(value),
                      ])
                  )
                : {},
        },
        repeat_alerts: normalizeRepeatAlerts(
            pick(root, [
                'repeated_alerts',
                'repeat_alerts',
                'repeats',
                'duplicate_alerts',
            ])
        ),
        resource_suggestions: suggestions,
        generated_at: toStringValue(pick(root, ['generated_at', 'created_at'])),
    }
}

/** 归一化预警列表响应 */
const normalizeAlerts = (payload: unknown): RiskAlert[] => {
    if (Array.isArray(payload)) return payload as RiskAlert[]
    if (isObject(payload)) {
        const items = pick(payload, ['items', 'alerts', 'data', 'results'])
        if (Array.isArray(items)) return items as RiskAlert[]
    }
    return []
}

/**
 * 发起风险评估并持久化预警。
 * @param payload 评估输入
 */
export const assessRisk = async (
    payload: RiskAssessRequest
): Promise<RiskAssessResponse> => {
    const { data } = await api.post<RiskAssessResponse>('/risk/assess', payload)
    return data
}

/**
 * 查询预警列表。
 * @param params 过滤条件（等级 / 地块 / 状态 / 数量上限）
 */
export const listAlerts = async (params?: {
    level?: RiskLevel | ''
    plot_id?: string
    status?: string
    limit?: number
}): Promise<RiskAlert[]> => {
    const query: Record<string, string | number> = {}
    if (params?.level) query.level = params.level
    if (params?.plot_id) query.plot_id = params.plot_id
    if (params?.status) query.status = params.status
    query.limit = params?.limit ?? 50
    const { data } = await api.get('/risk/alerts', { params: query })
    return normalizeAlerts(data)
}

/**
 * 查询单条预警详情（含角色投影视图）。
 * @param alertId 预警 ID
 */
export const getAlertDetail = async (
    alertId: string
): Promise<{ alert: RiskAlert | null; role_view: RoleView | null }> => {
    const { data } = await api.get(`/risk/alerts/${alertId}`)
    if (isObject(data)) {
        const alert = pick(data, ['alert', 'data'])
        return {
            alert: isObject(alert) ? (alert as unknown as RiskAlert) : (data as unknown as RiskAlert),
            role_view: (pick(data, ['role_view', 'roleView']) as RoleView) ?? null,
        }
    }
    return { alert: null, role_view: null }
}

/**
 * 查询区域风险汇总（管理员/操作员）。
 * @param days 统计天数，默认 7
 */
export const getRegionSummary = async (days = 7): Promise<RegionSummary> => {
    const { data } = await api.get('/risk/region-summary', { params: { days } })
    return normalizeRegionSummary(data, days)
}
