import React, { useEffect, useState } from 'react'
import {
    Alert,
    Button,
    Descriptions,
    Divider,
    Drawer,
    Empty,
    Form,
    Input,
    InputNumber,
    Modal,
    Select,
    Space,
    Spin,
    Tag,
    Typography,
    message,
} from 'antd'
import RiskBadge from '../risk/RiskBadge'
import PhotoUploader from './PhotoUploader'
import ReviewForm from './ReviewForm'
import { useAuth } from '../../hooks/useAuth'
import { getFriendlyErrorMessage } from '../../services/errorHandler'
import {
    assignWorkOrder,
    cancelWorkOrder,
    closeWorkOrder,
    submitReview,
    uploadPhotos,
} from '../../services/workOrderService'
import {
    EFFECTIVENESS_LABELS,
    WORK_ORDER_PRIORITY_COLORS,
    WORK_ORDER_PRIORITY_LABELS,
    WORK_ORDER_STATUS_COLORS,
    WORK_ORDER_STATUS_LABELS,
} from '../../types/workOrder'
import type {
    CloseWorkOrderPayload,
    SubmitReviewPayload,
    WorkOrder,
    WorkOrderEffectiveness,
} from '../../types/workOrder'

const { Text, Paragraph } = Typography

/** 可指派人下拉选项 */
export interface AssigneeOption {
    value: number
    label: string
}

type DrawerAction = 'assign' | 'review' | 'close' | 'cancel' | null

interface AssignFormValues {
    assignee_id: number
}

interface CloseFormValues {
    close_note: string
    effectiveness: WorkOrderEffectiveness
}

interface CancelFormValues {
    reason: string
}

interface WorkOrderDrawerProps {
    /** 是否打开 */
    open: boolean
    /** 当前工单（由列表刷新后回传） */
    order: WorkOrder | null
    /** 详情加载中 */
    loading?: boolean
    /** 管理员可用的被指派人选项；非管理员可留空，改为输入用户 ID */
    assigneeOptions?: AssigneeOption[]
    /** 关闭抽屉 */
    onClose: () => void
    /** 操作成功后刷新列表/详情 */
    onChanged: () => void | Promise<void>
}

const formatDateTime = (value?: string | null): string => {
    if (!value) return '-'
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return value
    return date.toLocaleString('zh-CN', { hour12: false })
}

/**
 * 工单详情抽屉：展示预警摘要、复核记录与照片，并按角色与状态提供
 * 指派 / 现场复核 / 上传处置照片 / 关闭 / 取消操作。
 */
