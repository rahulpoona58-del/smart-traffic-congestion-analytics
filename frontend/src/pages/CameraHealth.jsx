import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  ShieldCheck, 
  ShieldAlert, 
  MapPin, 
  Activity, 
  Wifi, 
  WifiOff, 
  Search,
  ChevronLeft,
  ChevronRight
} from 'lucide-react';

const CameraHealth = () => {
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedZone, setSelectedZone] = useState('All');
  
  // Pagination State
  const [currentPage, setCurrentPage] = useState(1);
  const itemsPerPage = 10;

  const zones = ['All', 'Central Zone', 'North Zone', 'South Zone', 'East Zone', 'West Zone'];

  const fetchHealthData = async () => {
    try {
      const res = await axios.get('/api/cameras');
      setCameras(res.data);
      setLoading(false);
    } catch (err) {
      console.error("Failed to fetch camera health profiles:", err);
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHealthData();
    // Refresh ping pings every 8 seconds
    const interval = setInterval(fetchHealthData, 8000);
    return () => clearInterval(interval);
  }, []);

  // Filter and search
  const filteredCameras = cameras.filter(c => {
    const matchesZone = selectedZone === 'All' || c.zone === selectedZone;
    const matchesSearch = c.name.toLowerCase().includes(searchQuery.toLowerCase()) || 
                          c.ip_address.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesZone && matchesSearch;
  });

  // Paginated chunk
  const indexOfLastItem = currentPage * itemsPerPage;
  const indexOfFirstItem = indexOfLastItem - itemsPerPage;
  const currentItems = filteredCameras.slice(indexOfFirstItem, indexOfLastItem);
  const totalPages = Math.ceil(filteredCameras.length / itemsPerPage);

  const handlePageChange = (pageNumber) => {
    if (pageNumber >= 1 && pageNumber <= totalPages) {
      setCurrentPage(pageNumber);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-semibold uppercase tracking-wider">Syncing surveillance Health Registry...</p>
        </div>
      </div>
    );
  }

  // Calculate aggregates
  const onlineCount = cameras.filter(c => c.status === 'active').length;
  const offlineCount = cameras.filter(c => c.status === 'inactive').length;
  const avgUptime = cameras.reduce((acc, c) => acc + (c.status === 'active' ? c.uptime : 0.0), 0.0) / (onlineCount || 1);

  return (
    <div className="space-y-6">
      
      {/* 1. Header & Aggregates row */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-brand-border/10 pb-4">
        <div>
          <h1 className="text-xl font-bold text-white tracking-tight">Camera Stream Health Registry</h1>
          <p className="text-xs text-slate-400 mt-0.5">Surveillance uptime metrics, pings, and operational connection loss logs</p>
        </div>
        
        <div className="flex gap-4 text-xs font-bold font-mono">
          <div className="px-4 py-2 rounded-xl bg-slate-900 border border-brand-border/10 text-center">
            <span className="text-slate-400 block text-[9px] uppercase font-sans">Streams Active</span>
            <span className="text-emerald-400 text-lg font-extrabold mt-0.5 block">{onlineCount} nodes</span>
          </div>
          <div className="px-4 py-2 rounded-xl bg-slate-900 border border-brand-border/10 text-center">
            <span className="text-slate-400 block text-[9px] uppercase font-sans">Streams Offline</span>
            <span className="text-rose-400 text-lg font-extrabold mt-0.5 block">{offlineCount} nodes</span>
          </div>
          <div className="px-4 py-2 rounded-xl bg-slate-900 border border-brand-border/10 text-center">
            <span className="text-slate-400 block text-[9px] uppercase font-sans">Average Uptime</span>
            <span className="text-indigo-400 text-lg font-extrabold mt-0.5 block">{avgUptime.toFixed(2)}%</span>
          </div>
        </div>
      </div>

      {/* 2. Controls Grid: search & filter */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        
        {/* Search */}
        <div className="relative md:col-span-1">
          <span className="absolute inset-y-0 left-0 pl-3.5 flex items-center text-slate-500 pointer-events-none">
            <Search size={14} />
          </span>
          <input
            type="text"
            placeholder="Search by node name or IP..."
            value={searchQuery}
            onChange={(e) => { setSearchQuery(e.target.value); setCurrentPage(1); }}
            className="w-full pl-10 pr-4 py-2 rounded-xl bg-slate-900 border border-brand-border/10 text-xs font-semibold text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500/50"
          />
        </div>

        {/* Zone Filters */}
        <div className="flex gap-1.5 md:col-span-2 overflow-x-auto pb-1">
          {zones.map((zone) => (
            <button
              key={zone}
              onClick={() => { setSelectedZone(zone); setCurrentPage(1); }}
              className={`
                px-3.5 py-2 rounded-xl text-xs font-semibold border transition-all shrink-0
                ${selectedZone === zone 
                  ? 'bg-indigo-600 border-indigo-500 text-white shadow shadow-indigo-600/30' 
                  : 'bg-slate-900 border-brand-border/10 text-slate-400 hover:text-slate-200'}
              `}
            >
              {zone}
            </button>
          ))}
        </div>

      </div>

      {/* 3. Node list Table */}
      <div className="glass-panel rounded-2xl overflow-hidden border border-white/5">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-semibold border-collapse">
            <thead>
              <tr className="border-b border-brand-border/10 text-slate-400 font-bold uppercase tracking-wider py-4 px-6 bg-slate-950/35">
                <th className="py-3 px-6"> Survelliance Node</th>
                <th>Zone profile</th>
                <th>IP / Stream URL</th>
                <th>Latency (Ping)</th>
                <th>Uptime ratio</th>
                <th>Health status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-brand-border/5">
              {currentItems.map((cam, idx) => {
                // Simulate latency: online cameras have fluctuating pings 8-25ms. offline has 999ms
                const latency = cam.status === 'active' 
                  ? `${(10 + (cam.id * 7) % 15 + Math.random() * 2).toFixed(1)} ms`
                  : '999.0 ms';
                  
                return (
                  <tr key={idx} className="hover:bg-white/[0.01] transition-colors group">
                    <td className="py-4 px-6 font-bold text-slate-200">
                      <div className="flex items-center gap-2.5">
                        <MapPin size={13} className="text-indigo-400" />
                        <div>
                          <span className="block">{cam.name}</span>
                          <span className="block text-[10px] text-slate-500 font-normal mt-0.5">{cam.location}</span>
                        </div>
                      </div>
                    </td>
                    <td className="text-slate-400">{cam.zone}</td>
                    <td>
                      <div className="font-mono text-[11px] leading-tight space-y-0.5">
                        <span className="text-slate-300 block">{cam.ip_address}</span>
                        <span className="text-slate-500 text-[9px] block truncate max-w-[200px]">{cam.stream_url}</span>
                      </div>
                    </td>
                    <td>
                      <span className={`font-mono font-bold ${cam.status === 'active' ? 'text-indigo-400' : 'text-rose-500'}`}>
                        {latency}
                      </span>
                    </td>
                    <td>
                      <div className="flex items-center gap-2">
                        <div className="w-16 h-1.5 bg-slate-900 rounded-full overflow-hidden">
                          <div 
                            className={`h-full rounded-full ${cam.status === 'active' ? 'bg-emerald-500' : 'bg-slate-700'}`} 
                            style={{ width: `${cam.uptime}%` }}
                          ></div>
                        </div>
                        <span className="font-mono text-[10px] text-slate-300">{cam.uptime}%</span>
                      </div>
                    </td>
                    <td>
                      <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold uppercase ${cam.status === 'active' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-rose-500/10 text-rose-400 border border-rose-500/20'}`}>
                        {cam.status === 'active' ? <ShieldCheck size={11} /> : <ShieldAlert size={11} />}
                        {cam.status === 'active' ? "Healthy" : "Offline"}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Pagination controls footer */}
        {totalPages > 1 && (
          <div className="px-6 py-4 border-t border-brand-border/10 bg-slate-950/20 flex items-center justify-between shrink-0">
            <span className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">
              Showing {indexOfFirstItem + 1}-{Math.min(indexOfLastItem, filteredCameras.length)} of {filteredCameras.length} Nodes
            </span>
            
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => handlePageChange(currentPage - 1)}
                disabled={currentPage === 1}
                className="p-1.5 rounded-lg bg-slate-900 border border-brand-border/10 hover:border-indigo-500/30 text-slate-400 disabled:opacity-30 disabled:hover:border-brand-border/10 hover:text-white transition-all"
              >
                <ChevronLeft size={14} />
              </button>
              
              {Array.from({ length: totalPages }, (_, i) => (
                <button
                  key={i + 1}
                  onClick={() => handlePageChange(i + 1)}
                  className={`
                    w-7 h-7 rounded-lg text-xs font-bold transition-all border
                    ${currentPage === i + 1 
                      ? 'bg-indigo-600 border-indigo-500 text-white shadow shadow-indigo-600/20' 
                      : 'bg-slate-900 border-brand-border/10 text-slate-400 hover:text-slate-200'}
                  `}
                >
                  {i + 1}
                </button>
              ))}

              <button
                onClick={() => handlePageChange(currentPage + 1)}
                disabled={currentPage === totalPages}
                className="p-1.5 rounded-lg bg-slate-900 border border-brand-border/10 hover:border-indigo-500/30 text-slate-400 disabled:opacity-30 disabled:hover:border-brand-border/10 hover:text-white transition-all"
              >
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>

    </div>
  );
};

export default CameraHealth;
