import { Button, Popconfirm, Select, Space, Table, Tag, message } from 'antd'
import { useEffect, useState } from 'react'
import { AdminUser, deleteUser, listUsers, updateUserActive, updateUserRole } from '../../services/admin'

export default function UserManagement() {
  const [users, setUsers] = useState<AdminUser[]>([])
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const data = await listUsers(1, 100)
      setUsers(data.items || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load()
  }, [])

  return (
    <Table<AdminUser>
      rowKey="id"
      loading={loading}
      dataSource={users}
      columns={[
        { title: 'ID', dataIndex: 'id', width: 80 },
        { title: '邮箱', dataIndex: 'email' },
        { title: '用户名', dataIndex: 'username' },
        {
          title: '角色',
          dataIndex: 'role',
          render: (role: AdminUser['role'], record) => (
            <Select
              value={role}
              style={{ width: 120 }}
              options={[
                { value: 'admin', label: '管理员' },
                { value: 'operator', label: '操作员' },
                { value: 'expert', label: '农技专家' },
                { value: 'user', label: '普通用户' },
              ]}
              onChange={async (value) => {
                await updateUserRole(record.id, value as AdminUser['role'])
                message.success('角色已更新')
                void load()
              }}
            />
          ),
        },
        {
          title: '状态',
          dataIndex: 'is_active',
          render: (active: boolean) => <Tag color={active ? 'green' : 'red'}>{active ? '启用' : '禁用'}</Tag>,
        },
        {
          title: '操作',
          render: (_, record) => (
            <Space>
              <Button
                size="small"
                onClick={async () => {
                  await updateUserActive(record.id, !record.is_active)
                  message.success('状态已更新')
                  void load()
                }}
              >
                {record.is_active ? '禁用' : '启用'}
              </Button>
              <Popconfirm
                title="确认删除该用户？"
                onConfirm={async () => {
                  await deleteUser(record.id)
                  message.success('用户已删除')
                  void load()
                }}
              >
                <Button size="small" danger>删除</Button>
              </Popconfirm>
            </Space>
          ),
        },
      ]}
    />
  )
}
