/**
 * 处置工单类型定义（对应 `docs/DESIGN_CONTRACT.md` §4.6 与 `/api/work-orders`）。
 */
import type { RiskLevel, RiskAlert, RepeatAlert } from './risk'

/** 工单状态机：created → assigned → in_progress → closed；created/assigned/in_progress → cancelled */
export type WorkOrderStatus =
    | 'created'
    | 'assigned'
    | 'in_progress'
    | 'closed'
    | 'cancelled'

/** 处置效果 */
export type WorkOrderEffectiveness = 'improved' | 'unchanged' | 'worse'

/** 现场复核记录 */
export interface WorkOrderReview {
    notes: string
    sample_points: number
    observed_count: number
    photos_before?: string[]
    reviewed_at?: string
    reviewer_name?: string
}

/** 工单实体 */
export interface WorkOrder {
    id: string
    alert_id: string
    plot_id: string
    pest_name: string
    risk_level: RiskLevel
    priority: number
    title?: string
    description?: string
    status: WorkOrderStatus
    assignee_id?: number | null
    assignee_name?: string | null
    assignee_role?: string | null
    created_by?: number | null
    created_at: string
    due_at?: string | null
    assigned_at?: string | null
    review_record?: WorkOrderReview | null
    photos_before?: string[]
    photos_after?: string[]
    closed_at?: string | null
    close_note?: string | null
    effectiveness?: WorkOrderEffectiveness | null
    cancel_reason?: string | null
    /** 后端详情接口可能内联的预警摘要 */
    alert?: RiskAlert | null
}

/** 工单统计（GET /work-orders/stats 归一化后） */
export interface WorkOrderStats {
    total: number
    closed: number
    completion_rate: number
    average_close_hours: number
    overdue: number
    effectiveness_distribution: Record<string, number>
    repeat_alerts: RepeatAlert[]
}

/** 工单列表查询参数 */
export interface WorkOrderQuery {
    status?: WorkOrderStatus | ''
    plot_id?: string
    mine?: boolean
}

/** 创建工单请求体 */
export interface CreateWorkOrderPayload {
    alert_id: string
    assignee_id?: number
    priority?: number
}

/** 现场复核请求体 */
export interface SubmitReviewPayload {
    notes: string
    sample_points: number
    observed_count: number
    photos_before?: string[]
}

/** 关闭工单请求体 */
export interface CloseWorkOrderPayload {
    close_note: string
    effectiveness: WorkOrderEffectiveness
}

/** 工单状态中文名 */
export const WORK_ORDER_STATUS_LABELS: Record<WorkOrderStatus, string> = {
    created: '待指派',
    assigned: '已指派',
    in_progress: '处置中',
    closed: '已关闭',
    cancelled: '已取消',
}

/** 工单状态对应的 antd Tag 颜色 */
export const WORK_ORDER_STATUS_COLORS: Record<WorkOrderStatus, string> = {
    created: 'default',
    assigned: 'blue',
    in_progress: 'orange',
    closed: 'green',
    cancelled: 'red',
}

/** 处置效果中文名 */
export const EFFECTIVENESS_LABELS: Record<string, string> = {
    improved: '明显改善',
    unchanged: '无明显变化',
    worse: '继续恶化',
}

/** 优先级中文名（1 最高） */
export const WORK_ORDER_PRIORITY_LABELS: Record<number, string> = {
    1: '特急',
    2: '紧急',
    3: '普通',
    4: '低',
}

/** 优先级标签颜色 */
export const WORK_ORDER_PRIORITY_COLORS: Record<number, string> = {
    1: 'red',
    2: 'orange',
    3: 'blue',
    4: 'default',
}
