import React, { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
    Alert,
    Button,
    Card,
    Checkbox,
    Col,
    Empty,
    Form,
    Input,
    InputNumber,
    Modal,
    Row,
    Select,
    Space,
    Statistic,
    Table,
    Tag,
    Typography,
    message,
} from 'antd'
import {
    CheckCircleOutlined,
    PlusOutlined,
    ReloadOutlined,
    SearchOutlined,
    ToolOutlined,
} from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import { PageLayout } from '../../components/layout'
import WorkOrderDrawer from '../../components/workorder/WorkOrderDrawer'
import RiskBadge from '../../components/risk/RiskBadge'
import { useAuth } from '../../hooks/useAuth'
import {
    createWorkOrder,
    getWorkOrder,
    getWorkOrderStats,
    listWorkOrders,
} from '../../services/workOrderService'
import { listUsers } from '../../services/admin'
import { getFriendlyErrorMessage } from '../../services/errorHandler'
import {
    EFFECTIVENESS_LABELS,
    WORK_ORDER_PRIORITY_COLORS,
    WORK_ORDER_PRIORITY_LABELS,
    WORK_ORDER_STATUS_COLORS,
    WORK_ORDER_STATUS_LABELS,
} from '../../types/workOrder'
import type {
    WorkOrder,
    WorkOrderStats,
    WorkOrderStatus,
} from '../../types/workOrder'
import type { AssigneeOption } from '../../components/workorder/WorkOrderDrawer'

const { Text } = Typography

interface CreateFormValues {
    alert_id: string
    priority: number
    assignee_id?: number
}

interface AdminUserLite {
    id: number
    email: string
    username?: string
    role: string
}

const ROLE_LABELS: Record<string, string> = {
    admin: '管理员',
    operator: '操作员',
    expert: '农技专家',
    user: '普通用户',
}

const formatDateTime = (value?: string | null): string => {
    if (!value) return '-'
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return value
    return date.toLocaleString('zh-CN', { hour12: false })
}

/** 完成率兼容 0-1 小数与 0-100 百分数两种返回 */
const formatRate = (value: number): string => {
    if (!Number.isFinite(value)) return '-'
    const rate = value <= 1 ? value * 100 : value
    return `${rate.toFixed(1)}%`
}

const isOverdue = (order: WorkOrder): boolean => {
    if (!order.due_at) return false
    if (order.status === 'closed' || order.status === 'cancelled') return false
    const due = new Date(order.due_at).getTime()
    return Number.isFinite(due) && due < Date.now()
}

/**
 * 工单中心：列表筛选、从预警创建、统计卡片，配合抽屉完成
 * 指派 / 现场复核 / 照片上传 / 关闭 / 取消。
 */
