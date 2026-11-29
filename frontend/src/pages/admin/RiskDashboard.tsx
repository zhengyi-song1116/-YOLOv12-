import React, { useCallback, useEffect, useState } from 'react'
import {
    Alert,
    Button,
    Card,
    Col,
    Empty,
    List,
    Row,
    Select,
    Space,
    Statistic,
    Table,
    Tag,
    Typography,
} from 'antd'
import {
    AlertOutlined,
    CheckCircleOutlined,
    ClockCircleOutlined,
    ReloadOutlined,
    TeamOutlined,
} from '@ant-design/icons'
import {
    Bar,
    BarChart,
    CartesianGrid,
    Cell,
    Legend,
    Pie,
    PieChart,
    ResponsiveContainer,
    Tooltip as RechartsTooltip,
    XAxis,
    YAxis,
} from 'recharts'
import type { ColumnsType } from 'antd/es/table'
import { PageLayout } from '../../components/layout'
import RiskBadge from '../../components/risk/RiskBadge'
import { RISK_LEVEL_COLORS, RISK_LEVEL_LABELS } from '../../types/risk'
import { getRegionSummary, listAlerts } from '../../services/riskService'
import { getFriendlyErrorMessage } from '../../services/errorHandler'
import { ChartTheme } from '../../utils/chartTheme'
import type {
    RegionSummary,
    RiskAlert,
    RiskLevel,
} from '../../types/risk'

const { Text, Title } = Typography

const LEVEL_HEX: Record<RiskLevel, string> = {
    low: '#52c41a',
    medium: '#faad14',
    high: '#fa8c16',
    severe: '#cf1322',
}

const formatDateTime = (value?: string | null): string => {
    if (!value) return '-'
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return value
    return date.toLocaleString('zh-CN', { hour12: false })
}

const formatRate = (value: number): string => {
    if (!Number.isFinite(value)) return '-'
    const rate = value <= 1 ? value * 100 : value
    return `${rate.toFixed(1)}%`
}

/**
 * 区域风险看板（管理员）：区域汇总卡片、风险等级分布、地块预警排行、
 * 工单完成率/效果分布、重复预警与资源调度建议。
 */
