import React, { useMemo } from 'react'
import {
    Alert,
    Card,
    Col,
    Descriptions,
    Divider,
    Empty,
    Row,
    Space,
    Spin,
    Statistic,
    Tag,
    Typography,
} from 'antd'
import {
    AlertOutlined,
    ArrowUpOutlined,
    CalendarOutlined,
    CheckCircleOutlined,
    FileTextOutlined,
    LinkOutlined,
    RobotOutlined,
    ThunderboltOutlined,
    ToolOutlined,
} from '@ant-design/icons'
import RiskBadge from './RiskBadge'
import RiskFactorChart from './RiskFactorChart'
import { RISK_LEVEL_LABELS } from '../../types/risk'
import type {
    AdviceSection,
    AdviceSectionKey,
    RiskAdvice,
    RiskBranch,
    RoleView,
    RoleViewName,
} from '../../types/risk'

const { Text, Paragraph } = Typography

/** 6 个部分的固定展示顺序 */
const ADVICE_SECTION_ORDER: AdviceSectionKey[] = [
    'risk_judgment',
    'immediate_actions',
    'short_term_actions',
    'monitoring_plan',
    'escalation',
    'evidence_and_records',
]

/** 部分键到中文标题 */
const ADVICE_SECTION_TITLES: Record<AdviceSectionKey, string> = {
    risk_judgment: '风险判断',
    immediate_actions: '立即处置',
    short_term_actions: '短期措施',
    monitoring_plan: '复查计划',
    escalation: '升级条件',
    evidence_and_records: '证据与记录',
}

const SECTION_ICONS: Record<AdviceSectionKey, React.ReactNode> = {
    risk_judgment: <AlertOutlined />,
    immediate_actions: <ThunderboltOutlined />,
    short_term_actions: <ToolOutlined />,
    monitoring_plan: <CalendarOutlined />,
    escalation: <ArrowUpOutlined />,
    evidence_and_records: <FileTextOutlined />,
}

/** 分支中文名与颜色 */
const BRANCH_LABELS: Record<RiskBranch, { label: string; color: string }> = {
        standard: { label: '标准建议', color: 'blue' },
        low_confidence: { label: '低置信度分支', color: 'purple' },
        kb_missing: { label: '知识库未收录', color: 'volcano' },
        multi_pest: { label: '多害虫分支', color: 'geekblue' },
        sudden_rise: { label: '数量激增分支', color: 'red' },
    }

const ROLE_LABELS: Record<RoleViewName, string> = {
    farmer: '农户视角',
    operator: '操作员视角',
    expert: '农技专家视角',
    admin: '管理员视角',
}

const DEFAULT_DISCLAIMER = '具体防治措施应遵循当地植保部门和农药标签要求。'

const isStringArray = (value: unknown): value is string[] =>
    Array.isArray(value) && value.every((item) => typeof item === 'string')

const describeExtra = (value: unknown): string => {
    if (typeof value === 'string') return value
    if (typeof value === 'number' || typeof value === 'boolean') {
        return String(value)
    }
    if (Array.isArray(value)) {
        return value.map(describeExtra).filter((item) => item !== '').join('；')
    }
    if (typeof value === 'object' && value !== null) {
        return Object.entries(value)
            .map(([key, item]) => `${key}: ${describeExtra(item)}`)
            .join('；')
    }
    return ''
}

interface SectionContent {
    key: AdviceSectionKey
    title: string
    items: string[]
    summary?: string
    extras: Array<{ key: string; text: string }>
}

interface AdviceCardProps {
    /** 处置建议卡数据 */
    advice: RiskAdvice | null
    /** 角色投影视图（决定可见部分） */
    roleView?: RoleView | null
    /** 是否处于加载状态 */
    loading?: boolean
    /** 卡片右上角附加操作 */
    extra?: React.ReactNode
}

