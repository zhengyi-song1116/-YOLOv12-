import React, { useState } from 'react'
import { Button, Image, Space, Typography, Upload, message } from 'antd'
import { DeleteOutlined, PlusOutlined, UploadOutlined } from '@ant-design/icons'
import type { UploadProps } from 'antd'

const { Text } = Typography

const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const MAX_SIZE_MB = 5

interface PhotoUploaderProps {
    /** 已上传照片 URL 列表 */
    urls: string[]
    /** URL 列表变化回调（只读模式下可省略） */
    onChange?: (urls: string[]) => void
    /** 单文件上传实现，返回后端保存后的 URL 列表 */
    uploadFile?: (file: File) => Promise<string[]>
    /** 是否禁用上传 */
    disabled?: boolean
    /** 最多照片数，默认 6 */
    maxCount?: number
    /** 辅助说明文案 */
    hint?: string
}

/**
 * 工单处置照片上传组件（jpg/png/webp，单个文件 <= 5MB）。
 *
 * 只读模式下只展示照片；传入 `uploadFile` 后显示上传按钮，
 * 上传成功后把后端返回的 URL 追加到列表。
 */
const PhotoUploader: React.FC<PhotoUploaderProps> = ({
    urls,
    onChange,
    uploadFile,
    disabled = false,
    maxCount = 6,
    hint = '支持 jpg / png / webp，单张不超过 5MB',
}) => {
    const [uploading, setUploading] = useState(false)
    const editable = Boolean(onChange && uploadFile) && !disabled
    const canAddMore = urls.length < maxCount

    const handleUpload = async (file: File) => {
        if (!uploadFile) return
        if (!ACCEPTED_TYPES.includes(file.type)) {
            message.error('仅支持 jpg / png / webp 格式的图片')
            return
        }
        if (file.size > MAX_SIZE_MB * 1024 * 1024) {
            message.error(`图片大小不能超过 ${MAX_SIZE_MB}MB`)
            return
        }
        setUploading(true)
        try {
            const uploaded = await uploadFile(file)
            if (uploaded.length === 0) {
                message.warning('上传成功但未返回照片地址')
                return
            }
            const merged = [...urls, ...uploaded].slice(0, maxCount)
            onChange?.(merged)
            message.success('照片上传成功')
        } catch {
            // 具体错误信息由调用方的错误提示统一处理
            message.error('照片上传失败，请稍后重试')
        } finally {
            setUploading(false)
        }
    }

    const uploadProps: UploadProps = {
        accept: ACCEPTED_TYPES.join(','),
        multiple: false,
        showUploadList: false,
        disabled: uploading || !canAddMore,
        beforeUpload: (file) => {
            void handleUpload(file)
            return Upload.LIST_IGNORE
        },
    }

    const removeAt = (index: number) => {
        const next = urls.filter((_, itemIndex) => itemIndex !== index)
        onChange?.(next)
    }

    return (
        <div>
            {urls.length > 0 ? (
                <Image.PreviewGroup>
                    <Space wrap size={[8, 8]}>
                        {urls.map((url, index) => (
                            <div
                                key={`${url}-${index}`}
                                style={{ position: 'relative' }}
                            >
                                <Image
                                    src={url}
                                    alt={`处置照片 ${index + 1}`}
                                    width={96}
                                    height={96}
                                    style={{
                                        objectFit: 'cover',
                                        borderRadius: 6,
                                        border: '1px solid #f0f0f0',
                                    }}
                                />
                                {editable && (
                                    <Button
                                        size="small"
                                        danger
                                        type="text"
                                        icon={<DeleteOutlined />}
                                        aria-label="移除照片"
                                        style={{
                                            position: 'absolute',
                                            top: 0,
                                            right: 0,
                                            background: 'rgba(0,0,0,0.45)',
                                            color: '#fff',
                                        }}
                                        onClick={() => removeAt(index)}
                                    />
                                )}
                            </div>
                        ))}
                    </Space>
                </Image.PreviewGroup>
            ) : (
                <Text type="secondary">暂无照片</Text>
            )}

            {editable && (
                <div style={{ marginTop: 12 }}>
                    <Space>
                        <Upload {...uploadProps}>
                            <Button
                                icon={<UploadOutlined />}
                                loading={uploading}
                                disabled={!canAddMore}
                            >
                                上传处置照片
                            </Button>
                        </Upload>
                        {!canAddMore && (
                            <Text type="secondary">
                                已达到 {maxCount} 张上限
                            </Text>
                        )}
                    </Space>
                    <div style={{ marginTop: 4 }}>
                        <Text type="secondary" style={{ fontSize: 12 }}>
                            <PlusOutlined /> {hint}
                        </Text>
                    </div>
                </div>
            )}
        </div>
    )
}

export default PhotoUploader
