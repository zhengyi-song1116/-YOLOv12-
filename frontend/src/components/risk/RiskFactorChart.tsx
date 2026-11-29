import React, { useMemo } from 'react'
import { Card, Descriptions, Empty, Row, Col, Typography } from 'antd'
import {
    Bar,
    BarChart,
    CartesianGrid,
    Legend,
    Line,
    LineChart,
    ResponsiveContainer,
    Tooltip as RechartsTooltip,
    XAxis,
    YAxis,
} from 'recharts'
import { ChartTheme } from '../../utils/chartTheme'
import type { FactorBreakdown, HistoryPoint } from '../../types/risk'

const { Text } = Typography

/** 各因子权重（与知识库风险评分公式一致，后端可覆盖） */
const DEFAULT_WEIGHTS: Record<string, number> = {
    density: 0.4,
    trend: 0.25,
    stage: 0.15,
    env: 0.1,
    hazard: 0.1,
}

const toFixed = (value: number, digits = 2): string =>
    Number.isFinite(value) ? value.toFixed(digits) : '-'

interface FactorRow {
    key: string
    name: string
    score: number
    weight: number
    contribution: number
    fullScore: number
    detail: string
}

interface RiskFactorChartProps {
    /** 因子明细（专家/管理员可见） */
    breakdown?: FactorBreakdown | null
    /** 近 7 天数量趋势 */
    trendSeries?: HistoryPoint[]
    /** 检测数量（因子明细未平铺时用于展示） */
    count?: number
    /** 主害虫置信度 */
    confidence?: number
    /** 最终风险分 */
    score?: number
    /** 标题，默认“风险因子拆解” */
    title?: string
}

/**
 * 风险因子拆解柱状图 + 历史趋势折线图。
 * 仅展示后端返回的确定性因子，不参与评分计算。
 */
