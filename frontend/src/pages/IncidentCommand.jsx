import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  ShieldAlert, 
  AlertOctagon, 
  AlertTriangle, 
  Info, 
  CheckCircle2, 
  Filter, 
  RefreshCw, 
  Sliders, 
  Clock, 
  MapPin,
  Flame,
  Truck
} from 'lucide-react';

const IncidentCommand = () => {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filterSeverity, setFilterSeverity] = useState('all');
  const [filterType, setFilterType] = useState('all');
  const [filterStatus, setFilterStatus] = useState('active');
  const [simulating, setSimulating] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');

  const fetchAlerts = async () => {
    try {
      const res = await axios.get('/api/analytics/alerts');
      setAlerts(res.data);
      setLoading(false);
    } catch (err) {
      console.error("Failed to fetch command alerts:", err);
      setErrorMessage("Could not connect to surveillance alert stream.");
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
    
    // Auto-refresh every 8 seconds to capture real-time feeds
    const interval = setInterval(fetchAlerts, 8000);
    return () => clearInterval(interval);
  }, []);

  const handleResolve = async (alertId) => {
    try {
      await axios.post(`/api/analytics/alerts/${alertId}/resolve`);
      // Update UI state locally for instant feedback
      setAlerts(prev => prev.map(a => a.id === alertId ? { ...a, status: 'resolved' } : a));
    } catch (err) {
      console.error("Incident resolution error:", err);
    }
  };

  const handleSimulate = async () => {
    setSimulating(true);
    try {
      const res = await axios.post('/api/analytics/alerts/simulate');
      setAlerts(prev => [res.data, ...prev]);
      setSimulating(false);
    } catch (err) {
      console.error("Simulation trigger failed:", err);
      setSimulating(false);
    }
  };

  // Helper to get severity badge layout & emoji
  const getSeverityMeta = (severity) => {
    switch (severity.toLowerCase()) {
      case 'critical':
        return {
          emoji: '🚨',
          label: 'Critical Priority',
          bg: 'bg-rose-500/10 border-rose-500/30 text-rose-400',
          text: 'text-rose-500',
          icon: AlertOctagon
        };
      case 'high':
      case 'medium':
        return {
          emoji: '⚠️',
          label: 'Warning Level',
          bg: 'bg-amber-500/10 border-amber-500/30 text-amber-400',
          text: 'text-amber-500',
          icon: AlertTriangle
        };
      case 'low':
      default:
        return {
          emoji: 'ℹ️',
          label: 'System Info',
          bg: 'bg-indigo-500/10 border-indigo-500/30 text-indigo-400',
          text: 'text-indigo-400',
          icon: Info
        };
    }
  };

  // Filter logic
  const filteredAlerts = alerts.filter(a => {
    const matchesSeverity = filterSeverity === 'all' || 
      (filterSeverity === 'critical' && a.severity.toLowerCase() === 'critical') ||
      (filterSeverity === 'warning' && (a.severity.toLowerCase() === 'high' || a.severity.toLowerCase() === 'medium')) ||
      (filterSeverity === 'info' && a.severity.toLowerCase() === 'low');
      
    const matchesType = filterType === 'all' || a.type === filterType;
    const matchesStatus = filterStatus === 'all' || a.status === filterStatus;
    
    return matchesSeverity && matchesType && matchesStatus;
  });

  const activeCount = alerts.filter(a => a.status === 'active').length;
  const criticalCount = alerts.filter(a => a.status === 'active' && a.severity.toLowerCase() === 'critical').length;
  const warningCount = alerts.filter(a => a.status === 'active' && (a.severity.toLowerCase() === 'high' || a.severity.toLowerCase() === 'medium')).length;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-semibold uppercase tracking-wider">Syncing Incident Command Feeds...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      
      {/* 1. Header & Actions Row */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-brand-border/10 pb-5">
        <div>
          <div className="flex items-center gap-2">
            <span className="p-1 text-rose-400 bg-rose-500/10 rounded-lg">
              <ShieldAlert size={18} />
            </span>
            <h1 className="text-2xl font-extrabold text-white tracking-tight leading-none">Incident Command Center</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1.5">Real-time surveillance alert panel and emergency transit priorities</p>
        </div>
        
        <div className="flex items-center gap-3">
          <button
            onClick={handleSimulate}
            disabled={simulating}
            className={`
              px-4 py-2.5 rounded-xl text-xs font-bold transition-all duration-200 flex items-center gap-2 shadow-lg
              ${simulating 
                ? 'bg-slate-900 border border-brand-border/10 text-slate-500' 
                : 'bg-rose-600 hover:bg-rose-500 border border-rose-500 text-white shadow-rose-600/10'}
            `}
          >
            <Flame size={13} className={simulating ? "animate-pulse" : "animate-bounce"} />
            {simulating ? 'Injecting Alarm...' : 'Trigger Simulated Incident'}
          </button>
          
          <button 
            onClick={() => { setLoading(true); fetchAlerts(); }}
            className="p-2.5 rounded-xl bg-slate-900 border border-brand-border/10 hover:border-indigo-500/30 text-slate-300 hover:text-white transition-all"
            title="Refresh Feed"
          >
            <RefreshCw size={13} />
          </button>
        </div>
      </div>

      {errorMessage && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold flex items-center gap-2">
          <AlertOctagon size={16} />
          {errorMessage}
        </div>
      )}

      {/* 2. Critical Emergency KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        
        {/* Card 1: Active Emergencies */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <span className="text-[10px] font-extrabold text-slate-400 uppercase tracking-widest block">Active Emergencies</span>
          <span className="text-3xl font-black text-white mt-1 block">{activeCount}</span>
          <div className="flex items-center gap-1.5 mt-3">
            <span className={`w-2 h-2 rounded-full ${activeCount > 0 ? 'bg-rose-500 animate-ping' : 'bg-emerald-500'}`}></span>
            <span className="text-[10px] text-slate-400 font-semibold uppercase tracking-wider">
              {activeCount > 0 ? 'Active dispatch required' : 'All corridors clear'}
            </span>
          </div>
        </div>

        {/* Card 2: Critical Severity */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <span className="text-[10px] font-extrabold text-slate-400 uppercase tracking-widest block">🚨 Critical Alerts</span>
          <span className="text-3xl font-black text-rose-400 mt-1 block">{criticalCount}</span>
          <div className="flex items-center gap-1.5 mt-3 text-[10px] text-slate-400 font-semibold uppercase tracking-wider">
            <span>Immediate Priority 1</span>
          </div>
        </div>

        {/* Card 3: Warnings */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <span className="text-[10px] font-extrabold text-slate-400 uppercase tracking-widest block">⚠️ Warning Alerts</span>
          <span className="text-3xl font-black text-amber-400 mt-1 block">{warningCount}</span>
          <div className="flex items-center gap-1.5 mt-3 text-[10px] text-slate-400 font-semibold uppercase tracking-wider">
            <span>Standard operator audit</span>
          </div>
        </div>

        {/* Card 4: Resolved Rate */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <span className="text-[10px] font-extrabold text-slate-400 uppercase tracking-widest block">Priority Resolution</span>
          <span className="text-3xl font-black text-emerald-400 mt-1 block">
            {alerts.length > 0 ? Math.round((alerts.filter(a => a.status === 'resolved').length / alerts.length) * 100) : 100}%
          </span>
          <div className="flex items-center gap-1.5 mt-3 text-[10px] text-slate-400 font-semibold uppercase tracking-wider">
            <CheckCircle2 size={12} className="text-emerald-400" />
            <span>PostgreSQL audit logged</span>
          </div>
        </div>

      </div>

      {/* 3. Filtering Workstation */}
      <div className="glass-panel p-5 rounded-2xl border border-white/5 shadow-xl flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <Sliders size={14} className="text-indigo-400" />
          <span className="text-xs font-bold text-slate-300 uppercase tracking-wide">Surveillance Filter Console</span>
        </div>
        
        <div className="flex flex-wrap items-center gap-3">
          
          {/* Status filter */}
          <div className="flex rounded-xl bg-slate-950 p-1 border border-brand-border/10 text-[10px] font-bold uppercase tracking-wider">
            <button
              onClick={() => setFilterStatus('active')}
              className={`px-3 py-1.5 rounded-lg transition-all ${filterStatus === 'active' ? 'bg-rose-600 text-white shadow shadow-rose-600/30' : 'text-slate-400 hover:text-slate-200'}`}
            >
              Active Alarms
            </button>
            <button
              onClick={() => setFilterStatus('resolved')}
              className={`px-3 py-1.5 rounded-lg transition-all ${filterStatus === 'resolved' ? 'bg-indigo-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'}`}
            >
              Resolved History
            </button>
            <button
              onClick={() => setFilterStatus('all')}
              className={`px-3 py-1.5 rounded-lg transition-all ${filterStatus === 'all' ? 'bg-slate-800 text-white' : 'text-slate-400 hover:text-slate-200'}`}
            >
              Show All
            </button>
          </div>

          {/* Severity filter */}
          <select
            value={filterSeverity}
            onChange={(e) => setFilterSeverity(e.target.value)}
            className="bg-slate-950 border border-brand-border/10 text-slate-300 rounded-xl px-3 py-2 text-xs font-bold focus:outline-none focus:border-indigo-500/50"
          >
            <option value="all">All Severities</option>
            <option value="critical">🚨 Critical</option>
            <option value="warning">⚠️ Warning</option>
            <option value="info">ℹ️ Info</option>
          </select>

          {/* Incident Type filter */}
          <select
            value={filterType}
            onChange={(e) => setFilterType(e.target.value)}
            className="bg-slate-950 border border-brand-border/10 text-slate-300 rounded-xl px-3 py-2 text-xs font-bold focus:outline-none focus:border-indigo-500/50"
          >
            <option value="all">All Incident Types</option>
            <option value="accident">Accident Alerts</option>
            <option value="wrong_side">Wrong-Side Driving</option>
            <option value="camera_offline">Camera Offline</option>
            <option value="sudden_congestion">Sudden Congestion</option>
            <option value="ambulance_detection">Ambulance Priorities</option>
          </select>

        </div>
      </div>

      {/* 4. Real-time Alert Panel Grid */}
      {filteredAlerts.length === 0 ? (
        <div className="glass-panel p-12 rounded-2xl text-center border border-white/5">
          <CheckCircle2 size={36} className="text-emerald-400 mx-auto mb-3" />
          <h3 className="text-sm font-bold text-white uppercase tracking-wider">No Incidents Logged</h3>
          <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto font-medium">Excellent. The filter selection matches zero active emergency alerts in the PostgreSQL database.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredAlerts.map((alert) => {
            const meta = getSeverityMeta(alert.severity);
            const Icon = meta.icon;
            const isResolved = alert.status === 'resolved';

            return (
              <div 
                key={alert.id}
                className={`
                  glass-panel rounded-2xl border p-5 flex flex-col justify-between transition-all duration-300 relative overflow-hidden group
                  ${isResolved ? 'opacity-65 border-white/5 hover:opacity-90' : 'border-white/10 hover:border-indigo-500/30'}
                `}
              >
                {/* Colored Priority Stripe */}
                {!isResolved && (
                  <div className={`absolute top-0 left-0 bottom-0 w-1 ${alert.severity.toLowerCase() === 'critical' ? 'bg-rose-500' : 'bg-amber-500'}`} />
                )}

                <div className="space-y-4">
                  
                  {/* Top Row: Severity badge & Timestamp */}
                  <div className="flex items-center justify-between">
                    <span className={`flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[9px] font-extrabold uppercase border ${meta.bg}`}>
                      <span>{meta.emoji}</span>
                      <span>{meta.label}</span>
                    </span>
                    
                    <span className="flex items-center gap-1 text-[10px] text-slate-500 font-bold font-mono">
                      <Clock size={10} />
                      {new Date(alert.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                    </span>
                  </div>

                  {/* Incident details info block */}
                  <div className="space-y-1.5">
                    <h3 className="text-xs font-bold text-slate-300 flex items-center gap-1">
                      <MapPin size={11} className="text-indigo-400" />
                      <span>{alert.camera_name}</span>
                    </h3>
                    <p className="text-xs text-white leading-normal font-medium">{alert.description}</p>
                  </div>

                </div>

                {/* Bottom Actions Row */}
                <div className="flex items-center justify-between border-t border-brand-border/10 pt-4 mt-5">
                  <div className="flex items-center gap-1.5 text-[9px] text-slate-500 font-bold uppercase tracking-wider">
                    {alert.type === 'ambulance_detection' ? (
                      <span className="flex items-center gap-1 text-sky-400 bg-sky-500/10 px-2 py-0.5 rounded">
                        <Truck size={10} />
                        Priority Lane Clearing
                      </span>
                    ) : (
                      <span className="text-slate-400">Type: {alert.type.replace('_', ' ')}</span>
                    )}
                  </div>

                  {isResolved ? (
                    <span className="flex items-center gap-1 text-[10px] text-emerald-400 font-extrabold uppercase bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-1 rounded-xl">
                      <CheckCircle2 size={12} />
                      Resolved
                    </span>
                  ) : (
                    <button
                      onClick={() => handleResolve(alert.id)}
                      className="px-3 py-1 text-[10px] font-bold text-indigo-400 hover:text-white bg-indigo-500/10 hover:bg-indigo-600 border border-indigo-500/20 hover:border-indigo-500 rounded-xl transition-all"
                    >
                      Resolve Alarm
                    </button>
                  )}
                </div>

              </div>
            );
          })}
        </div>
      )}

    </div>
  );
};

export default IncidentCommand;
