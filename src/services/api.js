import axios from 'axios'

export const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL ?? '', headers: { 'Content-Type': 'application/json' }, timeout: 15000 })
api.interceptors.request.use(config => {
  const token = localStorage.getItem('resolveai_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

export const authService = {
  login: payload => api.post('/api/auth/login', payload).then(r => r.data),
  register: payload => api.post('/api/auth/register', payload).then(r => r.data),
  me: () => api.get('/api/auth/me').then(r => r.data),
}
export const ticketService = {
  list: params => api.get('/api/tickets', { params }).then(r => r.data),
  get: ticketId => api.get(`/api/tickets/${ticketId}`).then(r => r.data),
  create: payload => api.post('/api/tickets', payload).then(r => r.data),
  update: (ticketId, payload) => api.patch(`/api/tickets/${ticketId}`, payload).then(r => r.data),
  delete: ticketId => api.delete(`/api/tickets/${ticketId}`),
  messages: ticketId => api.get(`/api/tickets/${ticketId}/messages`).then(r => r.data),
  sendMessage: (ticketId, payload) => api.post(`/api/tickets/${ticketId}/messages`, payload).then(r => r.data),
  chat: payload => api.post('/api/chat', payload).then(r => r.data),
}
export const userService = {
  list: () => api.get('/api/users').then(r => r.data),
  get: id => api.get(`/api/users/${id}`).then(r => r.data),
  createAgent: payload => api.post('/api/users', payload).then(r => r.data),
  update: (id, payload) => api.patch(`/api/users/${id}`, payload).then(r => r.data),
  agents: () => api.get('/api/users/agents').then(r => r.data),
  customers: () => api.get('/api/users/customers').then(r => r.data),
  teams: () => api.get('/api/teams').then(r => r.data),
}
export const teamService = {
  teams: () => api.get('/api/teams').then(r => r.data),
  create: payload => api.post('/api/teams', payload).then(r => r.data),
  update: (id, payload) => api.patch(`/api/teams/${id}`, payload).then(r => r.data),
  remove: id => api.delete(`/api/teams/${id}`),
}
export const dashboardService = {
  stats: () => api.get('/api/dashboard/stats').then(r => r.data),
  recentTickets: () => api.get('/api/dashboard/recent-tickets').then(r => r.data),
  agentPerformance: () => api.get('/api/dashboard/agent-performance').then(r => r.data),
}
export const notificationService = {
  list: params => api.get('/api/notifications', { params }).then(r => r.data),
  markRead: id => api.patch(`/api/notifications/${id}/read`).then(r => r.data),
  markAllRead: () => api.patch('/api/notifications/read-all').then(r => r.data),
}
export const knowledgeService = {
  documents: () => api.get("/api/knowledge-base/documents").then(r=>r.data),
  get: id => api.get(`/api/knowledge-base/documents/${id}`).then(r=>r.data),
  stats: () => api.get("/api/knowledge-base/stats").then(r=>r.data),
  upload: (files,onProgress) => { const data=new FormData(); files.forEach(file=>data.append("files",file)); return api.post("/api/knowledge-base/upload",data,{headers:{"Content-Type":"multipart/form-data"},onUploadProgress:event=>onProgress?.(event.total?Math.round(event.loaded*100/event.total):0)}).then(r=>r.data) },
  remove: id => api.delete(`/api/knowledge-base/documents/${id}`),
  reprocess: id => api.post(`/api/knowledge-base/documents/${id}/reprocess`).then(r=>r.data),
}
export const aiService = {
  ragChat: payload => api.post("/api/ai/rag-chat",payload).then(r=>r.data),
  chat: payload => api.post('/api/ai/chat', payload).then(r => r.data),
  classifyTicket: ticketId => api.post(`/api/ai/classify-ticket/${ticketId}`).then(r => r.data),
  suggestReply: ticketId => api.post(`/api/ai/suggest-reply/${ticketId}`).then(r => r.data),
  summarize: ticketId => api.post(`/api/ai/summarize/${ticketId}`).then(r => r.data),
  escalate: (ticketId, reason) => api.post(`/api/ai/escalate/${ticketId}`, { reason }).then(r => r.data),
}

export function apiErrorMessage(error) {
  const detail = error?.response?.data?.detail
  if (Array.isArray(detail)) return detail.map(item => item.msg || item.message).filter(Boolean).join(' Â· ')
  return detail || error?.message || 'Something went wrong. Please try again.'
}


