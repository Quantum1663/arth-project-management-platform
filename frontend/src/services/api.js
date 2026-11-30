/**
 * One Axios instance for the whole app.
 *
 * - Request interceptor: attaches the JWT to every call.
 * - Response interceptor: unwraps the backend envelope ({ success, data })
 *   and, on 401, clears the session so the user is sent to the login page.
 */
import axios from 'axios'

const TOKEN_KEY = 'arth_token'

export const tokenStorage = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  timeout: 15000,
})

api.interceptors.request.use((config) => {
  const token = tokenStorage.get()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response.data, // { success, message, data }
  (error) => {
    const isLoginCall = error.config?.url?.includes('/auth/login')
    if (error.response?.status === 401 && !isLoginCall) {
      tokenStorage.clear()
      window.dispatchEvent(new Event('auth:logout'))
    }
    return Promise.reject(error)
  },
)

export default api

// ---- Endpoints, grouped by resource -----------------------------------------

export const authApi = {
  register: (body) => api.post('/auth/register', body),
  login: (body) => api.post('/auth/login', body),
  logout: () => api.post('/auth/logout'),
  me: () => api.get('/auth/me'),
}

export const usersApi = {
  search: (search) => api.get('/users', { params: { search } }),
}

export const projectsApi = {
  list: (params) => api.get('/projects', { params }),
  get: (id) => api.get(`/projects/${id}`),
  create: (body) => api.post('/projects', body),
  update: (id, body) => api.patch(`/projects/${id}`, body),
  remove: (id) => api.delete(`/projects/${id}`),
  members: (id) => api.get(`/projects/${id}/members`),
  addMember: (id, body) => api.post(`/projects/${id}/members`, body),
  removeMember: (id, userId) => api.delete(`/projects/${id}/members/${userId}`),
}

export const tasksApi = {
  list: (projectId, params) => api.get(`/projects/${projectId}/tasks`, { params }),
  create: (projectId, body) => api.post(`/projects/${projectId}/tasks`, body),
  get: (id) => api.get(`/tasks/${id}`),
  update: (id, body) => api.patch(`/tasks/${id}`, body),
  remove: (id) => api.delete(`/tasks/${id}`),
}

export const dashboardApi = {
  stats: () => api.get('/dashboard/stats'),
}
