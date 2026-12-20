import React, { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import { sendChatQueryApi, getChatHistoryApi } from '../services/api';
import { SourceCard } from '../components/SourceCard';
import { useToast } from '../context/ToastContext';
import {
  Send,
  Bot,
  User,
  Zap,
  Sparkles,
  Copy,
  RotateCcw,
  Check,
  Cpu,
  Bookmark,
  MessageSquare,
  Clock,
  ShieldCheck,
  ChevronRight
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

export const ChatPage = () => {
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      sender: 'bot',
      text: "Hello! I am your AI Company Brain Assistant powered by the Enron Email Dataset. Ask me about email communications, business discussions, trading matters, HR topics, or any corporate correspondence. All answers are grounded strictly in the retrieved email data.",
      retrievalType: 'Hybrid',
      confidenceScore: 100,
      sources: []
    }
  ]);
  const [inputQuery, setInputQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [historyList, setHistoryList] = useState([]);
  const [copiedId, setCopiedId] = useState(null);
  const messagesEndRef = useRef(null);
  const { addToast } = useToast();

  const suggestedQuestions = [
    "What did Phillip Allen write about business meetings?",
    "Find emails about energy trading and gas prices",
    "Show emails related to travel or business trips",
    "What were the discussions about project planning?",
    "Find emails from phillip.allen@enron.com"
  ];

  useEffect(() => {
    fetchHistory();
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const fetchHistory = async () => {
    try {
      const data = await getChatHistoryApi(15);
      setHistoryList(data.history || []);
    } catch (err) {
      console.error("Failed to load history:", err);
    }
  };

  const handleSendQuery = async (queryText = inputQuery) => {
    const text = queryText.trim();
    if (!text || loading) return;

    const userMsg = {
      id: Date.now().toString(),
      sender: 'user',
      text: text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };

    setMessages((prev) => [...prev, userMsg]);
    setInputQuery('');
    setLoading(true);

    try {
      // Execute RAG Pipeline via non-streamed endpoint for crisp formatted answer + sources
      const data = await sendChatQueryApi(text, false);

      const botMsg = {
        id: (Date.now() + 1).toString(),
        sender: 'bot',
        text: data.answer,
        retrievalType: data.retrieval_type,
        confidenceScore: data.confidence_score,
        sources: data.sources || [],
        execTime: data.execution_time_seconds,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      };

      setMessages((prev) => [...prev, botMsg]);
      fetchHistory();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to generate response.', 'error');
      const errorMsg = {
        id: (Date.now() + 1).toString(),
        sender: 'bot',
        text: "I couldn't find this information in the enterprise knowledge base.",
        retrievalType: 'Hybrid',
        confidenceScore: 0,
        sources: []
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  const handleCopyText = (id, text) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    addToast('Answer copied to clipboard!', 'info');
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleRetry = (msgText) => {
    handleSendQuery(msgText);
  };

  return (
    <div className="h-[calc(100vh-6rem)] flex gap-6 pb-2 overflow-hidden">
      {/* Left Chat History Sidebar (Desktop) */}
      <aside className="hidden lg:flex flex-col w-72 bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 p-4 space-y-4">
        <div className="flex items-center gap-2 px-2">
          <MessageSquare className="w-4 h-4 text-indigo-500" />
          <h3 className="font-bold text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Recent RAG Queries
          </h3>
        </div>

        <div className="flex-1 overflow-y-auto space-y-2 pr-1">
          {historyList.length > 0 ? (
            historyList.map((item) => (
              <button
                key={item.id}
                onClick={() => handleSendQuery(item.query)}
                className="w-full text-left p-3 rounded-2xl bg-slate-50 dark:bg-slate-800/50 hover:bg-indigo-500/10 border border-slate-200 dark:border-slate-800 hover:border-indigo-500/30 transition-all group"
              >
                <span className="block text-xs font-semibold text-slate-800 dark:text-slate-200 line-clamp-1 group-hover:text-indigo-600 dark:group-hover:text-indigo-400">
                  {item.query}
                </span>
                <div className="flex items-center justify-between text-[10px] text-slate-400 mt-1">
                  <span>{item.retrieval_type}</span>
                  <span className="font-bold text-emerald-500">{item.confidence_score}% Match</span>
                </div>
              </button>
            ))
          ) : (
            <div className="text-center py-8 text-xs text-slate-400">No query history yet.</div>
          )}
        </div>
      </aside>

      {/* Main Conversation Center Panel */}
      <div className="flex-1 flex flex-col bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-sm">
        {/* Top Chat Header Status Bar */}
        <div className="px-6 py-3.5 border-b border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-500 text-white flex items-center justify-center shadow-md">
              <Bot className="w-4 h-4" />
            </div>
            <div>
              <span className="block text-xs font-bold text-slate-900 dark:text-white leading-tight">
                Enterprise AI Assistant
              </span>
              <span className="text-[10px] text-emerald-500 font-semibold flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-ping" />
                Hybrid Retrieval Online
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span className="px-2.5 py-1 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-semibold border border-emerald-500/20">
              🏠 100% Local · No API Keys
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 font-semibold border border-indigo-500/20">
              Enron Email Dataset
            </span>
          </div>
        </div>

        {/* Message Thread */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          <AnimatePresence>
            {messages.map((msg) => (
              <motion.div
                key={msg.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.2 }}
                className={`flex gap-3.5 ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {msg.sender === 'bot' && (
                  <div className="w-8 h-8 rounded-xl bg-indigo-600 text-white flex items-center justify-center flex-shrink-0 mt-1 shadow-sm">
                    <Bot className="w-4 h-4" />
                  </div>
                )}

                <div className={`max-w-2xl space-y-2 ${msg.sender === 'user' ? 'items-end' : 'items-start'}`}>
                  {/* User or Bot Bubble */}
                  <div
                    className={`p-4 rounded-3xl text-sm leading-relaxed ${
                      msg.sender === 'user'
                        ? 'bg-indigo-600 text-white rounded-tr-sm shadow-md'
                        : 'bg-slate-100 dark:bg-slate-800 text-slate-800 dark:text-slate-100 rounded-tl-sm border border-slate-200 dark:border-slate-700/60'
                    }`}
                  >
                    {/* Strategy & Confidence Metadata Pill for Bot Messages */}
                    {msg.sender === 'bot' && msg.retrievalType && (
                      <div className="flex flex-wrap items-center gap-2 mb-3 pb-2 border-b border-slate-200/60 dark:border-slate-700/60 text-[10px] font-mono">
                        <span className="px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-300 font-semibold">
                          Strategy: {msg.retrievalType}
                        </span>
                        {msg.confidenceScore > 0 && (
                          <span className="px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 font-semibold">
                            Confidence: {msg.confidenceScore}%
                          </span>
                        )}
                        {msg.execTime && (
                          <span className="text-slate-400 ml-auto flex items-center gap-1">
                            <Clock className="w-3 h-3" />
                            {msg.execTime}s
                          </span>
                        )}
                      </div>
                    )}

                    <div className="prose dark:prose-invert prose-xs max-w-none">
                      <ReactMarkdown>{msg.text}</ReactMarkdown>
                    </div>

                    {/* Source citations rendering */}
                    {msg.sender === 'bot' && msg.sources && msg.sources.length > 0 && (
                      <SourceCard sources={msg.sources} />
                    )}
                  </div>

                  {/* Message Bottom Action Controls */}
                  {msg.sender === 'bot' && msg.id !== 'welcome' && (
                    <div className="flex items-center gap-2 text-[11px] text-slate-400 px-1">
                      <button
                        onClick={() => handleCopyText(msg.id, msg.text)}
                        className="hover:text-indigo-600 dark:hover:text-indigo-400 flex items-center gap-1 transition-colors"
                      >
                        {copiedId === msg.id ? <Check className="w-3.5 h-3.5 text-emerald-500" /> : <Copy className="w-3.5 h-3.5" />}
                        <span>{copiedId === msg.id ? 'Copied' : 'Copy'}</span>
                      </button>
                    </div>
                  )}
                </div>

                {msg.sender === 'user' && (
                  <div className="w-8 h-8 rounded-xl bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200 flex items-center justify-center flex-shrink-0 mt-1 font-bold text-xs">
                    U
                  </div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>

          {/* Dynamic Thinking / RAG Loading Indicator */}
          {loading && (
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-indigo-600 text-white flex items-center justify-center animate-pulse">
                <Bot className="w-4 h-4" />
              </div>
              <div className="px-4 py-3 rounded-2xl bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 text-xs font-medium flex flex-col gap-1">
                <div className="flex items-center gap-2">
                  <Zap className="w-4 h-4 text-amber-500 animate-spin" />
                  <span>Running Hybrid Retrieval (FAISS + BM25) → Cross-Encoder Reranking...</span>
                </div>
                <div className="flex items-center gap-2 text-[10px] text-slate-400">
                  <Cpu className="w-3 h-3 text-violet-400" />
                  <span>Generating answer locally (no internet / API keys required)</span>
                </div>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Suggested Prompts Pills */}
        <div className="px-6 py-2 bg-slate-50/50 dark:bg-slate-900/50 border-t border-slate-100 dark:border-slate-800 flex items-center gap-2 overflow-x-auto no-scrollbar">
          <span className="text-[10px] font-bold uppercase text-slate-400 flex-shrink-0">Suggested:</span>
          {suggestedQuestions.map((q, idx) => (
            <button
              key={idx}
              onClick={() => handleSendQuery(q)}
              className="text-xs bg-white dark:bg-slate-800 hover:bg-indigo-500/10 hover:border-indigo-500/40 border border-slate-200 dark:border-slate-700/60 text-slate-700 dark:text-slate-300 px-3 py-1 rounded-full whitespace-nowrap transition-colors flex-shrink-0"
            >
              {q}
            </button>
          ))}
        </div>

        {/* Bottom Input Area */}
        <div className="p-4 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSendQuery();
            }}
            className="flex items-center gap-2"
          >
            <input
              type="text"
              value={inputQuery}
              onChange={(e) => setInputQuery(e.target.value)}
              placeholder="Ask any natural language question about company policies, specs, or documents..."
              className="flex-1 px-4 py-3 rounded-2xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 text-slate-900 dark:text-white placeholder-slate-400 font-medium"
            />
            <button
              type="submit"
              disabled={!inputQuery.trim() || loading}
              className="p-3.5 rounded-2xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white shadow-md shadow-indigo-500/20 transition-all"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
