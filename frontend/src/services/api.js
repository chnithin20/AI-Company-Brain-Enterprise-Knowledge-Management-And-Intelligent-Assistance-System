import axios from 'axios';

// FIX: Ensure API_BASE_URL reads from import.meta.env.VITE_API_URL per Phase 3.8 specification
const API_HOST = import.meta.env.VITE_API_URL || '';
const API_BASE_URL = API_HOST ? `${API_HOST.replace(/\/$/, '')}/api/v1` : '/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor to attach bearer token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor for auth errors
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.removeItem('token');
      localStorage.removeItem('user');
      if (window.location.pathname !== '/login') {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

// Auth Endpoints
export const loginApi = async (email, password) => {
  const formData = new URLSearchParams();
  formData.append('username', email);
  formData.append('password', password);
  
  const response = await api.post('/auth/login', formData, {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  });
  return response.data;
};

export const registerApi = async (userData) => {
  const response = await api.post('/auth/register', userData);
  return response.data;
};

export const getMeApi = async () => {
  const response = await api.get('/auth/me');
  return response.data;
};

// Document Endpoints
export const uploadDocumentApi = async (file, department) => {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('department', department);
  
  const response = await api.post('/documents/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
};

export const getDocumentsApi = async (params = {}) => {
  const response = await api.get('/documents/list', { params });
  return response.data;
};

export const deleteDocumentApi = async (docId) => {
  const response = await api.delete(`/documents/delete/${docId}`);
  return response.data;
};

// Chat Endpoints
export const sendChatQueryApi = async (query, stream = false) => {
  const response = await api.post('/chat/query', { query, stream });
  return response.data;
};

export const getChatHistoryApi = async (limit = 20) => {
  const response = await api.get('/chat/history', { params: { limit } });
  return response.data;
};

// Dashboard Endpoints
export const getDashboardStatsApi = async () => {
  const response = await api.get('/dashboard/stats');
  return response.data;
};

// Search Endpoints
export const searchDocumentsApi = async (query, department = 'All', limit = 10) => {
  const response = await api.get('/search/document', {
    params: { q: query, department, limit },
  });
  return response.data;
};

// Profile Endpoints
export const getProfileApi = async () => {
  const response = await api.get('/profile');
  return response.data;
};

export const updateProfileApi = async (profileData) => {
  const response = await api.put('/profile', profileData);
  return response.data;
};

// Admin Endpoints
export const listAdminUsersApi = async () => {
  const response = await api.get('/admin/users');
  return response.data;
};

export const updateUserRoleApi = async (updateData) => {
  const response = await api.put('/admin/users/update', updateData);
  return response.data;
};

export const getAuditLogsApi = async (limit = 50) => {
  const response = await api.get('/admin/logs', { params: { limit } });
  return response.data;
};

export const getSystemStatusApi = async () => {
  const response = await api.get('/admin/system-status');
  return response.data;
};

export default api;
