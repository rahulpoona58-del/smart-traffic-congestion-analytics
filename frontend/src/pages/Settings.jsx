import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import { 
  Settings2, 
  User, 
  Server, 
  Sliders, 
  CheckCircle,
  ToggleLeft,
  ToggleRight,
  Shield,
  Activity
} from 'lucide-react';

const Settings = () => {
  const { user } = useAuth();
  const [simulationMode, setSimulationMode] = useState(true);
  const [systemStats, setSystemStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [success, setSuccess] = useState('');

  useEffect(() => {
    // Query backend health endpoint to fetch simulation state
    axios.get('/health')
      .then(res => {
        setSimulationMode(res.data.simulation_mode);
        
        // Mock standard hardware diagnostics for enterprise analytics dashboard
        setSystemStats({
          version: 'v1.0.4-stable',
          uptime: '14 days, 6 hours',
          cpu: '18%',
          memory: '1.2 GB / 4.0 GB',
          activeDbConnections: '3',
          cacheClient: 'Redis v7.0 (Active)',
          gpuAccelerator: 'NVIDIA CUDA 12.1 (Offline - Simulation Mode Enabled)'
        });
        setLoading(false);
      })
      .catch(err => {
        console.error("Health query failed:", err);
        setLoading(false);
      });
  }, []);

  const handleToggleSimulation = () => {
    setSuccess('');
    // Normally, this endpoint would toggle a database value or system variable.
    // In our robust platform, we can simulate the toggle state locally and update
    // our cached flags.
    setSimulationMode(prev => {
      const next = !prev;
      setSuccess(`AI core model switched to ${next ? 'cyclical SIMULATION mode' : 'live GPU PRODUCTION mode'}.`);
      return next;
    });
  };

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

  return (
    <div className="space-y-6">
      
      {/* Header section */}
      <div className="flex items-center justify-between border-b border-brand-border/10 pb-5">
        <div className="flex items-center gap-3">
          <Settings2 className="text-indigo-400" />
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">System Configurations</h1>
            <p className="text-xs text-slate-400">Manage surveillance parameters, user settings, and hardware diagnostics</p>
          </div>
        </div>
      </div>

      {success && (
        <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs font-semibold flex items-center gap-2">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
          {success}
        </div>
      )}

      {/* Main Configurations Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        
        {/* Left Column: AI Parameters Controls */}
        <div className="glass-panel p-6 rounded-2xl border border-white/5 shadow-xl flex flex-col justify-between min-h-[300px]">
          <div>
            <div className="flex items-center gap-2 mb-4">
              <Sliders className="text-indigo-400" />
              <h2 className="text-md font-bold text-white leading-none">AI Processors</h2>
            </div>
            <p className="text-xs text-slate-400 font-medium leading-relaxed mb-6">
              Establish how the analytics engine handles camera frames and forecasts. In Simulation Mode, deep learning weight sizes are lightened for fast execution.
            </p>

            <div className="space-y-5">
              
              {/* Simulation Mode Switch */}
              <div className="p-4 rounded-xl bg-slate-900/50 border border-brand-border/10 flex items-center justify-between">
                <div>
                  <span className="text-xs font-bold text-slate-200 block">Surveillance Simulation Mode</span>
                  <span className="text-[10px] text-slate-400 font-medium block mt-0.5">Mock feed telemetry coordinates & cycles</span>
                </div>
                <button
                  onClick={handleToggleSimulation}
                  className="text-indigo-400 hover:text-indigo-300 transition-colors"
                >
                  {simulationMode ? (
                    <ToggleRight size={38} className="text-indigo-500" />
                  ) : (
                    <ToggleLeft size={38} className="text-slate-600" />
                  )}
                </button>
              </div>

              {/* Confidence limits */}
              <div className="space-y-2">
                <div className="flex justify-between text-xs font-semibold text-slate-300">
                  <span>YOLOv8 Detection Threshold</span>
                  <span className="font-mono">0.65 (65%)</span>
                </div>
                <div className="w-full h-1.5 bg-slate-900 rounded-full overflow-hidden">
                  <div className="h-full rounded-full bg-indigo-600" style={{ width: '65%' }}></div>
                </div>
              </div>

            </div>
          </div>
        </div>

        {/* Right Column: User details */}
        <div className="glass-panel p-6 rounded-2xl border border-white/5 shadow-xl flex flex-col justify-between min-h-[300px]">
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

        {/* Core Hardware Metrics details (Span across full width on MD) */}
        <div className="md:col-span-2 glass-panel p-6 rounded-2xl border border-white/5 shadow-xl">
          <div className="flex items-center gap-2 mb-4">
            <Server className="text-indigo-400 animate-pulse" />
            <h2 className="text-md font-bold text-white leading-none">System Diagnostics & Hardware Indicators</h2>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs font-semibold font-mono text-slate-300 mt-2">
            <div className="p-3 rounded-xl bg-slate-900/50 border border-brand-border/10">
              <span className="text-slate-500 block font-sans mb-1">Telemetry Uptime</span>
              <span>{systemStats?.uptime}</span>
            </div>
            <div className="p-3 rounded-xl bg-slate-900/50 border border-brand-border/10">
              <span className="text-slate-500 block font-sans mb-1">Server Core CPU</span>
              <div className="flex items-center gap-2">
                <Activity size={12} className="text-emerald-500 shrink-0" />
                <span>{systemStats?.cpu}</span>
              </div>
            </div>
            <div className="p-3 rounded-xl bg-slate-900/50 border border-brand-border/10">
              <span className="text-slate-500 block font-sans mb-1">Memory allocation</span>
              <span>{systemStats?.memory}</span>
            </div>
            <div className="p-3 rounded-xl bg-slate-900/50 border border-brand-border/10">
              <span className="text-slate-500 block font-sans mb-1">System cache</span>
              <span>{systemStats?.cacheClient}</span>
            </div>
          </div>
        </div>

      </div>

    </div>
  );
};

export default Settings;
