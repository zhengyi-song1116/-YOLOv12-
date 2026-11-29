import React from 'react'
import { Routes, Route, Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './hooks/useAuth'
import AppLayout from './components/layout/AppLayout/AppLayout'
import HomePage from './pages/Home'
import LoginPage from './pages/Login'
import Register from './pages/Register'
import Profile from './pages/Profile'
import ImageDetection from './pages/ImageDetection'
import VideoDetection from './pages/VideoDetection'
import Statistics from './pages/Statistics'
import History from './pages/History'
import RiskAssessment from './pages/risk/RiskAssessment'
import KnowledgeBase from './pages/knowledge/KnowledgeBase'
import WorkOrders from './pages/workorders/WorkOrders'
import AdminLayout from './components/admin/AdminLayout'
import AdminDashboard from './pages/admin/AdminDashboard'
import UserManagement from './pages/admin/UserManagement'
import ModelConfigPage from './pages/admin/ModelConfig'
import AuditLogs from './pages/admin/AuditLogs'
import RiskDashboard from './pages/admin/RiskDashboard'

import './App.css'

// 受保护的路由组件
const ProtectedRoute = ({ children }: { children: React.ReactNode }) => {
    const { user, loading } = useAuth()

    if (loading) return <div>加载中...</div>
    if (!user) return <Navigate to="/login" />

    return <>{children}</>
}

// 管理员路由：仅 admin 或 superuser 可访问
const AdminRoute = () => {
    const { user, loading } = useAuth()

    if (loading) return <div>加载中...</div>

    const current = user as { role?: string; is_superuser?: boolean } | null
    const isAdmin = Boolean(
        current && (current.role === 'admin' || current.is_superuser)
    )

    return isAdmin ? <Outlet /> : <Navigate to="/" replace />
}

// 角色路由：operator / expert / admin 可访问（superuser 视为 admin）
const RoleRoute = ({
    allowed,
    children,
}: {
    allowed: Array<'user' | 'operator' | 'expert' | 'admin'>
    children: React.ReactNode
}) => {
    const { user, loading } = useAuth()

    if (loading) return <div>加载中...</div>
    if (!user) return <Navigate to="/login" />

    const current = user as { role?: string; is_superuser?: boolean } | null
    const role = current?.role ?? 'user'
    const hasAccess =
        allowed.includes(role as 'user' | 'operator' | 'expert' | 'admin') ||
        Boolean(current?.is_superuser && allowed.includes('admin'))

    return hasAccess ? <>{children}</> : <Navigate to="/" replace />
}

const App: React.FC = () => {
    return (
        <AppLayout>
            <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<Register />} />
                <Route path="/" element={<HomePage />} />
                <Route
                    path="/profile"
                    element={
                        <ProtectedRoute>
                            <Profile />
                        </ProtectedRoute>
                    }
                />
                <Route
                    path="/image-detection"
                    element={
                        <ProtectedRoute>
                            <ImageDetection />
                        </ProtectedRoute>
                    }
                />
                <Route
                    path="/video-detection"
                    element={
                        <ProtectedRoute>
                            <VideoDetection />
                        </ProtectedRoute>
                    }
                />
                <Route
                    path="/statistics"
                    element={
                        <ProtectedRoute>
                            <Statistics />
                        </ProtectedRoute>
                    }
                />
                <Route
                    path="/history"
                    element={
                        <ProtectedRoute>
                            <History />
                        </ProtectedRoute>
                    }
                />
                <Route
                    path="/risk"
                    element={
                        <ProtectedRoute>
                            <RiskAssessment />
                        </ProtectedRoute>
                    }
                />
                <Route
                    path="/knowledge"
                    element={
                        <ProtectedRoute>
                            <KnowledgeBase />
                        </ProtectedRoute>
                    }
                />
                <Route
                    path="/work-orders"
                    element={
                        <RoleRoute allowed={['operator', 'expert', 'admin']}>
                            <WorkOrders />
                        </RoleRoute>
                    }
                />
                <Route element={<AdminRoute />}>
                    <Route path="/admin" element={<AdminLayout />}>
                        <Route index element={<AdminDashboard />} />
                        <Route path="users" element={<UserManagement />} />
                        <Route path="model" element={<ModelConfigPage />} />
                        <Route path="audit" element={<AuditLogs />} />
                        <Route path="risk" element={<RiskDashboard />} />
                    </Route>
                </Route>
            </Routes>
        </AppLayout>
    )
}

export default App
