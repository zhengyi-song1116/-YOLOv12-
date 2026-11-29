import React, { useEffect, useMemo, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import {
    Alert,
    AutoComplete,
    Button,
    Card,
    Col,
    DatePicker,
    Divider,
    Form,
    Input,
    InputNumber,
    Row,
    Select,
    Space,
    Tag,
    Typography,
    message,
} from 'antd'
import {
    ExperimentOutlined,
    MinusCircleOutlined,
    PlusOutlined,
    ReloadOutlined,
} from '@ant-design/icons'
import type { Dayjs } from 'dayjs'
import { PageLayout } from '../../components/layout'
import AdviceCard from '../../components/risk/AdviceCard'
import RiskBadge from '../../components/risk/RiskBadge'
import { useAuth } from '../../hooks/useAuth'
import { assessRisk } from '../../services/riskService'
import { listKnowledge } from '../../services/knowledgeService'
import { getFriendlyErrorMessage } from '../../services/errorHandler'
import type {
    RiskAdvice,
    RiskAssessRequest,
    RiskItemInput,
    RoleView,
} from '../../types/risk'

const { Text, Paragraph } = Typography

const CROP_OPTIONS = [
    '水稻',
    '小麦',
    '玉米',
    '大豆',
    '棉花',
    '蔬菜',
    '果树',
    '其他',
].map((crop) => ({ value: crop, label: crop }))

const STAGE_OPTIONS = [
    '苗期',
    '分蘖期',
    '拔节期',
    '抽穗期',
    '灌浆期',
    '成熟期',
    '生长期',
].map((stage) => ({ value: stage, label: stage }))

interface HistoryFormItem {
    date: Dayjs | null
    count: number
}

interface AssessFormValues {
    plot_id: string
    crop: string
    growth_stage: string
    temperature?: number | null
    humidity?: number | null
    items: RiskItemInput[]
    history?: HistoryFormItem[]
}

/** 由图片/视频检测页跳转时携带的预填参数 */
interface RiskPageState {
    plot_id?: string
    crop?: string
    growth_stage?: string
    items?: RiskItemInput[]
}

interface PestOption {
    value: string
    label: string
}

/**
 * 风险评估页：填写地块/作物/生育期/害虫数量/置信度/近 7 天历史，
 * 调用 `/api/risk/assess` 并展示 6 部分处置建议卡。
 */
const RiskAssessment: React.FC = () => {
    const [form] = Form.useForm<AssessFormValues>()
    const location = useLocation()
    const { user } = useAuth()
    const role = user?.role ?? 'user'

    const prefill = useMemo<RiskPageState | null>(() => {
        const state = location.state
        return state && typeof state === 'object' ? (state as RiskPageState) : null
    }, [location.state])

    const [pestOptions, setPestOptions] = useState<PestOption[]>([])
    const [knowledgeError, setKnowledgeError] = useState<string | null>(null)
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [advice, setAdvice] = useState<RiskAdvice | null>(null)
    const [roleView, setRoleView] = useState<RoleView | null>(null)
    const [alertId, setAlertId] = useState<string | null>(null)

    const canCreateWorkOrder =
        Boolean(user?.is_superuser) ||
        role === 'operator' ||
        role === 'expert' ||
        role === 'admin'

    // 加载知识库名称建议（失败不阻塞手工录入）
    useEffect(() => {
        let active = true
        listKnowledge()
            .then((result) => {
                if (!active) return
                setPestOptions(
                    result.items.map((entry) => ({
                        value: entry.name,
                        label: `${entry.display_name || entry.name}${
                            entry.crops && entry.crops.length > 0
                                ? `（${entry.crops.join('/')}）`
                                : ''
                        }`,
                    }))
                )
            })
            .catch(() => {
                if (active) {
                    setKnowledgeError(
                        '知识库名称建议加载失败，可直接手工输入害虫名称'
                    )
                }
            })
        return () => {
            active = false
        }
    }, [])

    // 从检测页跳转时预填检测结果
    useEffect(() => {
        if (!prefill) return
        const values: Partial<AssessFormValues> = {}
        if (prefill.items && prefill.items.length > 0) {
            values.items = prefill.items
        }
        if (prefill.plot_id) values.plot_id = prefill.plot_id
        if (prefill.crop) values.crop = prefill.crop
        if (prefill.growth_stage) values.growth_stage = prefill.growth_stage
        form.setFieldsValue(values)
    }, [prefill, form])

    const handleSubmit = async () => {
        let values: AssessFormValues
        try {
            values = await form.validateFields()
        } catch {
            return
        }

        const items: RiskItemInput[] = values.items.map((item) => ({
            pest_name: item.pest_name.trim(),
            count: Number(item.count),
            confidence: Number(item.confidence),
        }))
        const duplicates = items.filter(
            (item) => item.pest_name.trim() === ''
        )
        if (duplicates.length > 0) {
            message.error('害虫名称不能为空')
            return
        }

        const history = (values.history ?? [])
            .filter((item) => item && item.date)
            .map((item) => ({
                date: (item.date as Dayjs).format('YYYY-MM-DD'),
                count: Number(item.count),
            }))

        const payload: RiskAssessRequest = {
            plot_id: values.plot_id.trim(),
            crop: values.crop,
            growth_stage: values.growth_stage,
            items,
            history: history.length > 0 ? history : undefined,
        }
        if (typeof values.temperature === 'number') {
            payload.temperature = values.temperature
        }
        if (typeof values.humidity === 'number') {
            payload.humidity = values.humidity
        }

        setLoading(true)
        setError(null)
        try {
            const response = await assessRisk(payload)
            setAdvice(response.advice)
            setRoleView(response.role_view ?? null)
            setAlertId(response.alert_id ?? null)
            message.success('风险评估完成，已生成处置建议')
        } catch (requestError) {
            setError(getFriendlyErrorMessage(requestError))
            setAdvice(null)
            setRoleView(null)
            setAlertId(null)
        } finally {
            setLoading(false)
        }
    }

    const handleReset = () => {
        form.resetFields()
        setAdvice(null)
        setRoleView(null)
        setAlertId(null)
        setError(null)
    }

    return (
        <PageLayout
            title="虫情风险评估"
            breadcrumb={[{ title: '风险评估' }]}
        >
            <Row gutter={[16, 16]}>
                <Col xs={24} xl={9}>
                    <Card
                        title={
                            <Space>
                                <ExperimentOutlined />
                                <span>评估参数</span>
                            </Space>
                        }
                        extra={
                            <Button
                                type="link"
                                icon={<ReloadOutlined />}
                                onClick={handleReset}
                            >
                                重置
                            </Button>
                        }
                    >
                        {knowledgeError && (
                            <Alert
                                type="warning"
                                showIcon
                                style={{ marginBottom: 12 }}
                                message={knowledgeError}
                            />
                        )}

                        <Form
                            form={form}
                            layout="vertical"
                            initialValues={{
                                plot_id: prefill?.plot_id ?? '',
                                crop: prefill?.crop ?? '水稻',
                                growth_stage:
                                    prefill?.growth_stage ?? '分蘖期',
                                items:
                                    prefill?.items && prefill.items.length > 0
                                        ? prefill.items
                                        : [
                                              {
                                                  pest_name: '',
                                                  count: 1,
                                                  confidence: 0.9,
                                              },
                                          ],
                                history: [],
                            }}
                        >
                            <Row gutter={12}>
                                <Col xs={24} sm={12}>
                                    <Form.Item
                                        name="plot_id"
                                        label="地块编号"
                                        rules={[
                                            {
                                                required: true,
                                                message: '请填写地块编号',
                                            },
                                        ]}
                                    >
                                        <Input placeholder="如 A-03" />
                                    </Form.Item>
                                </Col>
                                <Col xs={24} sm={12}>
                                    <Form.Item
                                        name="crop"
                                        label="作物"
                                        rules={[
                                            {
                                                required: true,
                                                message: '请选择作物',
                                            },
                                        ]}
                                    >
                                        <Select options={CROP_OPTIONS} />
                                    </Form.Item>
                                </Col>
                            </Row>

                            <Form.Item
                                name="growth_stage"
                                label="生育期"
                                rules={[
                                    {
                                        required: true,
                                        message: '请选择生育期',
                                    },
                                ]}
                            >
                                <Select options={STAGE_OPTIONS} />
                            </Form.Item>

                            <Divider orientation="left" style={{ margin: '8px 0' }}>
                                害虫检测项
                            </Divider>

                            <Form.List
                                name="items"
                                rules={[
                                    {
                                        validator: async (_, items) => {
                                            if (!items || items.length === 0) {
                                                throw new Error(
                                                    '至少填写一个害虫检测项'
                                                )
                                            }
                                        },
                                    },
                                ]}
                            >
                                {(fields, { add, remove }, { errors }) => (
                                    <>
                                        {fields.map((field) => (
                                            <Card
                                                key={field.key}
                                                size="small"
                                                style={{ marginBottom: 8 }}
                                            >
                                                <Row gutter={8}>
                                                    <Col span={24}>
                                                        <Form.Item
                                                            name={[
                                                                field.name,
                                                                'pest_name',
                                                            ]}
                                                            label="害虫名称"
                                                            rules={[
                                                                {
                                                                    required:
                                                                        true,
                                                                    message:
                                                                        '请选择或输入害虫名称',
                                                                },
                                                            ]}
                                                            style={{
                                                                marginBottom: 8,
                                                            }}
                                                        >
                                                            <AutoComplete
                                                                options={
                                                                    pestOptions
                                                                }
                                                                placeholder="如 稻飞虱 / rice planthopper"
                                                                filterOption={(
                                                                    input,
                                                                    option
                                                                ) =>
                                                                    String(
                                                                        option?.value ??
                                                                            ''
                                                                    )
                                                                        .toLowerCase()
                                                                        .includes(
                                                                            input.toLowerCase()
                                                                        )
                                                                }
                                                            />
                                                        </Form.Item>
                                                    </Col>
                                                    <Col xs={24} sm={9}>
                                                        <Form.Item
                                                            name={[
                                                                field.name,
                                                                'count',
                                                            ]}
                                                            label="数量（头）"
                                                            rules={[
                                                                {
                                                                    required:
                                                                        true,
                                                                    message:
                                                                        '请填写数量',
                                                                },
                                                                {
                                                                    type: 'number',
                                                                    min: 0,
                                                                    message:
                                                                        '数量不能为负数',
                                                                },
                                                            ]}
                                                            style={{
                                                                marginBottom: 0,
                                                            }}
                                                        >
                                                            <InputNumber
                                                                min={0}
                                                                max={1000000}
                                                                precision={0}
                                                                style={{
                                                                    width: '100%',
                                                                }}
                                                            />
                                                        </Form.Item>
                                                    </Col>
                                                    <Col xs={24} sm={9}>
                                                        <Form.Item
                                                            name={[
                                                                field.name,
                                                                'confidence',
                                                            ]}
                                                            label="置信度（0-1）"
                                                            rules={[
                                                                {
                                                                    required:
                                                                        true,
                                                                    message:
                                                                        '请填写置信度',
                                                                },
                                                                {
                                                                    type: 'number',
                                                                    min: 0,
                                                                    max: 1,
                                                                    message:
                                                                        '置信度必须在 0 到 1 之间',
                                                                },
                                                            ]}
                                                            style={{
                                                                marginBottom: 0,
                                                            }}
                                                        >
                                                            <InputNumber
                                                                min={0}
                                                                max={1}
                                                                step={0.01}
                                                                precision={2}
                                                                style={{
                                                                    width: '100%',
                                                                }}
                                                            />
                                                        </Form.Item>
                                                    </Col>
                                                    <Col
                                                        xs={24}
                                                        sm={6}
                                                        style={{
                                                            display: 'flex',
                                                            alignItems: 'end',
                                                        }}
                                                    >
                                                        <Button
                                                            type="text"
                                                            danger
                                                            icon={
                                                                <MinusCircleOutlined />
                                                            }
                                                            onClick={() =>
                                                                remove(
                                                                    field.name
                                                                )
                                                            }
                                                        >
                                                            移除
                                                        </Button>
                                                    </Col>
                                                </Row>
                                            </Card>
                                        ))}
                                        <Button
                                            type="dashed"
                                            block
                                            icon={<PlusOutlined />}
                                            onClick={() =>
                                                add({
                                                    pest_name: '',
                                                    count: 1,
                                                    confidence: 0.9,
                                                })
                                            }
                                        >
                                            添加害虫
                                        </Button>
                                        <Form.ErrorList errors={errors} />
                                    </>
                                )}
                            </Form.List>

                            <Row gutter={12} style={{ marginTop: 12 }}>
                                <Col xs={12}>
                                    <Form.Item
                                        name="temperature"
                                        label="温度（℃，可选）"
                                    >
                                        <InputNumber
                                            min={-20}
                                            max={60}
                                            step={0.5}
                                            style={{ width: '100%' }}
                                        />
                                    </Form.Item>
                                </Col>
                                <Col xs={12}>
                                    <Form.Item
                                        name="humidity"
                                        label="湿度（%，可选）"
                                    >
                                        <InputNumber
                                            min={0}
                                            max={100}
                                            step={1}
                                            style={{ width: '100%' }}
                                        />
                                    </Form.Item>
                                </Col>
                            </Row>

                            <Divider orientation="left" style={{ margin: '8px 0' }}>
                                近 7 天历史（可选）
                            </Divider>

                            <Form.List name="history">
                                {(fields, { add, remove }) => (
                                    <>
                                        {fields.map(({ key, name, ...restField }) => (
                                            <Row
                                                key={key}
                                                gutter={8}
                                                align="middle"
                                                style={{ marginBottom: 8 }}
                                            >
                                                <Col xs={14}>
                                                    <Form.Item
                                                        {...restField}
                                                        name={[name, 'date']}
                                                        style={{ marginBottom: 0 }}
                                                        rules={[
                                                            {
                                                                required: true,
                                                                message:
                                                                    '请选择日期',
                                                            },
                                                        ]}
                                                    >
                                                        <DatePicker
                                                            style={{
                                                                width: '100%',
                                                            }}
                                                            placeholder="检测日期"
                                                        />
                                                    </Form.Item>
                                                </Col>
                                                <Col xs={7}>
                                                    <Form.Item
                                                        {...restField}
                                                        name={[name, 'count']}
                                                        style={{ marginBottom: 0 }}
                                                        rules={[
                                                            {
                                                                required: true,
                                                                message:
                                                                    '请填写数量',
                                                            },
                                                            {
                                                                type: 'number',
                                                                min: 0,
                                                                message:
                                                                    '历史数量不能为负数',
                                                            },
                                                        ]}
                                                    >
                                                        <InputNumber
                                                            min={0}
                                                            precision={0}
                                                            placeholder="数量"
                                                            style={{
                                                                width: '100%',
                                                            }}
                                                        />
                                                    </Form.Item>
                                                </Col>
                                                <Col xs={3}>
                                                    <Button
                                                        type="text"
                                                        danger
                                                        icon={
                                                            <MinusCircleOutlined />
                                                        }
                                                        onClick={() =>
                                                            remove(name)
                                                        }
                                                    />
                                                </Col>
                                            </Row>
                                        ))}
                                        <Button
                                            type="dashed"
                                            block
                                            icon={<PlusOutlined />}
                                            onClick={() => add()}
                                        >
                                            添加历史检测点
                                        </Button>
                                    </>
                                )}
                            </Form.List>

                            <Form.Item style={{ marginTop: 16 }}>
                                <Space>
                                    <Button
                                        type="primary"
                                        loading={loading}
                                        onClick={() => {
                                            void handleSubmit()
                                        }}
                                    >
                                        开始评估
                                    </Button>
                                    <Text type="secondary">
                                        评估结果会持久化为预警记录
                                    </Text>
                                </Space>
                            </Form.Item>
                        </Form>
                    </Card>
                </Col>

                <Col xs={24} xl={15}>
                    <Space
                        direction="vertical"
                        size="middle"
                        style={{ width: '100%' }}
                    >
                        {error && (
                            <Alert
                                type="error"
                                showIcon
                                message="风险评估失败"
                                description={error}
                            />
                        )}

                        {alertId && (
                            <Card size="small">
                                <Space wrap>
                                    <Tag color="blue">预警 ID：{alertId}</Tag>
                                    <RiskBadge
                                        level={advice?.risk_level}
                                        score={advice?.risk_score}
                                        showScore
                                    />
                                    {canCreateWorkOrder ? (
                                        <Link
                                            to={`/work-orders?alert_id=${encodeURIComponent(
                                                alertId
                                            )}`}
                                        >
                                            <Button type="primary" size="small">
                                                前往工单中心创建处置工单
                                            </Button>
                                        </Link>
                                    ) : (
                                        <Text type="secondary">
                                            如需处置工单，请联系农技人员
                                        </Text>
                                    )}
                                </Space>
                            </Card>
                        )}

                        {!advice && !loading && !error && (
                            <Card>
                                <Paragraph type="secondary">
                                    填写左侧参数并点击“开始评估”，系统将结合知识库
                                    计算四级风险、给出可解释原因与 6
                                    部分处置建议。
                                </Paragraph>
                            </Card>
                        )}

                        <AdviceCard
                            advice={advice}
                            roleView={roleView}
                            loading={loading}
                        />
                    </Space>
                </Col>
            </Row>
        </PageLayout>
    )
}

export default RiskAssessment
