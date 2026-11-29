/**
 * 处置工单服务。
 *
 * 对应后端 `/api/work-orders` 系列接口；列表/详情/统计响应做归一化，
 * 兼容 `{items:[...]}`、`{order:{...}}`、`{data:{...}}` 等包装。
 */
import api from './api'
import type {
    CloseWorkOrderPayload,
    CreateWorkOrderPayload,
    SubmitReviewPayload,
    WorkOrder,
    WorkOrderEffectiveness,
    WorkOrderQuery,
    WorkOrderReview,
    WorkOrderStats,
    WorkOrderStatus,
} from '../types/workOrder'
import type { RepeatAlert, RiskLevel } from '../types/risk'

type JsonObject = Record<string, unknown>

const isObject = (value: unknown): value is JsonObject =>
    typeof value === 'object' && value !== null && !Array.isArray(value)

const pick = (source: JsonObject, keys: string[]): unknown => {
    for (const key of keys) {
        if (source[key] !== undefined && source[key] !== null) return source[key]
    }
    return undefined
}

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

const toNullableString = (value: unknown): string | null =>
    typeof value === 'string' && value.trim() !== '' ? value : null

const toNumberOrNull = (value: unknown): number | null => {
    if (value === null || value === undefined || value === '') return null
    const parsed = toNumber(value, Number.NaN)
    return Number.isFinite(parsed) ? parsed : null
}

const toStringArray = (value: unknown): string[] =>
    Array.isArray(value)
        ? value
              .map((item) => (typeof item === 'string' ? item : ''))
              .filter((item) => item !== '')
        : []

const STATUSES: WorkOrderStatus[] = [
    'created',
    'assigned',
    'in_progress',
    'closed',
    'cancelled',
]

const normalizeStatus = (value: unknown): WorkOrderStatus => {
    const text = String(value ?? '')
    return STATUSES.includes(text as WorkOrderStatus)
        ? (text as WorkOrderStatus)
        : 'created'
}

const normalizeLevel = (value: unknown): RiskLevel => {
    const text = String(value ?? '').toLowerCase()
    if (['severe', '严重', 'critical'].includes(text)) return 'severe'
    if (['high', '高风险', '高'].includes(text)) return 'high'
    if (['medium', '中风险', '中'].includes(text)) return 'medium'
    return 'low'
}

const normalizeEffectiveness = (
    value: unknown
): WorkOrderEffectiveness | null => {
    const text = String(value ?? '')
    return ['improved', 'unchanged', 'worse'].includes(text)
        ? (text as WorkOrderEffectiveness)
        : null
}

/** 归一化复核记录 */
const normalizeReview = (value: unknown): WorkOrderReview | null => {
    if (typeof value === 'string') {
        return value.trim() === ''
            ? null
            : { notes: value, sample_points: 0, observed_count: 0 }
    }
    if (!isObject(value)) return null
    return {
        notes: toStringValue(pick(value, ['notes', 'note']), ''),
        sample_points: toNumber(pick(value, ['sample_points', 'samplePoints'])),
        observed_count: toNumber(
            pick(value, ['observed_count', 'observedCount'])
        ),
        photos_before: toStringArray(
            pick(value, ['photos_before', 'photosBefore'])
        ),
        reviewed_at: toNullableString(
            pick(value, ['reviewed_at', 'created_at', 'time'])
        ) ?? undefined,
        reviewer_name:
            toNullableString(
                pick(value, ['reviewer_name', 'reviewer', 'operator_name'])
            ) ?? undefined,
    }
}

