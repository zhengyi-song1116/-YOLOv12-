/**
 * 虫情风险预警相关类型定义。
 *
 * 字段与 `docs/DESIGN_CONTRACT.md` §4.2 / §4.3 / §4.4 / §5 保持一致，
 * 后端若干可选字段（因子明细、区域汇总）在不同实现阶段可能存在命名差异，
 * 服务层会做归一化，组件只依赖本文件中的稳定结构。
 */
import type { KnowledgeSource } from './knowledge'

/** 四级风险等级：低风险 / 中风险 / 高风险 / 严重 */
export type RiskLevel = 'low' | 'medium' | 'high' | 'severe'

/** 风险等级中文名 */
export const RISK_LEVEL_LABELS: Record<RiskLevel, string> = {
    low: '低风险',
    medium: '中风险',
    high: '高风险',
    severe: '严重',
}

/** 风险等级对应的 antd Tag 颜色 */
export const RISK_LEVEL_COLORS: Record<RiskLevel, string> = {
    low: 'green',
    medium: 'gold',
    high: 'orange',
    severe: 'red',
}

/** 风险等级排序权重（越大越严重） */
export const RISK_LEVEL_ORDER: Record<RiskLevel, number> = {
    low: 0,
    medium: 1,
    high: 2,
    severe: 3,
}

/**
 * 根据风险分推算等级（后端未返回等级时的兜底展示）。
 * @param score 风险分（0-100）
 */
export const scoreToLevel = (score: number): RiskLevel => {
    if (score < 30) return 'low'
    if (score < 55) return 'medium'
    if (score < 85) return 'high'
    return 'severe'
}

/** 处置建议分支：标准 / 低置信度 / 知识库未收录 / 多害虫 / 数量激增 */
export type RiskBranch =
    | 'standard'
    | 'low_confidence'
    | 'kb_missing'
    | 'multi_pest'
    | 'sudden_rise'

/** 角色视图名称（user 角色在 role_view 中投影为 farmer） */
export type RoleViewName = 'farmer' | 'operator' | 'expert' | 'admin'

/** 处置建议卡的 6 个部分 */
export type AdviceSectionKey =
    | 'risk_judgment'
    | 'immediate_actions'
    | 'short_term_actions'
    | 'monitoring_plan'
    | 'escalation'
    | 'evidence_and_records'

/** 前端用户角色（与 User.role 对应） */
export type UserRole = 'user' | 'operator' | 'expert' | 'admin'

/** 单个害虫的评估输入 */
export interface RiskItemInput {
    pest_name: string
    count: number
    confidence: number
}

/** 近 7 天历史检测点 */
export interface HistoryPoint {
    date: string
    count: number
}

/** 风险因子明细（专家/管理员可见） */
export interface FactorBreakdown {
    pest_name?: string
    count?: number
    confidence?: number
    threshold?: number
    density_ratio?: number
    density_score?: number
    trend_rate?: number
    trend_score?: number
    stage_factor?: number
    stage_score?: number
    env_score?: number
    hazard_weight?: number
    hazard_score?: number
    raw_score?: number
    /** 后端字段：置信度系数 */
    confidence_factor?: number
    /** 后端字段：各因子加权得分 */
    contributions?: Record<string, number>
    /** 兼容字段：置信度系数（旧命名） */
    conf_factor?: number
    /** 兼容字段：最终风险分（部分接口可能平铺） */
    score?: number
    weights?: Record<string, number>
}

/** 复查计划 */
export interface MonitoringPlan {
    recheck_after_hours: number
    sample_points: number
    upgrade_if_count_above: number
}

/** 处置建议卡单个部分 */
export interface AdviceSection {
    title?: string
    items?: string[]
    summary?: string
    [key: string]: unknown
}

export type AdviceSections = Partial<Record<AdviceSectionKey, AdviceSection>>

/** 多害虫优先级条目 */
export interface PriorityItem {
    priority: number
    pest_name: string
    risk_level: RiskLevel
    risk_score: number
}

/** 6 部分处置建议卡（同时包含用户给定 JSON 字段） */
export interface RiskAdvice {
    detection_id?: string | null
    alert_id?: string | null
    plot_id?: string | null
    pest_name: string
    count?: number
    confidence?: number
    crop: string
    growth_stage: string
    risk_level: RiskLevel
    risk_level_label?: string
    risk_score: number
    risk_reasons: string[]
    immediate_actions: string[]
    short_term_actions: string[]
    monitoring_plan: MonitoringPlan
    escalation: string[]
    sources?: KnowledgeSource[]
    disclaimer?: string
    sections?: AdviceSections
    branch?: RiskBranch
    priority_list?: PriorityItem[]
    factor_breakdown?: FactorBreakdown
    trend_series?: HistoryPoint[]
    work_order_id?: string | null
    expert_notes?: string | null
    llm_status?: string
    llm_provider?: string
    llm?: {
        status?: string
        provider?: string
        error?: string | null
        expert_notes?: string
    }
    /** evidence_and_records 中的现场照片与反馈（后端平铺时也可直接读取） */
    photos_before?: string[]
    photos_after?: string[]
    feedback?: string | Record<string, unknown> | null
}

/** 角色投影视图 */
export interface FieldTasks {
    recheck_plot?: string
    sample_points?: number
    photo_requirements?: string[] | string
    [key: string]: unknown
}

export interface RoleView {
    role: RoleViewName
    detail_level: 'brief' | 'standard' | 'full' | string
    sections?: AdviceSections
    visible_sections?: AdviceSectionKey[]
    factor_breakdown?: FactorBreakdown
    trend_series?: HistoryPoint[]
    sources?: KnowledgeSource[]
    field_tasks?: FieldTasks
    admin_notes?: string[] | Record<string, unknown>
}

/** POST /risk/assess 请求体 */
export interface RiskAssessRequest {
    detection_id?: string
    plot_id: string
    crop: string
    growth_stage: string
    items: RiskItemInput[]
    history?: HistoryPoint[]
    temperature?: number
    humidity?: number
}

/** POST /risk/assess 响应 */
export interface RiskAssessResponse {
    alert_id: string
    advice: RiskAdvice
    role_view?: RoleView
}

/** 预警列表条目 */
export interface RiskAlert {
    id: string
    plot_id: string
    crop: string
    growth_stage: string
    pest_name: string
    risk_level: RiskLevel
    risk_score: number
    branch?: RiskBranch
    status?: string
    created_by?: number | null
    created_at: string
    advice?: RiskAdvice
}

/** 重复预警提示（同地块 + 同害虫 7 天内 >= 2 次） */
export interface RepeatAlert {
    plot_id: string
    pest_name: string
    count: number
}

/** 区域看板中的单个地块汇总 */
export interface RegionPlotSummary {
    plot_id: string
    alert_count: number
    risk_level?: RiskLevel
    max_score?: number
    top_pest?: string
    high_risk_count?: number
}

/** 区域工单汇总 */
export interface RegionWorkOrderSummary {
    total: number
    closed: number
    completion_rate: number
    average_close_hours: number
    overdue: number
    effectiveness_distribution: Record<string, number>
}

/** GET /risk/region-summary 归一化后的结构 */
export interface RegionSummary {
    days: number
    total_alerts: number
    level_distribution: Record<RiskLevel, number>
    plots: RegionPlotSummary[]
    work_orders: RegionWorkOrderSummary
    repeat_alerts: RepeatAlert[]
    resource_suggestions: string[]
    generated_at?: string
}
