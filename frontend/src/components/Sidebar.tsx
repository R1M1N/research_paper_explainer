import React from 'react'
import { motion } from 'framer-motion'

interface SidebarProps {
  children: React.ReactNode
  isOpen: boolean
  onClose: () => void
}

const Sidebar: React.FC<SidebarProps> = ({ children, isOpen, onClose }) => {
  return (
    <>
      {/* Overlay */}
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={onClose}
        />
      )}
      
      {/* Sidebar */}
      <motion.div
        initial={{ x: '100%' }}
        animate={{ x: isOpen ? 0 : '100%' }}
        transition={{ type: 'spring', damping: 25, stiffness: 200 }}
        className={`
          fixed top-0 right-0 h-full w-96 bg-surface border-l border-border-default z-50
          lg:relative lg:w-96 lg:border-l lg:border-r lg:z-auto
          ${isOpen ? 'translate-x-0' : 'translate-x-full lg:translate-x-0'}
        `}
      >
        <div className="h-full flex flex-col">
          {children}
        </div>
      </motion.div>
    </>
  )
}

export default Sidebar