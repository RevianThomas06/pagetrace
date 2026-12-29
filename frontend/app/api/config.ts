// API Configuration
const API_CONFIG = {
  BASE_URL: (process.env.NEXT_PUBLIC_API_URL || (typeof window !== 'undefined' && window.location.hostname === '127.0.0.1' ? 'http://127.0.0.1:8000' : 'http://localhost:8000')).replace(/\/$/, ''),
};

export default API_CONFIG;

export const API_ENDPOINTS = {
  SESSION: `${API_CONFIG.BASE_URL}/session/`,
  CHAT: `${API_CONFIG.BASE_URL}/chat/`,
  GENERAL_CHAT: `${API_CONFIG.BASE_URL}/general-chat/`,
  DOCUMENTS: `${API_CONFIG.BASE_URL}/documents/`,
  DOCUMENT_VERSIONS: (id: string) => `${API_CONFIG.BASE_URL}/documents/${encodeURIComponent(id)}/versions/`,
  DOCUMENT_VERSION: (id: string, version: string) => `${API_CONFIG.BASE_URL}/documents/${encodeURIComponent(id)}/versions/${encodeURIComponent(version)}/`,
  UPLOAD_PDF: `${API_CONFIG.BASE_URL}/upload-pdf/`,
}; 
// Session cookies are HttpOnly. A 401 moves the UI back to sign-in; no token
// is saved in local storage or attached to download URLs.
export async function apiFetch(input: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(input, {...init, credentials: "include"});
  if (response.status === 401 && input !== API_ENDPOINTS.SESSION && typeof window !== "undefined") {
    window.dispatchEvent(new Event("pagetrace:locked"));
  }
  return response;
}
