import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
    Alert,
    Button,
    Card,
    Col,
    Descriptions,
    Divider,
    Drawer,
    Empty,
    Input,
    Row,
    Select,
    Space,
    Spin,
    Tag,
    Typography,
} from 'antd'
import {
    BookOutlined,
    ReloadOutlined,
    SearchOutlined,
    WarningOutlined,
} from '@ant-design/icons'
import { PageLayout } from '../../components/layout'
import KnowledgeCard from '../../components/knowledge/KnowledgeCard'
import {
    getKnowledgeEntry,
    getThresholdSummary,
    listKnowledge,
} from '../../services/knowledgeService'
import { getFriendlyErrorMessage } from '../../services/errorHandler'
import type { KnowledgeEntry } from '../../types/knowledge'

const { Paragraph, Text, Title } = Typography

const renderRange = (
    range?: [number, number]
): string => {
    if (!range || range.length !== 2) return '未提供'
    return `${range[0]} ~ ${range[1]}`
}

/**
 * 虫情知识库页：按作物/关键词检索知识条目，列表展示，抽屉展示
 * 危害症状、高发条件、风险阈值、处置措施与引用来源。
 */
const KnowledgeBase: React.FC = () => {
    const [keyword, setKeyword] = useState('')
    const [crop, setCrop] = useState<string | undefined>(undefined)
    const [entries, setEntries] = useState<KnowledgeEntry[]>([])
    const [cropOptions, setCropOptions] = useState<string[]>([])
    const [version, setVersion] = useState<string | null>(null)
    const [updatedAt, setUpdatedAt] = useState<string | null>(null)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [detail, setDetail] = useState<KnowledgeEntry | null>(null)
    const [detailLoading, setDetailLoading] = useState(false)
    const [detailOpen, setDetailOpen] = useState(false)

    const loadEntries = useCallback(
        async (searchKeyword: string, searchCrop?: string) => {
            setLoading(true)
            setError(null)
            try {
                const result = await listKnowledge({
                    q: searchKeyword,
                    crop: searchCrop,
                })
                setEntries(result.items)
                setVersion(result.version ?? null)
                setUpdatedAt(result.updated_at ?? null)
                if (!searchCrop && searchKeyword.trim() === '') {
                    const crops = new Set<string>()
                    result.items.forEach((entry) => {
                        ;(entry.crops ?? []).forEach((item) => crops.add(item))
                    })
                    setCropOptions(Array.from(crops).sort())
                }
            } catch (requestError) {
                setError(getFriendlyErrorMessage(requestError))
                setEntries([])
            } finally {
                setLoading(false)
            }
        },
        []
    )

    useEffect(() => {
        void loadEntries('', undefined)
    }, [loadEntries])

    const handleSearch = () => {
        void loadEntries(keyword, crop)
    }

    const handleReset = () => {
        setKeyword('')
        setCrop(undefined)
        void loadEntries('', undefined)
    }

    const openDetail = async (entry: KnowledgeEntry) => {
        setDetail(entry)
        setDetailOpen(true)
        setDetailLoading(true)
        try {
            const full = await getKnowledgeEntry(entry.id)
            setDetail(full)
        } catch (requestError) {
            setDetail(entry)
            setError(`知识库详情加载失败：${getFriendlyErrorMessage(requestError)}`)
        } finally {
            setDetailLoading(false)
        }
    }

    const cropSelectOptions = useMemo(
        () => cropOptions.map((item) => ({ value: item, label: item })),
        [cropOptions]
    )

    return (
        <PageLayout title="虫情知识库" breadcrumb={[{ title: '知识库' }]}>
            <Card size="small" style={{ marginBottom: 16 }}>
                <Space wrap>
                    <Input
                        allowClear
                        style={{ width: 280 }}
                        prefix={<SearchOutlined />}
                        placeholder="搜索害虫中文名、英文名或别名"
                        value={keyword}
                        onChange={(event) => setKeyword(event.target.value)}
                        onPressEnter={handleSearch}
                    />
                    <Select
                        allowClear
                        style={{ width: 180 }}
                        placeholder="按作物筛选"
                        options={cropSelectOptions}
                        value={crop}
                        onChange={(value) => setCrop(value)}
                    />
                    <Button
                        type="primary"
                        icon={<SearchOutlined />}
                        loading={loading}
                        onClick={handleSearch}
                    >
                        搜索
                    </Button>
                    <Button icon={<ReloadOutlined />} onClick={handleReset}>
                        重置
                    </Button>
                    <Text type="secondary">
                        {version ? `知识库版本 ${version}` : ''}
                        {updatedAt ? ` · 更新时间 ${updatedAt}` : ''}
                    </Text>
                </Space>
            </Card>

            {error && (
                <Alert
                    type="error"
                    showIcon
                    style={{ marginBottom: 16 }}
                    message="知识库加载失败"
                    description={error}
                />
            )}

            {loading ? (
                <div style={{ textAlign: 'center', padding: '64px 0' }}>
                    <Spin size="large" />
                    <p style={{ marginTop: 16 }}>正在加载知识库...</p>
                </div>
            ) : entries.length === 0 ? (
                <Empty description="没有匹配的知识库条目，请调整作物或关键词" />
            ) : (
                <Row gutter={[16, 16]}>
                    {entries.map((entry) => (
                        <Col xs={24} sm={12} lg={8} xl={6} key={entry.id}>
                            <KnowledgeCard
                                entry={entry}
                                onSelect={(selected) => {
                                    void openDetail(selected)
                                }}
                            />
                        </Col>
                    ))}
                </Row>
            )}

            <Drawer
                title={
                    <Space>
                        <BookOutlined />
                        <span>
                            {detail?.display_name || detail?.name || '知识库详情'}
                        </span>
                    </Space>
                }
                width={640}
                open={detailOpen}
                onClose={() => setDetailOpen(false)}
            >
                {detailLoading ? (
                    <div style={{ textAlign: 'center', padding: '48px 0' }}>
                        <Spin size="large" />
                        <p style={{ marginTop: 16 }}>正在加载详情...</p>
                    </div>
                ) : !detail ? (
                    <Empty description="暂无详情" />
                ) : (
                    <Space
                        direction="vertical"
                        size="middle"
                        style={{ width: '100%' }}
                    >
                        <Space wrap>
                            {(detail.crops ?? []).map((item) => (
                                <Tag color="blue" key={item}>
                                    {item}
                                </Tag>
                            ))}
                            <Tag color="volcano">
                                危害权重 {detail.hazard_weight ?? 1}
                            </Tag>
                            <Tag color="gold">
                                风险阈值：{getThresholdSummary(detail)}
                            </Tag>
                        </Space>

                        {(detail.aliases ?? []).length > 0 && (
                            <Text type="secondary">
                                别名：{(detail.aliases ?? []).join('、')}
                            </Text>
                        )}

                        <div>
                            <Title level={5}>危害症状</Title>
                            <Paragraph style={{ whiteSpace: 'pre-wrap' }}>
                                {detail.symptoms || '暂无描述'}
                            </Paragraph>
                        </div>

                        {detail.high_incidence && (
                            <div>
                                <Title level={5}>高发条件</Title>
                                <Descriptions
                                    size="small"
                                    bordered
                                    column={1}
                                >
                                    <Descriptions.Item label="条件说明">
                                        {detail.high_incidence.description ||
                                            '-'}
                                    </Descriptions.Item>
                                    <Descriptions.Item label="适宜温度">
                                        {renderRange(
                                            detail.high_incidence.temp
                                        )}{' '}
                                        ℃
                                    </Descriptions.Item>
                                    <Descriptions.Item label="适宜湿度">
                                        {renderRange(
                                            detail.high_incidence.humidity
                                        )}{' '}
                                        %
                                    </Descriptions.Item>
                                    <Descriptions.Item label="高发季节">
                                        {detail.high_incidence.season || '-'}
                                    </Descriptions.Item>
                                </Descriptions>
                            </div>
                        )}

                        {detail.risk_thresholds && (
                            <div>
                                <Title level={5}>风险阈值</Title>
                                <Space wrap>
                                    {Object.entries(
                                        detail.risk_thresholds
                                    ).map(([key, value]) => (
                                        <Tag key={key} color="gold">
                                            {key === 'default'
                                                ? '默认'
                                                : key}
                                            ：{value} 头
                                        </Tag>
                                    ))}
                                </Space>
                            </div>
                        )}

                        {detail.stage_risk && (
                            <div>
                                <Title level={5}>生育期风险系数</Title>
                                <Space wrap>
                                    {Object.entries(detail.stage_risk).map(
                                        ([key, value]) => (
                                            <Tag
                                                key={key}
                                                color={
                                                    value >= 1.1
                                                        ? 'red'
                                                        : 'default'
                                                }
                                            >
                                                {key}：{value}
                                            </Tag>
                                        )
                                    )}
                                </Space>
                            </div>
                        )}

                        {detail.measures && (
                            <div>
                                <Title level={5}>推荐处置措施</Title>
                                <Divider orientation="left" style={{ margin: '8px 0' }}>
                                    立即处置
                                </Divider>
                                <ul>
                                    {(detail.measures.immediate ?? []).map(
                                        (item, index) => (
                                            <li key={`immediate-${index}`}>
                                                <Text>{item}</Text>
                                            </li>
                                        )
                                    )}
                                </ul>
                                <Divider orientation="left" style={{ margin: '8px 0' }}>
                                    短期措施
                                </Divider>
                                <ul>
                                    {(detail.measures.short_term ?? []).map(
                                        (item, index) => (
                                            <li key={`short-${index}`}>
                                                <Text>{item}</Text>
                                            </li>
                                        )
                                    )}
                                </ul>
                                <Divider orientation="left" style={{ margin: '8px 0' }}>
                                    升级条件
                                </Divider>
                                <ul>
                                    {(detail.measures.escalation ?? []).map(
                                        (item, index) => (
                                            <li key={`escalation-${index}`}>
                                                <Text>{item}</Text>
                                            </li>
                                        )
                                    )}
                                </ul>
                                {(detail.measures?.monitoring ??
                                    detail.monitoring) && (
                                    <Alert
                                        style={{ marginTop: 8 }}
                                        type="info"
                                        showIcon
                                        message="监测参数"
                                        description={`复查间隔 ${
                                            (
                                                detail.measures?.monitoring ??
                                                detail.monitoring
                                            )?.recheck_after_hours
                                        } 小时，采样点 ${
                                            (
                                                detail.measures?.monitoring ??
                                                detail.monitoring
                                            )?.sample_points
                                        } 个，单次数量超过 ${
                                            (
                                                detail.measures?.monitoring ??
                                                detail.monitoring
                                            )?.upgrade_if_count_above
                                        } 头需升级处置。`}
                                    />
                                )}
                            </div>
                        )}

                        {(detail.cautions ?? []).length > 0 && (
                            <Alert
                                type="warning"
                                showIcon
                                icon={<WarningOutlined />}
                                message="注意事项"
                                description={
                                    <ul style={{ margin: 0 }}>
                                        {(detail.cautions ?? []).map(
                                            (item, index) => (
                                                <li key={`caution-${index}`}>
                                                    {item}
                                                </li>
                                            )
                                        )}
                                    </ul>
                                }
                            />
                        )}

                        {(detail.sources ?? []).length > 0 && (
                            <div>
                                <Title level={5}>引用来源</Title>
                                <ul>
                                    {(detail.sources ?? []).map(
                                        (source, index) => (
                                            <li key={`source-${index}`}>
                                                <Text>
                                                    [{source.type}] {source.title}
                                                </Text>
                                            </li>
                                        )
                                    )}
                                </ul>
                            </div>
                        )}
                    </Space>
                )}
            </Drawer>
        </PageLayout>
    )
}

export default KnowledgeBase