const RiskDashboard: React.FC = () => {
    const [days, setDays] = useState(7)
    const [summary, setSummary] = useState<RegionSummary | null>(null)
    const [alerts, setAlerts] = useState<RiskAlert[]>([])
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [alertError, setAlertError] = useState<string | null>(null)

    const load = useCallback(async (range: number) => {
        setLoading(true)
        setError(null)
        setAlertError(null)
        const [summaryResult, alertsResult] = await Promise.allSettled([
            getRegionSummary(range),
            listAlerts({ limit: 20 }),
        ])
        if (summaryResult.status === 'fulfilled') {
            setSummary(summaryResult.value)
        } else {
            setError(getFriendlyErrorMessage(summaryResult.reason))
            setSummary(null)
        }
        if (alertsResult.status === 'fulfilled') {
            setAlerts(alertsResult.value)
        } else {
            setAlertError(getFriendlyErrorMessage(alertsResult.reason))
            setAlerts([])
        }
        setLoading(false)
    }, [])

    useEffect(() => {
        void load(days)
    }, [days, load])

    const levelData = summary
        ? (Object.keys(RISK_LEVEL_LABELS) as RiskLevel[]).map((level) => ({
              level,
              name: RISK_LEVEL_LABELS[level],
              value: summary.level_distribution[level] ?? 0,
          }))
        : []

    const plotData = summary
        ? summary.plots
              .slice()
              .sort((a, b) => b.alert_count - a.alert_count)
              .slice(0, 10)
              .map((plot) => ({
                  name: plot.plot_id,
                  count: plot.alert_count,
                  level: plot.risk_level,
              }))
        : []

    const highRiskCount = summary
        ? (summary.level_distribution.high ?? 0) +
          (summary.level_distribution.severe ?? 0)
        : 0

    const effectivenessTags = summary
        ? Object.entries(summary.work_orders.effectiveness_distribution).map(
              ([key, value]) => (
                  <Tag key={key} color="blue">
                      {key === 'improved'
                          ? '明显改善'
                          : key === 'unchanged'
                            ? '无明显变化'
                            : key === 'worse'
                              ? '继续恶化'
                              : key}
                      ：{value}
                  </Tag>
              )
          )
        : []

    const alertColumns: ColumnsType<RiskAlert> = [
        {
            title: '时间',
            dataIndex: 'created_at',
            width: 170,
            render: (value: string) => formatDateTime(value),
        },
        { title: '地块', dataIndex: 'plot_id', width: 100 },
        { title: '作物', dataIndex: 'crop', width: 90 },
        { title: '害虫', dataIndex: 'pest_name', width: 120 },
        {
            title: '风险等级',
            dataIndex: 'risk_level',
            width: 110,
            render: (_, record) => (
                <RiskBadge
                    level={record.risk_level}
                    score={record.risk_score}
                    showScore
                />
            ),
        },
        {
            title: '状态',
            dataIndex: 'status',
            width: 100,
            render: (value: string) => (
                <Tag>{value || '待处置'}</Tag>
            ),
        },
    ]

    return (
        <PageLayout
            title="区域风险看板"
            breadcrumb={[{ title: '管理后台' }, { title: '区域风险看板' }]}
        >
            <Space direction="vertical" size="middle" style={{ width: '100%' }}>
                <Card size="small">
                    <Space wrap>
                        <Text>统计范围</Text>
                        <Select
                            value={days}
                            style={{ width: 140 }}
                            onChange={(value) => setDays(value)}
                            options={[
                                { value: 7, label: '近 7 天' },
                                { value: 14, label: '近 14 天' },
                                { value: 30, label: '近 30 天' },
                            ]}
                        />
                        <Button
                            icon={<ReloadOutlined />}
                            loading={loading}
                            onClick={() => {
                                void load(days)
                            }}
                        >
                            刷新
                        </Button>
                        {summary?.generated_at && (
                            <Text type="secondary">
                                生成时间：{formatDateTime(summary.generated_at)}
                            </Text>
                        )}
                    </Space>
                </Card>

                {error && (
                    <Alert
                        type="error"
                        showIcon
                        message="区域风险汇总加载失败"
                        description={error}
                        action={
                            <Button
                                size="small"
                                onClick={() => {
                                    void load(days)
                                }}
                            >
                                重试
                            </Button>
                        }
                    />
                )}

                <Row gutter={[16, 16]}>
                    <Col xs={12} md={8} lg={4}>
                        <Card size="small" loading={loading}>
                            <Statistic
                                title="预警总数"
                                value={summary?.total_alerts ?? 0}
                                prefix={<AlertOutlined />}
                                suffix="条"
                            />
                        </Card>
                    </Col>
                    <Col xs={12} md={8} lg={5}>
                        <Card size="small" loading={loading}>
                            <Statistic
                                title="高风险及严重"
                                value={highRiskCount}
                                valueStyle={{ color: '#cf1322' }}
                                suffix="条"
                            />
                        </Card>
                    </Col>
                    <Col xs={12} md={8} lg={5}>
                        <Card size="small" loading={loading}>
                            <Statistic
                                title="工单完成率"
                                value={formatRate(
                                    summary?.work_orders.completion_rate ?? 0
                                )}
                                prefix={<CheckCircleOutlined />}
                            />
                        </Card>
                    </Col>
                    <Col xs={12} md={12} lg={5}>
                        <Card size="small" loading={loading}>
                            <Statistic
                                title="平均关闭时长"
                                value={Number(
                                    (
                                        summary?.work_orders
                                            .average_close_hours ?? 0
                                    ).toFixed(1)
                                )}
                                prefix={<ClockCircleOutlined />}
                                suffix="小时"
                            />
                        </Card>
                    </Col>
                    <Col xs={12} md={12} lg={5}>
                        <Card size="small" loading={loading}>
                            <Statistic
                                title="逾期工单"
                                value={summary?.work_orders.overdue ?? 0}
                                valueStyle={{
                                    color:
                                        (summary?.work_orders.overdue ?? 0) > 0
                                            ? '#cf1322'
                                            : undefined,
                                }}
                                suffix="单"
                            />
                        </Card>
                    </Col>
                </Row>

                {!loading && summary && summary.total_alerts === 0 && (
                    <Card>
                        <Empty description={`近 ${days} 天暂无预警数据`} />
                    </Card>
                )}

                <Row gutter={[16, 16]}>
                    <Col xs={24} lg={8}>
                        <Card title="风险等级分布" size="small">
                            {levelData.some((item) => item.value > 0) ? (
                                <ResponsiveContainer
                                    width="100%"
                                    height={ChartTheme.responsiveHeight.small}
                                >
                                    <PieChart>
                                        <Pie
                                            data={levelData}
                                            dataKey="value"
                                            nameKey="name"
                                            innerRadius={50}
                                            outerRadius={80}
                                            paddingAngle={5}
                                            label={(entry) =>
                                                `${String(
                                                    entry.name
                                                )} ${String(entry.value)}`
                                            }
                                        >
                                            {levelData.map((item) => (
                                                <Cell
                                                    key={item.level}
                                                    fill={LEVEL_HEX[item.level]}
                                                />
                                            ))}
                                        </Pie>
                                        <RechartsTooltip
                                            contentStyle={
                                                ChartTheme.tooltipStyle
                                            }
                                        />
                                        <Legend />
                                    </PieChart>
                                </ResponsiveContainer>
                            ) : (
                                <Empty description="暂无等级分布数据" />
                            )}
                        </Card>
                    </Col>
                    <Col xs={24} lg={16}>
                        <Card title="地块预警排行（Top 10）" size="small">
                            {plotData.length > 0 ? (
                                <ResponsiveContainer
                                    width="100%"
                                    height={ChartTheme.responsiveHeight.small}
                                >
                                    <BarChart
                                        data={plotData}
                                        margin={ChartTheme.margin.default}
                                    >
                                        <CartesianGrid
                                            strokeDasharray={
                                                ChartTheme.axisStyle
                                                    .strokeDasharray
                                            }
                                            stroke={ChartTheme.axisStyle.stroke}
                                        />
                                        <XAxis
                                            dataKey="name"
                                            tick={{ fontSize: 12 }}
                                        />
                                        <YAxis allowDecimals={false} />
                                        <RechartsTooltip
                                            formatter={(value: number) => [
                                                `${value} 条`,
                                                '预警数量',
                                            ]}
                                            contentStyle={
                                                ChartTheme.tooltipStyle
                                            }
                                        />
                                        <Bar
                                            dataKey="count"
                                            name="预警数量"
                                            radius={[6, 6, 0, 0]}
                                        >
                                            {plotData.map((item) => (
                                                <Cell
                                                    key={item.name}
                                                    fill={
                                                        LEVEL_HEX[
                                                            item.level as RiskLevel
                                                        ] ?? '#1890ff'
                                                    }
                                                />
                                            ))}
                                        </Bar>
                                    </BarChart>
                                </ResponsiveContainer>
                            ) : (
                                <Empty description="暂无地块预警数据" />
                            )}
                        </Card>
                    </Col>
                </Row>

                <Row gutter={[16, 16]}>
                    <Col xs={24} lg={8}>
                        <Card
                            title={
                                <Space>
                                    <TeamOutlined />
                                    <span>重复预警地块</span>
                                </Space>
                            }
                            size="small"
                        >
                            {(summary?.repeat_alerts?.length ?? 0) > 0 ? (
                                <Table
                                    rowKey={(record) =>
                                        `${record.plot_id}-${record.pest_name}`
                                    }
                                    size="small"
                                    pagination={false}
                                    dataSource={summary?.repeat_alerts ?? []}
                                    columns={[
                                        {
                                            title: '地块',
                                            dataIndex: 'plot_id',
                                        },
                                        {
                                            title: '害虫',
                                            dataIndex: 'pest_name',
                                        },
                                        {
                                            title: '预警次数',
                                            dataIndex: 'count',
                                            width: 100,
                                            render: (value: number) => (
                                                <Tag color="volcano">
                                                    {value} 次
                                                </Tag>
                                            ),
                                        },
                                    ]}
                                />
                            ) : (
                                <Empty description="近 7 天没有重复预警地块" />
                            )}
                        </Card>
                    </Col>
                    <Col xs={24} lg={8}>
                        <Card title="工单处置效果分布" size="small">
                            {effectivenessTags.length > 0 ? (
                                <Space direction="vertical" size={8}>
                                    {effectivenessTags}
                                </Space>
                            ) : (
                                <Empty description="暂无工单效果数据" />
                            )}
                        </Card>
                    </Col>
                    <Col xs={24} lg={8}>
                        <Card title="资源调度建议" size="small">
                            {(summary?.resource_suggestions?.length ?? 0) >
                            0 ? (
                                <List
                                    size="small"
                                    dataSource={summary?.resource_suggestions ?? []}
                                    renderItem={(item, index) => (
                                        <List.Item>
                                            <Text>
                                                {index + 1}. {item}
                                            </Text>
                                        </List.Item>
                                    )}
                                />
                            ) : (
                                <Empty description="暂无资源调度建议" />
                            )}
                        </Card>
                    </Col>
                </Row>

                <Card title="最近预警" size="small">
                    {alertError && (
                        <Alert
                            type="warning"
                            showIcon
                            style={{ marginBottom: 12 }}
                            message="最近预警加载失败"
                            description={alertError}
                        />
                    )}
                    <Table<RiskAlert>
                        rowKey="id"
                        size="small"
                        loading={loading}
                        columns={alertColumns}
                        dataSource={alerts}
                        pagination={{ pageSize: 8, showSizeChanger: false }}
                        scroll={{ x: 800 }}
                        locale={{
                            emptyText: <Empty description="暂无预警记录" />,
                        }}
                    />
                </Card>

                <Card size="small">
                    <Title level={5}>说明</Title>
                    <Text type="secondary">
                        区域风险汇总与工单完成率来自 `/api/risk/region-summary`；
                        工单效果分布与重复预警由工单统计与预警记录聚合得到。
                        风险等级颜色：低风险
                        <Tag color={RISK_LEVEL_COLORS.low}>低风险</Tag>
                        中风险
                        <Tag color={RISK_LEVEL_COLORS.medium}>中风险</Tag>
                        高风险
                        <Tag color={RISK_LEVEL_COLORS.high}>高风险</Tag>
                        严重
                        <Tag color={RISK_LEVEL_COLORS.severe}>严重</Tag>
                    </Text>
                </Card>
            </Space>
        </PageLayout>
    )
}

export default RiskDashboard
