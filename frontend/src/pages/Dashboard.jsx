import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { getDashboardStatsApi } from '../services/api';
import { LoadingSpinner } from '../components/Loader';
import { Link } from 'react-router-dom';
import {
  FileText,
  Users,
  Building2,
  HelpCircle,
  Database,
  ArrowUpRight,
  MessageSquareText,
  UploadCloud,
  FolderKanban,
  Sparkles,
  Zap,
  CheckCircle,
  Activity
} from 'lucide-react';
import { motion } from 'framer-motion';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, PieChart, Pie, Cell } from 'recharts';

export const Dashboard = () => {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const data = await getDashboardStatsApi();
        setStats(data);
      } catch (err) {
        console.error("Failed to load dashboard stats:", err);
      } finally {
        setLoading(false);
      }
    };
    fetchStats();
  }, []);

  if (loading) return <LoadingSpinner label="Compiling Enterprise Brain Intelligence..." />;

  const cards = stats?.cards || {};
  const latestUploads = stats?.latest_uploads || [];
  const recentQueries = stats?.recent_queries || [];
  const deptChartData = stats?.charts?.department_breakdown || [];
  const stratChartData = stats?.charts?.retrieval_breakdown || [];

  const COLORS = ['#6366f1', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#ef4444'];

  const statCardItems = [
    { title: 'Documents Uploaded', value: cards.documents_uploaded || 0, icon: FileText, color: 'text-indigo-500', bg: 'bg-indigo-500/10' },
    { title: 'Active Users', value: cards.users || 0, icon: Users, color: 'text-violet-500', bg: 'bg-violet-500/10' },
    { title: 'Departments', value: cards.departments || 0, icon: Building2, color: 'text-cyan-500', bg: 'bg-cyan-500/10' },
    { title: 'Queries Today', value: cards.queries_today || 0, icon: HelpCircle, color: 'text-emerald-500', bg: 'bg-emerald-500/10' },
    { title: 'FAISS Vectors', value: cards.vector_count || 0, icon: Database, color: 'text-amber-500', bg: 'bg-amber-500/10' },
    { title: 'Total RAG Runs', value: cards.total_queries || 0, icon: Activity, color: 'text-rose-500', bg: 'bg-rose-500/10' },
  ];

  return (
    <div className="space-y-8 pb-12">
      {/* Hero Welcome Banner (I - Impact) */}
      <motion.div
        initial={{ opacity: 0, y: 15 }}
        animate={{ opacity: 1, y: 0 }}
        className="p-6 lg:p-8 rounded-3xl bg-gradient-to-r from-indigo-600 via-indigo-700 to-violet-700 text-white shadow-xl relative overflow-hidden"
      >
        <div className="absolute right-0 top-0 translate-x-12 -translate-y-12 w-64 h-64 bg-white/10 rounded-full blur-2xl pointer-events-none" />

        <div className="relative z-10 max-w-3xl space-y-3">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 backdrop-blur-md text-xs font-semibold text-indigo-100">
            <Sparkles className="w-3.5 h-3.5 text-amber-300 animate-spin" />
            <span>AI Company Brain — Base Paper Architecture</span>
          </div>
          <h1 className="text-2xl lg:text-3xl font-extrabold tracking-tight">
            Welcome back, {user?.full_name || 'Enterprise Team Member'}!
          </h1>
          <p className="text-sm text-indigo-100/90 leading-relaxed">
            Your institutional knowledge assistant is active. Explore documents across{' '}
            <span className="font-semibold text-white">{cards.departments} departments</span>, powered by dense FAISS vectors, BM25 keyword matching, and Cross-Encoder reranking.
          </p>

          <div className="pt-2 flex flex-wrap gap-3">
            <Link
              to="/chat"
              className="px-5 py-2.5 rounded-xl bg-white text-indigo-700 hover:bg-indigo-50 font-semibold text-xs transition-all shadow-md inline-flex items-center gap-2"
            >
              <MessageSquareText className="w-4 h-4" />
              Ask AI Assistant
            </Link>
            <Link
              to="/upload"
              className="px-5 py-2.5 rounded-xl bg-white/10 hover:bg-white/20 border border-white/20 text-white font-semibold text-xs transition-all inline-flex items-center gap-2"
            >
              <UploadCloud className="w-4 h-4" />
              Upload Document
            </Link>
          </div>
        </div>
      </motion.div>

      {/* Stats Cards Grid (D - Dynamic) */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        {statCardItems.map((item, idx) => {
          const Icon = item.icon;
          return (
            <motion.div
              key={item.title}
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.05 }}
              whileHover={{ y: -3 }}
              className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col justify-between"
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400 line-clamp-1">
                  {item.title}
                </span>
                <div className={`p-2 rounded-xl ${item.bg} ${item.color}`}>
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <span className="text-2xl font-extrabold text-slate-900 dark:text-white tracking-tight">
                {item.value.toLocaleString()}
              </span>
            </motion.div>
          );
        })}
      </div>

      {/* Analytics Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Department Breakdown */}
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
              <Building2 className="w-4 h-4 text-indigo-500" />
              Document Department Distribution
            </h3>
            <span className="text-xs text-slate-400">FAISS Indexing</span>
          </div>

          <div className="h-64">
            {deptChartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={deptChartData}>
                  <XAxis dataKey="department" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" fontSize={12} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderRadius: '12px', border: 'none', color: '#fff' }}
                  />
                  <Bar dataKey="count" fill="#6366f1" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-slate-400">
                No department data available.
              </div>
            )}
          </div>
        </div>

        {/* Retrieval Strategy Usage */}
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
              <Zap className="w-4 h-4 text-amber-500" />
              Query Router Strategy Selection
            </h3>
            <span className="text-xs text-slate-400">RRF + Router</span>
          </div>

          <div className="h-64 flex items-center justify-center">
            {stratChartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={stratChartData}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={80}
                    paddingAngle={5}
                    dataKey="count"
                    nameKey="strategy"
                    label
                  >
                    {stratChartData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderRadius: '12px', border: 'none', color: '#fff' }}
                  />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="text-xs text-slate-400">No query strategy data logged.</div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Activity Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Latest Document Uploads */}
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-sm text-slate-900 dark:text-white">Latest Indexed Documents</h3>
            <Link to="/documents" className="text-xs text-indigo-600 dark:text-indigo-400 font-semibold hover:underline">
              View All
            </Link>
          </div>

          <div className="space-y-3">
            {latestUploads.length > 0 ? (
              latestUploads.map((doc) => (
                <div
                  key={doc.id}
                  className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 flex items-center justify-between border border-slate-200 dark:border-slate-700/50"
                >
                  <div className="flex items-center gap-3">
                    <FileText className="w-4 h-4 text-indigo-500" />
                    <div>
                      <span className="block text-xs font-semibold text-slate-800 dark:text-slate-200">
                        {doc.filename}
                      </span>
                      <span className="text-[10px] text-slate-400">
                        Dept: {doc.department} | Type: {doc.file_type}
                      </span>
                    </div>
                  </div>
                  <span className="text-[10px] text-slate-400 font-mono">
                    {new Date(doc.upload_time).toLocaleDateString()}
                  </span>
                </div>
              ))
            ) : (
              <div className="text-xs text-slate-400 text-center py-6">No documents uploaded yet.</div>
            )}
          </div>
        </div>

        {/* Recent Queries */}
        <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-sm text-slate-900 dark:text-white">Recent RAG Questions</h3>
            <Link to="/history" className="text-xs text-indigo-600 dark:text-indigo-400 font-semibold hover:underline">
              View History
            </Link>
          </div>

          <div className="space-y-3">
            {recentQueries.length > 0 ? (
              recentQueries.map((q) => (
                <div
                  key={q.id}
                  className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 flex items-center justify-between border border-slate-200 dark:border-slate-700/50"
                >
                  <div className="space-y-1">
                    <span className="block text-xs font-semibold text-slate-800 dark:text-slate-200 line-clamp-1">
                      "{q.query}"
                    </span>
                    <div className="flex items-center gap-2 text-[10px] text-slate-400">
                      <span>By: {q.user}</span>
                      <span>•</span>
                      <span className="font-semibold text-indigo-600 dark:text-indigo-400">{q.retrieval_type}</span>
                    </div>
                  </div>
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
                    {q.confidence}% Match
                  </span>
                </div>
              ))
            ) : (
              <div className="text-xs text-slate-400 text-center py-6">No queries submitted yet.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
