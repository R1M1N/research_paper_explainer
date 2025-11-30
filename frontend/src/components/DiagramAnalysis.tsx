import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Image as ImageIcon, 
  Eye, 
  Download, 
  ZoomIn, 
  ZoomOut,
  RotateCw,
  Lightbulb,
  ArrowRight,
  AlertCircle
} from 'lucide-react'
import { Paper, AnalysisResult } from '../types'

interface DiagramAnalysisProps {
  paper: Paper
  analysisResult: AnalysisResult | null
  isAnalyzing: boolean
}

const DiagramAnalysis: React.FC<DiagramAnalysisProps> = ({
  paper,
  analysisResult,
  isAnalyzing
}) => {
  const [selectedImage, setSelectedImage] = useState<string | null>(null)
  const [zoomLevel, setZoomLevel] = useState(1)
  const [imageError, setImageError] = useState<{ [key: string]: boolean }>({})

  const handleImageError = (imagePath: string) => {
    setImageError(prev => ({ ...prev, [imagePath]: true }))
  }

  const handleZoomIn = () => {
    setZoomLevel(prev => Math.min(prev + 0.25, 3))
  }

  const handleZoomOut = () => {
    setZoomLevel(prev => Math.max(prev - 0.25, 0.5))
  }

  const handleResetZoom = () => {
    setZoomLevel(1)
  }

  // Get diagram analysis from result
  const diagramAnalyses = analysisResult?.diagram_analysis || []

  if (isAnalyzing) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="h-full flex items-center justify-center p-6"
      >
        <div className="card max-w-md text-center">
          <div className="w-16 h-16 mx-auto mb-4 relative">
            <div className="w-16 h-16 border-4 border-explanation-technical/20 border-t-explanation-technical rounded-full animate-spin"></div>
            <ImageIcon className="absolute inset-0 m-auto w-8 h-8 text-explanation-technical" />
          </div>
          <h3 className="text-lg font-semibold text-primary mb-2">
            Analyzing diagrams and figures...
          </h3>
          <p className="text-secondary">
            Our AI is examining all visual elements in the paper
          </p>
        </div>
      </motion.div>
    )
  }

  if (paper.images.length === 0) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="h-full flex items-center justify-center p-6"
      >
        <div className="card max-w-md text-center">
          <ImageIcon className="w-12 h-12 text-secondary mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-primary mb-2">No Diagrams Found</h3>
          <p className="text-secondary">
            This paper doesn't contain extractable diagrams or images
          </p>
        </div>
      </motion.div>
    )
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="h-full flex overflow-hidden"
    >
      {/* Images List */}
      <div className="w-1/3 border-r border-border-default bg-surface overflow-y-auto">
        <div className="p-4 border-b border-border-default">
          <h3 className="text-lg font-semibold text-primary">
            Diagrams & Figures ({paper.images.length})
          </h3>
        </div>
        
        <div className="p-4 space-y-3">
          {paper.images.map((imagePath, index) => {
            const analysis = diagramAnalyses[index]
            const hasError = imageError[imagePath]
            
            return (
              <motion.div
                key={imagePath}
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: index * 0.1 }}
                className={`
                  border rounded-lg p-3 cursor-pointer transition-all
                  ${selectedImage === imagePath
                    ? 'border-explanation-technical bg-explanation-technical/5'
                    : 'border-border-default hover:border-primary-300'
                  }
                `}
                onClick={() => setSelectedImage(imagePath)}
              >
                {/* Image Preview */}
                <div className="aspect-video bg-gray-100 dark:bg-gray-800 rounded-lg mb-3 flex items-center justify-center overflow-hidden">
                  {hasError ? (
                    <div className="text-center">
                      <AlertCircle className="w-8 h-8 text-secondary mx-auto mb-2" />
                      <p className="text-xs text-secondary">Failed to load</p>
                    </div>
                  ) : (
                    <img
                      src={`/api/images/${encodeURIComponent(imagePath)}`}
                      alt={`Figure ${index + 1}`}
                      className="w-full h-full object-cover"
                      onError={() => handleImageError(imagePath)}
                      loading="lazy"
                    />
                  )}
                </div>
                
                {/* Analysis Summary */}
                {analysis ? (
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-medium text-explanation-technical">
                        {analysis.diagram_type}
                      </span>
                      <span className="text-xs text-secondary">
                        {Math.round(analysis.confidence_score * 100)}%
                      </span>
                    </div>
                    <p className="text-sm text-secondary line-clamp-2">
                      {analysis.description}
                    </p>
                  </div>
                ) : (
                  <div className="text-center">
                    <span className="text-xs text-secondary">Analysis pending</span>
                  </div>
                )}
              </motion.div>
            )
          })}
        </div>
      </div>

      {/* Detailed Analysis */}
      <div className="flex-1 flex flex-col">
        {selectedImage ? (
          <div className="flex-1 flex flex-col">
            {/* Image Viewer Header */}
            <div className="bg-surface border-b border-border-default p-4">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="text-lg font-semibold text-primary">
                    Figure Analysis
                  </h3>
                  <p className="text-sm text-secondary">
                    {paper.images.findIndex(img => img === selectedImage) + 1} of {paper.images.length}
                  </p>
                </div>
                
                {/* Image Controls */}
                <div className="flex items-center space-x-2">
                  <button
                    onClick={handleZoomOut}
                    className="p-2 rounded-lg hover:bg-page transition-colors"
                    title="Zoom out"
                  >
                    <ZoomOut className="w-4 h-4 text-secondary" />
                  </button>
                  <span className="text-sm text-secondary px-2">
                    {Math.round(zoomLevel * 100)}%
                  </span>
                  <button
                    onClick={handleZoomIn}
                    className="p-2 rounded-lg hover:bg-page transition-colors"
                    title="Zoom in"
                  >
                    <ZoomIn className="w-4 h-4 text-secondary" />
                  </button>
                  <button
                    onClick={handleResetZoom}
                    className="p-2 rounded-lg hover:bg-page transition-colors"
                    title="Reset zoom"
                  >
                    <RotateCw className="w-4 h-4 text-secondary" />
                  </button>
                  <button
                    className="p-2 rounded-lg hover:bg-page transition-colors"
                    title="Download image"
                  >
                    <Download className="w-4 h-4 text-secondary" />
                  </button>
                </div>
              </div>
            </div>

            {/* Image and Analysis Content */}
            <div className="flex-1 overflow-y-auto">
              <div className="p-6">
                <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-8">
                  {/* Image Viewer */}
                  <div className="space-y-4">
                    <h4 className="text-lg font-semibold text-primary">Visual Content</h4>
                    <div className="border border-border-default rounded-lg p-4 bg-page">
                      <div className="overflow-auto max-h-96">
                        <img
                          src={`/api/images/${encodeURIComponent(selectedImage)}`}
                          alt="Selected figure"
                          className="transition-transform duration-200"
                          style={{ transform: `scale(${zoomLevel})` }}
                          onError={() => handleImageError(selectedImage)}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Analysis */}
                  <div className="space-y-6">
                    {(() => {
                      const analysis = diagramAnalyses.find(a => a.image_path === selectedImage)
                      
                      if (!analysis) {
                        return (
                          <div className="text-center py-8">
                            <Lightbulb className="w-12 h-12 text-secondary mx-auto mb-4" />
                            <h4 className="text-lg font-semibold text-primary mb-2">
                              Analysis in Progress
                            </h4>
                            <p className="text-secondary">
                              The AI is analyzing this diagram...
                            </p>
                          </div>
                        )
                      }

                      return (
                        <>
                          {/* Diagram Type */}
                          <div>
                            <h4 className="text-lg font-semibold text-primary mb-2">Type</h4>
                            <span className="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-explanation-technical/10 text-explanation-technical">
                              {analysis.diagram_type}
                            </span>
                            <div className="mt-2 text-sm text-secondary">
                              Confidence: {Math.round(analysis.confidence_score * 100)}%
                            </div>
                          </div>

                          {/* Description */}
                          <div>
                            <h4 className="text-lg font-semibold text-primary mb-2">Description</h4>
                            <p className="text-primary leading-relaxed">{analysis.description}</p>
                          </div>

                          {/* Key Points */}
                          {analysis.key_points.length > 0 && (
                            <div>
                              <h4 className="text-lg font-semibold text-primary mb-2">Key Points</h4>
                              <ul className="space-y-2">
                                {analysis.key_points.map((point, index) => (
                                  <li key={index} className="flex items-start space-x-2">
                                    <ArrowRight className="w-4 h-4 text-explanation-technical mt-0.5 flex-shrink-0" />
                                    <span className="text-primary">{point}</span>
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {/* Relationships */}
                          {analysis.relationships.length > 0 && (
                            <div>
                              <h4 className="text-lg font-semibold text-primary mb-2">Relationships</h4>
                              <ul className="space-y-2">
                                {analysis.relationships.map((relationship, index) => (
                                  <li key={index} className="flex items-start space-x-2">
                                    <div className="w-2 h-2 rounded-full bg-explanation-technical mt-2 flex-shrink-0" />
                                    <span className="text-primary">{relationship}</span>
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {/* Technical Details */}
                          {analysis.technical_details && (
                            <div>
                              <h4 className="text-lg font-semibold text-primary mb-2">Technical Details</h4>
                              <div className="bg-page border border-border-default rounded-lg p-4">
                                <p className="text-primary leading-relaxed">{analysis.technical_details}</p>
                              </div>
                            </div>
                          )}
                        </>
                      )
                    })()}
                  </div>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <Eye className="w-12 h-12 text-secondary mx-auto mb-4" />
              <h3 className="text-lg font-semibold text-primary mb-2">Select a Diagram</h3>
              <p className="text-secondary">
                Choose a diagram from the list to view detailed analysis
              </p>
            </div>
          </div>
        )}
      </div>
    </motion.div>
  )
}

export default DiagramAnalysis