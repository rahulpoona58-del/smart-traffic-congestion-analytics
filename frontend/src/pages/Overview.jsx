import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { io } from 'socket.io-client';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip
} from 'recharts';

import {
  Activity,
  AlertOctagon,
  Car,
  Clock,
  Navigation,
  RefreshCw,
  CheckCircle,
  AlertTriangle,
  ShieldAlert,
  Gauge
} from 'lucide-react';

const Overview = ({ setActiveTab, setSelectedCameraId }) => {
  const [stats, setStats] = useState({
    total_cameras: 0,
    active_cameras: 0,
    camera_uptime: 0,
    average_density: 0,
    congestion_bottlenecks: 0,
    active_alerts: 0,
    vehicles_processed_24h: 0,
    average_speed: 0,
    is_simulated: true
  });

  const [alerts, setAlerts] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [historicalData, setHistoricalData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [isLiveConnected, setIsLiveConnected] = useState(false);
  const isLiveRef = useRef(false);

  const fetchOverviewData = async () => {
    try {
      const [statsRes, alertsRes, camerasRes] = await Promise.all([
        axios.get('/api/analytics/overview-stats'),
        axios.get('/api/analytics/alerts'),
        axios.get('/api/cameras')
      ]);

      setStats(prev => ({
        ...prev,
        ...statsRes.data
      }));
      setAlerts(alertsRes.data.filter(a => a.status === 'active').slice(0, 5));
      setCameras(camerasRes.data);

      if (camerasRes.data.length > 0) {
        const histRes = await axios.get(`/api/analytics/history/${camerasRes.data[0].id}`);
        setHistoricalData(histRes.data);
      } else {
        setHistoricalData([]);
      }

      setError('');
      setLoading(false);
    } catch (err) {
      console.error("Error fetching overview datasets:", err);
      setError('Unable to reach telemetry API. Check backend connection.');
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOverviewData();

    const socket = io(axios.defaults.baseURL || 'http://localhost:5000');

    socket.on('connect', () => {
      isLiveRef.current = true;
      setIsLiveConnected(true);
    });

    socket.on('live_telemetry', (data) => {
      setStats(prev => ({
        ...prev,
        total_cameras: data.total_cameras ?? prev.total_cameras,
        active_cameras: data.active_cameras ?? prev.active_cameras,
        camera_uptime: data.camera_uptime ?? prev.camera_uptime,
        average_density: data.congestion_score ?? prev.average_density,
        congestion_bottlenecks: data.congestion_bottlenecks ?? prev.congestion_bottlenecks,
        active_alerts: data.active_incidents ?? prev.active_alerts,
        vehicles_processed_24h: data.vehicles_today ?? prev.vehicles_processed_24h,
        average_speed: data.average_speed ?? prev.average_speed
      }));
    });

    socket.on('disconnect', () => {
      isLiveRef.current = false;
      setIsLiveConnected(false);
    });

    const interval = setInterval(() => {
      if (!isLiveRef.current) {
        fetchOverviewData();
      }
    }, 10000);

    return () => {
      socket.disconnect();
      clearInterval(interval);
    };
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-semibold uppercase tracking-wider">Syncing Command Center Telemetry...</p>
        </div>
      </div>
    );
  }

  let totalCar = 0, totalBike = 0, totalBus = 0, totalTruck = 0, totalRickshaw = 0;
  historicalData.forEach(d => {
    totalCar += d.counts?.car || 0;
    totalBike += d.counts?.bike || 0;
    totalBus += d.counts?.bus || 0;
    totalTruck += d.counts?.truck || 0;
    totalRickshaw += d.counts?.rickshaw || 0;
  });

  const totalVehicles = totalCar + totalBike + totalBus + totalTruck + totalRickshaw;

  const vehicleComposition = [
    { name: 'Cars', value: totalCar, color: '#4F46E5' },
    { name: 'Bikes', value: totalBike, color: '#10B981' },
    { name: 'Buses', value: totalBus, color: '#EF4444' },
    { name: 'Trucks', value: totalTruck, color: '#8B5CF6' },
    { name: 'Auto-rickshaws', value: totalRickshaw, color: '#F59E0B' },
  ];

  return (
    <div className="space-y-6">

      {/* 1. Executive Dashboard Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-white tracking-tight">Executive Command Dashboard</h1>
          <p className="text-xs text-slate-400 mt-1">Unified traffic metrics and alert center backed by PostgreSQL</p>
        </div>

        <div className="flex items-center gap-3">
          <div className={`flex items-center gap-2 px-3 py-1.5 rounded-xl border text-xs font-bold transition-all ${isLiveConnected ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400' : 'bg-amber-500/10 border-amber-500/20 text-amber-400'}`}>
            <span className={`w-2 h-2 rounded-full ${isLiveConnected ? 'bg-emerald-400 animate-ping' : 'bg-amber-400'}`}></span>
            {isLiveConnected ? "WebSockets Real-time Active" : "Polling Mode Backup"}
          </div>

          <button
            onClick={() => { setLoading(true); fetchOverviewData(); }}
            className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900 border border-brand-border/10 hover:border-indigo-500/30 text-slate-300 hover:text-white text-xs font-semibold transition-all duration-200"
          >
            <RefreshCw size={12} />
            Force Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold flex items-center gap-2">
          <AlertOctagon size={16} />
          {error}
        </div>
      )}

      {/* 2. Critical Metrics cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-5">

        {/* Metric 1: Average density */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <Activity size={60} className="text-indigo-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Congestion Index</span>
          <span className="text-2xl font-extrabold text-white mt-1 block font-sans">{stats.average_density}%</span>
          <div className="flex items-center gap-1.5 mt-3">
            <span className={`w-1.5 h-1.5 rounded-full ${stats.average_density > 60 ? 'bg-traffic-high animate-ping' : 'bg-emerald-500'}`}></span>
            <span className="text-[10px] text-slate-400 font-medium font-sans">
              {stats.average_density > 60 ? 'Peak capacity' : 'Stable flow load'}
            </span>
          </div>
        </div>

        {/* Metric 2: Average Speed */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <Gauge size={60} className="text-sky-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Average Speed</span>
          <span className="text-2xl font-extrabold text-white mt-1 block font-sans">{stats.average_speed} km/h</span>
          <div className="flex items-center gap-1.5 mt-3">
            <span className={`w-1.5 h-1.5 rounded-full ${stats.average_speed < 30 ? 'bg-rose-500 animate-ping' : 'bg-sky-500'}`}></span>
            <span className="text-[10px] text-slate-400 font-medium font-sans">
              {stats.average_speed < 30 ? 'Severe city delays' : 'Normal speeds'}
            </span>
          </div>
        </div>

        {/* Metric 3: Bottlenecks */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <Navigation size={60} className="text-orange-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Congested nodes</span>
          <span className="text-2xl font-extrabold text-white mt-1 block">{stats.congestion_bottlenecks}</span>
          <div className="flex items-center gap-1.5 mt-3 text-[10px] text-slate-400 font-medium">
            <CheckCircle size={10} className={stats.congestion_bottlenecks > 0 ? "text-orange-400" : "text-emerald-500"} />
            <span>{stats.congestion_bottlenecks > 0 ? `${stats.congestion_bottlenecks} queues logged` : 'Corridors optimal'}</span>
          </div>
        </div>

        {/* Metric 4: Active Incidents */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <AlertOctagon size={60} className="text-rose-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Active Alerts</span>
          <span className="text-2xl font-extrabold text-white mt-1 block">{stats.active_alerts}</span>
          <div className="flex items-center gap-1.5 mt-3 text-[10px] text-slate-400 font-medium">
            <span className={`w-1.5 h-1.5 rounded-full ${stats.active_alerts > 0 ? 'bg-rose-500 animate-ping' : 'bg-slate-500'}`}></span>
            <span>{stats.active_alerts > 0 ? 'Urgent alarm responses' : 'Zero disruptions'}</span>
          </div>
        </div>

        {/* Metric 5: Total Vehicles today */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <Car size={60} className="text-emerald-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Vehicles (24h)</span>
          <span className="text-2xl font-extrabold text-white mt-1 block">{(stats.vehicles_processed_24h || 0).toLocaleString()}</span>
          <div className="flex items-center gap-1.5 mt-3 text-[10px] text-slate-400 font-medium">
            <Clock size={10} className="text-emerald-500" />
            <span>{stats.is_simulated ? 'Simulation telemetry' : 'YOLOv8 counting active'}</span>
          </div>
        </div>

        {/* Metric 6: Camera Status */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <ShieldAlert size={60} className="text-indigo-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Stream Health</span>
          <span className="text-2xl font-extrabold text-white mt-1 block">{stats.active_cameras}/{stats.total_cameras}</span>
          <div className="flex items-center gap-1.5 mt-3 text-[10px] text-slate-400 font-medium">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
            <span>Avg Uptime: {stats.camera_uptime}%</span>
          </div>
        </div>

      </div>

      {/* 3. Main Dashboard Visualization Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* Line Chart Area (2/3 width) */}
        <div className="lg:col-span-2 glass-panel p-6 rounded-2xl flex flex-col min-h-[350px]">
          <div className="flex justify-between items-center mb-5">
            <div>
              <h2 className="text-md font-bold text-white leading-none">Corridor Congestion Trend</h2>
              <span className="text-xs text-slate-400 mt-1 block">Recent hourly density readings from PostgreSQL telemetry</span>
            </div>
            <div className="px-3 py-1 rounded-xl bg-slate-900 border border-brand-border/10 text-[10px] text-slate-300 font-bold uppercase tracking-wider">
              {cameras[0]?.name || "No Camera"}
            </div>
          </div>
          <div className="flex-1 w-full text-xs font-semibold">
            {historicalData.length > 0 ? (
              <ResponsiveContainer width="100%" height={260}>
                <AreaChart data={historicalData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="colorDensity" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#4F46E5" stopOpacity={0.4}/>
                      <stop offset="95%" stopColor="#4F46E5" stopOpacity={0.0}/>
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.03)" />
                  <XAxis dataKey="hour" stroke="#64748B" />
                  <YAxis stroke="#64748B" domain={[0, 100]} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: 'rgba(255,255,255,0.07)', borderRadius: '12px' }}
                    labelStyle={{ color: '#F1F5F9' }}
                    itemStyle={{ color: '#818CF8' }}
                  />
                  <Area type="monotone" dataKey="density_score" stroke="#4F46E5" strokeWidth={2} fillOpacity={1} fill="url(#colorDensity)" name="Density Score" />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex items-center justify-center h-[260px] text-slate-500">No historical records logged for this node yet.</div>
            )}
          </div>
        </div>

        {/* Vehicle distribution Pie Chart */}
        <div className="glass-panel p-6 rounded-2xl flex flex-col min-h-[350px]">
          <h2 className="text-md font-bold text-white leading-none mb-1">Modal Split Composition</h2>
          <span className="text-xs text-slate-400 mb-5 block">Aggregated shares of recorded vehicle classifications</span>
          {totalVehicles > 0 ? (
            <div className="flex-1 flex flex-col justify-center items-center">
              <div className="w-full h-[180px] text-xs">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={vehicleComposition}
                      cx="50%"
                      cy="50%"
                      innerRadius={50}
                      outerRadius={70}
                      paddingAngle={3}
                      dataKey="value"
                    >
                      {vehicleComposition.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0F172A', borderColor: 'rgba(255,255,255,0.07)', borderRadius: '12px' }}
                      itemStyle={{ color: '#F1F5F9' }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              <div className="grid grid-cols-2 gap-x-6 gap-y-2 mt-4 text-[11px] font-semibold w-full px-2">
                {vehicleComposition.map((item, i) => (
                  <div key={i} className="flex items-center gap-1.5">
                    <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: item.color }}></span>
                    <span className="text-slate-400 truncate">{item.name}</span>
                    <span className="text-white ml-auto font-mono">
                      {`${round(item.value / totalVehicles * 100, 1)}%`}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center text-xs text-slate-500 text-center">
              No vehicle classification counts recorded in recent history.
            </div>
          )}
        </div>

      </div>

      {/* 4. Alerts Ticker & Camera Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* Active Alerts Ticker */}
        <div className="glass-panel p-6 rounded-2xl flex flex-col max-h-[400px]">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-md font-bold text-white leading-none">Safety Disruption Alerts</h2>
            {alerts.length > 0 && (
              <span className="px-2 py-0.5 rounded-full bg-rose-500/10 border border-rose-500/20 text-rose-400 font-extrabold text-[9px] uppercase tracking-wide">
                Live
              </span>
            )}
          </div>
          <div className="flex-1 overflow-y-auto space-y-3 pr-1">
            {alerts.length > 0 ? (
              alerts.map((a) => (
                <div key={a.id} className="p-3.5 rounded-xl bg-slate-950/60 border border-brand-border/10 flex items-start gap-3">
                  <span className={`p-1.5 rounded-lg shrink-0 ${a.severity === 'critical' ? 'bg-rose-500/15 text-rose-400 border border-rose-500/20 animate-pulse' : 'bg-orange-500/15 text-orange-400 border border-orange-500/20'}`}>
                    <AlertTriangle size={15} />
                  </span>
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span className="text-[10px] font-bold text-slate-400 truncate max-w-[100px]">{a.camera_name}</span>
                      <span className={`text-[9px] font-extrabold uppercase shrink-0 px-1.5 rounded-md ${a.severity === 'critical' ? 'text-rose-400 bg-rose-500/5' : 'text-orange-400 bg-orange-500/5'}`}>
                        {a.severity}
                      </span>
                    </div>
                    <p className="text-xs font-semibold text-slate-200 mt-1 leading-normal">{a.description}</p>
                  </div>
                </div>
              ))
            ) : (
              <div className="flex flex-col items-center justify-center h-full text-slate-500 text-xs py-8">
                <CheckCircle size={28} className="text-emerald-500 mb-2 opacity-50" />
                <span>Zero Active safety incidents logged</span>
              </div>
            )}
          </div>
        </div>

        {/* Intersection node status grid */}
        <div className="lg:col-span-2 glass-panel p-6 rounded-2xl flex flex-col max-h-[400px]">
          <h2 className="text-md font-bold text-white leading-none mb-1">Intersection Network Status</h2>
          <span className="text-xs text-slate-400 mb-5 block">Latest surveillance node metrics from PostgreSQL</span>
          <div className="flex-1 overflow-y-auto pr-1">
            {cameras.length > 0 ? (
              <table className="w-full text-left text-xs font-semibold border-collapse">
                <thead>
                  <tr className="border-b border-brand-border/10 text-slate-400 font-bold uppercase tracking-wider pb-3 font-sans">
                    <th className="py-2">Junction node</th>
                    <th>Zone</th>
                    <th>IP Address</th>
                    <th>Status</th>
                    <th>Congestion Score</th>
                    <th className="text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-brand-border/5">
                  {cameras.slice(0, 15).map((cam) => (
                    <tr key={cam.id} className="hover:bg-white/[0.01] transition-colors group">
                      <td className="py-3.5 font-bold text-slate-200">{cam.name}</td>
                      <td className="text-slate-400">{cam.zone}</td>
                      <td className="text-slate-400 font-mono">{cam.ip_address}</td>
                      <td>
                        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold capitalize ${cam.status === 'active' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-slate-800 text-slate-400 border border-slate-700'}`}>
                          <span className={`w-1.5 h-1.5 rounded-full ${cam.status === 'active' ? 'bg-emerald-400 animate-ping' : 'bg-slate-500'}`}></span>
                          {cam.status}
                        </span>
                      </td>
                      <td>
                        <span className={`inline-block font-extrabold uppercase text-[10px] tracking-wide rounded px-2 py-0.5 ${
                          cam.status === 'inactive' ? 'bg-slate-900 text-slate-500' :
                          cam.congestion_score > 80.0 ? 'bg-rose-500/10 text-rose-400 border border-rose-500/20' :
                          cam.congestion_score > 60.0 ? 'bg-orange-500/10 text-orange-400 border border-orange-500/20' :
                          'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                        }`}>
                          {cam.status === 'inactive' ? 'OFFLINE' : `${cam.congestion_score}%`}
                        </span>
                      </td>
                      <td className="text-right">
                        <button
                          onClick={() => {
                            if (setSelectedCameraId) setSelectedCameraId(cam.id);
                            setActiveTab('live');
                          }}
                          disabled={cam.status !== 'active'}
                          className={`px-3 py-1 rounded-xl text-[10px] font-bold transition-all ${
                            cam.status === 'active'
                              ? 'bg-indigo-600 hover:bg-indigo-500 text-white shadow shadow-indigo-600/20'
                              : 'bg-slate-900 text-slate-600 cursor-not-allowed border border-brand-border/10'
                          }`}
                        >
                          Inspect
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="flex items-center justify-center h-full text-xs text-slate-500 py-8">
                No surveillance cameras registered yet.
              </div>
            )}
          </div>
        </div>

      </div>

    </div>
  );
};

const round = (val, decimals = 1) => {
  return parseFloat(val).toFixed(decimals);
};

export default Overview;
