// Core types for the Research Paper Explainer

export interface PaperMetadata {
  authors: string[]
  abstract: string
  keywords: string[]
  publication_year?: number
  journal: string
  doi: string
  page_count: number
  figure_count: number
  table_count: number
  equation_count: number
}

export interface PageData {
  page_number: number
  text: string
  images: string[]
  tables: any[]
  equations: string[]
}

export interface Paper {
  paper_id: string
  title: string
  authors: string[]
  abstract: string
  text: string
  pages: PageData[]
  images: string[]
  metadata: PaperMetadata
  upload_time: string
}

export interface ExplanationResult {
  summary: string
  key_findings: string[]
  methodology: string
  implications: string
  limitations: string[]
  citations: string[]
  confidence_score: number
}

export interface DiagramAnalysis {
  image_path: string
  diagram_type: string
  description: string
  key_points: string[]
  relationships: string[]
  technical_details: string
  confidence_score: number
}

export interface AnalysisResult {
  paper_id: string
  simple_explanation: ExplanationResult
  technical_explanation: ExplanationResult
  diagram_analysis: DiagramAnalysis[]
  metadata: Record<string, any>
}

export interface ComparisonDifference {
  category: string
  paper1_content: string
  paper2_content: string
  significance: string
  explanation: string
}

export interface ComparisonResult {
  paper1_id: string
  paper2_id: string
  similarities: string[]
  differences: ComparisonDifference[]
  complementary_aspects: string[]
  conflict_points: string[]
  overall_assessment: string
}

export interface QuestionAnswer {
  question: string
  answer: string
  relevant_sections: string[]
  confidence_score: number
  follow_up_suggestions: string[]
}

export interface ProcessingStatus {
  paper_id: string
  stage: string
  progress: number
  message: string
  timestamp: string
}

export interface UploadResponse {
  paper_id: string
  filename: string
  status: string
  message: string
}

export interface ApiResponse<T = any> {
  success: boolean
  data?: T
  error?: string
  message?: string
}

export interface WebSocketMessage {
  type: 'status' | 'error' | 'complete'
  data: ProcessingStatus | { error: string } | { completed: boolean }
}