/** 归一化单个工单 */
const normalizeWorkOrder = (raw: unknown): WorkOrder => {
    const item = isObject(raw) ? raw : {}
    const reviewRecord = pick(item, ['review_record', 'review'])
    const alert = pick(item, ['alert', 'alert_summary'])
    return {
        id: String(pick(item, ['id', 'work_order_id']) ?? ''),
        alert_id: String(pick(item, ['alert_id', 'alertId']) ?? ''),
        plot_id: String(pick(item, ['plot_id', 'plot']) ?? '未知地块'),
        pest_name: String(pick(item, ['pest_name', 'pest']) ?? '未知害虫'),
        risk_level: normalizeLevel(pick(item, ['risk_level', 'level'])),
        priority: toNumber(pick(item, ['priority']), 1),
        title: toNullableString(item.title) ?? undefined,
        description: toNullableString(item.description) ?? undefined,
        status: normalizeStatus(item.status),
        assignee_id: toNumberOrNull(pick(item, ['assignee_id'])),
        assignee_name: toNullableString(
            pick(item, ['assignee_name', 'assignee'])
        ),
        assignee_role: toNullableString(pick(item, ['assignee_role'])),
        created_by: toNumberOrNull(pick(item, ['created_by'])),
        created_at: toStringValue(item.created_at, ''),
        due_at: toNullableString(item.due_at),
        assigned_at: toNullableString(item.assigned_at),
        review_record: normalizeReview(reviewRecord),
        photos_before: toStringArray(
            pick(item, ['photos_before', 'before_photos'])
        ),
        photos_after: toStringArray(
            pick(item, ['photos_after', 'after_photos'])
        ),
        closed_at: toNullableString(item.closed_at),
        close_note: toNullableString(item.close_note),
        effectiveness: normalizeEffectiveness(item.effectiveness),
        cancel_reason: toNullableString(item.cancel_reason),
        alert: isObject(alert) ? (alert as unknown as WorkOrder['alert']) : null,
    }
}

/** 归一化工单列表响应 */
const normalizeWorkOrders = (payload: unknown): WorkOrder[] => {
    if (Array.isArray(payload)) return payload.map(normalizeWorkOrder)
    if (isObject(payload)) {
        const items = pick(payload, ['items', 'orders', 'data', 'results'])
        if (Array.isArray(items)) return items.map(normalizeWorkOrder)
        const wrapped = pick(payload, ['data'])
        if (isObject(wrapped)) return normalizeWorkOrders(wrapped)
    }
    return []
}

/** 归一化重复预警 */
const normalizeRepeatAlerts = (value: unknown): RepeatAlert[] => {
    if (!Array.isArray(value)) return []
    return value.filter(isObject).map((item) => ({
        plot_id: toStringValue(pick(item, ['plot_id', 'plot']), '未知地块'),
        pest_name: toStringValue(pick(item, ['pest_name', 'pest']), '未知害虫'),
        count: toNumber(pick(item, ['count', 'times']), 1),
    }))
}

/** 归一化工单统计响应 */
const normalizeStats = (payload: unknown): WorkOrderStats => {
    const root = isObject(payload) ? payload : {}
    const nested = pick(root, ['stats', 'data', 'summary'])
    const source = isObject(nested) ? { ...root, ...nested } : root
    const effectiveness = pick(source, [
        'effectiveness_distribution',
        'effectiveness',
        'effect_distribution',
        'effects',
    ])
    return {
        total: toNumber(pick(source, ['total', 'total_count'])),
        closed: toNumber(pick(source, ['closed', 'closed_count'])),
        completion_rate: toNumber(
            pick(source, [
                'completion_rate',
                'completion_rate_percent',
                'close_rate',
            ])
        ),
        average_close_hours: toNumber(
            pick(source, [
                'average_close_hours',
                'avg_close_hours',
                'avg_close_time_hours',
            ])
        ),
        overdue: toNumber(
            pick(source, ['overdue', 'overdue_count', 'overdue_total'])
        ),
        effectiveness_distribution: isObject(effectiveness)
            ? Object.fromEntries(
                  Object.entries(effectiveness).map(([key, value]) => [
                      key,
                      toNumber(value),
                  ])
              )
            : {},
        repeat_alerts: normalizeRepeatAlerts(
            pick(source, [
                'repeated_alerts',
                'repeat_alerts',
                'repeats',
                'duplicate_alerts',
            ])
        ),
    }
}

