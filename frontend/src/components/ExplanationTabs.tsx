import React from 'react'
import { motion } from 'framer-motion'
import { Brain, Target, Lightbulb, AlertTriangle, TrendingUp, FileText } from 'lucide-react'
import { AnalysisResult } from '../types'

interface ExplanationTabsProps {
  type: 'simple' | 'technical'
  analysisResult: AnalysisResult | null
  isAnalyzing: boolean
  analysisError: string | null
}

const ExplanationTabs: React.FC<ExplanationTabsProps> = ({
  type,
  analysisResult,
  isAnalyzing,
  analysisError
}) => {
  const explanation = analysisResult?.[`${type}_explanation`]
  const colorScheme = type === 'simple' ? 'simple' : 'technical'

  if (analysisError) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="h-full flex items-center justify-center p-6"
      >
        <div className="card max-w-md text-center">
          <AlertTriangle className="w-12 h-12 text-red-500 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-primary mb-2">Analysis Error</h3>
          <p className="text-secondary">{analysisError}</p>
        </div>
      </motion.div>
    )
  }

  if (isAnalyzing) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="h-full flex items-center justify-center p-6"
      >
        <div className="card max-w-md text-center">
          <div className="w-16 h-16 mx-auto mb-4 relative">
            <div className="w-16 h-16 border-4 border-primary-500/20 border-t-primary-500 rounded-full animate-spin"></div>
            <Brain className="absolute inset-0 m-auto w-8 h-8 text-primary-500" />
          </div>
          <h3 className="text-lg font-semibold text-primary mb-2">
            Generating {type} explanation...
          </h3>
          <p className="text-secondary">
            Our AI is analyzing the paper content to create a {type} explanation
          </p>
        </div>
      </motion.div>
    )
  }

  if (!explanation) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="h-full flex items-center justify-center p-6"
      >
        <div className="card max-w-md text-center">
          <Brain className="w-12 h-12 text-secondary mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-primary mb-2">No Analysis Yet</h3>
          <p className="text-secondary">
            Start the analysis to get a {type} explanation of this paper
          </p>
        </div>
      </motion.div>
    )
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="h-full overflow-y-auto p-6"
    >
      <div className="max-w-4xl mx-auto space-y-6">
        {/* Summary */}
        <div className="card">
          <div className="flex items-center space-x-2 mb-4">
            <FileText className={`w-5 h-5 text-explanation-${colorScheme}`} />
            <h3 className="text-lg font-semibold text-primary">Summary</h3>
          </div>
          <p className="text-primary leading-relaxed">{explanation.summary}</p>
          
          {/* Confidence Score */}
          <div className="mt-4 flex items-center justify-between">
            <div className="text-sm text-secondary">
              Confidence: <span className="font-medium">{Math.round(explanation.confidence_score * 100)}%</span>
            </div>
            <div className="flex items-center space-x-2">
              <div className="w-24 bg-gray-200 dark:bg-gray-700 rounded-full h-2">
                <div 
                  className={`bg-explanation-${colorScheme} h-2 rounded-full transition-all duration-500`}
                  style={{ width: `${explanation.confidence_score * 100}%` }}
                />
              </div>
            </div>
          </div>
        </div>

        {/* Key Findings */}
        {explanation.key_findings.length > 0 && (
          <div className="card">
            <div className="flex items-center space-x-2 mb-4">
              <Target className={`w-5 h-5 text-explanation-${colorScheme}`} />
              <h3 className="text-lg font-semibold text-primary">Key Findings</h3>
            </div>
            <ul className="space-y-3">
              {explanation.key_findings.map((finding, index) => (
                <motion.li
                  key={index}
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: index * 0.1 }}
                  className="flex items-start space-x-3"
                >
                  <div className={`w-2 h-2 rounded-full bg-explanation-${colorScheme} mt-2 flex-shrink-0`} />
                  <span className="text-primary leading-relaxed">{finding}</span>
                </motion.li>
              ))}
            </ul>
          </div>
        )}

        {/* Methodology */}
        {explanation.methodology && (
          <div className="card">
            <div className="flex items-center space-x-2 mb-4">
              <Brain className={`w-5 h-5 text-explanation-${colorScheme}`} />
              <h3 className="text-lg font-semibold text-primary">
                {type === 'simple' ? 'How it Works' : 'Methodology'}
              </h3>
            </div>
            <p className="text-primary leading-relaxed">{explanation.methodology}</p>
          </div>
        )}

        {/* Implications */}
        {explanation.implications && (
          <div className="card">
            <div className="flex items-center space-x-2 mb-4">
              <TrendingUp className={`w-5 h-5 text-explanation-${colorScheme}`} />
              <h3 className="text-lg font-semibold text-primary">
                {type === 'simple' ? 'Why This Matters' : 'Implications & Impact'}
              </h3>
            </div>
            <p className="text-primary leading-relaxed">{explanation.implications}</p>
          </div>
        )}

        {/* Limitations */}
        {explanation.limitations.length > 0 && (
          <div className="card">
            <div className="flex items-center space-x-2 mb-4">
              <AlertTriangle className="w-5 h-5 text-amber-500" />
              <h3 className="text-lg font-semibold text-primary">Limitations</h3>
            </div>
            <ul className="space-y-2">
              {explanation.limitations.map((limitation, index) => (
                <motion.li
                  key={index}
                  initial={{ opacity: 0, x: -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: index * 0.1 }}
                  className="flex items-start space-x-3"
                >
                  <div className="w-2 h-2 rounded-full bg-amber-500 mt-2 flex-shrink-0" />
                  <span className="text-primary leading-relaxed">{limitation}</span>
                </motion.li>
              ))}
            </ul>
          </div>
        )}

        {/* Citations (Technical only) */}
        {type === 'technical' && explanation.citations.length > 0 && (
          <div className="card">
            <div className="flex items-center space-x-2 mb-4">
              <Lightbulb className="w-5 h-5 text-explanation-technical" />
              <h3 className="text-lg font-semibold text-primary">Related Work & Citations</h3>
            </div>
            <ul className="space-y-2">
              {explanation.citations.map((citation, index) => (
                <li key={index} className="text-sm text-secondary font-mono">
                  {citation}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </motion.div>
  )
}

export default ExplanationTabs