const RiskFactorChart: React.FC<RiskFactorChartProps> = ({
    breakdown,
    trendSeries,
    count,
    confidence,
    score,
    title = '风险因子拆解',
}) => {
    const weights = useMemo(
        () => ({ ...DEFAULT_WEIGHTS, ...(breakdown?.weights ?? {}) }),
        [breakdown]
    )

    const factors = useMemo<FactorRow[]>(() => {
        if (!breakdown) return []
        const densityScore = breakdown.density_score ?? 0
        const trendScore = breakdown.trend_score ?? 0
        const stageScore = breakdown.stage_score ?? 0
        const envScore = breakdown.env_score ?? 0
        const hazardScore = breakdown.hazard_score ?? 0
        const contributions = breakdown.contributions ?? {}
        const items: Array<Omit<FactorRow, 'contribution' | 'fullScore'>> = [
            {
                key: 'density',
                name: '数量密度',
                score: densityScore,
                weight: weights.density ?? 0.4,
                detail: `检测数量 ${count ?? breakdown.count ?? '-'}，置信度 ${toFixed(
                    confidence ?? breakdown.confidence ?? 0
                )}，阈值 ${breakdown.threshold ?? '-'}，密度比 ${toFixed(
                    breakdown.density_ratio ?? 0
                )} 倍`,
            },
            {
                key: 'trend',
                name: '近期趋势',
                score: trendScore,
                weight: weights.trend ?? 0.25,
                detail: `近 7 天变化 ${toFixed(
                    (breakdown.trend_rate ?? 0) * 100,
                    0
                )}%`,
            },
            {
                key: 'stage',
                name: '生育期',
                score: stageScore,
                weight: weights.stage ?? 0.15,
                detail: `生育期系数 ${toFixed(breakdown.stage_factor ?? 1)}`,
            },
            {
                key: 'env',
                name: '温湿度',
                score: envScore,
                weight: weights.env ?? 0.1,
                detail: `环境匹配度 ${toFixed(envScore, 1)}（1=完全匹配）`,
            },
            {
                key: 'hazard',
                name: '危害权重',
                score: hazardScore,
                weight: weights.hazard ?? 0.1,
                detail: `危害权重 ${toFixed(
                    breakdown.hazard_weight ?? 1
                )}，归一化 ${toFixed(hazardScore)}`,
            },
        ]
        return items.map((item) => ({
            ...item,
            contribution:
                contributions[item.key] ??
                Math.round(item.score * item.weight * 1000) / 10,
            fullScore: Math.round(item.weight * 1000) / 10,
        }))
    }, [breakdown, weights, count, confidence])

    const trendData = useMemo(
        () =>
            (trendSeries ?? []).map((point) => ({
                date: point.date,
                count: point.count,
            })),
        [trendSeries]
    )

    if (!breakdown && trendData.length === 0) {
        return (
            <Card title={title}>
                <Empty description="当前角色或本次评估没有因子明细" />
            </Card>
        )
    }

    return (
        <Card title={title} size="small">
            {factors.length > 0 && (
                <>
                    <Descriptions
                        size="small"
                        column={{ xs: 1, sm: 3 }}
                        style={{ marginBottom: 8 }}
                    >
                        <Descriptions.Item label="原始分">
                            {toFixed(breakdown?.raw_score ?? 0, 1)}
                        </Descriptions.Item>
                        <Descriptions.Item label="置信度系数">
                            {toFixed(
                                breakdown?.confidence_factor ??
                                    breakdown?.conf_factor ??
                                    1,
                                2
                            )}
                        </Descriptions.Item>
                        <Descriptions.Item label="最终风险分">
                            {score ?? breakdown?.score ?? '-'}
                        </Descriptions.Item>
                    </Descriptions>

                    <ResponsiveContainer
                        width="100%"
                        height={ChartTheme.responsiveHeight.small}
                    >
                        <BarChart
                            data={factors}
                            margin={ChartTheme.margin.withBothLabels}
                        >
                            <CartesianGrid
                                strokeDasharray={
                                    ChartTheme.axisStyle.strokeDasharray
                                }
                                stroke={ChartTheme.axisStyle.stroke}
                            />
                            <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                            <YAxis
                                domain={[0, 40]}
                                label={{
                                    value: '加权得分',
                                    angle: -90,
                                    position: 'insideLeft',
                                    offset: 10,
                                }}
                            />
                            <RechartsTooltip
                                formatter={(value: number, name: string) => [
                                    `${value} 分`,
                                    name === 'contribution'
                                        ? '因子加权得分'
                                        : '该项满分',
                                ]}
                                contentStyle={ChartTheme.tooltipStyle}
                            />
                            <Legend
                                formatter={(value: string) =>
                                    value === 'contribution'
                                        ? '因子加权得分'
                                        : '该项满分'
                                }
                            />
                            <Bar
                                dataKey="contribution"
                                fill={ChartTheme.colors.trend.line}
                                radius={[6, 6, 0, 0]}
                            />
                            <Bar
                                dataKey="fullScore"
                                fill="#d9d9d9"
                                radius={[6, 6, 0, 0]}
                            />
                        </BarChart>
                    </ResponsiveContainer>

                    <Row gutter={[8, 8]} style={{ marginTop: 8 }}>
                        {factors.map((factor) => (
                            <Col xs={24} sm={12} key={factor.key}>
                                <Text type="secondary" style={{ fontSize: 12 }}>
                                    {factor.name}：{factor.detail}
                                </Text>
                            </Col>
                        ))}
                    </Row>
                </>
            )}

            {trendData.length > 0 && (
                <div style={{ marginTop: 16 }}>
                    <Text strong>近 7 天检测数量趋势</Text>
                    <ResponsiveContainer
                        width="100%"
                        height={ChartTheme.responsiveHeight.small}
                    >
                        <LineChart
                            data={trendData}
                            margin={ChartTheme.margin.withBothLabels}
                        >
                            <CartesianGrid
                                strokeDasharray={
                                    ChartTheme.axisStyle.strokeDasharray
                                }
                                stroke={ChartTheme.axisStyle.stroke}
                            />
                            <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                            <YAxis
                                allowDecimals={false}
                                label={{
                                    value: '数量',
                                    angle: -90,
                                    position: 'insideLeft',
                                    offset: 10,
                                }}
                            />
                            <RechartsTooltip
                                formatter={(value: number) => [
                                    `${value} 头`,
                                    '检测数量',
                                ]}
                                labelFormatter={(label) => `日期: ${String(label)}`}
                                contentStyle={ChartTheme.tooltipStyle}
                            />
                            <Line
                                type="monotone"
                                dataKey="count"
                                name="检测数量"
                                stroke={ChartTheme.colors.trend.line}
                                strokeWidth={3}
                                dot={{ r: 4 }}
                                activeDot={{ r: 6 }}
                            />
                        </LineChart>
                    </ResponsiveContainer>
                </div>
            )}
        </Card>
    )
}

export default RiskFactorChart
