import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token') || localStorage.getItem('access_token')
  if (token) {
    config.headers = config.headers ?? {}
    ;(config.headers as Record<string, string>).Authorization = `Bearer ${token}`
  }
  return config
})

export type AdminUser = {
  id: number
  email: string
  username?: string
  role: 'admin' | 'operator' | 'expert' | 'user'
  is_active: boolean
  is_superuser: boolean
  is_verified: boolean
}

export async function listUsers(page = 1, pageSize = 20) {
  const { data } = await api.get('/admin/users', { params: { page, page_size: pageSize } })
  return data
}

export async function updateUserRole(userId: number, role: AdminUser['role']) {
  const { data } = await api.patch(`/admin/users/${userId}/role`, { role })
  return data
}

export async function updateUserActive(userId: number, isActive: boolean) {
  const { data } = await api.patch(`/admin/users/${userId}/active`, { is_active: isActive })
  return data
}

export async function deleteUser(userId: number) {
  const { data } = await api.delete(`/admin/users/${userId}`)
  return data
}

export async function getStatsOverview() {
  const { data } = await api.get('/statistics/overview')
  return data
}

export async function listAuditLogs(page = 1, pageSize = 20) {
  const { data } = await api.get('/audit/', { params: { page, page_size: pageSize } })
  return data
}

export async function getModelConfig() {
  const { data } = await api.get('/model-config/')
  return data
}

export async function updateModelConfig(payload: {
  model_name: string
  model_path: string
  img_size: number
  conf_thresh: number
}) {
  const { data } = await api.put('/model-config/', payload)
  return data
}
