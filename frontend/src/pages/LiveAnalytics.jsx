import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  Tv2, 
  MapPin, 
  Settings, 
  AlertOctagon, 
  Zap, 
  ShieldCheck, 
  Flame, 
  RefreshCw, 
  TrendingDown, 
  Sliders
} from 'lucide-react';

const LiveAnalytics = ({ selectedCameraId: propSelectedCameraId, setSelectedCameraId: propSetSelectedCameraId }) => {
  const [cameras, setCameras] = useState([]);
  const [localSelectedCameraId, setLocalSelectedCameraId] = useState(null);
  
  const selectedCameraId = propSelectedCameraId || localSelectedCameraId;
  const setSelectedCameraId = propSetSelectedCameraId || setLocalSelectedCameraId;
  
  const [liveData, setLiveData] = useState(null);
  const [viewMode, setViewMode] = useState('yolo'); // 'yolo' or 'heatmap'
  const [loading, setLoading] = useState(true);
  const [pollingError, setPollingError] = useState(false);
  
  // Dynamic countdown timer state
  const [signalSeconds, setSignalSeconds] = useState(30);
  const [signalColor, setSignalColor] = useState('green'); // 'green', 'yellow', 'red'
  
  const timerRef = useRef(null);

  // Fetch cameras on load
  useEffect(() => {
    axios.get('/api/cameras')
      .then(res => {
        const active = res.data.filter(c => c.status === 'active');
        setCameras(active);
        if (active.length > 0 && !selectedCameraId) {
          setSelectedCameraId(active[0].id);
        }
        setLoading(false);
      })
      .catch(err => {
        console.error("Failed to load active camera lists:", err);
        setLoading(false);
      });
  }, []);

  // Poll live telemetry when camera changes
  useEffect(() => {
    if (!selectedCameraId) return;

    const fetchLiveStats = () => {
      axios.get(`/api/analytics/live/${selectedCameraId}`)
        .then(res => {
          setLiveData(res.data);
          setPollingError(false);
          
          // Re-initialize signal duration on significant density updates
          const recGreen = res.data.signal_recommendation?.recommended_green_seconds || 35;
          setSignalSeconds(recGreen);
          setSignalColor('green');
        })
        .catch(err => {
          console.error("Live telemetry polling error:", err);
          setPollingError(true);
        });
    };

    fetchLiveStats();
    const interval = setInterval(fetchLiveStats, 5000); // Poll every 5s

    return () => clearInterval(interval);
  }, [selectedCameraId]);

  // Handle signal countdown timer ticking in real-time (every 1 second)
  useEffect(() => {
    if (timerRef.current) clearInterval(timerRef.current);
    
    timerRef.current = setInterval(() => {
      setSignalSeconds(prev => {
        if (prev <= 1) {
          // Switch light state or loop
          if (signalColor === 'green') {
            setSignalColor('yellow');
            return 3; // 3 seconds of yellow light
          } else if (signalColor === 'yellow') {
            setSignalColor('red');
            return 25; // 25 seconds of red light
          } else {
            setSignalColor('green');
            return liveData?.signal_recommendation?.recommended_green_seconds || 35;
          }
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(timerRef.current);
  }, [signalColor, liveData]);

  const handleResolveAlert = async (alertId) => {
    try {
      await axios.post(`/api/analytics/alerts/${alertId}/resolve`);
      // Update local state alerts immediately
      if (liveData) {
        setLiveData({
          ...liveData,
          active_alerts: liveData.active_alerts.filter(a => a.id !== alertId)
        });
      }
    } catch (err) {
      console.error("Failed to resolve incident:", err);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-bold uppercase tracking-wider">Acquiring Video Feeds...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      
      {/* 1. Camera Selector Tab Row */}
      <div className="flex flex-col gap-4 border-b border-brand-border/10 pb-5">
        <div className="flex items-center gap-3">
          <Tv2 className="text-indigo-400" />
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">Active Surveillance Streams</h1>
            <p className="text-xs text-slate-400">RTSP live capture node selector</p>
          </div>
        </div>

        <div className="CameraLocationContainer flex flex-wrap gap-2 pr-2">
          {cameras.map((c) => (
            <button
              key={c.id}
              onClick={(e) => {
                e.preventDefault();
                setSelectedCameraId(c.id);
              }}
              className={`
                px-4 py-2 rounded-xl text-xs font-semibold border transition-all duration-200 flex items-center gap-2
                ${selectedCameraId === c.id 
                  ? 'bg-indigo-600 border-indigo-500 text-white shadow shadow-indigo-600/30 font-bold' 
                  : 'bg-slate-900 border-brand-border/10 text-slate-400 hover:text-slate-200'}
              `}
            >
              <MapPin size={12} />
              {c.name}
            </button>
          ))}
        </div>
      </div>

      {pollingError && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold flex items-center gap-2 animate-pulse">
          <AlertOctagon size={16} />
          Telemetry Feed Interrupted: Attempting to reconnect database streams...
        </div>
      )}

      {/* 2. Core Workspace View */}
      {liveData && (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          
          {/* Stream Player & Overlay Canvas (2/3 width) */}
          <div className="xl:col-span-2 space-y-5 flex flex-col">
            <div className="glass-panel rounded-2xl overflow-hidden relative border border-white/5 flex-1 flex flex-col min-h-[420px]">
              
              {/* Top Stream Control Bar */}
              <div className="px-5 py-3.5 bg-slate-950/60 border-b border-brand-border/10 flex justify-between items-center z-10">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-ping"></span>
                  <span className="text-xs font-bold text-slate-200 tracking-wider">LIVE NODE CAM-0{selectedCameraId}</span>
                  {liveData?.is_simulated && (
                    <span className="ml-2 px-2 py-0.5 rounded bg-yellow-500/25 text-yellow-500 border border-yellow-500/30 text-[9px] font-extrabold tracking-wider uppercase animate-pulse">
                      SIMULATION MODE
                    </span>
                  )}
                </div>
                
                {/* View Mode Toggle */}
                <div className="flex rounded-lg bg-slate-900 p-0.5 border border-brand-border/10 text-[10px] font-bold uppercase">
                  <button
                    onClick={() => setViewMode('yolo')}
                    className={`px-3 py-1 rounded-md transition-all ${viewMode === 'yolo' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
                  >
                    YOLO Detections
                  </button>
                  <button
                    onClick={() => setViewMode('heatmap')}
                    className={`px-3 py-1 rounded-md transition-all ${viewMode === 'heatmap' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
                  >
                    OpenCV Heatmap
                  </button>
                </div>
              </div>

              {/* Video Stream Simulated Visualisation */}
              <div className="flex-1 bg-slate-950 relative overflow-hidden flex items-center justify-center min-h-[350px]">
                
                {viewMode === 'heatmap' ? (
                  // Heatmap View
                  <img 
                    src={liveData.heatmap} 
                    alt="Traffic Heatmap"
                    className="w-full h-full object-cover filter saturate-[1.2]" 
                  />
                ) : (
                  // YOLO Detections View
                  <div className="w-full h-full relative">
                    
                    {/* Simulated Background Road Grid */}
                    <div className="absolute inset-0 bg-[#070b16] opacity-90 flex flex-col justify-between p-8">
                      {/* Grid perspective lanes */}
                      <div className="absolute top-0 bottom-0 left-[20%] w-[1px] bg-slate-800/40 transform rotate-12 origin-top"></div>
                      <div className="absolute top-0 bottom-0 left-[40%] w-[1px] bg-slate-800/60 dashed-lane transform rotate-6 origin-top"></div>
                      <div className="absolute top-0 bottom-0 left-[60%] w-[1px] bg-slate-800/60 dashed-lane transform -rotate-6 origin-top"></div>
                      <div className="absolute top-0 bottom-0 left-[80%] w-[1px] bg-slate-800/40 transform -rotate-12 origin-top"></div>
                    </div>

                    {/* Scan Line Animation */}
                    <div className="absolute left-0 right-0 h-0.5 bg-indigo-500/30 shadow-[0_0_10px_rgba(79,70,229,0.5)] animate-bounce z-20"></div>

                    {/* Rendering simulated vehicle bounding box cards inside the feed grid */}
                    {Object.entries(liveData.vehicle_counts).map(([v_type, count], groupIdx) => {
                      // Generate bounding boxes depending on counts
                      const items = [];
                      for (let i = 0; i < count; i++) {
                        // Deterministic pseudo-random coordinates based on camera and count
                        const x = (22 + (groupIdx * 14) + (i * 7)) % 80;
                        const y = (32 + (i * 12) + (groupIdx * 5)) % 65 + 15;
                        
                        const colorMap = {
                          car: 'border-indigo-500 text-indigo-400 bg-indigo-500/10',
                          bike: 'border-emerald-500 text-emerald-400 bg-emerald-500/10',
                          bus: 'border-rose-500 text-rose-400 bg-rose-500/10',
                          truck: 'border-purple-500 text-purple-400 bg-purple-500/10',
                          rickshaw: 'border-amber-500 text-amber-400 bg-amber-500/10'
                        };
                        const classes = colorMap[v_type] || 'border-slate-500 text-slate-400 bg-slate-500/10';

                        items.push(
                          <div 
                            key={`${v_type}-${i}`}
                            style={{ left: `${x}%`, top: `${y}%` }}
                            className={`absolute p-1 border rounded-lg text-[9px] font-extrabold flex flex-col pointer-events-none transition-all duration-500 ${classes}`}
                          >
                            <span className="font-mono">{(0.78 + (i * 0.03)).toFixed(2)}</span>
                            <span className="uppercase text-[7px] font-bold">{v_type}</span>
                          </div>
                        );
                      }
                      return items;
                    })}

                    {/* Bounding box dashboard overlay stats info */}
                    <div className="absolute bottom-5 left-5 p-3 rounded-xl bg-slate-900/90 border border-brand-border/10 backdrop-blur text-[10px] font-bold space-y-1 z-10 max-w-[200px]">
                      <span className="text-slate-400 block uppercase tracking-wider">Feed stats</span>
                      <span className="text-white block">Resolution: 1920x1080 @ 30 FPS</span>
                      <span className="text-indigo-400 block">Detector: YOLOv8-Nano (COCO)</span>
                    </div>

                  </div>
                )}
              </div>

            </div>

            {/* Signal recommendation controls split */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
              
              {/* Traffic Light State card */}
              <div className="glass-panel p-5 rounded-2xl border border-white/5 flex items-center justify-between">
                <div>
                  <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Optimized Signal Timer</span>
                  <span className="text-lg font-bold text-white mt-1.5 block capitalize leading-none">
                    Phase 01 Recommendation
                  </span>
                  <span className="text-xs text-slate-400 mt-2 block font-medium">
                    Webster delay-reduction cycle active
                  </span>
                </div>

                <div className="flex flex-col items-center justify-center relative pl-4">
                  {/* Traffic Light Visual */}
                  <div className="w-10 py-2.5 rounded-full bg-slate-950 border border-brand-border/10 flex flex-col gap-2.5 items-center glow-indigo">
                    <span className={`w-4.5 h-4.5 rounded-full border transition-all duration-300 ${signalColor === 'red' ? 'bg-rose-500 border-rose-400/50 shadow-[0_0_10px_#EF4444]' : 'bg-rose-950 border-rose-900/30'}`}></span>
                    <span className={`w-4.5 h-4.5 rounded-full border transition-all duration-300 ${signalColor === 'yellow' ? 'bg-amber-400 border-amber-300/50 shadow-[0_0_10px_#F59E0B]' : 'bg-amber-950 border-amber-900/30'}`}></span>
                    <span className={`w-4.5 h-4.5 rounded-full border transition-all duration-300 ${signalColor === 'green' ? 'bg-emerald-500 border-emerald-400/50 shadow-[0_0_10px_#10B981]' : 'bg-emerald-950 border-emerald-900/30'}`}></span>
                  </div>
                  <div className="mt-2 text-center">
                    <span className="text-xs font-mono font-bold text-white bg-slate-900 px-2 py-0.5 rounded border border-brand-border/10">
                      {signalSeconds}s
                    </span>
                  </div>
                </div>
              </div>

              {/* Signal performance index */}
              <div className="glass-panel p-5 rounded-2xl border border-white/5 flex flex-col justify-between">
                <div className="flex justify-between items-start">
                  <div>
                    <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Delay Reduction Index</span>
                    <span className="text-2xl font-extrabold text-emerald-400 mt-1 block">
                      -{liveData.signal_recommendation?.delay_saved_percentage}%
                    </span>
                  </div>
                  <span className="p-2 rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                    <TrendingDown size={18} />
                  </span>
                </div>
                <p className="text-[11px] font-medium text-slate-400 mt-3 leading-normal">
                  Dynamic green light timings saved <b>{liveData.signal_recommendation?.delay_saved_percentage}% idling delays</b> compared to prefixed cycles.
                </p>
              </div>

            </div>

          </div>

          {/* Density gauges & Metrics list (1/3 width) */}
          <div className="space-y-6">
            
            {/* Circular Density score gauge */}
            <div className="glass-panel p-6 rounded-2xl border border-white/5 flex flex-col items-center text-center">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block mb-4 self-start">Congestion Load Index</span>
              
              <div className="relative flex items-center justify-center w-36 h-36 mt-2">
                {/* SVG Circular Gauge */}
                <svg className="w-full h-full transform -rotate-90">
                  <circle
                    cx="72"
                    cy="72"
                    r="58"
                    stroke="rgba(255,255,255,0.03)"
                    strokeWidth="12"
                    fill="transparent"
                  />
                  <circle
                    cx="72"
                    cy="72"
                    r="58"
                    stroke={
                      liveData.density_score < 30 ? '#10B981' :
                      liveData.density_score < 60 ? '#F59E0B' :
                      liveData.density_score < 80 ? '#F97316' : '#EF4444'
                    }
                    strokeWidth="12"
                    fill="transparent"
                    strokeDasharray={2 * Math.PI * 58}
                    strokeDashoffset={2 * Math.PI * 58 * (1 - liveData.density_score / 100)}
                    className="transition-all duration-1000 ease-out"
                    strokeLinecap="round"
                  />
                </svg>
                <div className="absolute flex flex-col items-center">
                  <span className="text-3xl font-extrabold text-white font-sans">{liveData.density_score}%</span>
                  <span className={`text-[9px] font-extrabold tracking-wider uppercase px-2 py-0.5 rounded-md mt-1 ${
                    liveData.congestion_level === 'low' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' :
                    liveData.congestion_level === 'medium' ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20' :
                    liveData.congestion_level === 'high' ? 'bg-orange-500/10 text-orange-400 border border-orange-500/20' :
                    'bg-rose-500/10 text-rose-400 border border-rose-500/20 animate-pulse'
                  }`}>
                    {liveData.congestion_level}
                  </span>
                </div>
              </div>

              <div className="w-full grid grid-cols-2 gap-4 mt-6 pt-5 border-t border-brand-border/10 text-left text-xs font-semibold">
                <div>
                  <span className="text-slate-400 block font-normal">Active Vehicles</span>
                  <span className="text-white text-md font-bold font-sans mt-0.5 block">{liveData.total_vehicles} units</span>
                </div>
                <div>
                  <span className="text-slate-400 block font-normal">Calculated PCUs</span>
                  <span className="text-white text-md font-bold font-sans mt-0.5 block">{liveData.signal_recommendation?.active_pcu_units} PCUs</span>
                </div>
              </div>
            </div>

            {/* Vehicle Detections Composition list */}
            <div className="glass-panel p-5 rounded-2xl border border-white/5 space-y-4">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Live Vehicle Distribution</span>
              
              <div className="space-y-3 font-semibold text-xs">
                {Object.entries(liveData.vehicle_counts).map(([v_type, count]) => {
                  const colors = {
                    car: { bar: 'bg-indigo-600', text: 'text-indigo-400' },
                    bike: { bar: 'bg-emerald-500', text: 'text-emerald-400' },
                    bus: { bar: 'bg-rose-500', text: 'text-rose-400' },
                    truck: { bar: 'bg-purple-500', text: 'text-purple-400' },
                    rickshaw: { bar: 'bg-amber-500', text: 'text-amber-400' }
                  };
                  const color = colors[v_type] || { bar: 'bg-slate-500', text: 'text-slate-400' };
                  const percent = liveData.total_vehicles > 0 ? (count / liveData.total_vehicles) * 100 : 0;

                  return (
                    <div key={v_type} className="space-y-1">
                      <div className="flex justify-between items-center">
                        <span className="text-slate-300 capitalize">{v_type}</span>
                        <span className="text-white font-mono">{count} units</span>
                      </div>
                      <div className="w-full h-1.5 bg-slate-900 rounded-full overflow-hidden">
                        <div 
                          className={`h-full rounded-full ${color.bar}`} 
                          style={{ width: `${percent}%` }}
                        ></div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Active camera incident alerts */}
            <div className="glass-panel p-5 rounded-2xl border border-white/5 flex flex-col min-h-[160px]">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block mb-4">Active Node Incidents</span>
              
              <div className="flex-1 overflow-y-auto space-y-3 pr-1 max-h-[180px]">
                {liveData.active_alerts?.length > 0 ? (
                  liveData.active_alerts.map((a) => (
                    <div key={a.id} className="p-3.5 rounded-xl bg-slate-950/60 border border-brand-border/10 flex items-start gap-2.5">
                      <span className="text-rose-400 shrink-0 mt-0.5">
                        <AlertOctagon size={14} className="animate-pulse" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="text-xs font-semibold text-slate-200 leading-normal">{a.description}</p>
                        <div className="flex items-center justify-between mt-2.5">
                          <span className="text-[9px] font-mono text-slate-500">
                            {new Date(a.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                          </span>
                          <button
                            onClick={() => handleResolveAlert(a.id)}
                            className="px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 hover:bg-emerald-500 hover:text-white font-bold text-[9px] transition-all"
                          >
                            Resolve Alert
                          </button>
                        </div>
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="flex flex-col items-center justify-center h-full text-slate-500 text-xs py-5">
                    <ShieldCheck size={26} className="text-emerald-500 mb-1 opacity-50" />
                    <span>Corridor status optimal</span>
                  </div>
                )}
              </div>
            </div>

          </div>

        </div>
      )}

    </div>
  );
};

export default LiveAnalytics;
