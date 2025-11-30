import React, { useState, useEffect } from 'react'
import { Routes, Route } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { Toaster } from 'react-hot-toast'

// Components
import Header from './components/Header'
import UploadArea from './components/UploadArea'
import PaperList from './components/PaperList'
import PaperViewer from './components/PaperViewer'
import ComparisonView from './components/ComparisonView'
import Sidebar from './components/Sidebar'
import ChatInterface from './components/ChatInterface'

// Types
import { Paper, ProcessingStatus } from './types'

// API
import { api } from './services/api'

function App() {
  const [papers, setPapers] = useState<Paper[]>([])
  const [selectedPaper, setSelectedPaper] = useState<Paper | null>(null)
  const [isProcessing, setIsProcessing] = useState(false)
  const [processingStatus, setProcessingStatus] = useState<ProcessingStatus | null>(null)
  const [darkMode, setDarkMode] = useState(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('darkMode') === 'true' || 
             (!localStorage.getItem('darkMode') && window.matchMedia('(prefers-color-scheme: dark)').matches)
    }
    return false
  })

  // Load papers on component mount
  useEffect(() => {
    loadPapers()
  }, [])

  // Apply dark mode
  useEffect(() => {
    if (darkMode) {
      document.documentElement.classList.add('dark')
    } else {
      document.documentElement.classList.remove('dark')
    }
    localStorage.setItem('darkMode', darkMode.toString())
  }, [darkMode])

  const loadPapers = async () => {
    try {
      const response = await api.getPapers()
      setPapers(response.papers || [])
    } catch (error) {
      console.error('Error loading papers:', error)
    }
  }

  const handlePaperUploaded = (paperId: string) => {
    setIsProcessing(true)
    setProcessingStatus({
      paper_id: paperId,
      stage: 'upload',
      progress: 0.1,
      message: 'Processing uploaded file...',
      timestamp: new Date().toISOString()
    })
  }

  const handleProcessingUpdate = (status: ProcessingStatus) => {
    setProcessingStatus(status)
    if (status.stage === 'completed') {
      setIsProcessing(false)
      loadPapers() // Reload papers list
    }
  }

  const handlePaperSelected = (paper: Paper) => {
    setSelectedPaper(paper)
  }

  const handlePaperDeselected = () => {
    setSelectedPaper(null)
  }

  const toggleDarkMode = () => {
    setDarkMode(!darkMode)
  }

  return (
    <div className="min-h-screen bg-page dark:bg-page text-primary">
      {/* Header */}
      <Header 
        darkMode={darkMode} 
        onToggleDarkMode={toggleDarkMode}
      />

      {/* Main Layout */}
      <div className="flex h-[calc(100vh-64px)]">
        {/* Left Sidebar */}
        <div className="w-80 border-r border-border-default bg-surface">
          <div className="h-full flex flex-col">
            {/* Upload Area */}
            {!selectedPaper && (
              <div className="p-4 border-b border-border-default">
                <UploadArea 
                  onUpload={handlePaperUploaded}
                  isProcessing={isProcessing}
                  onProcessingUpdate={handleProcessingUpdate}
                />
              </div>
            )}

            {/* Papers List */}
            <div className="flex-1 overflow-hidden">
              <PaperList 
                papers={papers}
                selectedPaper={selectedPaper}
                onPaperSelect={handlePaperSelected}
                onPaperDeselect={handlePaperDeselected}
                onRefresh={loadPapers}
              />
            </div>
          </div>
        </div>

        {/* Main Content Area */}
        <div className="flex-1 flex">
          {/* Primary Content */}
          <div className="flex-1 overflow-hidden">
            <AnimatePresence mode="wait">
              {selectedPaper ? (
                <PaperViewer
                  key={selectedPaper.paper_id}
                  paper={selectedPaper}
                  onClose={handlePaperDeselected}
                />
              ) : (
                <motion.div
                  key="welcome"
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -20 }}
                  className="h-full flex items-center justify-center p-8"
                >
                  <div className="max-w-2xl text-center">
                    <motion.div
                      initial={{ scale: 0.9 }}
                      animate={{ scale: 1 }}
                      transition={{ delay: 0.2 }}
                      className="mb-8"
                    >
                      <h1 className="text-4xl font-bold text-primary mb-4">
                        Research Paper Explainer
                      </h1>
                      <p className="text-lg text-secondary text-balance">
                        Upload a research paper to get simple explanations, technical analysis, 
                        and compare it with other papers using AI-powered tools.
                      </p>
                    </motion.div>

                    <motion.div
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ delay: 0.4 }}
                      className="grid grid-cols-1 md:grid-cols-3 gap-6"
                    >
                      <div className="card text-center">
                        <div className="w-12 h-12 bg-explanation-simple/20 rounded-lg flex items-center justify-center mx-auto mb-4">
                          <svg className="w-6 h-6 text-explanation-simple" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.746 0 3.332.477 4.5 1.253v13C19.832 18.477 18.246 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
                          </svg>
                        </div>
                        <h3 className="font-semibold mb-2">Simple Explanations</h3>
                        <p className="text-sm text-secondary">Get easy-to-understand explanations of complex research</p>
                      </div>

                      <div className="card text-center">
                        <div className="w-12 h-12 bg-explanation-technical/20 rounded-lg flex items-center justify-center mx-auto mb-4">
                          <svg className="w-6 h-6 text-explanation-technical" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                          </svg>
                        </div>
                        <h3 className="font-semibold mb-2">Technical Analysis</h3>
                        <p className="text-sm text-secondary">Detailed technical breakdown for researchers</p>
                      </div>

                      <div className="card text-center">
                        <div className="w-12 h-12 bg-primary-500/20 rounded-lg flex items-center justify-center mx-auto mb-4">
                          <svg className="w-6 h-6 text-primary-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" />
                          </svg>
                        </div>
                        <h3 className="font-semibold mb-2">Paper Comparison</h3>
                        <p className="text-sm text-secondary">Compare papers and find differences easily</p>
                      </div>
                    </motion.div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Right Sidebar */}
          {selectedPaper && (
            <div className="w-96 border-l border-border-default bg-surface">
              <ChatInterface 
                paper={selectedPaper}
                onCompare={() => {/* TODO: Implement comparison */}}
              />
            </div>
          )}
        </div>
      </div>

      {/* Processing Status Overlay */}
      <AnimatePresence>
        {isProcessing && processingStatus && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/50 flex items-center justify-center z-50"
          >
            <motion.div
              initial={{ scale: 0.9, y: 20 }}
              animate={{ scale: 1, y: 0 }}
              exit={{ scale: 0.9, y: 20 }}
              className="bg-surface rounded-xl p-6 max-w-md w-full mx-4"
            >
              <div className="text-center mb-4">
                <h3 className="text-lg font-semibold mb-2">Processing Paper</h3>
                <p className="text-sm text-secondary">{processingStatus.message}</p>
              </div>
              
              <div className="progress-bar mb-2">
                <motion.div 
                  className="progress-fill"
                  initial={{ width: 0 }}
                  animate={{ width: `${processingStatus.progress * 100}%` }}
                  transition={{ duration: 0.5 }}
                />
              </div>
              
              <div className="text-center text-xs text-secondary">
                {Math.round(processingStatus.progress * 100)}% • {processingStatus.stage}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default App