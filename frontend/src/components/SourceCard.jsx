import React, { useState } from 'react';
import { Mail, FileText, ChevronDown, ChevronUp, User, AtSign, Calendar, Tag } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

export const SourceCard = ({ sources = [] }) => {
  const [expanded, setExpanded] = useState(false);

  if (!sources || sources.length === 0) return null;

  const isEmail = (src) => src.document_type === 'EMAIL' || src.from || src.subject;

  return (
    <div className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800">
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex items-center justify-between w-full text-xs font-semibold text-slate-500 dark:text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors py-1"
      >
        <div className="flex items-center gap-2">
          <Mail className="w-3.5 h-3.5 text-indigo-500" />
          <span>Retrieved Sources ({sources.length} email{sources.length !== 1 ? 's' : ''})</span>
        </div>
        {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
      </button>

      <div className="mt-2 grid grid-cols-1 gap-2">
        {sources.slice(0, expanded ? sources.length : 3).map((src, idx) => (
          <motion.div
            key={idx}
            initial={{ opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2, delay: idx * 0.05 }}
            className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/50 text-xs hover:border-indigo-400 dark:hover:border-indigo-500/50 transition-colors"
          >
            {isEmail(src) ? (
              <div className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <Mail className="w-3.5 h-3.5 text-indigo-500 flex-shrink-0" />
                  <span className="font-semibold text-slate-800 dark:text-slate-200 truncate" title={src.filename}>
                    {src.subject ? `"${src.subject}"` : src.filename}
                  </span>
                </div>
                {src.from && (
                  <div className="flex items-center gap-1.5 text-[10px] text-slate-500 dark:text-slate-400">
                    <User className="w-3 h-3 text-indigo-400" />
                    <span className="truncate">{src.from}</span>
                  </div>
                )}
                {src.date && (
                  <div className="flex items-center gap-1.5 text-[10px] text-slate-500 dark:text-slate-400">
                    <Calendar className="w-3 h-3 text-violet-400" />
                    <span>{src.date}</span>
                  </div>
                )}
                <div className="flex items-center justify-between text-[10px] font-mono">
                  <span className="bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 px-1.5 py-0.5 rounded">
                    {src.department || 'General'}
                  </span>
                  <span className="text-slate-400">
                    Score: {(src.score * 100).toFixed(1)}%
                  </span>
                </div>
              </div>
            ) : (
              <div className="space-y-1.5">
                <div className="flex items-center gap-2">
                  <FileText className="w-3.5 h-3.5 text-indigo-500 flex-shrink-0" />
                  <span className="font-semibold text-slate-800 dark:text-slate-200 truncate" title={src.filename}>
                    {src.filename}
                  </span>
                </div>
                <div className="flex items-center justify-between text-[10px] text-slate-500 dark:text-slate-400 font-mono">
                  <span>Page {src.page_number}</span>
                  <span className="bg-indigo-100 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-300 px-1.5 py-0.5 rounded">
                    {src.department}
                  </span>
                </div>
              </div>
            )}
          </motion.div>
        ))}
      </div>

      {sources.length > 3 && (
        <button
          onClick={() => setExpanded(!expanded)}
          className="mt-2 w-full text-center text-[10px] text-indigo-500 hover:text-indigo-700 dark:hover:text-indigo-300 transition-colors py-1"
        >
          {expanded ? 'Show less' : `Show ${sources.length - 3} more sources`}
        </button>
      )}
    </div>
  );
};
