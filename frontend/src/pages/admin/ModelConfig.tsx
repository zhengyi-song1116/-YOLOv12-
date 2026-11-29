import { Button, Form, Input, InputNumber, message } from 'antd'
import { useEffect } from 'react'
import { getModelConfig, updateModelConfig } from '../../services/admin'

export default function ModelConfigPage() {
  const [form] = Form.useForm()

  useEffect(() => {
    getModelConfig().then((data) => form.setFieldsValue(data)).catch(() => undefined)
  }, [form])

  return (
    <Form
      form={form}
      layout="vertical"
      style={{ maxWidth: 640 }}
      onFinish={async (values) => {
        await updateModelConfig(values)
        message.success('模型配置已保存')
      }}
    >
      <Form.Item label="模型名称" name="model_name" rules={[{ required: true }]}>
        <Input />
      </Form.Item>
      <Form.Item label="模型路径" name="model_path" rules={[{ required: true }]}>
        <Input />
      </Form.Item>
      <Form.Item label="图片尺寸" name="img_size" rules={[{ required: true }]}>
        <InputNumber min={320} max={2048} />
      </Form.Item>
      <Form.Item label="置信度阈值" name="conf_thresh" rules={[{ required: true }]}>
        <InputNumber min={0.05} max={1} step={0.05} />
      </Form.Item>
      <Button type="primary" htmlType="submit">保存</Button>
    </Form>
  )
}
