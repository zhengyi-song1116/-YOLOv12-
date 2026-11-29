/**
 * 虫情知识库类型定义（对应 `backend/data/pest_knowledge.json` 与
 * `/api/knowledge/pests` 接口）。
 */

/** 知识来源引用（处置建议卡 sources 与知识库条目共用） */
export interface KnowledgeSource {
    type: string
    title: string
    url?: string
}

/** 高发条件 */
export interface KnowledgeHighIncidence {
    description?: string
    temp?: [number, number]
    humidity?: [number, number]
    season?: string
}

/** 知识库中的监测参数 */
export interface KnowledgeMonitoring {
    recheck_after_hours: number
    sample_points: number
    upgrade_if_count_above: number
}

/** 知识库推荐处置措施 */
export interface KnowledgeMeasures {
    immediate: string[]
    short_term: string[]
    escalation: string[]
    monitoring?: KnowledgeMonitoring
}

/** 单条知识库条目 */
export interface KnowledgeEntry {
    id: string
    name: string
    display_name?: string
    aliases?: string[]
    crops?: string[]
    hazard_weight?: number
    symptoms?: string
    high_incidence?: KnowledgeHighIncidence
    risk_thresholds?: Record<string, number>
    stage_risk?: Record<string, number>
    measures?: KnowledgeMeasures
    /** 后端详情接口平铺的监测参数（与 measures.monitoring 等价） */
    monitoring?: KnowledgeMonitoring
    cautions?: string[]
    sources?: KnowledgeSource[]
    /** 后端列表接口可能返回的模型标签 */
    model_labels?: string[]
    /** 后端列表接口可能返回的阈值摘要 */
    threshold_summary?: string | Record<string, number>
}

/** 知识库列表查询参数 */
export interface KnowledgeQuery {
    crop?: string
    q?: string
}

/** 知识库列表响应（归一化后） */
export interface KnowledgeListResult {
    items: KnowledgeEntry[]
    total: number
    version?: string
    updated_at?: string
}
