import React from 'react';

export const SkeletonCard = () => (
  <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse space-y-4">
    <div className="flex items-center gap-3">
      <div className="w-10 h-10 rounded-xl bg-slate-200 dark:bg-slate-800" />
      <div className="flex-1 space-y-2">
        <div className="h-4 bg-slate-200 dark:bg-slate-800 rounded w-3/4" />
        <div className="h-3 bg-slate-200 dark:bg-slate-800 rounded w-1/2" />
      </div>
    </div>
    <div className="h-12 bg-slate-100 dark:bg-slate-800/50 rounded-xl" />
  </div>
);

export const LoadingSpinner = ({ label = 'Loading Enterprise Brain...' }) => (
  <div className="flex flex-col items-center justify-center p-12 space-y-3">
    <div className="w-10 h-10 border-4 border-indigo-500/30 border-t-indigo-600 rounded-full animate-spin" />
    <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
  </div>
);
