import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  ResponsiveContainer, 
  AreaChart, 
  Area, 
  BarChart, 
  Bar, 
  PieChart, 
  Pie, 
  Cell, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  Legend 
} from 'recharts';

import { 
  Activity, 
  AlertOctagon, 
  Car, 
  Clock, 
  Navigation, 
  RefreshCw, 
  CheckCircle,
  AlertTriangle
} from 'lucide-react';

const Overview = ({ setActiveTab }) => {
  const [stats, setStats] = useState({
    total_cameras: 0,
    active_cameras: 0,
    average_density: 0,
    congestion_bottlenecks: 0,
    active_alerts: 0,
    vehicles_processed_24h: 0
  });
  const [alerts, setAlerts] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [historicalData, setHistoricalData] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchOverviewData = async () => {
    try {
      // 1. Fetch overview statistics
      const statsRes = await axios.get('/api/analytics/overview-stats');
      setStats(statsRes.data);

      // 2. Fetch active alerts
      const alertsRes = await axios.get('/api/analytics/alerts');
      setAlerts(alertsRes.data.filter(a => a.status === 'active').slice(0, 5));

      // 3. Fetch cameras
      const camerasRes = await axios.get('/api/cameras');
      setCameras(camerasRes.data);

      // 4. Fetch historical timeline for MG Road (ID=1) as general indicator
      if (camerasRes.data.length > 0) {
        const histRes = await axios.get(`/api/analytics/history/${camerasRes.data[0].id}`);
        setHistoricalData(histRes.data);
      }
      
      setLoading(false);
    } catch (err) {
      console.error("Error fetching overview datasets:", err);
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOverviewData();
    // Auto refresh telemetry every 15 seconds
    const interval = setInterval(fetchOverviewData, 15000);
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-semibold uppercase tracking-wider">Syncing Grid Telemetry...</p>
        </div>
      </div>
    );
  }

  // Format vehicle type data for bar/pie charts
  // Aggregate vehicle counts from historical data
  let totalCar = 0, totalBike = 0, totalBus = 0, totalTruck = 0, totalRickshaw = 0;
  
  if (historicalData.length > 0) {
    historicalData.forEach(d => {
      totalCar += d.counts.car;
      totalBike += d.counts.bike;
      totalBus += d.counts.bus;
      totalTruck += d.counts.truck;
      totalRickshaw += d.counts.rickshaw;
    });
  } else {
    // Standard default distributions if history is blank
    totalCar = 450; totalBike = 320; totalBus = 60; totalTruck = 40; totalRickshaw = 180;
  }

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
      
      {/* 1. Dashboard Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-white tracking-tight">System Telemetry</h1>
          <p className="text-xs text-slate-400 mt-1">Unified monitor for real-time vehicular flow and incidents</p>
        </div>
        <button 
          onClick={() => { setLoading(true); fetchOverviewData(); }}
          className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900 border border-brand-border/10 hover:border-indigo-500/30 text-slate-300 hover:text-white text-xs font-semibold transition-all duration-200"
        >
          <RefreshCw size={12} />
          Reload Grid
        </button>
      </div>

      {/* 2. Critical Metrics cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        
        {/* Metric 1: Average density */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <Activity size={80} className="text-indigo-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Average Density</span>
          <span className="text-3xl font-extrabold text-white mt-1 block font-sans">{stats.average_density}%</span>
          <div className="flex items-center gap-1.5 mt-3">
            <span className={`w-2 h-2 rounded-full ${stats.average_density > 60 ? 'bg-traffic-high animate-ping' : 'bg-emerald-500'}`}></span>
            <span className="text-xs text-slate-400 font-medium font-sans">
              {stats.average_density > 60 ? 'High capacity loaded' : 'Within normal limits'}
            </span>
          </div>
        </div>

        {/* Metric 2: Bottlenecks */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <Navigation size={80} className="text-orange-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Congestion Bottlenecks</span>
          <span className="text-3xl font-extrabold text-white mt-1 block">{stats.congestion_bottlenecks}</span>
          <div className="flex items-center gap-1.5 mt-3 text-xs text-slate-400 font-medium">
            <CheckCircle size={12} className={stats.congestion_bottlenecks > 0 ? "text-orange-400" : "text-emerald-500"} />
            <span>{stats.congestion_bottlenecks > 0 ? `${stats.congestion_bottlenecks} intersections critical` : 'All corridors flowing'}</span>
          </div>
        </div>

        {/* Metric 3: Active Incidents */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <AlertOctagon size={80} className="text-rose-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Active Alerts</span>
          <span className="text-3xl font-extrabold text-white mt-1 block">{stats.active_alerts}</span>
          <div className="flex items-center gap-1.5 mt-3 text-xs text-slate-400 font-medium">
            <span className={`w-1.5 h-1.5 rounded-full ${stats.active_alerts > 0 ? 'bg-rose-500 animate-ping' : 'bg-slate-500'}`}></span>
            <span>{stats.active_alerts > 0 ? 'Requires immediate response' : 'Zero safety disruptions'}</span>
          </div>
        </div>

        {/* Metric 4: Total Vehicles today */}
        <div className="glass-panel p-5 rounded-2xl relative overflow-hidden group">
          <div className="absolute top-0 right-0 p-6 opacity-5 group-hover:scale-110 transition-transform">
            <Car size={80} className="text-emerald-400" />
          </div>
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">Vehicles Processed (24h)</span>
          <span className="text-3xl font-extrabold text-white mt-1 block">{stats.vehicles_processed_24h.toLocaleString()}</span>
          <div className="flex items-center gap-1.5 mt-3 text-xs text-slate-400 font-medium">
            <Clock size={12} className="text-emerald-500" />
            <span>AI YOLOv8 counting active</span>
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
              <span className="text-xs text-slate-400 mt-1 block">Hourly density statistics for key intersections</span>
            </div>
            <div className="px-3 py-1 rounded-xl bg-slate-900 border border-brand-border/10 text-[10px] text-slate-300 font-bold uppercase tracking-wider">
              {cameras[0]?.name || "MG Road Junction"}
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
              <div className="flex items-center justify-center h-full text-slate-500">Historical dataset loading...</div>
            )}
          </div>
        </div>

        {/* Vehicle distribution Pie Chart */}
        <div className="glass-panel p-6 rounded-2xl flex flex-col min-h-[350px]">
          <h2 className="text-md font-bold text-white leading-none mb-1">Modal Split Composition</h2>
          <span className="text-xs text-slate-400 mb-5 block">Aggregated shares of vehicle classifications</span>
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
            
            {/* Custom Legends list */}
            <div className="grid grid-cols-2 gap-x-6 gap-y-2 mt-4 text-[11px] font-semibold w-full px-2">
              {vehicleComposition.map((item, i) => (
                <div key={i} className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: item.color }}></span>
                  <span className="text-slate-400 truncate">{item.name}</span>
                  <span className="text-white ml-auto font-mono">
                    {totalVehicles > 0 ? `${round(item.value/totalVehicles*100, 1)}%` : '0%'}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

      </div>

      {/* 4. Alerts Ticker & Camera Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Active Alerts Ticker (1/3 width) */}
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
              alerts.map((a, i) => (
                <div key={i} className="p-3.5 rounded-xl bg-slate-950/60 border border-brand-border/10 flex items-start gap-3">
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
          <span className="text-xs text-slate-400 mb-5 block">Real-time indicators across system nodes</span>
          <div className="flex-1 overflow-y-auto pr-1">
            <table className="w-full text-left text-xs font-semibold border-collapse">
              <thead>
                <tr className="border-b border-brand-border/10 text-slate-400 font-bold uppercase tracking-wider pb-3">
                  <th className="py-2">Junction node</th>
                  <th>Location Profile</th>
                  <th>Status</th>
                  <th>Congestion Level</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-brand-border/5">
                {cameras.map((cam, idx) => (
                  <tr key={idx} className="hover:bg-white/[0.01] transition-colors group">
                    <td className="py-3.5 font-bold text-slate-200">{cam.name}</td>
                    <td className="text-slate-400">{cam.location}</td>
                    <td>
                      <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold capitalize ${cam.status === 'active' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-slate-800 text-slate-400 border border-slate-700'}`}>
                        <span className={`w-1.5 h-1.5 rounded-full ${cam.status === 'active' ? 'bg-emerald-400 animate-ping' : 'bg-slate-500'}`}></span>
                        {cam.status}
                      </span>
                    </td>
                    <td>
                      <span className={`inline-block font-extrabold uppercase text-[10px] tracking-wide rounded px-2 py-0.5 ${
                        cam.status === 'inactive' ? 'bg-slate-900 text-slate-500' :
                        idx === 0 ? 'bg-orange-500/10 text-orange-400 border border-orange-500/20' : 
                        idx === 1 ? 'bg-rose-500/10 text-rose-400 border border-rose-500/20' : 
                        'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                      }`}>
                        {cam.status === 'inactive' ? 'OFFLINE' : idx === 0 ? 'HIGH' : idx === 1 ? 'CRITICAL' : 'LOW'}
                      </span>
                    </td>
                    <td className="text-right">
                      <button 
                        onClick={() => setActiveTab('live')}
                        disabled={cam.status !== 'active'}
                        className={`px-3 py-1 rounded-xl text-[10px] font-bold transition-all ${
                          cam.status === 'active' 
                            ? 'bg-indigo-600 hover:bg-indigo-500 text-white shadow shadow-indigo-600/20' 
                            : 'bg-slate-900 text-slate-600 cursor-not-allowed border border-brand-border/10'
                        }`}
                      >
                        Inspect Feed
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

      </div>

    </div>
  );
};

// Helper round function
const round = (val, decimals = 1) => {
  return parseFloat(val).toFixed(decimals);
};

export default Overview;
