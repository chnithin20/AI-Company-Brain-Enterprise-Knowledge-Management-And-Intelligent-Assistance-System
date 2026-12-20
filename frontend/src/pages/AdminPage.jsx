import React, { useEffect, useState } from 'react';
import { listAdminUsersApi, updateUserRoleApi, getAuditLogsApi, getSystemStatusApi } from '../services/api';
import { LoadingSpinner } from '../components/Loader';
import { useToast } from '../context/ToastContext';
import { ShieldAlert, Users, Activity, Database, CheckCircle, RefreshCw, Lock } from 'lucide-react';
import { motion } from 'framer-motion';

export const AdminPage = () => {
  const [users, setUsers] = useState([]);
  const [logs, setLogs] = useState([]);
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const { addToast } = useToast();

  useEffect(() => {
    fetchAdminData();
  }, []);

  const fetchAdminData = async () => {
    setLoading(true);
    try {
      const [userData, logData, statusData] = await Promise.all([
        listAdminUsersApi(),
        getAuditLogsApi(30),
        getSystemStatusApi()
      ]);
      setUsers(userData || []);
      setLogs(logData.logs || []);
      setStatus(statusData || null);
    } catch (err) {
      addToast('Failed to load admin management data.', 'error');
    } finally {
      setLoading(false);
    }
  };

  const handleRoleChange = async (userId, newRole, dept, isActive) => {
    try {
      await updateUserRoleApi({
        user_id: userId,
        role: newRole,
        department: dept,
        is_active: isActive
      });
      addToast('User role updated successfully!', 'success');
      fetchAdminData();
    } catch (err) {
      addToast(err.response?.data?.detail || 'Failed to update user role.', 'error');
    }
  };

  if (loading) return <LoadingSpinner label="Loading Admin Governance Dashboard..." />;

  return (
    <div className="max-w-6xl mx-auto space-y-8 pb-12">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900 dark:text-white tracking-tight flex items-center gap-2">
          <ShieldAlert className="w-6 h-6 text-rose-500" />
          Admin Governance & Vector Store Manager
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Manage system users, role authorizations, audit logs, and vector database status.
        </p>
      </div>

      {/* System Vector Store Status Banner */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex items-center justify-between">
          <div>
            <span className="block text-xs font-semibold text-slate-500">FAISS Index Vectors</span>
            <span className="text-2xl font-extrabold text-indigo-600 dark:text-indigo-400">
              {status?.faiss_vector_count || 0}
            </span>
          </div>
          <Database className="w-8 h-8 text-indigo-500/30" />
        </div>

        <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex items-center justify-between">
          <div>
            <span className="block text-xs font-semibold text-slate-500">BM25 Sparse Chunks</span>
            <span className="text-2xl font-extrabold text-violet-600 dark:text-violet-400">
              {status?.bm25_chunk_count || 0}
            </span>
          </div>
          <Activity className="w-8 h-8 text-violet-500/30" />
        </div>

        <div className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm flex items-center justify-between">
          <div>
            <span className="block text-xs font-semibold text-slate-500">Index Sync Status</span>
            <span className="text-sm font-extrabold text-emerald-600 dark:text-emerald-400 flex items-center gap-1 mt-1">
              <CheckCircle className="w-4 h-4" />
              {status?.index_synced ? 'Fully Synchronized' : 'Desynced'}
            </span>
          </div>
          <RefreshCw className="w-8 h-8 text-emerald-500/30" />
        </div>
      </div>

      {/* User Management Table */}
      <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
        <h3 className="font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
          <Users className="w-4 h-4 text-indigo-500" />
          Enterprise User RBAC Management
        </h3>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-slate-600 dark:text-slate-300">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 uppercase text-[10px] font-bold tracking-wider">
              <tr>
                <th className="p-3">User</th>
                <th className="p-3">Role</th>
                <th className="p-3">Department</th>
                <th className="p-3">Status</th>
                <th className="p-3">Joined Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                  <td className="p-3">
                    <span className="block font-semibold text-slate-900 dark:text-white">{u.full_name}</span>
                    <span className="text-[10px] text-slate-400">{u.email}</span>
                  </td>
                  <td className="p-3">
                    <select
                      value={u.role}
                      onChange={(e) => handleRoleChange(u.id, e.target.value, u.department, u.is_active)}
                      className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-semibold focus:outline-none"
                    >
                      <option value="Admin">Admin</option>
                      <option value="Manager">Manager</option>
                      <option value="Employee">Employee</option>
                    </select>
                  </td>
                  <td className="p-3 font-semibold">{u.department}</td>
                  <td className="p-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        u.is_active ? 'bg-emerald-500/10 text-emerald-600' : 'bg-rose-500/10 text-rose-600'
                      }`}
                    >
                      {u.is_active ? 'Active' : 'Disabled'}
                    </span>
                  </td>
                  <td className="p-3 font-mono text-[10px]">
                    {new Date(u.created_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* System Audit Logs */}
      <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
        <h3 className="font-bold text-sm text-slate-900 dark:text-white flex items-center gap-2">
          <Activity className="w-4 h-4 text-violet-500" />
          Security Audit & Activity Logs
        </h3>

        <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
          {logs.map((log) => (
            <div
              key={log.id}
              className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs"
            >
              <div className="flex items-center gap-3">
                <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
                  {log.action}
                </span>
                <span className="text-slate-800 dark:text-slate-200">{log.details}</span>
              </div>
              <div className="flex items-center gap-3 text-[10px] text-slate-400 font-mono">
                <span>By: {log.user}</span>
                <span>{new Date(log.timestamp).toLocaleTimeString()}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
