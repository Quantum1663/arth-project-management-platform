/**
 * One Axios instance for the whole app.
 *
 * - Request interceptor: attaches the access token to every call.
 * - Response interceptor: unwraps the backend envelope ({ success, data }).
 *   On a 401 it tries ONCE to get a new access token with the refresh token,
 *   then replays the original request. If that fails, the user is logged out.
 */
import axios from 'axios'

const ACCESS_KEY = 'arth_token'
const REFRESH_KEY = 'arth_refresh_token'

export const tokenStorage = {
  get: () => localStorage.getItem(ACCESS_KEY),
  getRefresh: () => localStorage.getItem(REFRESH_KEY),
  set: (access, refresh) => {
    localStorage.setItem(ACCESS_KEY, access)
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear: () => {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

const baseURL = import.meta.env.VITE_API_URL || '/api'
const api = axios.create({ baseURL, timeout: 15000 })

api.interceptors.request.use((config) => {
  const token = tokenStorage.get()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// If several requests fail at the same moment, they all wait for ONE refresh call.
let refreshPromise = null

function refreshAccessToken() {
  if (!refreshPromise) {
    const refreshToken = tokenStorage.getRefresh()
    refreshPromise = (refreshToken
      ? axios.post(`${baseURL}/auth/refresh`, { refresh_token: refreshToken })
      : Promise.reject(new Error('No refresh token')))
      .then((res) => {
        const { access_token, refresh_token } = res.data.data
        tokenStorage.set(access_token, refresh_token)   // rotation: store the NEW refresh token
        return access_token
      })
      .finally(() => {
        refreshPromise = null
      })
  }
  return refreshPromise
}

function forceLogout() {
  tokenStorage.clear()
  window.dispatchEvent(new Event('auth:logout'))
}

api.interceptors.response.use(
  (response) => response.data, // { success, message, data }
  async (error) => {
    const original = error.config
    const url = original?.url || ''
    const isAuthCall = /\/auth\/(login|refresh|register)/.test(url)

    if (error.response?.status === 401 && !isAuthCall && !original._retried) {
      original._retried = true                         // never loop
      try {
        const newToken = await refreshAccessToken()
        original.headers.Authorization = `Bearer ${newToken}`
        return api(original)                           // replay the request
      } catch {
        forceLogout()
      }
    }
    return Promise.reject(error)
  },
)

export default api

// ---- Endpoints, grouped by resource -----------------------------------------

export const authApi = {
  register: (body) => api.post('/auth/register', body),
  login: (body) => api.post('/auth/login', body),
  logout: () => api.post('/auth/logout', { refresh_token: tokenStorage.getRefresh() }),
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

export const attachmentsApi = {
  list: (taskId) => api.get(`/tasks/${taskId}/attachments`),
  upload: (taskId, file, onProgress) => {
    const form = new FormData()
    form.append('file', file)
    return api.post(`/tasks/${taskId}/attachments`, form, {
      timeout: 120000,
      onUploadProgress: (e) => onProgress?.(Math.round((e.loaded / (e.total || 1)) * 100)),
    })
  },
  download: (id) => api.get(`/attachments/${id}/download`, { responseType: 'blob', timeout: 120000 }),
  remove: (id) => api.delete(`/attachments/${id}`),
}

export const activityApi = {
  forProject: (projectId, pageSize = 10) => api.get(`/projects/${projectId}/activity`, { params: { page_size: pageSize } }),
  forTask: (taskId, pageSize = 10) => api.get(`/tasks/${taskId}/activity`, { params: { page_size: pageSize } }),
  mine: (pageSize = 20) => api.get('/activity/me', { params: { page_size: pageSize } }),
}

export const dashboardApi = {
  stats: () => api.get('/dashboard/stats'),
}
