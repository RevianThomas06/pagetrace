// API Configuration
const API_CONFIG = {
  BASE_URL: (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').replace(/\/$/, ''),
};

export default API_CONFIG;

export const API_ENDPOINTS = {
  CHAT: `${API_CONFIG.BASE_URL}/chat/`,
  GENERAL_CHAT: `${API_CONFIG.BASE_URL}/general-chat/`,
  DOCUMENTS: `${API_CONFIG.BASE_URL}/documents/`,
  DOCUMENT_VERSIONS: (id: string) => `${API_CONFIG.BASE_URL}/documents/${encodeURIComponent(id)}/versions/`,
  UPLOAD_PDF: `${API_CONFIG.BASE_URL}/upload-pdf/`,
}; 