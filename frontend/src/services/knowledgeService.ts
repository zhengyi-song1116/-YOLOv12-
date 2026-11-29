/**
 * 虫情知识库服务。
 *
 * 对应后端 `/api/knowledge/pests` 与 `/api/knowledge/pests/{id_or_name}`，
 * 列表响应兼容纯数组与 `{items,total}` / `{pests:[...]}` 两种包装。
 */
import api from './api'
import type {
    KnowledgeEntry,
    KnowledgeListResult,
    KnowledgeQuery,
} from '../types/knowledge'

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

const splitPests = (payload: unknown): { pests: unknown[]; root: JsonObject } => {
    if (Array.isArray(payload)) return { pests: payload, root: {} }
    if (isObject(payload)) {
        const direct = pick(payload, ['items', 'pests', 'data', 'results'])
        if (Array.isArray(direct)) {
            const nested = pick(payload, ['data'])
            return {
                pests: direct,
                root: isObject(nested) ? { ...payload, ...nested } : payload,
            }
        }
        const wrapped = pick(payload, ['data'])
        if (isObject(wrapped)) return splitPests(wrapped)
    }
    return { pests: [], root: {} }
}

/** 归一化单条知识库条目，缺失字段给出安全默认值 */
const normalizeEntry = (raw: unknown): KnowledgeEntry => {
    const item = isObject(raw) ? raw : {}
    const name = String(pick(item, ['name', 'display_name']) ?? '未命名害虫')
    const riskThresholds = pick(item, ['risk_thresholds', 'thresholds'])
    const measures = pick(item, ['measures', 'actions'])
    return {
        id: String(pick(item, ['id', 'key', 'name']) ?? name),
        name,
        display_name:
            typeof item.display_name === 'string'
                ? item.display_name
                : name,
        aliases: Array.isArray(item.aliases)
            ? item.aliases.map((alias) => String(alias))
            : [],
        crops: Array.isArray(item.crops)
            ? item.crops.map((crop) => String(crop))
            : [],
        hazard_weight: toNumber(pick(item, ['hazard_weight']), 1),
        symptoms: typeof item.symptoms === 'string' ? item.symptoms : '',
        high_incidence: isObject(item.high_incidence)
            ? (item.high_incidence as KnowledgeEntry['high_incidence'])
            : undefined,
        risk_thresholds: isObject(riskThresholds)
            ? Object.fromEntries(
                  Object.entries(riskThresholds).map(([key, value]) => [
                      key,
                      toNumber(value),
                  ])
              )
            : undefined,
        stage_risk: isObject(item.stage_risk)
            ? Object.fromEntries(
                  Object.entries(item.stage_risk).map(([key, value]) => [
                      key,
                      toNumber(value),
                  ])
              )
            : undefined,
        measures: isObject(measures)
            ? (measures as unknown as KnowledgeEntry['measures'])
            : undefined,
        monitoring: isObject(item.monitoring)
            ? (item.monitoring as unknown as KnowledgeEntry['monitoring'])
            : undefined,
        model_labels: Array.isArray(item.model_labels)
            ? item.model_labels.map((label) => String(label))
            : [],
        cautions: Array.isArray(item.cautions)
            ? item.cautions.map((caution) => String(caution))
            : [],
        sources: Array.isArray(item.sources)
            ? (item.sources as KnowledgeEntry['sources'])
            : [],
        threshold_summary: pick(item, [
            'threshold_summary',
            'thresholds_summary',
            'thresholds',
        ]) as KnowledgeEntry['threshold_summary'],
    }
}

/**
 * 查询知识库害虫列表。
 * @param query 作物过滤与关键词搜索
 */
export const listKnowledge = async (
    query: KnowledgeQuery = {}
): Promise<KnowledgeListResult> => {
    const params: Record<string, string> = {}
    if (query.crop && query.crop.trim() !== '') params.crop = query.crop.trim()
    if (query.q && query.q.trim() !== '') params.q = query.q.trim()
    const { data } = await api.get('/knowledge/pests', { params })
    const { pests, root } = splitPests(data)
    return {
        items: pests.map(normalizeEntry),
        total:
            root.total !== undefined
                ? toNumber(root.total, pests.length)
                : pests.length,
        version: typeof root.version === 'string' ? root.version : undefined,
        updated_at:
            typeof root.updated_at === 'string' ? root.updated_at : undefined,
    }
}

/**
 * 查询单条知识库详情。
 * @param idOrName 知识库 ID、中文名或英文别名
 */
export const getKnowledgeEntry = async (
    idOrName: string
): Promise<KnowledgeEntry> => {
    const { data } = await api.get(
        `/knowledge/pests/${encodeURIComponent(idOrName)}`
    )
    const wrapped = isObject(data) ? pick(data, ['data', 'pest', 'item']) : null
    return normalizeEntry(isObject(wrapped) ? wrapped : data)
}

/**
 * 从条目中提取“阈值摘要”文案，列表卡片与详情共用。
 * @param entry 知识库条目
 */
export const getThresholdSummary = (entry: KnowledgeEntry): string => {
    if (typeof entry.threshold_summary === 'string') {
        return entry.threshold_summary
    }
    if (isObject(entry.threshold_summary)) {
        return Object.entries(entry.threshold_summary)
            .map(([key, value]) => `${key} ${value}`)
            .join(' / ')
    }
    const thresholds = entry.risk_thresholds
    if (!thresholds) return '未设置阈值'
    const entries = Object.entries(thresholds)
    if (entries.length === 0) return '未设置阈值'
    return entries.map(([key, value]) => `${key} ${value} 头`).join(' / ')
}