const WorkOrders: React.FC = () => {
    const { user } = useAuth()
    const role = user?.role ?? 'user'
    const [searchParams] = useSearchParams()
    const alertIdFromQuery = searchParams.get('alert_id') ?? ''

    const [orders, setOrders] = useState<WorkOrder[]>([])
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState<string | null>(null)
    const [status, setStatus] = useState<WorkOrderStatus | ''>('')
    const [plotId, setPlotId] = useState('')
    const [mine, setMine] = useState(false)

    const [stats, setStats] = useState<WorkOrderStats | null>(null)
    const [statsLoading, setStatsLoading] = useState(false)
    const [statsError, setStatsError] = useState<string | null>(null)

    const [drawerOpen, setDrawerOpen] = useState(false)
    const [selected, setSelected] = useState<WorkOrder | null>(null)
    const [detailLoading, setDetailLoading] = useState(false)

    const [createOpen, setCreateOpen] = useState(false)
    const [creating, setCreating] = useState(false)
    const [createForm] = Form.useForm<CreateFormValues>()
    const [assigneeOptions, setAssigneeOptions] = useState<AssigneeOption[]>([])

    const canManage = Boolean(user?.is_superuser) ||
        role === 'operator' ||
        role === 'expert' ||
        role === 'admin'
    const canAssign = Boolean(user?.is_superuser) ||
        role === 'admin' ||
        role === 'expert'

    const loadOrders = useCallback(async () => {
        setLoading(true)
        setError(null)
        try {
            const data = await listWorkOrders({
                status: status || undefined,
                plot_id: plotId,
                mine,
            })
            setOrders(data)
        } catch (requestError) {
            setError(getFriendlyErrorMessage(requestError))
            setOrders([])
        } finally {
            setLoading(false)
        }
    }, [mine, plotId, status])

    const loadStats = useCallback(async () => {
        if (!canManage) return
        setStatsLoading(true)
        setStatsError(null)
        try {
            setStats(await getWorkOrderStats())
        } catch (requestError) {
            setStatsError(getFriendlyErrorMessage(requestError))
        } finally {
            setStatsLoading(false)
        }
    }, [canManage])

    useEffect(() => {
        void loadOrders()
    }, [loadOrders])

    useEffect(() => {
        void loadStats()
    }, [loadStats])

    // 管理员可加载用户下拉用于指派
    useEffect(() => {
        if (role !== 'admin') {
            setAssigneeOptions([])
            return
        }
        let active = true
        listUsers(1, 100)
            .then((data: unknown) => {
                if (!active) return
                const payload = data as { items?: AdminUserLite[] }
                const items = Array.isArray(payload.items) ? payload.items : []
                setAssigneeOptions(
                    items
                        .filter((item) =>
                            ['operator', 'expert', 'admin'].includes(item.role)
                        )
                        .map((item) => ({
                            value: item.id,
                            label: `${
                                item.username || item.email
                            }（${ROLE_LABELS[item.role] ?? item.role}）`,
                        }))
                )
            })
            .catch(() => {
                if (active) setAssigneeOptions([])
            })
        return () => {
            active = false
        }
    }, [role])

    const refreshAll = useCallback(async () => {
        await Promise.all([loadOrders(), loadStats()])
    }, [loadOrders, loadStats])

    // 抽屉内操作成功后：刷新列表、统计与当前工单详情
    const refreshAfterChange = useCallback(async () => {
        await refreshAll()
        if (selected?.id) {
            try {
                const detail = await getWorkOrder(selected.id)
                if (detail) setSelected(detail)
            } catch {
                // 详情刷新失败时保留抽屉内已有数据，列表刷新仍生效
            }
        }
    }, [refreshAll, selected?.id])

    const handleSearch = () => {
        void loadOrders()
    }

    const handleResetFilters = () => {
        setStatus('')
        setPlotId('')
        setMine(false)
    }

    const openDetail = async (order: WorkOrder) => {
        setSelected(order)
        setDrawerOpen(true)
        setDetailLoading(true)
        try {
            const detail = await getWorkOrder(order.id)
            if (detail) setSelected(detail)
        } catch (requestError) {
            message.error(getFriendlyErrorMessage(requestError))
        } finally {
            setDetailLoading(false)
        }
    }

    const handleCreate = async () => {
        let values: CreateFormValues
        try {
            values = await createForm.validateFields()
        } catch {
            return
        }
        setCreating(true)
        try {
            const created = await createWorkOrder({
                alert_id: values.alert_id.trim(),
                priority: values.priority,
                assignee_id:
                    values.assignee_id === undefined
                        ? undefined
                        : Number(values.assignee_id),
            })
            message.success('工单创建成功')
            setCreateOpen(false)
            createForm.resetFields()
            await refreshAll()
            if (created.id) {
                await openDetail(created)
            }
        } catch (requestError) {
            message.error(getFriendlyErrorMessage(requestError))
        } finally {
            setCreating(false)
        }
    }

    const openCreate = () => {
        setCreateOpen(true)
    }

    const statusOptions = useMemo(
        () =>
            (
                Object.keys(WORK_ORDER_STATUS_LABELS) as WorkOrderStatus[]
            ).map((value) => ({
                value,
                label: WORK_ORDER_STATUS_LABELS[value],
            })),
        []
    )

    const columns: ColumnsType<WorkOrder> = [
        {
            title: '工单',
            dataIndex: 'id',
            width: 160,
            render: (value: string, record) => (
                <Space direction="vertical" size={0}>
                    <Text strong ellipsis style={{ maxWidth: 140 }}>
                        {value || '-'}
                    </Text>
                    {record.title && (
                        <Text type="secondary" style={{ fontSize: 12 }}>
                            {record.title}
                        </Text>
                    )}
                </Space>
            ),
        },
        { title: '地块', dataIndex: 'plot_id', width: 100 },
        { title: '害虫', dataIndex: 'pest_name', width: 120 },
        {
            title: '风险等级',
            dataIndex: 'risk_level',
            width: 100,
            render: (_, record) => <RiskBadge level={record.risk_level} />,
        },
        {
            title: '优先级',
            dataIndex: 'priority',
            width: 90,
            render: (value: number) => (
                <Tag color={WORK_ORDER_PRIORITY_COLORS[value] ?? 'default'}>
                    {WORK_ORDER_PRIORITY_LABELS[value] ?? `P${value}`}
                </Tag>
            ),
        },
        {
            title: '状态',
            dataIndex: 'status',
            width: 100,
            render: (value: WorkOrderStatus) => (
                <Tag color={WORK_ORDER_STATUS_COLORS[value]}>
                    {WORK_ORDER_STATUS_LABELS[value]}
                </Tag>
            ),
        },
        {
            title: '被指派人',
            dataIndex: 'assignee_name',
            width: 120,
            render: (value: string | null, record) =>
                value || (record.assignee_id ? `用户 ${record.assignee_id}` : '未指派'),
        },
        {
            title: '创建时间',
            dataIndex: 'created_at',
            width: 170,
            render: (value: string) => formatDateTime(value),
        },
        {
            title: '截止时间',
            dataIndex: 'due_at',
            width: 170,
            render: (value: string | null, record) => (
                <Text type={isOverdue(record) ? 'danger' : undefined}>
                    {formatDateTime(value)}
                    {isOverdue(record) ? '（已逾期）' : ''}
                </Text>
            ),
        },
        {
            title: '操作',
            key: 'action',
            width: 90,
            fixed: 'right',
            render: (_, record) => (
                <Button
                    type="link"
                    onClick={() => {
                        void openDetail(record)
                    }}
                >
                    详情
                </Button>
            ),
        },
    ]

    const effectivenessTags = stats
        ? Object.entries(stats.effectiveness_distribution ?? {}).map(
              ([key, value]) => (
                  <Tag key={key} color="blue">
                      {EFFECTIVENESS_LABELS[key] ?? key}：{value}
                  </Tag>
              )
          )
        : []

    return (
        <PageLayout title="工单中心" breadcrumb={[{ title: '工单中心' }]}>
            <Space direction="vertical" size="middle" style={{ width: '100%' }}>
                {statsError && (
                    <Alert
                        type="warning"
                        showIcon
                        message="统计信息加载失败"
                        description={statsError}
                    />
                )}

                {canManage && (
                    <Row gutter={[16, 16]}>
                        <Col xs={12} md={6} lg={4}>
                            <Card size="small" loading={statsLoading}>
                                <Statistic
                                    title="工单总数"
                                    value={stats?.total ?? 0}
                                    suffix="单"
                                />
                            </Card>
                        </Col>
                        <Col xs={12} md={6} lg={4}>
                            <Card size="small" loading={statsLoading}>
                                <Statistic
                                    title="完成率"
                                    value={formatRate(stats?.completion_rate ?? 0)}
                                    prefix={<CheckCircleOutlined />}
                                />
                            </Card>
                        </Col>
                        <Col xs={12} md={6} lg={4}>
                            <Card size="small" loading={statsLoading}>
                                <Statistic
                                    title="平均关闭时长"
                                    value={Number(
                                        (stats?.average_close_hours ?? 0).toFixed(
                                            1
                                        )
                                    )}
                                    suffix="小时"
                                />
                            </Card>
                        </Col>
                        <Col xs={12} md={6} lg={4}>
                            <Card size="small" loading={statsLoading}>
                                <Statistic
                                    title="逾期工单"
                                    value={stats?.overdue ?? 0}
                                    suffix="单"
                                    valueStyle={{
                                        color:
                                            (stats?.overdue ?? 0) > 0
                                                ? '#cf1322'
                                                : undefined,
                                    }}
                                />
                            </Card>
                        </Col>
                        <Col xs={24} md={12} lg={8}>
                            <Card size="small" loading={statsLoading}>
                                <Space direction="vertical" size={4}>
                                    <Text type="secondary">效果分布</Text>
                                    {effectivenessTags.length > 0 ? (
                                        <Space wrap>{effectivenessTags}</Space>
                                    ) : (
                                        <Text type="secondary">暂无数据</Text>
                                    )}
                                </Space>
                            </Card>
                        </Col>
                    </Row>
                )}

                {canManage &&
                    stats &&
                    (stats.repeat_alerts?.length ?? 0) > 0 && (
                        <Alert
                            type="warning"
                            showIcon
                            message="重复预警地块（7 天内同地块同害虫 ≥2 次）"
                            description={
                                <Space wrap>
                                    {stats.repeat_alerts.map((item, index) => (
                                        <Tag
                                            color="volcano"
                                            key={`${item.plot_id}-${item.pest_name}-${index}`}
                                        >
                                            {item.plot_id} / {item.pest_name}：{item.count} 次
                                        </Tag>
                                    ))}
                                </Space>
                            }
                        />
                    )}

                <Card size="small">
                    <Row gutter={[12, 12]} align="middle">
                        <Col xs={24} sm={8} md={4}>
                            <Select
                                allowClear
                                style={{ width: '100%' }}
                                placeholder="按状态筛选"
                                value={status || undefined}
                                options={statusOptions}
                                onChange={(value) =>
                                    setStatus((value as WorkOrderStatus) ?? '')
                                }
                            />
                        </Col>
                        <Col xs={24} sm={8} md={4}>
                            <Input
                                allowClear
                                placeholder="地块编号"
                                value={plotId}
                                onChange={(event) =>
                                    setPlotId(event.target.value)
                                }
                                onPressEnter={handleSearch}
                            />
                        </Col>
                        {canManage && role !== 'admin' && (
                            <Col xs={12} sm={4} md={3}>
                                <Checkbox
                                    checked={mine}
                                    onChange={(event) =>
                                        setMine(event.target.checked)
                                    }
                                >
                                    只看我的
                                </Checkbox>
                            </Col>
                        )}
                        <Col xs={24} sm={12} md={5}>
                            <Space>
                                <Button
                                    type="primary"
                                    icon={<SearchOutlined />}
                                    loading={loading}
                                    onClick={handleSearch}
                                >
                                    查询
                                </Button>
                                <Button
                                    icon={<ReloadOutlined />}
                                    onClick={handleResetFilters}
                                >
                                    重置
                                </Button>
                            </Space>
                        </Col>
                        <Col xs={24} md={5} style={{ textAlign: 'right' }}>
                            <Button
                                type="primary"
                                icon={<PlusOutlined />}
                                disabled={!canManage}
                                onClick={openCreate}
                            >
                                从预警创建工单
                            </Button>
                        </Col>
                    </Row>
                </Card>

                {alertIdFromQuery && (
                    <Alert
                        type="info"
                        showIcon
                        message={`已从预警 ${alertIdFromQuery} 进入，可点击“从预警创建工单”完成创建`}
                    />
                )}

                {error && (
                    <Alert
                        type="error"
                        showIcon
                        message="工单列表加载失败"
                        description={error}
                        action={
                            <Button size="small" onClick={handleSearch}>
                                重试
                            </Button>
                        }
                    />
                )}

                <Card size="small">
                    <Table<WorkOrder>
                        rowKey="id"
                        size="middle"
                        loading={loading}
                        columns={columns}
                        dataSource={orders}
                        scroll={{ x: 1200 }}
                        locale={{
                            emptyText: (
                                <Empty description="暂无工单，可从预警创建处置工单" />
                            ),
                        }}
                        pagination={{
                            pageSize: 10,
                            showSizeChanger: false,
                            showTotal: (total) => `共 ${total} 条工单`,
                        }}
                    />
                </Card>
            </Space>

            <WorkOrderDrawer
                open={drawerOpen}
                order={selected}
                loading={detailLoading}
                assigneeOptions={canAssign ? assigneeOptions : []}
                onClose={() => setDrawerOpen(false)}
                onChanged={refreshAfterChange}
            />

            <Modal
                title={
                    <Space>
                        <ToolOutlined />
                        <span>从预警创建工单</span>
                    </Space>
                }
                open={createOpen}
                onCancel={() => setCreateOpen(false)}
                onOk={() => {
                    void handleCreate()
                }}
                okText="创建工单"
                cancelText="取消"
                confirmLoading={creating}
                destroyOnClose
                afterOpenChange={(visible) => {
                    if (visible) {
                        createForm.setFieldsValue({
                            alert_id: alertIdFromQuery,
                            priority: 2,
                        })
                    }
                }}
                afterClose={() => createForm.resetFields()}
            >
                <Form
                    form={createForm}
                    layout="vertical"
                    initialValues={{ priority: 2, alert_id: alertIdFromQuery }}
                >
                    <Form.Item
                        name="alert_id"
                        label="预警 ID"
                        rules={[
                            { required: true, message: '请填写预警 ID' },
                        ]}
                        extra="可在风险评估页完成后获取预警 ID"
                    >
                        <Input placeholder="预警 ID" />
                    </Form.Item>
                    <Form.Item
                        name="priority"
                        label="优先级"
                        rules={[{ required: true, message: '请选择优先级' }]}
                    >
                        <Select
                            options={Object.entries(
                                WORK_ORDER_PRIORITY_LABELS
                            ).map(([value, label]) => ({
                                value: Number(value),
                                label,
                            }))}
                        />
                    </Form.Item>
                    <Form.Item
                        name="assignee_id"
                        label="被指派人（可选）"
                        extra="被指派人需为操作员或农技专家；也可创建后再指派。"
                    >
                        {assigneeOptions.length > 0 ? (
                            <Select
                                allowClear
                                showSearch
                                optionFilterProp="label"
                                placeholder="选择操作员/农技专家"
                                options={assigneeOptions}
                            />
                        ) : (
                            <InputNumber
                                min={1}
                                max={999999}
                                precision={0}
                                placeholder="用户 ID（可选）"
                                style={{ width: '100%' }}
                            />
                        )}
                    </Form.Item>
                </Form>
            </Modal>
        </PageLayout>
    )
}

export default WorkOrders
