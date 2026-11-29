import { Table } from 'antd'
import { useEffect, useState } from 'react'
import { listAuditLogs } from '../../services/admin'

export default function AuditLogs() {
  const [items, setItems] = useState<any[]>([])

  useEffect(() => {
    listAuditLogs(1, 100).then((data) => setItems(data.items || [])).catch(() => undefined)
  }, [])

  return (
    <Table
      rowKey="id"
      dataSource={items}
      columns={[
        { title: 'ID', dataIndex: 'id', width: 80 },
        { title: '用户ID', dataIndex: 'user_id', width: 100 },
        { title: '操作', dataIndex: 'action' },
        { title: '对象', dataIndex: 'target_type' },
        { title: '对象ID', dataIndex: 'target_id' },
        { title: '详情', dataIndex: 'detail' },
        { title: 'IP', dataIndex: 'ip_address' },
        { title: '时间', dataIndex: 'created_at' },
      ]}
    />
  )
}
