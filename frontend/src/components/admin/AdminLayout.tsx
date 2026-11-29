import { Layout, Menu } from 'antd'
import { Link, Outlet, useLocation } from 'react-router-dom'

const items = [
  { key: '/admin', label: <Link to="/admin">统计总览</Link> },
  { key: '/admin/users', label: <Link to="/admin/users">用户管理</Link> },
  { key: '/admin/risk', label: <Link to="/admin/risk">区域看板</Link> },
  { key: '/admin/model', label: <Link to="/admin/model">模型配置</Link> },
  { key: '/admin/audit', label: <Link to="/admin/audit">审计日志</Link> },
]

export default function AdminLayout() {
  const location = useLocation()
  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Layout.Sider theme="dark">
        <div style={{ color: '#fff', padding: 16, fontWeight: 600 }}>YoloPest 管理后台</div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          items={items}
        />
      </Layout.Sider>
      <Layout.Content style={{ padding: 24, background: '#f5f5f5' }}>
        <Outlet />
      </Layout.Content>
    </Layout>
  )
}
