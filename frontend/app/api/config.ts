// API Configuration
const API_CONFIG = {
  BASE_URL: 'http://localhost:8000',
};

export default API_CONFIG;

export const API_ENDPOINTS = {
  CHAT: `${API_CONFIG.BASE_URL}/chat/`,
  GENERAL_CHAT: `${API_CONFIG.BASE_URL}/general-chat/`,
  UPLOAD_PDF: `${API_CONFIG.BASE_URL}/upload-pdf/`,
}; 