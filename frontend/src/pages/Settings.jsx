import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import {
  Settings2,
  User,
  Server,
  Sliders,
  Shield,
  Activity,
  AlertOctagon
} from 'lucide-react';

const Settings = () => {
  const { user } = useAuth();
  const [healthData, setHealthData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    axios.get('/health')
      .then(res => {
        setHealthData(res.data);
        setError('');
        setLoading(false);
      })
      .catch(err => {
        console.error("Health query failed:", err);
        setError('Unable to reach backend /health diagnostic endpoint.');
        setLoading(false);
      });
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-bold uppercase tracking-wider">Syncing configurations...</p>
        </div>
      </div>
    );
  }

  const sys = healthData?.system || {};

  return (
    <div className="space-y-6">

      <div className="flex items-center justify-between border-b border-brand-border/10 pb-5">
        <div className="flex items-center gap-3">
          <Settings2 className="text-indigo-400" />
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">System Configurations</h1>
            <p className="text-xs text-slate-400">Live runtime parameters, user role details, and backend health status</p>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold flex items-center gap-2">
          <AlertOctagon size={16} />
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">

        <div className="glass-panel p-6 rounded-2xl border border-white/5 shadow-xl flex flex-col justify-between min-h-[260px]">
          <div>
            <div className="flex items-center gap-2 mb-4">
              <Sliders className="text-indigo-400" />
              <h2 className="text-md font-bold text-white leading-none">AI Pipeline Mode</h2>
            </div>
            <p className="text-xs text-slate-400 font-medium leading-relaxed mb-6">
              Runtime inference mode is configured via the backend <code className="text-indigo-300">SIMULATION_MODE</code> environment variable.
            </p>

            <div className="space-y-4 text-xs">
              <div className="p-4 rounded-xl bg-slate-900/50 border border-brand-border/10 flex items-center justify-between">
                <div>
                  <span className="font-bold text-slate-200 block">Execution Mode</span>
                  <span className="text-[10px] text-slate-400 font-medium block mt-0.5">Reported by backend /health</span>
                </div>
                <span className={`px-3 py-1 rounded-lg font-extrabold text-[10px] uppercase ${healthData?.simulation_mode ? 'bg-amber-500/15 text-amber-400 border border-amber-500/30' : 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30'}`}>
                  {healthData?.simulation_mode ? 'Simulation Mode' : 'Model Inference'}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-center font-mono text-[10px]">
                <div className="p-2.5 rounded-lg bg-slate-900/50 border border-brand-border/10">
                  <span className="text-slate-500 block font-sans">OpenCV</span>
                  <span className={sys.has_opencv ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
                    {sys.has_opencv ? 'Installed' : 'Missing'}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-900/50 border border-brand-border/10">
                  <span className="text-slate-500 block font-sans">PyTorch</span>
                  <span className={sys.has_torch ? 'text-emerald-400 font-bold' : 'text-amber-400 font-bold'}>
                    {sys.has_torch ? 'Installed' : 'Fallback'}
                  </span>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-900/50 border border-brand-border/10">
                  <span className="text-slate-500 block font-sans">Ultralytics</span>
                  <span className={sys.has_yolo ? 'text-emerald-400 font-bold' : 'text-amber-400 font-bold'}>
                    {sys.has_yolo ? 'Installed' : 'Simulated'}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="glass-panel p-6 rounded-2xl border border-white/5 shadow-xl flex flex-col justify-between min-h-[260px]">
          <div>
            <div className="flex items-center gap-2 mb-4">
              <User className="text-indigo-400" />
              <h2 className="text-md font-bold text-white leading-none">Security Profile Details</h2>
            </div>

            <div className="space-y-4 text-xs font-semibold text-slate-300">
              <div className="p-4 rounded-xl bg-slate-900/50 border border-brand-border/10 flex items-center gap-3">
                <span className="p-2.5 rounded-lg bg-indigo-600/10 text-indigo-400 border border-indigo-500/20">
                  <Shield size={16} />
                </span>
                <div>
                  <span className="block text-slate-200">{user?.name}</span>
                  <span className="block text-[10px] text-slate-400 font-mono mt-0.5 truncate">{user?.email}</span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 pt-2">
                <div>
                  <span className="text-slate-500 block font-sans">Role Level</span>
                  <span className="text-slate-200 capitalize font-bold">{user?.role}</span>
                </div>
                <div>
                  <span className="text-slate-500 block font-sans">Access Status</span>
                  <span className="text-emerald-400 font-bold">Authenticated</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="md:col-span-2 glass-panel p-6 rounded-2xl border border-white/5 shadow-xl">
          <div className="flex items-center gap-2 mb-4">
            <Server className="text-indigo-400" />
            <h2 className="text-md font-bold text-white leading-none">Live Backend Service Diagnostics</h2>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs font-semibold font-mono text-slate-300 mt-2">
            <div className="p-3 rounded-xl bg-slate-900/50 border border-brand-border/10">
              <span className="text-slate-500 block font-sans mb-1">PostgreSQL</span>
              <span className={healthData?.database === 'healthy' ? 'text-emerald-400' : 'text-rose-400'}>
                {healthData?.database || 'unknown'}
              </span>
            </div>
            <div className="p-3 rounded-xl bg-slate-900/50 border border-brand-border/10">
              <span className="text-slate-500 block font-sans mb-1">Redis Cache</span>
              <span className={healthData?.redis === 'healthy' ? 'text-emerald-400' : 'text-amber-400'}>
                {healthData?.redis || 'unknown'}
              </span>
            </div>
            <div className="p-3 rounded-xl bg-slate-900/50 border border-brand-border/10">
              <span className="text-slate-500 block font-sans mb-1">Python Runtime</span>
              <div className="flex items-center gap-2">
                <Activity size={12} className="text-indigo-400 shrink-0" />
                <span>{sys.python_version ? `v${sys.python_version} (${sys.platform})` : 'N/A'}</span>
              </div>
            </div>
            <div className="p-3 rounded-xl bg-slate-900/50 border border-brand-border/10">
              <span className="text-slate-500 block font-sans mb-1">API Memory (RSS)</span>
              <span>{sys.process_memory_mb != null ? `${sys.process_memory_mb} MB` : 'N/A'}</span>
            </div>
          </div>
        </div>

      </div>

    </div>
  );
};

export default Settings;