/**
 * 6 部分处置建议卡。
 *
 * - 按 `role_view.visible_sections` 隐藏当前角色不可见的部分；
 * - `role_view.sections` 优先于完整 `advice.sections`；
 * - 始终展示 `sources` 引用来源与 `disclaimer` 免责声明。
 */
const AdviceCard: React.FC<AdviceCardProps> = ({
    advice,
    roleView,
    loading = false,
    extra,
}) => {
    const visibleSectionSet = useMemo(() => {
        const visible = roleView?.visible_sections
        if (Array.isArray(visible) && visible.length > 0) {
            return new Set<AdviceSectionKey>(visible)
        }
        return null
    }, [roleView])

    const sectionSource = useMemo(() => {
        const projected = roleView?.sections
        if (projected && Object.keys(projected).length > 0) return projected
        return advice?.sections ?? {}
    }, [advice, roleView])

    const sections: SectionContent[] = useMemo(() => {
        if (!advice) return []
        const visibleKeys = ADVICE_SECTION_ORDER.filter(
            (key) => visibleSectionSet === null || visibleSectionSet.has(key)
        )
        return visibleKeys.map((key) => {
            const section: AdviceSection | undefined = sectionSource[key]
            const items = isStringArray(section?.items)
                ? section.items
                : buildFallbackItems(key, advice)
            // 已由结构化描述展示的字段不再重复作为附加信息输出
            const excludedExtras =
                key === 'monitoring_plan'
                    ? [
                          'title',
                          'items',
                          'summary',
                          'recheck_after_hours',
                          'sample_points',
                          'upgrade_if_count_above',
                          'plot_id',
                          'crop',
                          'growth_stage',
                      ]
                    : key === 'evidence_and_records'
                      ? [
                            'title',
                            'items',
                            'summary',
                            'sources',
                            'work_order_id',
                            'photos_before',
                            'photos_after',
                            'feedback',
                        ]
                      : ['title', 'items', 'summary']
            const extras = Object.entries(section ?? {})
                .filter(
                    ([extraKey, value]) =>
                        !excludedExtras.includes(extraKey) &&
                        value !== null &&
                        value !== undefined &&
                        value !== ''
                )
                .map(([extraKey, value]) => ({
                    key: extraKey,
                    text: describeExtra(value),
                }))
                .filter((item) => item.text !== '')
            return {
                key,
                title:
                    typeof section?.title === 'string' && section.title !== ''
                        ? section.title
                        : ADVICE_SECTION_TITLES[key],
                items,
                summary:
                    typeof section?.summary === 'string'
                        ? section.summary
                        : undefined,
                extras,
            }
        })
    }, [advice, sectionSource, visibleSectionSet])

    if (loading) {
        return (
            <Card>
                <div style={{ textAlign: 'center', padding: '48px 0' }}>
                    <Spin size="large" />
                    <p style={{ marginTop: 16 }}>正在生成处置建议...</p>
                </div>
            </Card>
        )
    }

    if (!advice) {
        return (
            <Card>
                <Empty description="尚未生成处置建议，请先完成风险评估" />
            </Card>
        )
    }

    // 引用来源优先使用角色投影中的 sources，兜底展示建议卡完整来源，
    // 保证任何角色都能看到可信引用（§6 要求展示 sources）。
    const sources = roleView?.sources ?? advice.sources ?? []
    const factorBreakdown =
        roleView?.factor_breakdown ?? advice.factor_breakdown
    const trendSeries = roleView?.trend_series ?? advice.trend_series
    const effectiveRole = roleView?.role
    const showExpertDetail =
        effectiveRole === 'expert' ||
        effectiveRole === 'admin' ||
        (!effectiveRole && Boolean(factorBreakdown))
    const branch = advice.branch ? BRANCH_LABELS[advice.branch] : null

    return (
        <Card
            title={
                <Space wrap>
                    <span>处置建议卡</span>
                    <RiskBadge
                        level={advice.risk_level}
                        score={advice.risk_score}
                        showScore
                        strong
                    />
                    {branch && <Tag color={branch.color}>{branch.label}</Tag>}
                    {advice.work_order_id && (
                        <Tag color="blue">工单 {advice.work_order_id}</Tag>
                    )}
                </Space>
            }
            extra={
                <Space wrap>
                    {effectiveRole && (
                        <Tag color="cyan">{ROLE_LABELS[effectiveRole]}</Tag>
                    )}
                    {extra}
                </Space>
            }
        >
            <Row gutter={[16, 16]}>
                <Col xs={12} sm={8} lg={6}>
                    <Statistic
                        title="害虫"
                        value={advice.pest_name || '未指明'}
                        valueStyle={{ fontSize: 18 }}
                    />
                </Col>
                <Col xs={12} sm={8} lg={6}>
                    <Statistic
                        title="风险等级"
                        value={RISK_LEVEL_LABELS[advice.risk_level]}
                        suffix={`/ ${advice.risk_score} 分`}
                        valueStyle={{ fontSize: 18 }}
                    />
                </Col>
                <Col xs={12} sm={8} lg={6}>
                    <Statistic
                        title="作物 / 生育期"
                        value={`${advice.crop || '-'} / ${
                            advice.growth_stage || '-'
                        }`}
                        valueStyle={{ fontSize: 16 }}
                    />
                </Col>
                <Col xs={12} sm={8} lg={6}>
                    <Statistic
                        title="建议复查"
                        value={advice.monitoring_plan?.recheck_after_hours ?? '-'}
                        suffix="小时后"
                        valueStyle={{ fontSize: 18 }}
                    />
                </Col>
            </Row>

            <Divider style={{ margin: '16px 0' }} />

            <Row gutter={[16, 16]}>
                {sections.map((section) => {
                    const key = section.key
                    const wide =
                        key === 'risk_judgment' ||
                        key === 'evidence_and_records'
                    return (
                        <Col xs={24} lg={wide ? 24 : 12} key={key}>
                            <Card
                                size="small"
                                title={
                                    <Space>
                                        {SECTION_ICONS[key]}
                                        <span>{section.title}</span>
                                    </Space>
                                }
                                style={{ height: '100%' }}
                            >
                                {section.items.length > 0 && (
                                    <ul
                                        style={{
                                            margin: 0,
                                            paddingInlineStart: 20,
                                        }}
                                    >
                                        {section.items.map((item, itemIndex) => (
                                            <li
                                                key={`${key}-${itemIndex}`}
                                                style={{ marginBottom: 6 }}
                                            >
                                                <Text>
                                                    <CheckCircleOutlined
                                                        style={{
                                                            color: '#52c41a',
                                                            marginInlineEnd: 6,
                                                        }}
                                                    />
                                                    {item}
                                                </Text>
                                            </li>
                                        ))}
                                    </ul>
                                )}

                                {section.summary && (
                                    <Paragraph
                                        type="secondary"
                                        style={{ marginTop: 8 }}
                                    >
                                        {section.summary}
                                    </Paragraph>
                                )}

                                {key === 'monitoring_plan' &&
                                    advice.monitoring_plan && (
                                        <Descriptions
                                            size="small"
                                            column={1}
                                            style={{ marginTop: 8 }}
                                        >
                                            <Descriptions.Item label="复查时间">
                                                {
                                                    advice.monitoring_plan
                                                        .recheck_after_hours
                                                }{' '}
                                                小时后
                                            </Descriptions.Item>
                                            <Descriptions.Item label="采样点数">
                                                {
                                                    advice.monitoring_plan
                                                        .sample_points
                                                }{' '}
                                                个
                                            </Descriptions.Item>
                                            <Descriptions.Item label="升级阈值">
                                                单次数量超过{' '}
                                                {
                                                    advice.monitoring_plan
                                                        .upgrade_if_count_above
                                                }{' '}
                                                头即升级处置
                                            </Descriptions.Item>
                                        </Descriptions>
                                    )}

                                {key === 'evidence_and_records' && (
                                    <Descriptions
                                        size="small"
                                        column={1}
                                        style={{ marginTop: 8 }}
                                    >
                                        <Descriptions.Item label="关联工单">
                                            {advice.work_order_id ? (
                                                <Tag color="blue">
                                                    {advice.work_order_id}
                                                </Tag>
                                            ) : (
                                                '未创建'
                                            )}
                                        </Descriptions.Item>
                                        <Descriptions.Item label="处置前照片">
                                            {(advice.photos_before?.length ?? 0) >
                                            0
                                                ? `已记录 ${
                                                      advice.photos_before
                                                          ?.length ?? 0
                                                  } 张`
                                                : '待现场复核上传'}
                                        </Descriptions.Item>
                                        <Descriptions.Item label="处置后照片">
                                            {(advice.photos_after?.length ?? 0) >
                                            0
                                                ? `已记录 ${
                                                      advice.photos_after
                                                          ?.length ?? 0
                                                  } 张`
                                                : '待处置后上传'}
                                        </Descriptions.Item>
                                        <Descriptions.Item label="反馈">
                                            {describeExtra(advice.feedback) ||
                                                '暂无反馈'}
                                        </Descriptions.Item>
                                    </Descriptions>
                                )}

                                {section.extras.length > 0 && (
                                    <div style={{ marginTop: 8 }}>
                                        {section.extras.map((extraItem) => (
                                            <Text
                                                type="secondary"
                                                key={extraItem.key}
                                                style={{
                                                    display: 'block',
                                                    fontSize: 12,
                                                }}
                                            >
                                                {extraItem.key}：{extraItem.text}
                                            </Text>
                                        ))}
                                    </div>
                                )}

                                {section.items.length === 0 &&
                                    !section.summary &&
                                    key !== 'monitoring_plan' &&
                                    key !== 'evidence_and_records' && (
                                        <Empty
                                            image={Empty.PRESENTED_IMAGE_SIMPLE}
                                            description="暂无内容"
                                        />
                                    )}
                            </Card>
                        </Col>
                    )
                })}
            </Row>

            {roleView?.field_tasks && (
                <Alert
                    style={{ marginTop: 16 }}
                    type="info"
                    showIcon
                    message="现场复核任务（操作员）"
                    description={
                        <ul style={{ margin: 0, paddingInlineStart: 18 }}>
                            {roleView.field_tasks.plot_id !== undefined && (
                                <li>
                                    复核地块：
                                    {describeExtra(roleView.field_tasks.plot_id)}
                                </li>
                            )}
                            {roleView.field_tasks.sample_points !==
                                undefined && (
                                <li>
                                    采样点数：
                                    {describeExtra(
                                        roleView.field_tasks.sample_points
                                    )}{' '}
                                    个
                                </li>
                            )}
                            {roleView.field_tasks.recheck_after_hours !==
                                undefined && (
                                <li>
                                    复查时限：
                                    {describeExtra(
                                        roleView.field_tasks
                                            .recheck_after_hours
                                    )}{' '}
                                    小时
                                </li>
                            )}
                            {Array.isArray(
                                roleView.field_tasks.photo_requirements
                            ) &&
                                roleView.field_tasks.photo_requirements.map(
                                    (item, index) => (
                                        <li key={`photo-${index}`}>
                                            照片要求：
                                            {describeExtra(item)}
                                        </li>
                                    )
                                )}
                        </ul>
                    }
                />
            )}

            {roleView?.admin_notes && (
                <Alert
                    style={{ marginTop: 16 }}
                    type="success"
                    showIcon
                    message="管理员提示（区域汇总与资源调度）"
                    description={
                        Array.isArray(roleView.admin_notes) ? (
                            <ul style={{ margin: 0, paddingInlineStart: 18 }}>
                                {roleView.admin_notes.map((item, index) => (
                                    <li key={`admin-note-${index}`}>
                                        {describeExtra(item)}
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <Text>{describeExtra(roleView.admin_notes)}</Text>
                        )
                    }
                />
            )}

            {(advice.priority_list?.length ?? 0) > 0 && (
                <>
                    <Divider orientation="left" style={{ margin: '16px 0' }}>
                        多害虫处置优先级
                    </Divider>
                    <Space wrap>
                        {advice.priority_list?.map((item) => (
                            <Tag
                                key={`${item.priority}-${item.pest_name}`}
                                color="geekblue"
                            >
                                优先级 {item.priority}：{item.pest_name}，
                                {RISK_LEVEL_LABELS[item.risk_level] ?? '未知'}
                                （{item.risk_score} 分）
                            </Tag>
                        ))}
                    </Space>
                </>
            )}

            {advice.expert_notes && (
                <Alert
                    style={{ marginTop: 16 }}
                    type="info"
                    showIcon
                    icon={<RobotOutlined />}
                    message={
                        <Space>
                            <span>专家补充说明</span>
                            <Tag
                                color={
                                    advice.llm_status === 'llm'
                                        ? 'green'
                                        : 'orange'
                                }
                            >
                                {advice.llm_status === 'llm'
                                    ? 'DeepSeek 知识增强'
                                    : advice.llm_status === 'fallback_error'
                                      ? '模板降级（模型调用失败）'
                                      : '模板降级'}
                            </Tag>
                        </Space>
                    }
                    description={advice.expert_notes}
                />
            )}

            {showExpertDetail &&
                (factorBreakdown || (trendSeries?.length ?? 0) > 0) && (
                    <div style={{ marginTop: 16 }}>
                        <RiskFactorChart
                            breakdown={factorBreakdown}
                            trendSeries={trendSeries}
                            count={advice.count}
                            confidence={advice.confidence}
                            score={advice.risk_score}
                        />
                    </div>
                )}

            <Divider orientation="left" style={{ margin: '16px 0' }}>
                引用来源
            </Divider>
            {sources.length > 0 ? (
                <Space direction="vertical" style={{ width: '100%' }}>
                    {sources.map((source, index) => (
                        <Space key={`${source.title}-${index}`} wrap>
                            <Tag color="processing">
                                {source.type === 'knowledge_base'
                                    ? '知识库'
                                    : source.type === 'history'
                                      ? '历史记录'
                                      : source.type}
                            </Tag>
                            {source.url ? (
                                <a
                                    href={source.url}
                                    target="_blank"
                                    rel="noreferrer"
                                >
                                    <LinkOutlined /> {source.title}
                                </a>
                            ) : (
                                <Text>{source.title}</Text>
                            )}
                        </Space>
                    ))}
                </Space>
            ) : (
                <Text type="secondary">本次建议未返回引用来源</Text>
            )}

            <Alert
                style={{ marginTop: 16 }}
                type="warning"
                showIcon
                message="安全提示"
                description={advice.disclaimer || DEFAULT_DISCLAIMER}
            />
        </Card>
    )
}

/**
 * 后端未返回某个部分时，用处置建议卡的平铺字段兜底。
 * @param key 部分键
 * @param advice 处置建议卡
 */
function buildFallbackItems(
    key: AdviceSectionKey,
    advice: RiskAdvice
): string[] {
    switch (key) {
        case 'risk_judgment':
            if (advice.risk_reasons?.length > 0) {
                return advice.risk_reasons
            }
            return [
                `检测到 ${advice.pest_name}，风险等级为 ${
                    RISK_LEVEL_LABELS[advice.risk_level]
                }，风险分 ${advice.risk_score}。`,
            ]
        case 'immediate_actions':
            return advice.immediate_actions ?? []
        case 'short_term_actions':
            return advice.short_term_actions ?? []
        case 'escalation':
            return advice.escalation ?? []
        default:
            return []
    }
}

export default AdviceCard
