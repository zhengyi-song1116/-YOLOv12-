import React from 'react'
import { Button, Card, Space, Tag, Typography } from 'antd'
import { BookOutlined, WarningOutlined } from '@ant-design/icons'
import { getThresholdSummary } from '../../services/knowledgeService'
import type { KnowledgeEntry } from '../../types/knowledge'

const { Paragraph, Text } = Typography

interface KnowledgeCardProps {
    /** 知识库条目 */
    entry: KnowledgeEntry
    /** 点击查看详情 */
    onSelect: (entry: KnowledgeEntry) => void
}

/**
 * 知识库条目卡片：展示中文名、适用作物、危害权重、风险阈值摘要与危害症状。
 */
const KnowledgeCard: React.FC<KnowledgeCardProps> = ({ entry, onSelect }) => {
    const displayName = entry.display_name || entry.name

    return (
        <Card
            hoverable
            title={
                <Space>
                    <BookOutlined />
                    <span>{displayName}</span>
                </Space>
            }
            extra={
                <Tag color="volcano">
                    危害权重 {entry.hazard_weight ?? 1}
                </Tag>
            }
            actions={[
                <Button
                    key="detail"
                    type="link"
                    onClick={() => onSelect(entry)}
                >
                    查看详情
                </Button>,
            ]}
        >
            <Space wrap size={[4, 8]} style={{ marginBottom: 8 }}>
                {(entry.crops ?? []).map((crop) => (
                    <Tag key={crop} color="blue">
                        {crop}
                    </Tag>
                ))}
                {(entry.aliases ?? []).length > 0 && (
                    <Text type="secondary" style={{ fontSize: 12 }}>
                        别名：{(entry.aliases ?? []).slice(0, 3).join('、')}
                    </Text>
                )}
            </Space>

            <Paragraph
                type="secondary"
                ellipsis={{ rows: 2, tooltip: entry.symptoms }}
                style={{ minHeight: 44, marginBottom: 8 }}
            >
                {entry.symptoms || '暂无危害症状描述'}
            </Paragraph>

            <Space wrap size={[4, 8]}>
                <Tag icon={<WarningOutlined />} color="gold">
                    阈值：{getThresholdSummary(entry)}
                </Tag>
                <Tag color="cyan">
                    来源 {(entry.sources ?? []).length} 条
                </Tag>
                {entry.measures && (
                    <Tag color="green">
                        处置措施{' '}
                        {(entry.measures.immediate?.length ?? 0) +
                            (entry.measures.short_term?.length ?? 0) +
                            (entry.measures.escalation?.length ?? 0)}{' '}
                        条
                    </Tag>
                )}
            </Space>
        </Card>
    )
}

export default KnowledgeCard
