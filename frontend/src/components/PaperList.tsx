import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  FileText, 
  Search, 
  Clock, 
  Users, 
  BookOpen,
  ChevronRight,
  MoreVertical,
  Trash2,
  Eye,
  Download
} from 'lucide-react'
import { Paper } from '../types'
import { formatDistanceToNow } from 'date-fns'

interface PaperListProps {
  papers: Paper[]
  selectedPaper: Paper | null
  onPaperSelect: (paper: Paper) => void
  onPaperDeselect: () => void
  onRefresh: () => void
}

const PaperList: React.FC<PaperListProps> = ({
  papers,
  selectedPaper,
  onPaperSelect,
  onPaperDeselect,
  onRefresh
}) => {
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState<'date' | 'title' | 'author'>('date')
  const [showActions, setShowActions] = useState<string | null>(null)

  // Filter and sort papers
  const filteredPapers = papers
    .filter(paper => {
      if (!searchQuery) return true
      const query = searchQuery.toLowerCase()
      return (
        paper.title.toLowerCase().includes(query) ||
        paper.authors.some(author => author.toLowerCase().includes(query)) ||
        (paper.abstract && paper.abstract.toLowerCase().includes(query))
      )
    })
    .sort((a, b) => {
      switch (sortBy) {
        case 'date':
          return new Date(b.upload_time).getTime() - new Date(a.upload_time).getTime()
        case 'title':
          return a.title.localeCompare(b.title)
        case 'author':
          return (a.authors[0] || '').localeCompare(b.authors[0] || '')
        default:
          return 0
      }
    })

  const handlePaperClick = (paper: Paper) => {
    if (selectedPaper?.paper_id === paper.paper_id) {
      onPaperDeselect()
    } else {
      onPaperSelect(paper)
    }
  }

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="p-4 border-b border-border-default">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-primary">
            Papers ({papers.length})
          </h2>
          <button
            onClick={onRefresh}
            className="p-2 rounded-lg hover:bg-page transition-colors"
            title="Refresh papers"
          >
            <svg className="w-4 h-4 text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
          </button>
        </div>

        {/* Search */}
        <div className="relative mb-3">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-secondary" />
          <input
            type="text"
            placeholder="Search papers..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-10 pr-4 py-2 input-field text-sm"
          />
        </div>

        {/* Sort Options */}
        <div className="flex space-x-2">
          {(['date', 'title', 'author'] as const).map((option) => (
            <button
              key={option}
              onClick={() => setSortBy(option)}
              className={`px-3 py-1 rounded-md text-xs font-medium transition-colors ${
                sortBy === option
                  ? 'bg-primary-500 text-white'
                  : 'bg-gray-100 dark:bg-gray-700 text-secondary hover:bg-gray-200 dark:hover:bg-gray-600'
              }`}
            >
              {option.charAt(0).toUpperCase() + option.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {/* Papers List */}
      <div className="flex-1 overflow-y-auto">
        <AnimatePresence>
          {filteredPapers.length === 0 ? (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex flex-col items-center justify-center h-full text-center p-8"
            >
              <FileText className="w-12 h-12 text-secondary mb-4" />
              <h3 className="text-lg font-medium text-primary mb-2">
                {papers.length === 0 ? 'No papers yet' : 'No papers found'}
              </h3>
              <p className="text-sm text-secondary text-balance">
                {papers.length === 0
                  ? 'Upload your first research paper to get started'
                  : 'Try adjusting your search query or filters'
                }
              </p>
            </motion.div>
          ) : (
            <div className="space-y-2 p-4">
              {filteredPapers.map((paper, index) => (
                <motion.div
                  key={paper.paper_id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -20 }}
                  transition={{ delay: index * 0.05 }}
                  className={`
                    relative group rounded-lg border transition-all duration-200 cursor-pointer
                    ${selectedPaper?.paper_id === paper.paper_id
                      ? 'border-primary-500 bg-primary-500/5'
                      : 'border-border-default hover:border-primary-300 hover:bg-page'
                    }
                  `}
                  onClick={() => handlePaperClick(paper)}
                >
                  <div className="p-4">
                    <div className="flex items-start justify-between mb-2">
                      <h3 className="text-sm font-semibold text-primary line-clamp-2 flex-1 mr-2">
                        {paper.title || 'Untitled Paper'}
                      </h3>
                      <div className="relative">
                        <button
                          onClick={(e) => {
                            e.stopPropagation()
                            setShowActions(showActions === paper.paper_id ? null : paper.paper_id)
                          }}
                          className="p-1 rounded hover:bg-page transition-colors opacity-0 group-hover:opacity-100"
                        >
                          <MoreVertical className="w-4 h-4 text-secondary" />
                        </button>
                        
                        {/* Actions Menu */}
                        <AnimatePresence>
                          {showActions === paper.paper_id && (
                            <motion.div
                              initial={{ opacity: 0, scale: 0.95, y: -10 }}
                              animate={{ opacity: 1, scale: 1, y: 0 }}
                              exit={{ opacity: 0, scale: 0.95, y: -10 }}
                              className="absolute right-0 top-8 bg-surface border border-border-default rounded-lg shadow-lg py-1 z-10 min-w-[120px]"
                              onMouseLeave={() => setShowActions(null)}
                            >
                              <button className="w-full px-3 py-2 text-left text-sm hover:bg-page flex items-center space-x-2">
                                <Eye className="w-3 h-3" />
                                <span>View</span>
                              </button>
                              <button className="w-full px-3 py-2 text-left text-sm hover:bg-page flex items-center space-x-2">
                                <Download className="w-3 h-3" />
                                <span>Download</span>
                              </button>
                              <hr className="my-1 border-border-default" />
                              <button className="w-full px-3 py-2 text-left text-sm hover:bg-page text-red-600 flex items-center space-x-2">
                                <Trash2 className="w-3 h-3" />
                                <span>Delete</span>
                              </button>
                            </motion.div>
                          )}
                        </AnimatePresence>
                      </div>
                    </div>

                    {/* Authors */}
                    {paper.authors.length > 0 && (
                      <div className="flex items-center text-xs text-secondary mb-2">
                        <Users className="w-3 h-3 mr-1" />
                        <span className="truncate">
                          {paper.authors.slice(0, 3).join(', ')}
                          {paper.authors.length > 3 && ` +${paper.authors.length - 3} more`}
                        </span>
                      </div>
                    )}

                    {/* Metadata */}
                    <div className="flex items-center justify-between text-xs text-secondary">
                      <div className="flex items-center">
                        <Clock className="w-3 h-3 mr-1" />
                        <span>{formatDistanceToNow(new Date(paper.upload_time), { addSuffix: true })}</span>
                      </div>
                      
                      <div className="flex items-center space-x-3">
                        <div className="flex items-center">
                          <BookOpen className="w-3 h-3 mr-1" />
                          <span>{paper.metadata.page_count}p</span>
                        </div>
                        {paper.metadata.figure_count > 0 && (
                          <div className="flex items-center">
                            <div className="w-3 h-3 mr-1 bg-explanation-simple rounded-full"></div>
                            <span>{paper.metadata.figure_count}</span>
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Abstract Preview */}
                    {paper.abstract && (
                      <p className="text-xs text-secondary mt-2 line-clamp-2">
                        {paper.abstract}
                      </p>
                    )}

                    {/* Selection Indicator */}
                    {selectedPaper?.paper_id === paper.paper_id && (
                      <motion.div
                        initial={{ scale: 0 }}
                        animate={{ scale: 1 }}
                        className="absolute left-0 top-0 bottom-0 w-1 bg-primary-500 rounded-r"
                      />
                    )}
                  </div>

                  {/* Click to select indicator */}
                  <div className="absolute right-4 top-1/2 transform -translate-y-1/2 opacity-0 group-hover:opacity-100 transition-opacity">
                    <ChevronRight className="w-4 h-4 text-secondary" />
                  </div>
                </motion.div>
              ))}
            </div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}

export default PaperList