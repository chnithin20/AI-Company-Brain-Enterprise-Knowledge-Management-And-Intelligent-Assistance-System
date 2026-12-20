import React, { useState } from 'react';
import { UploadArea } from '../components/UploadArea';
import { FileText, ShieldCheck, Database, Layers, CheckCircle2 } from 'lucide-react';
import { motion } from 'framer-motion';

export const UploadPage = () => {
  const [uploadHistory, setUploadHistory] = useState([]);

  const handleUploadSuccess = (docData) => {
    setUploadHistory((prev) => [docData, ...prev]);
  };

  return (
    <div className="max-w-5xl mx-auto space-y-8 pb-12">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white tracking-tight">
          Ingest Enterprise Documents
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Upload PDF, DOCX, TXT, or CSV files into the FAISS dense vector store and BM25 sparse keyword store.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Upload Form Component */}
        <div className="lg:col-span-2">
          <UploadArea onUploadSuccess={handleUploadSuccess} />
        </div>

        {/* Pipeline Info Sidebar */}
        <div className="space-y-6">
          <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
            <h3 className="font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
              <Layers className="w-4 h-4 text-indigo-500" />
              Ingestion Pipeline Specs
            </h3>

            <ul className="space-y-3 text-xs text-slate-600 dark:text-slate-300">
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 mt-0.5 flex-shrink-0" />
                <span><strong>Semantic Chunking:</strong> 600 tokens chunk size with 120 token overlap.</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 mt-0.5 flex-shrink-0" />
                <span><strong>Embeddings:</strong> sentence-transformers/all-MiniLM-L6-v2 (384d).</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 mt-0.5 flex-shrink-0" />
                <span><strong>FAISS Storage:</strong> Normalized vectors with L2 Cosine similarity search.</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 mt-0.5 flex-shrink-0" />
                <span><strong>BM25 Indexing:</strong> Tokenized keyword index for sparse search precision.</span>
              </li>
            </ul>
          </div>

          {/* Recently Uploaded Session List */}
          {uploadHistory.length > 0 && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-3"
            >
              <h3 className="font-bold text-xs uppercase tracking-wider text-slate-400">
                Uploaded In This Session
              </h3>
              <div className="space-y-2">
                {uploadHistory.map((item, idx) => (
                  <div key={idx} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800 flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2">
                      <FileText className="w-4 h-4 text-emerald-500" />
                      <span className="font-semibold text-slate-800 dark:text-slate-200">{item.filename}</span>
                    </div>
                    <span className="text-[10px] bg-emerald-500/10 text-emerald-600 px-2 py-0.5 rounded-full font-bold">
                      {item.total_chunks} chunks
                    </span>
                  </div>
                ))}
              </div>
            </motion.div>
          )}
        </div>
      </div>
    </div>
  );
};
