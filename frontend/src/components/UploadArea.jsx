import React, { useState, useRef } from 'react';
import { UploadCloud, File, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';
import { uploadDocumentApi } from '../services/api';
import { useToast } from '../context/ToastContext';
import { useAuth } from '../context/AuthContext';
import { motion } from 'framer-motion';

export const UploadArea = ({ onUploadSuccess }) => {
  const [file, setFile] = useState(null);
  const [department, setDepartment] = useState('General');
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const fileInputRef = useRef(null);
  const { addToast } = useToast();
  const { user } = useAuth();

  const allowedDepartments = ['General', 'HR', 'Finance', 'Engineering', 'Policies', 'Projects', 'Legal'];

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndSetFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      validateAndSetFile(e.target.files[0]);
    }
  };

  const validateAndSetFile = (selectedFile) => {
    const ext = selectedFile.name.split('.').pop().toLowerCase();
    if (!['pdf', 'docx', 'txt', 'csv'].includes(ext)) {
      addToast('Invalid file format. Please upload PDF, DOCX, TXT, or CSV.', 'error');
      return;
    }
    setFile(selectedFile);
  };

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!file) return;

    setUploading(true);
    setProgress(20);

    try {
      const interval = setInterval(() => {
        setProgress((prev) => (prev < 85 ? prev + 15 : prev));
      }, 200);

      const response = await uploadDocumentApi(file, department);
      clearInterval(interval);
      setProgress(100);

      addToast(response.message || 'Document ingested successfully!', 'success');
      setFile(null);
      setProgress(0);

      if (onUploadSuccess) onUploadSuccess(response);
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to upload document.', 'error');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-6">
      <div>
        <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <UploadCloud className="w-5 h-5 text-indigo-500" />
          Upload Company Document
        </h2>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Supported Formats: PDF, DOCX, TXT, CSV. Files will be parsed, semantically chunked, and indexed into FAISS & BM25 stores.
        </p>
      </div>

      <form onSubmit={handleUploadSubmit} className="space-y-4">
        {/* Department Selector */}
        <div>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
            Select Department Classification
          </label>
          <select
            value={department}
            onChange={(e) => setDepartment(e.target.value)}
            disabled={user?.role === 'Manager' && user?.department !== 'General'}
            className="w-full px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm font-medium text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            {allowedDepartments.map((dept) => (
              <option key={dept} value={dept}>
                {dept} Department
              </option>
            ))}
          </select>
        </div>

        {/* Drag & Drop Zone */}
        <div
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-all ${
            isDragging
              ? 'border-indigo-500 bg-indigo-500/10 scale-[0.99]'
              : file
              ? 'border-emerald-500/50 bg-emerald-500/5'
              : 'border-slate-200 dark:border-slate-800 hover:border-indigo-400 dark:hover:border-indigo-500 bg-slate-50/50 dark:bg-slate-800/30'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.csv"
            onChange={handleFileChange}
            className="hidden"
          />

          {file ? (
            <div className="flex flex-col items-center gap-2">
              <CheckCircle2 className="w-10 h-10 text-emerald-500" />
              <span className="font-semibold text-sm text-slate-900 dark:text-white">{file.name}</span>
              <span className="text-xs text-slate-400 font-mono">
                {(file.size / 1024 / 1024).toFixed(2)} MB
              </span>
              <span className="text-xs text-indigo-600 dark:text-indigo-400 underline mt-1">
                Click to replace file
              </span>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-2">
              <UploadCloud className="w-10 h-10 text-slate-400 group-hover:text-indigo-500 transition-colors" />
              <span className="font-semibold text-sm text-slate-800 dark:text-slate-200">
                Drag and drop your enterprise file here
              </span>
              <span className="text-xs text-slate-400">or click to browse from device</span>
            </div>
          )}
        </div>

        {/* Upload Progress Bar */}
        {uploading && (
          <div className="space-y-1.5">
            <div className="flex justify-between text-xs text-slate-500 font-medium">
              <span>Extracting text, chunking & generating FAISS embeddings...</span>
              <span>{progress}%</span>
            </div>
            <div className="w-full h-2 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${progress}%` }}
                className="h-full bg-gradient-to-r from-indigo-500 to-violet-500"
              />
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={!file || uploading}
          className="w-full py-3 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white font-semibold text-sm transition-all shadow-md shadow-indigo-500/20 flex items-center justify-center gap-2"
        >
          {uploading ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Ingesting into Vector Database...</span>
            </>
          ) : (
            <span>Ingest Document Now</span>
          )}
        </button>
      </form>
    </div>
  );
};
