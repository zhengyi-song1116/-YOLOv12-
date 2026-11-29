import { Card, Col, Row, Statistic } from 'antd'
import { useEffect, useState } from 'react'
import { getStatsOverview } from '../../services/admin'

export default function AdminDashboard() {
  const [stats, setStats] = useState({
    user_count: 0,
    detection_count: 0,
    history_count: 0,
    audit_count: 0,
  })

  useEffect(() => {
    getStatsOverview().then(setStats).catch(() => undefined)
  }, [])

  return (
    <Row gutter={16}>
      <Col span={6}><Card><Statistic title="用户数" value={stats.user_count} /></Card></Col>
      <Col span={6}><Card><Statistic title="检测次数" value={stats.detection_count} /></Card></Col>
      <Col span={6}><Card><Statistic title="历史记录" value={stats.history_count} /></Card></Col>
      <Col span={6}><Card><Statistic title="审计日志" value={stats.audit_count} /></Card></Col>
    </Row>
  )
}
