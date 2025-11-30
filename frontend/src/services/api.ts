import axios from 'axios'
import { 
  Paper, 
  UploadResponse, 
  AnalysisResult, 
  ComparisonResult, 
  ApiResponse 
} from '../types'

const API_BASE_URL = import.meta.env.VITE_API_URL || '/api'

// Create axios instance with default config
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor for logging
apiClient.interceptors.request.use(
  (config) => {
    console.log(`API Request: ${config.method?.toUpperCase()} ${config.url}`)
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor for error handling
apiClient.interceptors.response.use(
  (response) => {
    return response
  },
  (error) => {
    console.error('API Error:', error)
    return Promise.reject(error)
  }
)

export const api = {
  // Paper management
  async uploadPaper(file: File): Promise<UploadResponse> {
    const formData = new FormData()
    formData.append('file', file)
    
    const response = await apiClient.post<UploadResponse>('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    
    return response.data
  },

  async getPapers(): Promise<{ papers: Paper[] }> {
    const response = await apiClient.get<{ papers: Paper[] }>('/papers')
    return response.data
  },

  async getPaper(paperId: string): Promise<Paper> {
    const response = await apiClient.get<Paper>(`/paper/${paperId}`)
    return response.data
  },

  // Analysis
  async analyzePaper(paperId: string): Promise<AnalysisResult> {
    const response = await apiClient.post<AnalysisResult>(`/analyze/${paperId}`)
    return response.data
  },

  // Comparison
  async comparePapers(paperId1: string, paperId2: string): Promise<ComparisonResult> {
    const response = await apiClient.post<ComparisonResult>(`/compare/${paperId1}/${paperId2}`)
    return response.data
  },

  // WebSocket connection for real-time updates
  createWebSocketConnection(paperId: string): WebSocket {
    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${wsProtocol}//${window.location.host}/ws/${paperId}`
    
    return new WebSocket(wsUrl)
  }
}

export default api