const WorkOrderDrawer: React.FC<WorkOrderDrawerProps> = ({
    open,
    order,
    loading = false,
    assigneeOptions = [],
    onClose,
    onChanged,
}) => {
    const { user } = useAuth()
    const role = (user?.is_superuser
        ? 'admin'
        : (user?.role ?? 'user')) as 'user' | 'operator' | 'expert' | 'admin'
    const currentUserId = user?.id ? String(user.id) : null

    const [activeAction, setActiveAction] = useState<DrawerAction>(null)
    const [submitting, setSubmitting] = useState(false)
    const [photoUrls, setPhotoUrls] = useState<string[]>([])
    const [assignForm] = Form.useForm<AssignFormValues>()
    const [closeForm] = Form.useForm<CloseFormValues>()
    const [cancelForm] = Form.useForm<CancelFormValues>()

    useEffect(() => {
        setPhotoUrls(order?.photos_after ?? [])
    }, [order?.photos_after])

    if (!open) {
        return null
    }

    const isAssignee =
        order?.assignee_id !== null &&
        order?.assignee_id !== undefined &&
        currentUserId !== null &&
        String(order.assignee_id) === currentUserId

    const canAssign =
        (role === 'admin' || role === 'expert') && order?.status === 'created'
    const canReview = isAssignee && order?.status === 'assigned'
    const canUpload = isAssignee && order?.status === 'in_progress'
    const canClose =
        (isAssignee || role === 'admin') && order?.status === 'in_progress'
    const canCancel =
        role === 'admin' &&
        order !== null &&
        ['created', 'assigned', 'in_progress'].includes(order.status)

    const refresh = async () => {
        await onChanged()
    }

    const handleAssign = async () => {
        if (!order) return
        const values = await assignForm.validateFields()
        setSubmitting(true)
        try {
            await assignWorkOrder(order.id, Number(values.assignee_id))
            message.success('工单已指派')
            setActiveAction(null)
            assignForm.resetFields()
            await refresh()
        } catch (error) {
            message.error(getFriendlyErrorMessage(error))
        } finally {
            setSubmitting(false)
        }
    }

    const handleReview = async (payload: SubmitReviewPayload) => {
        if (!order) return
        try {
            await submitReview(order.id, payload)
            message.success('现场复核记录已提交')
            setActiveAction(null)
            await refresh()
        } catch (error) {
            message.error(getFriendlyErrorMessage(error))
            throw error
        }
    }

    const handleClose = async () => {
        if (!order) return
        const values = await closeForm.validateFields()
        const payload: CloseWorkOrderPayload = {
            close_note: values.close_note.trim(),
            effectiveness: values.effectiveness,
        }
        setSubmitting(true)
        try {
            await closeWorkOrder(order.id, payload)
            message.success('工单已关闭')
            setActiveAction(null)
            closeForm.resetFields()
            await refresh()
        } catch (error) {
            message.error(getFriendlyErrorMessage(error))
        } finally {
            setSubmitting(false)
        }
    }

    const handleCancel = async () => {
        if (!order) return
        const values = await cancelForm.validateFields()
        setSubmitting(true)
        try {
            await cancelWorkOrder(order.id, values.reason.trim())
            message.success('工单已取消')
            setActiveAction(null)
            cancelForm.resetFields()
            await refresh()
        } catch (error) {
            message.error(getFriendlyErrorMessage(error))
        } finally {
            setSubmitting(false)
        }
    }

    const uploadAfterPhoto = async (file: File): Promise<string[]> => {
        if (!order) return []
        const urls = await uploadPhotos(order.id, [file])
        await refresh()
        return urls
    }

    const beforePhotos = Array.from(
        new Set([
            ...(order?.photos_before ?? []),
            ...(order?.review_record?.photos_before ?? []),
        ])
    )

    const footer = (
        <Space wrap>
            {canAssign && (
                <Button type="primary" onClick={() => setActiveAction('assign')}>
                    指派工单
                </Button>
            )}
            {canReview && (
                <Button type="primary" onClick={() => setActiveAction('review')}>
                    填写现场复核
                </Button>
            )}
            {canClose && (
                <Button
                    type="primary"
                    ghost
                    onClick={() => setActiveAction('close')}
                >
                    关闭工单
                </Button>
            )}
            {canCancel && (
                <Button danger onClick={() => setActiveAction('cancel')}>
                    取消工单
                </Button>
            )}
            <Button onClick={onClose}>关闭</Button>
        </Space>
    )

    return (
        <Drawer
            title={
                <Space wrap>
                    <span>工单详情</span>
                    {order && (
                        <Tag
                            color={WORK_ORDER_STATUS_COLORS[order.status]}
                        >
                            {WORK_ORDER_STATUS_LABELS[order.status]}
                        </Tag>
                    )}
                    {order && <Text type="secondary">{order.id}</Text>}
                </Space>
            }
            width={720}
            open={open}
            onClose={onClose}
            footer={footer}
        >
            {loading ? (
                <div style={{ textAlign: 'center', padding: '48px 0' }}>
                    <Spin size="large" />
                    <p style={{ marginTop: 16 }}>正在加载工单详情...</p>
                </div>
            ) : !order ? (
                <Empty description="工单不存在或已被删除" />
            ) : (
                <Space direction="vertical" size="middle" style={{ width: '100%' }}>
                    <Descriptions
                        title="工单信息"
                        bordered
                        size="small"
                        column={{ xs: 1, sm: 2 }}
                    >
                        <Descriptions.Item label="工单状态">
                            <Tag color={WORK_ORDER_STATUS_COLORS[order.status]}>
                                {WORK_ORDER_STATUS_LABELS[order.status]}
                            </Tag>
                        </Descriptions.Item>
                        <Descriptions.Item label="优先级">
                            <Tag
                                color={
                                    WORK_ORDER_PRIORITY_COLORS[order.priority] ??
                                    'default'
                                }
                            >
                                {WORK_ORDER_PRIORITY_LABELS[order.priority] ??
                                    `P${order.priority}`}
                            </Tag>
                        </Descriptions.Item>
                        <Descriptions.Item label="地块">
                            {order.plot_id}
                        </Descriptions.Item>
                        <Descriptions.Item label="害虫">
                            {order.pest_name}
                        </Descriptions.Item>
                        <Descriptions.Item label="风险等级">
                            <RiskBadge level={order.risk_level} />
                        </Descriptions.Item>
                        <Descriptions.Item label="被指派人">
                            {order.assignee_name ||
                                (order.assignee_id
                                    ? `用户 ${order.assignee_id}`
                                    : '未指派')}
                            {order.assignee_role
                                ? `（${order.assignee_role}）`
                                : ''}
                        </Descriptions.Item>
                        <Descriptions.Item label="创建时间">
                            {formatDateTime(order.created_at)}
                        </Descriptions.Item>
                        <Descriptions.Item label="截止时间">
                            {formatDateTime(order.due_at)}
                        </Descriptions.Item>
                        <Descriptions.Item label="指派时间">
                            {formatDateTime(order.assigned_at)}
                        </Descriptions.Item>
                        <Descriptions.Item label="关闭时间">
                            {formatDateTime(order.closed_at)}
                        </Descriptions.Item>
                        <Descriptions.Item label="处置效果">
                            {order.effectiveness
                                ? EFFECTIVENESS_LABELS[order.effectiveness] ??
                                  order.effectiveness
                                : '-'}
                        </Descriptions.Item>
                        <Descriptions.Item label="取消原因">
                            {order.cancel_reason || '-'}
                        </Descriptions.Item>
                        <Descriptions.Item label="关联预警" span={2}>
                            {order.alert_id ? (
                                <Tag color="blue">{order.alert_id}</Tag>
                            ) : (
                                '无'
                            )}
                        </Descriptions.Item>
                        {(order.title || order.description) && (
                            <Descriptions.Item label="工单说明" span={2}>
                                {order.description || order.title}
                            </Descriptions.Item>
                        )}
                    </Descriptions>

                    {order.alert && (
                        <Alert
                            type="warning"
                            showIcon
                            message={
                                <Space wrap>
                                    <span>关联预警</span>
                                    <RiskBadge
                                        level={order.alert.risk_level}
                                        score={order.alert.risk_score}
                                        showScore
                                    />
                                </Space>
                            }
                            description={`地块 ${
                                order.alert.plot_id
                            }，${order.alert.crop || ''}${
                                order.alert.growth_stage || ''
                            }，创建于 ${formatDateTime(
                                order.alert.created_at
                            )}`}
                        />
                    )}

                    {order.review_record && (
                        <>
                            <Divider orientation="left" style={{ margin: 0 }}>
                                现场复核记录
                            </Divider>
                            <Descriptions
                                bordered
                                size="small"
                                column={{ xs: 1, sm: 2 }}
                            >
                                <Descriptions.Item label="复核说明" span={2}>
                                    <Paragraph style={{ margin: 0 }}>
                                        {order.review_record.notes || '无'}
                                    </Paragraph>
                                </Descriptions.Item>
                                <Descriptions.Item label="采样点数">
                                    {order.review_record.sample_points}
                                </Descriptions.Item>
                                <Descriptions.Item label="观察数量">
                                    {order.review_record.observed_count} 头
                                </Descriptions.Item>
                                {order.review_record.reviewer_name && (
                                    <Descriptions.Item label="复核人">
                                        {order.review_record.reviewer_name}
                                    </Descriptions.Item>
                                )}
                                {order.review_record.reviewed_at && (
                                    <Descriptions.Item label="复核时间">
                                        {formatDateTime(
                                            order.review_record.reviewed_at
                                        )}
                                    </Descriptions.Item>
                                )}
                            </Descriptions>
                        </>
                    )}

                    <Divider orientation="left" style={{ margin: 0 }}>
                        处置前照片
                    </Divider>
                    <PhotoUploader urls={beforePhotos} />

                    <Divider orientation="left" style={{ margin: 0 }}>
                        处置后照片
                    </Divider>
                    {canUpload ? (
                        <PhotoUploader
                            urls={photoUrls}
                            onChange={setPhotoUrls}
                            uploadFile={uploadAfterPhoto}
                        />
                    ) : (
                        <PhotoUploader urls={photoUrls} />
                    )}
                    {!canUpload && order.status === 'in_progress' && (
                        <Text type="secondary">
                            仅被指派人在“处置中”状态可上传处置后照片。
                        </Text>
                    )}

                    {order.close_note && (
                        <Alert
                            type="success"
                            showIcon
                            message="关闭说明"
                            description={order.close_note}
                        />
                    )}
                </Space>
            )}

            <Modal
                title="指派工单"
                open={activeAction === 'assign'}
                onCancel={() => setActiveAction(null)}
                onOk={() => {
                    void handleAssign()
                }}
                okText="确认指派"
                cancelText="取消"
                confirmLoading={submitting}
                destroyOnClose
            >
                <Form form={assignForm} layout="vertical">
                    <Form.Item
                        name="assignee_id"
                        label="被指派人"
                        rules={[
                            {
                                required: true,
                                message: '请选择或输入被指派人用户 ID',
                            },
                        ]}
                        extra="被指派人需为操作员或农技专家；指派后截止时间为 24 小时后。"
                    >
                        {assigneeOptions.length > 0 ? (
                            <Select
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
                                placeholder="请输入用户 ID"
                                style={{ width: '100%' }}
                            />
                        )}
                    </Form.Item>
                </Form>
            </Modal>

            <ReviewForm
                open={activeAction === 'review'}
                onSubmit={handleReview}
                onCancel={() => setActiveAction(null)}
            />

            <Modal
                title="关闭工单"
                open={activeAction === 'close'}
                onCancel={() => setActiveAction(null)}
                onOk={() => {
                    void handleClose()
                }}
                okText="确认关闭"
                cancelText="取消"
                confirmLoading={submitting}
                destroyOnClose
            >
                <Form form={closeForm} layout="vertical">
                    <Form.Item
                        name="effectiveness"
                        label="处置效果"
                        rules={[
                            { required: true, message: '请选择处置效果' },
                        ]}
                    >
                        <Select
                            placeholder="请选择处置效果"
                            options={Object.entries(EFFECTIVENESS_LABELS).map(
                                ([value, label]) => ({ value, label })
                            )}
                        />
                    </Form.Item>
                    <Form.Item
                        name="close_note"
                        label="关闭说明"
                        rules={[
                            {
                                required: true,
                                message: '请填写关闭说明',
                            },
                        ]}
                    >
                        <Input.TextArea
                            rows={3}
                            maxLength={500}
                            showCount
                            placeholder="说明处置措施、效果与后续复查安排"
                        />
                    </Form.Item>
                </Form>
            </Modal>

            <Modal
                title="取消工单"
                open={activeAction === 'cancel'}
                onCancel={() => setActiveAction(null)}
                onOk={() => {
                    void handleCancel()
                }}
                okText="确认取消"
                okButtonProps={{ danger: true }}
                cancelText="返回"
                confirmLoading={submitting}
                destroyOnClose
            >
                <Form form={cancelForm} layout="vertical">
                    <Form.Item
                        name="reason"
                        label="取消原因"
                        rules={[
                            {
                                required: true,
                                message: '请填写取消原因',
                            },
                        ]}
                    >
                        <Input.TextArea
                            rows={3}
                            maxLength={300}
                            showCount
                            placeholder="例如：重复工单、预警已自动解除"
                        />
                    </Form.Item>
                </Form>
            </Modal>
        </Drawer>
    )
}

export default WorkOrderDrawer
