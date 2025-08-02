import axios from 'axios';

// Use different API URLs based on environment
const API_BASE_URL = process.env.NODE_ENV === 'production' 
  ? '/api'  // In production (Docker), use nginx proxy
  : 'http://localhost:8000';  // In development, direct to backend

export interface FileUploadResponse {
  file_id: string;
  filename: string;
  message: string;
  status: string;
}

export interface ProcessingStatus {
  file_id: string;
  status: string;
  message?: string;
  processed_at?: string;
}

export interface ChatMessage {
  message: string;
}

export interface ChatResponse {
  response: string;
  sources: Array<{
    file_id: string;
    filename: string;
    chunk_text: string;
    similarity_score: number;
  }>;
}

export const api = {
  uploadFile: async (file: File): Promise<FileUploadResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    
    const response = await axios.post(`${API_BASE_URL}/upload`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    
    return response.data;
  },

  getProcessingStatus: async (fileId: string): Promise<ProcessingStatus> => {
    const response = await axios.get(`${API_BASE_URL}/status/${fileId}`);
    return response.data;
  },

  sendChatMessage: async (message: string): Promise<ChatResponse> => {
    const response = await axios.post(`${API_BASE_URL}/chat`, { message });
    return response.data;
  },

  healthCheck: async () => {
    const response = await axios.get(`${API_BASE_URL}/health`);
    return response.data;
  },
};
