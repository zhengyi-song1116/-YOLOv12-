import React from 'react'
import { Tag, Space } from 'antd'
import {
    RISK_LEVEL_COLORS,
    RISK_LEVEL_LABELS,
    scoreToLevel,
} from '../../types/risk'
import type { RiskLevel } from '../../types/risk'

interface RiskBadgeProps {
    /** 风险等级；为空时按分数推算 */
    level?: RiskLevel | null
    /** 风险分（0-100），可选 */
    score?: number
    /** 是否显示风险分 */
    showScore?: boolean
    /** 是否使用圆角实心标签样式 */
    strong?: boolean
}

/**
 * 四级风险标签：低风险 / 中风险 / 高风险 / 严重。
 * 颜色语义固定，供列表、详情、看板统一使用。
 */
const RiskBadge: React.FC<RiskBadgeProps> = ({
    level,
    score,
    showScore = false,
    strong = false,
}) => {
    const resolved =
        level ?? (typeof score === 'number' ? scoreToLevel(score) : 'low')

    const tag = (
        <Tag
            color={RISK_LEVEL_COLORS[resolved]}
            style={strong ? { fontWeight: 600, marginInlineEnd: 0 } : undefined}
        >
            {RISK_LEVEL_LABELS[resolved]}
        </Tag>
    )

    if (!showScore || typeof score !== 'number') {
        return tag
    }

    return (
        <Space size={4}>
            {tag}
            <span style={{ color: 'rgba(0, 0, 0, 0.45)' }}>
                风险分 {Math.round(score)}
            </span>
        </Space>
    )
}

export default RiskBadge
