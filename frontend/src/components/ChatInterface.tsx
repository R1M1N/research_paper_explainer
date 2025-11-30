import React, { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Send, 
  MessageSquare, 
  Clock, 
  ThumbsUp, 
  ThumbsDown, 
  Lightbulb,
  User,
  Bot,
  RotateCcw
} from 'lucide-react'
import { Paper, QuestionAnswer } from '../types'
import { api } from '../services/api'

interface ChatInterfaceProps {
  paper: Paper
  onCompare: () => void
}

interface ChatMessage {
  id: string
  type: 'question' | 'answer' | 'suggestion'
  content: string
  timestamp: Date
  relevant_sections?: string[]
  confidence_score?: number
  follow_up_suggestions?: string[]
}

const ChatInterface: React.FC<ChatInterfaceProps> = ({ paper, onCompare }) => {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [inputValue, setInputValue] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  useEffect(() => {
    // Add welcome message when component mounts
    if (messages.length === 0) {
      const welcomeMessage: ChatMessage = {
        id: 'welcome',
        type: 'answer',
        content: `Hi! I'm your AI assistant for "${paper.title}". I can help you understand this paper by answering questions about its content, methodology, findings, or anything else you'd like to know. What would you like to ask?`,
        timestamp: new Date(),
        follow_up_suggestions: [
          "What is the main finding of this paper?",
          "How was this research conducted?",
          "What are the limitations of this study?",
          "How does this relate to other research?"
        ]
      }
      setMessages([welcomeMessage])
    }
  }, [paper.title])

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  const handleSendMessage = async (question: string) => {
    if (!question.trim()) return

    const userMessage: ChatMessage = {
      id: `user_${Date.now()}`,
      type: 'question',
      content: question,
      timestamp: new Date()
    }

    setMessages(prev => [...prev, userMessage])
    setInputValue('')
    setIsTyping(true)
    setError(null)

    try {
      // In a real implementation, you would call the Q&A agent
      // const result = await api.askQuestion(paper.paper_id, question)
      
      // For now, simulate AI response
      await new Promise(resolve => setTimeout(resolve, 1500))
      
      const aiResponse: ChatMessage = {
        id: `ai_${Date.now()}`,
        type: 'answer',
        content: generateSimulatedResponse(question, paper),
        timestamp: new Date(),
        relevant_sections: ['Abstract', 'Introduction', 'Results'],
        confidence_score: 0.8,
        follow_up_suggestions: generateFollowUpQuestions(question)
      }

      setMessages(prev => [...prev, aiResponse])
    } catch (error: any) {
      console.error('Error getting AI response:', error)
      setError('Failed to get response. Please try again.')
    } finally {
      setIsTyping(false)
    }
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    handleSendMessage(inputValue)
  }

  const handleSuggestionClick = (suggestion: string) => {
    handleSendMessage(suggestion)
  }

  const clearChat = () => {
    setMessages([])
    setError(null)
  }

  const renderMessage = (message: ChatMessage) => {
    const isUser = message.type === 'question'
    
    return (
      <motion.div
        key={message.id}
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}
      >
        <div className={`flex ${isUser ? 'flex-row-reverse' : 'flex-row'} items-start space-x-2 max-w-[80%]`}>
          {/* Avatar */}
          <div className={`
            w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0
            ${isUser ? 'bg-primary-500 ml-2' : 'bg-gray-200 dark:bg-gray-700 mr-2'}
          `}>
            {isUser ? (
              <User className="w-4 h-4 text-white" />
            ) : (
              <Bot className="w-4 h-4 text-gray-600 dark:text-gray-300" />
            )}
          </div>

          {/* Message Content */}
          <div className={`
            px-4 py-3 rounded-2xl
            ${isUser 
              ? 'bg-primary-500 text-white rounded-br-sm' 
              : 'bg-gray-100 dark:bg-gray-800 text-primary rounded-bl-sm'
            }
          `}>
            <p className="text-sm leading-relaxed whitespace-pre-wrap">
              {message.content}
            </p>
            
            {/* Message metadata */}
            <div className={`flex items-center justify-between mt-2 text-xs ${
              isUser ? 'text-primary-200' : 'text-secondary'
            }`}>
              <span>{message.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
              {!isUser && message.confidence_score && (
                <span>Confidence: {Math.round(message.confidence_score * 100)}%</span>
              )}
            </div>

            {/* Relevant sections */}
            {!isUser && message.relevant_sections && message.relevant_sections.length > 0 && (
              <div className="mt-2 pt-2 border-t border-gray-200 dark:border-gray-700">
                <div className="text-xs text-secondary mb-1">Relevant sections:</div>
                <div className="flex flex-wrap gap-1">
                  {message.relevant_sections.map((section, index) => (
                    <span
                      key={index}
                      className="text-xs bg-primary-500/10 text-primary-500 px-2 py-1 rounded"
                    >
                      {section}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Follow-up suggestions */}
            {!isUser && message.follow_up_suggestions && message.follow_up_suggestions.length > 0 && (
              <div className="mt-3 pt-2 border-t border-gray-200 dark:border-gray-700">
                <div className="text-xs text-secondary mb-2">Follow-up questions:</div>
                <div className="space-y-1">
                  {message.follow_up_suggestions.map((suggestion, index) => (
                    <button
                      key={index}
                      onClick={() => handleSuggestionClick(suggestion)}
                      className="block w-full text-left text-xs bg-primary-500/5 hover:bg-primary-500/10 text-primary-500 px-2 py-1 rounded transition-colors"
                    >
                      • {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Feedback buttons for AI responses */}
            {!isUser && (
              <div className="flex items-center space-x-2 mt-2 pt-2 border-t border-gray-200 dark:border-gray-700">
                <span className="text-xs text-secondary">Was this helpful?</span>
                <button className="p-1 rounded hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors">
                  <ThumbsUp className="w-3 h-3 text-secondary" />
                </button>
                <button className="p-1 rounded hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors">
                  <ThumbsDown className="w-3 h-3 text-secondary" />
                </button>
              </div>
            )}
          </div>
        </div>
      </motion.div>
    )
  }

  const renderTypingIndicator = () => (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex justify-start mb-4"
    >
      <div className="flex items-start space-x-2 max-w-[80%]">
        <div className="w-8 h-8 rounded-full bg-gray-200 dark:bg-gray-700 flex items-center justify-center mr-2">
          <Bot className="w-4 h-4 text-gray-600 dark:text-gray-300" />
        </div>
        <div className="bg-gray-100 dark:bg-gray-800 px-4 py-3 rounded-2xl rounded-bl-sm">
          <div className="flex space-x-1">
            <div className="w-2 h-2 bg-secondary rounded-full animate-bounce"></div>
            <div className="w-2 h-2 bg-secondary rounded-full animate-bounce" style={{ animationDelay: '0.1s' }}></div>
            <div className="w-2 h-2 bg-secondary rounded-full animate-bounce" style={{ animationDelay: '0.2s' }}></div>
          </div>
        </div>
      </div>
    </motion.div>
  )

  return (
    <div className="h-full flex flex-col bg-surface">
      {/* Header */}
      <div className="p-4 border-b border-border-default">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <MessageSquare className="w-5 h-5 text-primary-500" />
            <h3 className="font-semibold text-primary">Chat with Paper</h3>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={onCompare}
              className="p-2 rounded-lg hover:bg-page transition-colors"
              title="Compare with other papers"
            >
              <RotateCcw className="w-4 h-4 text-secondary" />
            </button>
            <button
              onClick={clearChat}
              className="p-2 rounded-lg hover:bg-page transition-colors"
              title="Clear chat"
            >
              <Lightbulb className="w-4 h-4 text-secondary" />
            </button>
          </div>
        </div>
        <p className="text-xs text-secondary mt-1">
          Ask anything about "{paper.title}"
        </p>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        <AnimatePresence>
          {messages.map(renderMessage)}
          {isTyping && renderTypingIndicator()}
        </AnimatePresence>
        
        {error && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm"
          >
            {error}
          </motion.div>
        )}
        
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="p-4 border-t border-border-default">
        <form onSubmit={handleSubmit} className="flex space-x-2">
          <input
            ref={inputRef}
            type="text"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder="Ask a question about this paper..."
            className="flex-1 input-field text-sm"
            disabled={isTyping}
          />
          <button
            type="submit"
            disabled={!inputValue.trim() || isTyping}
            className="p-3 bg-primary-500 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
        
        <div className="flex items-center justify-between mt-2 text-xs text-secondary">
          <span>Press Enter to send</span>
          <div className="flex items-center space-x-1">
            <Clock className="w-3 h-3" />
            <span>AI powered</span>
          </div>
        </div>
      </div>
    </div>
  )
}

// Helper functions for simulated responses
function generateSimulatedResponse(question: string, paper: Paper): string {
  const responses = {
    main_findings: `Based on the paper "${paper.title}", the main findings appear to focus on ${paper.abstract?.substring(0, 100) || 'key research insights'}. The authors investigate important aspects that contribute to our understanding of the subject matter.`,
    
    methodology: `The research methodology in "${paper.title}" involves systematic investigation using established research methods. The authors describe their approach in detail, including data collection and analysis procedures.`,
    
    limitations: `According to the paper "${paper.title}", the authors acknowledge several limitations in their study. These include constraints in sample size, methodology choices, and scope that may affect the generalizability of their findings.`,
    
    default: `That's a great question about "${paper.title}". Based on my analysis of the paper, I can provide insights based on the content, methodology, and findings presented by the authors.`
  }

  const lowerQuestion = question.toLowerCase()
  if (lowerQuestion.includes('main finding') || lowerQuestion.includes('key result')) {
    return responses.main_findings
  } else if (lowerQuestion.includes('how') || lowerQuestion.includes('method')) {
    return responses.methodology
  } else if (lowerQuestion.includes('limit') || lowerQuestion.includes('problem')) {
    return responses.limitations
  } else {
    return responses.default
  }
}

function generateFollowUpQuestions(question: string): string[] {
  const suggestions = [
    "Can you explain this in more detail?",
    "What are the practical implications?",
    "How does this compare to other research?",
    "What are the next steps suggested?"
  ]
  
  return suggestions.slice(0, 3)
}

export default ChatInterface