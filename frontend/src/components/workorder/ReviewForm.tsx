import React, { useState } from 'react'
import { Button, Form, Input, InputNumber, Modal, Space, Typography } from 'antd'
import { MinusCircleOutlined, PlusOutlined } from '@ant-design/icons'
import type { SubmitReviewPayload } from '../../types/workOrder'

const { Text } = Typography

interface ReviewFormValues {
    notes: string
    sample_points: number
    observed_count: number
    photos_before?: string[]
}

interface ReviewFormProps {
    /** 是否打开 */
    open: boolean
    /** 提交实现（由调用方负责调用 API 与刷新） */
    onSubmit: (payload: SubmitReviewPayload) => Promise<void> | void
    /** 关闭回调 */
    onCancel: () => void
}

/**
 * 现场复核表单：必填复核说明、采样点数（>=1）、观察数量（>=0），
 * 可选补充现场照片链接（处置前照片）。
 */
const ReviewForm: React.FC<ReviewFormProps> = ({ open, onSubmit, onCancel }) => {
    const [form] = Form.useForm<ReviewFormValues>()
    const [submitting, setSubmitting] = useState(false)

    const handleOk = async () => {
        const values = await form.validateFields()
        const photos = (values.photos_before ?? []).filter(
            (url) => typeof url === 'string' && url.trim() !== ''
        )
        setSubmitting(true)
        try {
            await onSubmit({
                notes: values.notes.trim(),
                sample_points: values.sample_points,
                observed_count: values.observed_count,
                photos_before: photos.length > 0 ? photos : undefined,
            })
            form.resetFields()
        } catch {
            // 错误提示由调用方统一处理，此处保持弹窗打开以便修正
        } finally {
            setSubmitting(false)
        }
    }

    return (
        <Modal
            title="现场复核记录"
            open={open}
            onCancel={onCancel}
            onOk={() => {
                void handleOk()
            }}
            okText="提交复核"
            cancelText="取消"
            confirmLoading={submitting}
            afterClose={() => form.resetFields()}
        >
            <Form
                form={form}
                layout="vertical"
                initialValues={{ sample_points: 5, observed_count: 0 }}
            >
                <Form.Item
                    name="notes"
                    label="复核说明"
                    rules={[{ required: true, message: '请填写现场复核说明' }]}
                >
                    <Input.TextArea
                        rows={4}
                        maxLength={500}
                        showCount
                        placeholder="记录现场虫量、危害部位、天气与已采取的处置措施"
                    />
                </Form.Item>

                <Space size="large" wrap>
                    <Form.Item
                        name="sample_points"
                        label="采样点数"
                        rules={[
                            {
                                required: true,
                                message: '请填写采样点数',
                            },
                        ]}
                    >
                        <InputNumber min={1} max={100} precision={0} />
                    </Form.Item>
                    <Form.Item
                        name="observed_count"
                        label="观察数量（头）"
                        rules={[
                            {
                                required: true,
                                message: '请填写观察到的害虫数量',
                            },
                        ]}
                    >
                        <InputNumber min={0} max={100000} precision={0} />
                    </Form.Item>
                </Space>

                <Form.Item label="现场照片链接（可选）">
                    <Form.List name="photos_before">
                        {(fields, { add, remove }) => (
                            <>
                                {fields.map(
                                    ({ key, name, ...restField }) => (
                                        <Space
                                            key={key}
                                            align="baseline"
                                            style={{
                                                display: 'flex',
                                                marginBottom: 8,
                                            }}
                                        >
                                            <Form.Item
                                                {...restField}
                                                name={name}
                                                rules={[
                                                    {
                                                        validator: async (
                                                            _,
                                                            value: string
                                                        ) => {
                                                            if (
                                                                !value ||
                                                                value.trim() ===
                                                                    ''
                                                            ) {
                                                                return
                                                            }
                                                            if (
                                                                !/^(https?:\/\/|\/).+/.test(
                                                                    value.trim()
                                                                )
                                                            ) {
                                                                throw new Error(
                                                                    '请输入 http(s) 链接或以 / 开头的路径'
                                                                )
                                                            }
                                                        },
                                                    },
                                                ]}
                                                style={{
                                                    flex: 1,
                                                    marginBottom: 0,
                                                }}
                                            >
                                                <Input placeholder="https://.../photo.jpg" />
                                            </Form.Item>
                                            <MinusCircleOutlined
                                                onClick={() => remove(name)}
                                            />
                                        </Space>
                                    )
                                )}
                                <Button
                                    type="dashed"
                                    block
                                    icon={<PlusOutlined />}
                                    onClick={() => add('')}
                                >
                                    添加现场照片链接
                                </Button>
                                <Text
                                    type="secondary"
                                    style={{ fontSize: 12 }}
                                >
                                    处置后照片请在工单详情中使用“上传处置照片”上传。
                                </Text>
                            </>
                        )}
                    </Form.List>
                </Form.Item>
            </Form>
        </Modal>
    )
}

export default ReviewForm
