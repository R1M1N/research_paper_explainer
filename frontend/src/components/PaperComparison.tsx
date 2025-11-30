import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  GitCompare, 
  ArrowRight, 
  CheckCircle, 
  AlertCircle, 
  XCircle,
  Users,
  Calendar,
  FileText,
  Target,
  Brain,
  TrendingUp,
  AlertTriangle
} from 'lucide-react'
import { Paper, ComparisonResult } from '../types'
import { api } from '../services/api'
import { formatDistanceToNow } from 'date-fns'

interface PaperComparisonProps {
  currentPaper: Paper
  onAnalysisResult: (result: any) => void
}

const PaperComparison: React.FC<PaperComparisonProps> = ({
  currentPaper,
  onAnalysisResult
}) => {
  const [selectedPaper2, setSelectedPaper2] = useState<Paper | null>(null)
  const [comparisonResult, setComparisonResult] = useState<ComparisonResult | null>(null)
  const [isComparing, setIsComparing] = useState(false)
  const [comparisonError, setComparisonError] = useState<string | null>(null)

  const handleCompare = async () => {
    if (!selectedPaper2) return

    try {
      setIsComparing(true)
      setComparisonError(null)
      const result = await api.comparePapers(currentPaper.paper_id, selectedPaper2.paper_id)
      setComparisonResult(result)
    } catch (error: any) {
      console.error('Comparison error:', error)
      setComparisonError(error.response?.data?.detail || 'Failed to compare papers')
    } finally {
      setIsComparing(false)
    }
  }

  const handlePaper2Select = (paper: Paper) => {
    setSelectedPaper2(paper)
    setComparisonResult(null)
  }

  const renderComparisonSection = (title: string, icon: React.ReactNode, content: string[], color: string) => (
    <div className="card">
      <div className="flex items-center space-x-2 mb-4">
        {icon}
        <h3 className="text-lg font-semibold text-primary">{title}</h3>
      </div>
      {content.length > 0 ? (
        <ul className="space-y-2">
          {content.map((item, index) => (
            <motion.li
              key={index}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: index * 0.1 }}
              className="flex items-start space-x-2"
            >
              <div className={`w-2 h-2 rounded-full ${color} mt-2 flex-shrink-0`} />
              <span className="text-primary leading-relaxed">{item}</span>
            </motion.li>
          ))}
        </ul>
      ) : (
        <p className="text-secondary italic">No {title.toLowerCase()} identified</p>
      )}
    </div>
  )

  const renderPaperCard = (paper: Paper, isSelected: boolean, onSelect: () => void) => (
    <motion.div
      layout
      className={`
        border rounded-lg p-6 cursor-pointer transition-all duration-200
        ${isSelected
          ? 'border-primary-500 bg-primary-500/5 shadow-lg'
          : 'border-border-default hover:border-primary-300 hover:bg-page'
        }
      `}
      onClick={onSelect}
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
    >
      <div className="flex items-start justify-between mb-4">
        <div className="flex-1">
          <h3 className="text-lg font-semibold text-primary mb-2 line-clamp-2">
            {paper.title}
          </h3>
          <div className="flex items-center space-x-4 text-sm text-secondary">
            {paper.authors.length > 0 && (
              <div className="flex items-center">
                <Users className="w-3 h-3 mr-1" />
                <span>{paper.authors[0]}</span>
                {paper.authors.length > 1 && (
                  <span className="ml-1">+{paper.authors.length - 1}</span>
                )}
              </div>
            )}
            <div className="flex items-center">
              <Calendar className="w-3 h-3 mr-1" />
              <span>{formatDistanceToNow(new Date(paper.upload_time), { addSuffix: true })}</span>
            </div>
            <div className="flex items-center">
              <FileText className="w-3 h-3 mr-1" />
              <span>{paper.metadata.page_count}p</span>
            </div>
          </div>
        </div>
        {isSelected && (
          <div className="ml-4">
            <CheckCircle className="w-6 h-6 text-primary-500" />
          </div>
        )}
      </div>
      
      {paper.abstract && (
        <p className="text-sm text-secondary line-clamp-3">
          {paper.abstract}
        </p>
      )}
    </motion.div>
  )

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="h-full overflow-y-auto p-6"
    >
      <div className="max-w-6xl mx-auto space-y-6">
        {!selectedPaper2 ? (
          /* Paper Selection */
          <>
            <div className="text-center mb-8">
              <GitCompare className="w-12 h-12 text-primary-500 mx-auto mb-4" />
              <h2 className="text-2xl font-bold text-primary mb-2">Compare Papers</h2>
              <p className="text-secondary">
                Select another paper to compare with "{currentPaper.title}"
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
              {/* Current Paper */}
              <div>
                <h3 className="text-lg font-semibold text-primary mb-4 flex items-center">
                  <span className="w-2 h-2 bg-green-500 rounded-full mr-2"></span>
                  Paper 1 (Selected)
                </h3>
                {renderPaperCard(currentPaper, true, () => {})}
              </div>

              {/* Paper Selection */}
              <div>
                <h3 className="text-lg font-semibold text-primary mb-4 flex items-center">
                  <span className="w-2 h-2 bg-gray-400 rounded-full mr-2"></span>
                  Paper 2 (Choose)
                </h3>
                <div className="space-y-4 max-h-96 overflow-y-auto">
                  {/* This would be populated with other papers from the user's library */}
                  <div className="text-center text-secondary py-8">
                    <FileText className="w-8 h-8 mx-auto mb-2" />
                    <p className="text-sm">
                      Upload more papers or select from your library to compare
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </>
        ) : (
          /* Comparison View */
          <>
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-2xl font-bold text-primary">Paper Comparison</h2>
              <button
                onClick={() => setSelectedPaper2(null)}
                className="text-secondary hover:text-primary transition-colors"
              >
                Change papers
              </button>
            </div>

            {/* Selected Papers Summary */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="card">
                <h3 className="text-lg font-semibold text-primary mb-4 flex items-center">
                  <span className="w-2 h-2 bg-green-500 rounded-full mr-2"></span>
                  Paper 1
                </h3>
                <h4 className="font-medium text-primary mb-2">{currentPaper.title}</h4>
                <div className="text-sm text-secondary space-y-1">
                  <div>Authors: {currentPaper.authors.slice(0, 2).join(', ')}</div>
                  <div>Pages: {currentPaper.metadata.page_count}</div>
                  <div>Figures: {currentPaper.metadata.figure_count}</div>
                </div>
              </div>

              <div className="card">
                <h3 className="text-lg font-semibold text-primary mb-4 flex items-center">
                  <span className="w-2 h-2 bg-blue-500 rounded-full mr-2"></span>
                  Paper 2
                </h3>
                <h4 className="font-medium text-primary mb-2">{selectedPaper2.title}</h4>
                <div className="text-sm text-secondary space-y-1">
                  <div>Authors: {selectedPaper2.authors.slice(0, 2).join(', ')}</div>
                  <div>Pages: {selectedPaper2.metadata.page_count}</div>
                  <div>Figures: {selectedPaper2.metadata.figure_count}</div>
                </div>
              </div>
            </div>

            {/* Compare Button */}
            <div className="text-center">
              <button
                onClick={handleCompare}
                disabled={isComparing}
                className="btn-primary"
              >
                {isComparing ? (
                  <div className="flex items-center space-x-2">
                    <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin"></div>
                    <span>Comparing...</span>
                  </div>
                ) : (
                  <div className="flex items-center space-x-2">
                    <GitCompare className="w-4 h-4" />
                    <span>Compare Papers</span>
                  </div>
                )}
              </button>
            </div>

            {/* Comparison Results */}
            <AnimatePresence>
              {comparisonResult && (
                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -20 }}
                  className="space-y-6"
                >
                  {/* Overall Assessment */}
                  {comparisonResult.overall_assessment && (
                    <div className="card">
                      <div className="flex items-center space-x-2 mb-4">
                        <Brain className="w-5 h-5 text-explanation-technical" />
                        <h3 className="text-lg font-semibold text-primary">Overall Assessment</h3>
                      </div>
                      <p className="text-primary leading-relaxed">{comparisonResult.overall_assessment}</p>
                    </div>
                  )}

                  {/* Similarities */}
                  {renderComparisonSection(
                    'Similarities',
                    <CheckCircle className="w-5 h-5 text-green-500" />,
                    comparisonResult.similarities,
                    'bg-green-500'
                  )}

                  {/* Differences */}
                  <div className="space-y-4">
                    <h3 className="text-lg font-semibold text-primary flex items-center">
                      <AlertCircle className="w-5 h-5 text-amber-500 mr-2" />
                      Key Differences
                    </h3>
                    <div className="grid gap-4">
                      {comparisonResult.differences.map((diff, index) => (
                        <motion.div
                          key={index}
                          initial={{ opacity: 0, x: -20 }}
                          animate={{ opacity: 1, x: 0 }}
                          transition={{ delay: index * 0.1 }}
                          className="card"
                        >
                          <div className="flex items-start justify-between mb-3">
                            <h4 className="font-medium text-primary">{diff.category}</h4>
                            <span className="text-xs bg-amber-100 text-amber-800 px-2 py-1 rounded">
                              {diff.significance}
                            </span>
                          </div>
                          
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-3">
                            <div>
                              <div className="text-xs text-secondary mb-1">Paper 1</div>
                              <div className="text-sm text-primary bg-green-50 p-3 rounded">
                                {diff.paper1_content}
                              </div>
                            </div>
                            <div>
                              <div className="text-xs text-secondary mb-1">Paper 2</div>
                              <div className="text-sm text-primary bg-blue-50 p-3 rounded">
                                {diff.paper2_content}
                              </div>
                            </div>
                          </div>
                          
                          <div className="text-sm text-secondary">
                            {diff.explanation}
                          </div>
                        </motion.div>
                      ))}
                    </div>
                  </div>

                  {/* Complementary Aspects */}
                  {renderComparisonSection(
                    'Complementary Aspects',
                    <TrendingUp className="w-5 h-5 text-blue-500" />,
                    comparisonResult.complementary_aspects,
                    'bg-blue-500'
                  )}

                  {/* Conflicts */}
                  {comparisonResult.conflict_points.length > 0 && (
                    <div className="card border-red-200">
                      <div className="flex items-center space-x-2 mb-4">
                        <XCircle className="w-5 h-5 text-red-500" />
                        <h3 className="text-lg font-semibold text-primary">Conflicting Findings</h3>
                      </div>
                      <ul className="space-y-2">
                        {comparisonResult.conflict_points.map((conflict, index) => (
                          <li key={index} className="flex items-start space-x-2">
                            <div className="w-2 h-2 rounded-full bg-red-500 mt-2 flex-shrink-0" />
                            <span className="text-primary leading-relaxed">{conflict}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </motion.div>
              )}
            </AnimatePresence>

            {/* Error State */}
            {comparisonError && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className="card border-red-200"
              >
                <div className="flex items-center space-x-2 mb-2">
                  <AlertTriangle className="w-5 h-5 text-red-500" />
                  <h3 className="text-lg font-semibold text-primary">Comparison Error</h3>
                </div>
                <p className="text-secondary">{comparisonError}</p>
              </motion.div>
            )}
          </>
        )}
      </div>
    </motion.div>
  )
}

export default PaperComparison