/** 归一化照片上传响应 */
const normalizeUploadedUrls = (payload: unknown): string[] => {
    if (Array.isArray(payload)) return toStringArray(payload)
    if (isObject(payload)) {
        const urls = pick(payload, ['urls', 'photos', 'files', 'items', 'data'])
        return toStringArray(urls)
    }
    return []
}

/**
 * 查询工单列表。
 * @param query 状态 / 地块 / 只看我的
 */
export const listWorkOrders = async (
    query: WorkOrderQuery = {}
): Promise<WorkOrder[]> => {
    const params: Record<string, string> = {}
    if (query.status) params.status = query.status
    if (query.plot_id && query.plot_id.trim() !== '') {
        params.plot_id = query.plot_id.trim()
    }
    if (query.mine) params.mine = 'true'
    const { data } = await api.get('/work-orders', { params })
    return normalizeWorkOrders(data)
}

/**
 * 查询工单详情。
 * @param id 工单 ID
 */
export const getWorkOrder = async (id: string): Promise<WorkOrder | null> => {
    const { data } = await api.get(`/work-orders/${id}`)
    const wrapped = isObject(data) ? pick(data, ['order', 'data']) : null
    return normalizeWorkOrder(isObject(wrapped) ? wrapped : data)
}

/**
 * 由预警创建工单。
 * @param payload 预警 ID 与可选被指派人/优先级
 */
export const createWorkOrder = async (
    payload: CreateWorkOrderPayload
): Promise<WorkOrder> => {
    const { data } = await api.post('/work-orders', payload)
    return normalizeWorkOrder(data)
}

/**
 * 指派工单。
 * @param id 工单 ID
 * @param assigneeId 被指派人用户 ID
 */
export const assignWorkOrder = async (
    id: string,
    assigneeId: number
): Promise<WorkOrder> => {
    const { data } = await api.patch(`/work-orders/${id}/assign`, {
        assignee_id: assigneeId,
    })
    return normalizeWorkOrder(data)
}

/**
 * 提交现场复核记录。
 * @param id 工单 ID
 * @param payload 复核记录
 */
export const submitReview = async (
    id: string,
    payload: SubmitReviewPayload
): Promise<WorkOrder> => {
    const { data } = await api.post(`/work-orders/${id}/review`, payload)
    return normalizeWorkOrder(data)
}

/**
 * 上传处置后照片。
 * @param id 工单 ID
 * @param files 图片文件（jpg/png/webp，<=5MB）
 */
export const uploadPhotos = async (
    id: string,
    files: File[]
): Promise<string[]> => {
    const formData = new FormData()
    files.forEach((file) => formData.append('files', file))
    const { data } = await api.post(`/work-orders/${id}/photos`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
    })
    return normalizeUploadedUrls(data)
}

/**
 * 关闭工单。
 * @param id 工单 ID
 * @param payload 处理说明与效果
 */
export const closeWorkOrder = async (
    id: string,
    payload: CloseWorkOrderPayload
): Promise<WorkOrder> => {
    const { data } = await api.post(`/work-orders/${id}/close`, payload)
    return normalizeWorkOrder(data)
}

/**
 * 取消工单（仅管理员）。
 * @param id 工单 ID
 * @param reason 取消原因
 */
export const cancelWorkOrder = async (
    id: string,
    reason: string
): Promise<WorkOrder> => {
    const { data } = await api.post(`/work-orders/${id}/cancel`, { reason })
    return normalizeWorkOrder(data)
}

/**
 * 查询工单统计（完成率、平均关闭时长、效果分布、逾期、重复预警）。
 */
export const getWorkOrderStats = async (): Promise<WorkOrderStats> => {
    const { data } = await api.get('/work-orders/stats')
    return normalizeStats(data)
}
