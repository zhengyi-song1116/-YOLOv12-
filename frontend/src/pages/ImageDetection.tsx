import React, { useMemo, useState } from 'react'
import { Row, Col, Tabs, Button, Space, Typography } from 'antd'
import type { TabsProps } from 'antd'
import { ExperimentOutlined } from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { ImageUploader } from '../components/media'
import { ResultDisplay, BatchResultDisplay } from '../components/display'
import { useImageUpload } from '../hooks/useImageUpload'
import { useMultipleImageUpload } from '../hooks/useMultipleImageUpload'
import { PageLayout } from '../components/layout'
import type { DetectionItem } from '../types'
import type { RiskItemInput } from '../types/risk'

const { Text } = Typography

/**
 * 将检测框结果聚合为风险评估输入：同名害虫按出现次数计数，
 * 置信度取平均值（保留两位小数）。
 */
const aggregateDetectionItems = (items: DetectionItem[]): RiskItemInput[] => {
    const grouped = new Map<string, { count: number; totalConfidence: number }>()
    items.forEach((item) => {
        const pestName = typeof item.class === 'string' ? item.class.trim() : ''
        if (pestName === '') return
        const current = grouped.get(pestName) ?? {
            count: 0,
            totalConfidence: 0,
        }
        current.count += 1
        current.totalConfidence += Number.isFinite(item.confidence)
            ? item.confidence
            : 0
        grouped.set(pestName, current)
    })
    return Array.from(grouped.entries()).map(([pestName, value]) => ({
        pest_name: pestName,
        count: value.count,
        confidence: Number(
            Math.min(1, Math.max(0, value.totalConfidence / Math.max(value.count, 1))).toFixed(
                2
            )
        ),
    }))
}

const ImageDetection: React.FC = () => {
    const [activeTab, setActiveTab] = useState<string>('single')
    const navigate = useNavigate()
    const { previewImage, result, loading, handleFileSelect } = useImageUpload()
    const {
        batchResult,
        loading: batchLoading,
        selectedFiles,
        handleFilesSelect,
        uploadFiles,
        clearResults,
    } = useMultipleImageUpload()

    const singleRiskItems = useMemo(
        () =>
            aggregateDetectionItems(
                result?.results ?? result?.predictions ?? []
            ),
        [result]
    )

    const batchRiskItems = useMemo(() => {
        if (!batchResult) return []
        const allItems = batchResult.results.flatMap(
            (item) => item.predictions ?? []
        )
        return aggregateDetectionItems(allItems)
    }, [batchResult])

    const goToRisk = (items: RiskItemInput[]) => {
        navigate('/risk', { state: { items } })
    }

    const tabItems: TabsProps['items'] = [
        {
            key: 'single',
            label: '单张识别',
            children: (
                <Row gutter={[16, 16]}>
                    <Col span={24}>
                        <ImageUploader onFileSelect={handleFileSelect} />
                    </Col>
                    <Col span={24}>
                        <ResultDisplay
                            loading={loading}
                            previewImage={previewImage}
                            result={result}
                        />
                    </Col>
                    {singleRiskItems.length > 0 && (
                        <Col span={24}>
                            <Space wrap>
                                <Button
                                    type="primary"
                                    icon={<ExperimentOutlined />}
                                    onClick={() => goToRisk(singleRiskItems)}
                                >
                                    带检测结果去风险评估
                                </Button>
                                <Text type="secondary">
                                    将 {singleRiskItems.length} 类害虫、共{' '}
                                    {singleRiskItems.reduce(
                                        (sum, item) => sum + item.count,
                                        0
                                    )}{' '}
                                    个检测目标带入风险评估表单
                                </Text>
                            </Space>
                        </Col>
                    )}
                </Row>
            ),
        },
        {
            key: 'batch',
            label: '批量识别',
            children: (
                <Row gutter={[16, 16]}>
                    <Col span={24}>
                        <ImageUploader
                            multiple={true}
                            onFilesSelect={handleFilesSelect}
                        />
                    </Col>
                    <Col
                        span={24}
                        style={{ textAlign: 'center', marginBottom: 16 }}
                    >
                        <Space wrap>
                            <Button
                                type="primary"
                                onClick={uploadFiles}
                                loading={batchLoading}
                                disabled={selectedFiles.length === 0}
                            >
                                开始批量识别 ({selectedFiles.length}个文件)
                            </Button>
                            {batchRiskItems.length > 0 && (
                                <Button
                                    icon={<ExperimentOutlined />}
                                    onClick={() => goToRisk(batchRiskItems)}
                                >
                                    带批量检测结果去风险评估
                                </Button>
                            )}
                        </Space>
                    </Col>
                    <Col span={24}>
                        <BatchResultDisplay
                            loading={batchLoading}
                            selectedFiles={selectedFiles}
                            batchResult={batchResult}
                            onClear={clearResults}
                        />
                    </Col>
                </Row>
            ),
        },
    ]

    return (
        <PageLayout title="图像害虫检测">
            <Tabs
                activeKey={activeTab}
                onChange={setActiveTab}
                items={tabItems}
                style={{ marginBottom: 16 }}
            />
        </PageLayout>
    )
}

export default ImageDetection
