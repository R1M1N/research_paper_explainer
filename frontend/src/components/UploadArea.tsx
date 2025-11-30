import React, { useState, useCallback } from 'react'
import { useDropzone } from 'react-dropzone'
import { motion, AnimatePresence } from 'framer-motion'
import { toast } from 'react-hot-toast'
import { UploadCloud, FileText, AlertCircle } from 'lucide-react'
import { api } from '../services/api'
import { ProcessingStatus } from '../types'

interface UploadAreaProps {
  onUpload: (paperId: string) => void
  isProcessing: boolean
  onProcessingUpdate: (status: ProcessingStatus) => void
}

const UploadArea: React.FC<UploadAreaProps> = ({ 
  onUpload, 
  isProcessing, 
  onProcessingUpdate 
}) => {
  const [uploadProgress, setUploadProgress] = useState(0)
  const [currentFile, setCurrentFile] = useState<string>('')

  const onDrop = useCallback(async (acceptedFiles: File[]) => {
    if (acceptedFiles.length === 0) return
    
    const file = acceptedFiles[0]
    
    // Validate file type
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      toast.error('Please upload a PDF file only')
      return
    }
    
    // Validate file size (max 50MB)
    if (file.size > 50 * 1024 * 1024) {
      toast.error('File size must be less than 50MB')
      return
    }
    
    try {
      setCurrentFile(file.name)
      setUploadProgress(0)
      
      // Start upload
      const uploadPromise = api.uploadPaper(file)
      
      // Simulate progress updates
      const progressInterval = setInterval(() => {
        setUploadProgress(prev => Math.min(prev + 10, 90))
      }, 200)
      
      const response = await uploadPromise
      
      clearInterval(progressInterval)
      setUploadProgress(100)
      
      toast.success('File uploaded successfully!')
      onUpload(response.paper_id)
      
      // Connect to WebSocket for real-time updates
      const ws = api.createWebSocketConnection(response.paper_id)
      
      ws.onmessage = (event) => {
        try {
          const status: ProcessingStatus = JSON.parse(event.data)
          onProcessingUpdate(status)
        } catch (error) {
          console.error('Error parsing WebSocket message:', error)
        }
      }
      
      ws.onerror = (error) => {
        console.error('WebSocket error:', error)
        toast.error('Connection error during processing')
      }
      
    } catch (error: any) {
      console.error('Upload error:', error)
      toast.error(error.response?.data?.detail || 'Failed to upload file')
      setCurrentFile('')
      setUploadProgress(0)
    }
  }, [onUpload, onProcessingUpdate])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf']
    },
    multiple: false,
    disabled: isProcessing
  })

  return (
    <div className="w-full">
      <div
        {...getRootProps()}
        className={`
          upload-zone p-8 text-center cursor-pointer
          ${isDragActive ? 'dragover' : ''}
          ${isProcessing ? 'opacity-50 cursor-not-allowed' : ''}
        `}
      >
        <input {...getInputProps()} />
        
        <AnimatePresence mode="wait">
          {isProcessing ? (
            <motion.div
              key="processing"
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.9 }}
              className="space-y-4"
            >
              <div className="w-16 h-16 mx-auto relative">
                <div className="w-16 h-16 border-4 border-primary-500/20 border-t-primary-500 rounded-full animate-spin"></div>
                <div className="absolute inset-0 flex items-center justify-center">
                  <FileText className="w-6 h-6 text-primary-500" />
                </div>
              </div>
              
              <div>
                <p className="font-medium text-primary">Processing {currentFile}</p>
                <p className="text-sm text-secondary mt-1">
                  Extracting text and analyzing content...
                </p>
              </div>
              
              <div className="w-full max-w-xs mx-auto">
                <div className="progress-bar">
                  <motion.div 
                    className="progress-fill"
                    initial={{ width: 0 }}
                    animate={{ width: `${uploadProgress}%` }}
                    transition={{ duration: 0.3 }}
                  />
                </div>
                <p className="text-xs text-secondary text-center mt-2">
                  {uploadProgress}% complete
                </p>
              </div>
            </motion.div>
          ) : (
            <motion.div
              key="upload"
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.9 }}
              className="space-y-4"
            >
              {isDragActive ? (
                <>
                  <UploadCloud className="w-12 h-12 mx-auto text-primary-500" />
                  <div>
                    <p className="text-lg font-medium text-primary">Drop your PDF here</p>
                    <p className="text-sm text-secondary">Release to upload</p>
                  </div>
                </>
              ) : (
                <>
                  <UploadCloud className="w-12 h-12 mx-auto text-secondary" />
                  <div>
                    <p className="text-lg font-medium text-primary mb-2">
                      Drop your PDF here, or click to browse
                    </p>
                    <p className="text-sm text-secondary">
                      Supports PDF files up to 50MB
                    </p>
                  </div>
                </>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      
      {/* File Requirements */}
      <motion.div 
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
        className="mt-4 text-center"
      >
        <div className="flex items-center justify-center space-x-4 text-xs text-secondary">
          <div className="flex items-center space-x-1">
            <FileText className="w-3 h-3" />
            <span>PDF only</span>
          </div>
          <div className="flex items-center space-x-1">
            <AlertCircle className="w-3 h-3" />
            <span>Max 50MB</span>
          </div>
          <div className="flex items-center space-x-1">
            <div className="w-3 h-3 rounded-full bg-green-500"></div>
            <span>Secure processing</span>
          </div>
        </div>
      </motion.div>
    </div>
  )
}

export default UploadArea