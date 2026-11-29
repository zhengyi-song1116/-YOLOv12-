import React from 'react'
import { Row, Col, Divider, Typography, Card, Space } from 'antd'
import {
    AlertOutlined,
    AppstoreOutlined,
    BookOutlined,
    FileImageOutlined,
    RocketOutlined,
    SafetyCertificateOutlined,
    ToolOutlined,
    VideoCameraOutlined,
} from '@ant-design/icons'
import MediaCard from '../components/common/MediaCard/MediaCard'
import { useAuth } from '../hooks/useAuth'

const { Title, Paragraph } = Typography

const Home: React.FC = () => {
    const { user } = useAuth()
    const role = user?.role ?? null
    const isAdmin = role === 'admin' || Boolean(user?.is_superuser)
    const canUseWorkOrders =
        role === 'operator' || role === 'expert' || isAdmin

    return (
        <div className="home-container">
            <Row gutter={[0, 48]}>
                {/* 头部区域 */}
                <Col span={24} className="text-center">
                    <Space direction="vertical" size="large">
                        <Title level={1}>YoloPest - 智能害虫检测系统</Title>
                        <Paragraph
                            type="secondary"
                            style={{ fontSize: '18px' }}
                        >
                            基于YOLOv12深度学习模型的农作物害虫智能识别平台
                        </Paragraph>
                    </Space>
                    <Divider />
                </Col>

                {/* 功能卡片区域 */}
                <Col span={24}>
                    <Row gutter={[24, 24]} justify="center">
                        <Col xs={24} sm={12} md={12} lg={8}>
                            <MediaCard
                                title="图像识别"
                                icon={<FileImageOutlined />}
                                description="上传单张或批量图像进行害虫识别，支持高精度目标检测和结果标注"
                                actionPath="/image-detection"
                                iconColor="#1890ff"
                            />
                        </Col>

                        <Col xs={24} sm={12} md={12} lg={8}>
                            <MediaCard
                                title="视频识别"
                                icon={<VideoCameraOutlined />}
                                description="上传视频文件进行害虫实时检测，支持逐帧分析和时间线结果展示"
                                actionPath="/video-detection"
                                iconColor="#52c41a"
                            />
                        </Col>

                        <Col xs={24} sm={12} md={12} lg={8}>
                            <MediaCard
                                title="风险预警"
                                icon={<AlertOutlined />}
                                description="结合害虫危害权重、数量置信度、历史趋势与生育期，输出四级风险与可解释处置建议"
                                actionPath="/risk"
                                iconColor="#fa8c16"
                            />
                        </Col>

                        <Col xs={24} sm={12} md={12} lg={8}>
                            <MediaCard
                                title="虫情知识库"
                                icon={<BookOutlined />}
                                description="查询害虫危害症状、高发条件、风险阈值与推荐处置措施，并查看引用来源"
                                actionPath="/knowledge"
                                iconColor="#722ed1"
                            />
                        </Col>

                        {canUseWorkOrders && (
                            <Col xs={24} sm={12} md={12} lg={8}>
                                <MediaCard
                                    title="工单中心"
                                    icon={<ToolOutlined />}
                                    description="由预警创建处置工单，完成指派、现场复核、处置照片上传与效果关闭"
                                    actionPath="/work-orders"
                                    iconColor="#13c2c2"
                                />
                            </Col>
                        )}

                        {isAdmin && (
                            <Col xs={24} sm={12} md={12} lg={8}>
                                <MediaCard
                                    title="区域风险看板"
                                    icon={<SafetyCertificateOutlined />}
                                    description="查看区域风险汇总、地块预警排行、工单完成率与重复预警，辅助资源调度"
                                    actionPath="/admin/risk"
                                    iconColor="#cf1322"
                                />
                            </Col>
                        )}
                    </Row>
                </Col>

                {/* 特性介绍区域 */}
                <Col span={24}>
                    <Divider orientation="left">系统特点</Divider>
                    <Row gutter={[24, 24]}>
                        <Col span={24} md={8}>
                            <Card
                                title="高效便捷"
                                variant="borderless"
                                className="feature-card"
                                extra={<RocketOutlined />}
                            >
                                快速上传图片或视频文件，系统自动进行害虫识别并返回结果
                            </Card>
                        </Col>
                        <Col span={24} md={8}>
                            <Card
                                title="准确可靠"
                                variant="borderless"
                                className="feature-card"
                                extra={<SafetyCertificateOutlined />}
                            >
                                基于先进的YOLOv12目标检测模型，准确率高，可识别多种常见农作物害虫
                            </Card>
                        </Col>
                        <Col span={24} md={8}>
                            <Card
                                title="功能丰富"
                                variant="borderless"
                                className="feature-card"
                                extra={<AppstoreOutlined />}
                            >
                                支持单张识别、批量处理和视频分析，提供详细的检测结果和标注图像
                            </Card>
                        </Col>
                    </Row>
                </Col>
            </Row>
        </div>
    )
}

export default Home
