import React, { useEffect, useState } from 'react';
import { getChatHistoryApi } from '../services/api';
import { LoadingSpinner } from '../components/Loader';
import { History, Search, Bookmark, Clock, ArrowRight, Zap } from 'lucide-react';
import { motion } from 'framer-motion';

export const HistoryPage = () => {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const data = await getChatHistoryApi(50);
        setHistory(data.history || []);
      } catch (err) {
        console.error("Failed to load search history:", err);
      } finally {
        setLoading(false);
      }
    };
    fetchHistory();
  }, []);

  const filteredHistory = history.filter((item) =>
    item.query.toLowerCase().includes(searchTerm.toLowerCase()) ||
    item.retrieval_type.toLowerCase().includes(searchTerm.toLowerCase())
  );

  if (loading) return <LoadingSpinner label="Retrieving Search Query History..." />;

  return (
    <div className="max-w-5xl mx-auto space-y-8 pb-12">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white tracking-tight flex items-center gap-2">
            <History className="w-6 h-6 text-indigo-500" />
            RAG Query & Search History
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Audit log of past queries, selected retrieval strategies, confidence scores, and retrieved sources.
          </p>
        </div>

        {/* Filter Bar */}
        <div className="relative w-full md:w-64">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Filter past queries..."
            className="w-full pl-9 pr-4 py-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-indigo-500 text-slate-900 dark:text-white"
          />
        </div>
      </div>

      {/* History Table / Cards List */}
      <div className="space-y-4">
        {filteredHistory.length > 0 ? (
          filteredHistory.map((item, idx) => (
            <motion.div
              key={item.id || idx}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.03 }}
              className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm hover:shadow-md transition-all space-y-3"
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h3 className="font-bold text-sm text-slate-900 dark:text-white">
                    "{item.query}"
                  </h3>
                  <div className="flex items-center gap-2 text-[11px] text-slate-400 mt-1">
                    <Clock className="w-3.5 h-3.5 text-slate-400" />
                    <span>{new Date(item.timestamp).toLocaleString()}</span>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <span className="text-[10px] font-mono px-2.5 py-1 rounded-full bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 font-bold border border-indigo-500/20">
                    {item.retrieval_type} Strategy
                  </span>
                  <span className="text-[10px] font-mono px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-bold border border-emerald-500/20">
                    {item.confidence_score}% Match
                  </span>
                </div>
              </div>

              {/* Answer Preview */}
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/50 text-xs text-slate-600 dark:text-slate-300 font-medium line-clamp-2">
                {item.answer_preview}
              </div>

              {/* Sources */}
              {item.sources && item.sources.length > 0 && (
                <div className="flex flex-wrap items-center gap-2 text-[10px] text-slate-400 pt-1">
                  <span className="font-bold text-slate-500">Sources:</span>
                  {item.sources.map((src, i) => (
                    <span key={i} className="bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 px-2 py-0.5 rounded border border-slate-200 dark:border-slate-700">
                      {src.filename} (p. {src.page_number})
                    </span>
                  ))}
                </div>
              )}
            </motion.div>
          ))
        ) : (
          <div className="p-12 text-center rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-400 text-sm">
            No search history found.
          </div>
        )}
      </div>
    </div>
  );
};
