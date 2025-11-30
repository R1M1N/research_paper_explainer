import React, { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  X, 
  FileText, 
  Brain, 
  Image, 
  MessageSquare, 
  Download,
  Share,
  Star,
  Clock,
  Users,
  Calendar
} from 'lucide-react'
import { Paper, AnalysisResult } from '../types'
import { api } from '../services/api'
import { formatDistanceToNow } from 'date-fns'
import ExplanationTabs from './ExplanationTabs'
import DiagramAnalysis from './DiagramAnalysis'
import PaperComparison from './PaperComparison'

interface PaperViewerProps {
  paper: Paper
  onClose: () => void
}

const PaperViewer: React.FC<PaperViewerProps> = ({ paper, onClose }) => {
  const [activeTab, setActiveTab] = useState<'overview' | 'simple' | 'technical' | 'diagrams' | 'comparison'>('overview')
  const [analysisResult, setAnalysisResult] = useState<AnalysisResult | null>(null)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [analysisError, setAnalysisError] = useState<string | null>(null)

  useEffect(() => {
    // Auto-analyze paper when opened
    handleAnalyze()
  }, [paper.paper_id])

  const handleAnalyze = async () => {
    try {
      setIsAnalyzing(true)
      setAnalysisError(null)
      const result = await api.analyzePaper(paper.paper_id)
      setAnalysisResult(result)
    } catch (error: any) {
      console.error('Analysis error:', error)
      setAnalysisError(error.response?.data?.detail || 'Failed to analyze paper')
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleDownload = () => {
    // TODO: Implement PDF download
    console.log('Download paper:', paper.paper_id)
  }

  const handleShare = () => {
    // TODO: Implement sharing functionality
    console.log('Share paper:', paper.paper_id)
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="h-full flex flex-col bg-page"
    >
      {/* Header */}
      <div className="bg-surface border-b border-border-default p-6">
        <div className="flex items-start justify-between mb-4">
          <div className="flex-1">
            <div className="flex items-center space-x-2 mb-2">
              <button
                onClick={onClose}
                className="p-1 rounded hover:bg-page transition-colors"
              >
                <X className="w-5 h-5 text-secondary" />
              </button>
              <span className="text-xs text-secondary uppercase tracking-wide font-medium">
                Research Paper
              </span>
            </div>
            
            <h1 className="text-2xl font-bold text-primary mb-3 leading-tight">
              {paper.title || 'Untitled Paper'}
            </h1>
            
            {/* Authors and Metadata */}
            <div className="flex flex-wrap items-center gap-4 text-sm text-secondary">
              {paper.authors.length > 0 && (
                <div className="flex items-center">
                  <Users className="w-4 h-4 mr-1" />
                  <span>{paper.authors.join(', ')}</span>
                </div>
              )}
              <div className="flex items-center">
                <Calendar className="w-4 h-4 mr-1" />
                <span>{formatDistanceToNow(new Date(paper.upload_time), { addSuffix: true })}</span>
              </div>
              <div className="flex items-center">
                <FileText className="w-4 h-4 mr-1" />
                <span>{paper.metadata.page_count} pages</span>
              </div>
              {paper.metadata.figure_count > 0 && (
                <div className="flex items-center">
                  <Image className="w-4 h-4 mr-1" />
                  <span>{paper.metadata.figure_count} figures</span>
                </div>
              )}
            </div>
          </div>
          
          {/* Actions */}
          <div className="flex items-center space-x-2 ml-4">
            <motion.button
              onClick={handleShare}
              className="p-2 rounded-lg hover:bg-page transition-colors"
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              title="Share paper"
            >
              <Share className="w-4 h-4 text-secondary" />
            </motion.button>
            <motion.button
              onClick={handleDownload}
              className="p-2 rounded-lg hover:bg-page transition-colors"
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              title="Download paper"
            >
              <Download className="w-4 h-4 text-secondary" />
            </motion.button>
            <motion.button
              onClick={handleAnalyze}
              disabled={isAnalyzing}
              className="btn-primary text-sm px-4 py-2"
              whileHover={{ scale: isAnalyzing ? 1 : 1.05 }}
              whileTap={{ scale: isAnalyzing ? 1 : 0.95 }}
            >
              {isAnalyzing ? (
                <div className="flex items-center space-x-2">
                  <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin"></div>
                  <span>Analyzing...</span>
                </div>
              ) : (
                <div className="flex items-center space-x-2">
                  <Brain className="w-4 h-4" />
                  <span>Analyze</span>
                </div>
              )}
            </motion.button>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex space-x-1 border-b border-border-default">
          {[
            { id: 'overview', label: 'Overview', icon: FileText },
            { id: 'simple', label: 'Simple', icon: MessageSquare },
            { id: 'technical', label: 'Technical', icon: Brain },
            { id: 'diagrams', label: 'Diagrams', icon: Image },
            { id: 'comparison', label: 'Compare', icon: Star }
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id as any)}
              className={`
                flex items-center space-x-2 px-4 py-2 text-sm font-medium rounded-t-lg transition-colors
                ${activeTab === id
                  ? 'bg-page text-primary border-b-2 border-primary-500'
                  : 'text-secondary hover:text-primary hover:bg-page/50'
                }
              `}
            >
              <Icon className="w-4 h-4" />
              <span>{label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-hidden">
        <AnimatePresence mode="wait">
          {activeTab === 'overview' && (
            <motion.div
              key="overview"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              className="h-full overflow-y-auto p-6"
            >
              <div className="max-w-4xl mx-auto space-y-6">
                {/* Abstract */}
                {paper.abstract && (
                  <div className="card">
                    <h3 className="text-lg font-semibold mb-4 text-primary">Abstract</h3>
                    <p className="text-primary leading-relaxed">{paper.abstract}</p>
                  </div>
                )}

                {/* Quick Stats */}
                <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                  <div className="card text-center">
                    <div className="text-2xl font-bold text-primary mb-1">{paper.metadata.page_count}</div>
                    <div className="text-sm text-secondary">Pages</div>
                  </div>
                  <div className="card text-center">
                    <div className="text-2xl font-bold text-explanation-simple mb-1">{paper.metadata.figure_count}</div>
                    <div className="text-sm text-secondary">Figures</div>
                  </div>
                  <div className="card text-center">
                    <div className="text-2xl font-bold text-explanation-technical mb-1">{paper.metadata.table_count}</div>
                    <div className="text-sm text-secondary">Tables</div>
                  </div>
                  <div className="card text-center">
                    <div className="text-2xl font-bold text-primary mb-1">{paper.metadata.equation_count}</div>
                    <div className="text-sm text-secondary">Equations</div>
                  </div>
                </div>

                {/* Keywords */}
                {paper.metadata.keywords.length > 0 && (
                  <div className="card">
                    <h3 className="text-lg font-semibold mb-4 text-primary">Keywords</h3>
                    <div className="flex flex-wrap gap-2">
                      {paper.metadata.keywords.map((keyword, index) => (
                        <span
                          key={index}
                          className="px-3 py-1 bg-primary-500/10 text-primary-500 text-sm rounded-full"
                        >
                          {keyword}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {/* Pages Preview */}
                {paper.pages.length > 0 && (
                  <div className="card">
                    <h3 className="text-lg font-semibold mb-4 text-primary">Pages Preview</h3>
                    <div className="space-y-4 max-h-96 overflow-y-auto">
                      {paper.pages.slice(0, 5).map((page, index) => (
                        <div key={index} className="border border-border-default rounded-lg p-4">
                          <h4 className="text-sm font-medium text-secondary mb-2">
                            Page {page.page_number}
                          </h4>
                          <p className="text-sm text-primary line-clamp-3">
                            {page.text.substring(0, 200)}...
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </motion.div>
          )}

          {activeTab === 'simple' && (
            <ExplanationTabs
              key="simple"
              type="simple"
              analysisResult={analysisResult}
              isAnalyzing={isAnalyzing}
              analysisError={analysisError}
            />
          )}

          {activeTab === 'technical' && (
            <ExplanationTabs
              key="technical"
              type="technical"
              analysisResult={analysisResult}
              isAnalyzing={isAnalyzing}
              analysisError={analysisError}
            />
          )}

          {activeTab === 'diagrams' && (
            <DiagramAnalysis
              key="diagrams"
              paper={paper}
              analysisResult={analysisResult}
              isAnalyzing={isAnalyzing}
            />
          )}

          {activeTab === 'comparison' && (
            <PaperComparison
              key="comparison"
              currentPaper={paper}
              onAnalysisResult={setAnalysisResult}
            />
          )}
        </AnimatePresence>
      </div>
    </motion.div>
  )
}

export default PaperViewer