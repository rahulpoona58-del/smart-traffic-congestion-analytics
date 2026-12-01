import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { MapPin, AlertOctagon } from 'lucide-react';

const SurveillanceMap = ({ setActiveTab, setSelectedCameraId }) => {
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedZone, setSelectedZone] = useState('All');
  const [selectedCamera, setSelectedCamera] = useState(null);
  const [leafletReady, setLeafletReady] = useState(Boolean(window.L));

  const mapInstanceRef = useRef(null);
  const markersLayerRef = useRef(null);

  const zones = ['All', 'Central Zone', 'North Zone', 'South Zone', 'East Zone', 'West Zone'];

  const fetchMapData = async () => {
    try {
      const res = await axios.get('/api/cameras');
      setCameras(res.data);
      setError('');
      setLoading(false);

      setSelectedCamera((prev) => {
        if (!prev) return null;
        return res.data.find((c) => c.id === prev.id) || prev;
      });
    } catch (err) {
      console.error("Failed to load map node sets:", err);
      setError('Unable to load camera coordinates from server.');
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMapData();
    const interval = setInterval(fetchMapData, 5000);
    return () => clearInterval(interval);
  }, []);

  // Load Leaflet assets once
  useEffect(() => {
    if (window.L) {
      setLeafletReady(true);
      return;
    }

    if (!document.getElementById('leaflet-css')) {
      const link = document.createElement('link');
      link.rel = 'stylesheet';
      link.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';
      link.id = 'leaflet-css';
      document.head.appendChild(link);
    }

    let script = document.getElementById('leaflet-js');
    if (!script) {
      script = document.createElement('script');
      script.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
      script.async = true;
      script.id = 'leaflet-js';
      script.onload = () => setLeafletReady(true);
      document.body.appendChild(script);
    } else {
      script.addEventListener('load', () => setLeafletReady(true), { once: true });
    }
  }, []);

  const filteredCameras = selectedZone === 'All'
    ? cameras
    : cameras.filter((c) => c.zone === selectedZone);

  // Initialize Leaflet map once
  useEffect(() => {
    if (loading || !leafletReady || !window.L) return;
    const container = document.getElementById('map-canvas');
    if (!container || mapInstanceRef.current) return;

    const L = window.L;
    const map = L.map('map-canvas', {
      center: [12.9716, 77.5946],
      zoom: 12,
      zoomControl: false,
    });
    L.control.zoom({ position: 'topright' }).addTo(map);
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      attribution: '&copy; OpenStreetMap &copy; CARTO',
      subdomains: 'abcd',
      maxZoom: 20,
    }).addTo(map);

    markersLayerRef.current = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
      markersLayerRef.current = null;
    };
  }, [loading, leafletReady]);

  // Update only markers layer when filteredCameras changes (preserves pan/zoom)
  useEffect(() => {
    const L = window.L;
    if (!L || !markersLayerRef.current) return;

    const layer = markersLayerRef.current;
    layer.clearLayers();

    filteredCameras.forEach((cam) => {
      if (!cam.latitude || !cam.longitude) return;

      const color = cam.status === 'inactive' ? '#64748B' :
                    cam.congestion_score > 70.0 ? '#EF4444' :
                    cam.congestion_score > 35.0 ? '#F59E0B' : '#10B981';

      const marker = L.circleMarker([cam.latitude, cam.longitude], {
        radius: cam.status === 'inactive' ? 6 : 9,
        fillColor: color,
        color: '#020617',
        weight: 1.5,
        opacity: 1,
        fillOpacity: 0.85,
      });

      marker.on('click', () => setSelectedCamera(cam));
      marker.bindPopup(`
        <div style="color:#f1f5f9;background:#0f172a;border:1px solid rgba(255,255,255,0.08);border-radius:12px;padding:10px;font-family:sans-serif;min-width:170px;">
          <h3 style="margin:0 0 5px 0;font-size:13px;font-weight:bold;color:#fff;">${cam.name}</h3>
          <span style="font-size:10px;color:#94a3b8;display:block;margin-bottom:8px;">IP: ${cam.ip_address || 'N/A'}</span>
          <div style="font-size:11px;">
            Zone: <b style="color:#818cf8;">${cam.zone}</b><br/>
            Congestion: <b style="color:${color};">${cam.status === 'inactive' ? 'OFFLINE' : cam.congestion_score + '%'}</b><br/>
            Vehicles: <b>${cam.vehicle_count} units</b><br/>
            Uptime: <b style="color:#34d399;">${cam.uptime}%</b>
          </div>
        </div>
      `, { className: 'custom-leaflet-popup' });

      marker.addTo(layer);
    });
  }, [filteredCameras, leafletReady, loading]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-semibold uppercase tracking-wider">Syncing OpenStreetMap Node Coordinates...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 h-[calc(100vh-140px)] flex flex-col">

      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-brand-border/10 pb-4 shrink-0">
        <div>
          <h1 className="text-xl font-bold text-white tracking-tight">Smart City Surveillance Map</h1>
          <p className="text-xs text-slate-400 mt-0.5">Geolocated surveillance cameras with live congestion tracking</p>
        </div>

        <div className="flex flex-wrap gap-2">
          {zones.map((zone) => (
            <button
              key={zone}
              onClick={() => setSelectedZone(zone)}
              className={`
                px-3 py-1.5 rounded-xl text-xs font-semibold border transition-all duration-200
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

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold flex items-center gap-2 shrink-0">
          <AlertOctagon size={16} />
          {error}
        </div>
      )}

      <div className="flex-1 flex flex-col lg:flex-row gap-6 min-h-[380px] overflow-hidden">

        <div className="flex-1 rounded-2xl overflow-hidden border border-brand-border/15 relative bg-[#090D1A] h-full">
          <div id="map-canvas" className="w-full h-full z-10"></div>

          <div className="absolute bottom-5 left-5 p-4 rounded-xl bg-slate-950/90 border border-brand-border/10 backdrop-blur z-20 text-[10px] font-bold space-y-2.5 max-w-[200px]">
            <span className="text-slate-400 block uppercase tracking-wider text-[9px] mb-1">Congestion Legend</span>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span>
              <span className="text-slate-300">Low Congestion (0-35%)</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-amber-500"></span>
              <span className="text-slate-300">Medium Congestion (35-70%)</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-500 animate-pulse"></span>
              <span className="text-slate-300">High Congestion (70%+)</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-slate-500"></span>
              <span className="text-slate-300">Junction Offline/Maintenance</span>
            </div>
          </div>
        </div>

        <div className="w-full lg:w-[360px] glass-panel rounded-2xl border border-white/5 p-6 flex flex-col justify-between shrink-0 h-full overflow-y-auto">
          {selectedCamera ? (
            <div className="space-y-6 flex flex-col justify-between h-full">
              <div className="space-y-5">
                <div className="border-b border-brand-border/10 pb-4">
                  <div className="flex items-center justify-between mb-2">
                    <span className={`px-2 py-0.5 rounded text-[8px] font-extrabold uppercase ${selectedCamera.status === 'active' ? 'bg-emerald-500/10 text-emerald-400' : 'bg-slate-500/10 text-slate-400'}`}>
                      {selectedCamera.status === 'active' ? '● Online' : '○ Offline'}
                    </span>
                    <span className="text-[10px] text-slate-400 font-semibold font-mono">{selectedCamera.ip_address}</span>
                  </div>
                  <h2 className="text-md font-bold text-white leading-snug">{selectedCamera.name}</h2>
                  <span className="text-[10px] text-slate-500 font-bold block mt-1">Zone: {selectedCamera.zone}</span>
                </div>

                <div className="space-y-3">
                  <span className="text-[10px] font-extrabold text-slate-400 uppercase tracking-widest block">Camera Analytics</span>
                  <div className="p-3.5 rounded-xl bg-slate-950/50 border border-brand-border/5 space-y-2">
                    <div className="flex justify-between text-xs text-slate-300 font-semibold">
                      <span>Congestion Load:</span>
                      <span className="font-extrabold text-white">{selectedCamera.congestion_score}%</span>
                    </div>
                    <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${selectedCamera.congestion_score > 70.0 ? 'bg-rose-500' : selectedCamera.congestion_score > 35.0 ? 'bg-amber-500' : 'bg-emerald-500'}`}
                        style={{ width: `${selectedCamera.congestion_score}%` }}
                      />
                    </div>
                    <div className="flex justify-between text-xs text-slate-300 font-semibold mt-3">
                      <span>Vehicles Logged:</span>
                      <span className="font-extrabold text-white">{selectedCamera.vehicle_count} units</span>
                    </div>
                  </div>
                </div>

                <div className="space-y-3">
                  <span className="text-[10px] font-extrabold text-slate-400 uppercase tracking-widest block">Camera Health</span>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div className="p-3 rounded-xl bg-slate-950/50 border border-brand-border/5">
                      <span className="text-slate-500 block text-[9px] font-bold uppercase tracking-wider">Uptime</span>
                      <span className="font-black text-emerald-400 block mt-0.5">{selectedCamera.uptime}%</span>
                    </div>
                    <div className="p-3 rounded-xl bg-slate-950/50 border border-brand-border/5">
                      <span className="text-slate-500 block text-[9px] font-bold uppercase tracking-wider">Node Status</span>
                      <span className="font-black text-slate-300 block mt-0.5 capitalize">{selectedCamera.health_status}</span>
                    </div>
                  </div>
                </div>

                <div className="space-y-3">
                  <span className="text-[10px] font-extrabold text-slate-400 uppercase tracking-widest block">Latest Sync</span>
                  <div className="p-3.5 rounded-xl bg-slate-950/50 border border-brand-border/5 space-y-2 text-xs">
                    <div className="flex justify-between text-slate-300 font-semibold">
                      <span>Est. Flow Speed:</span>
                      <span className="font-extrabold text-white">
                        {selectedCamera.status === 'active'
                          ? `${Math.max(8.0, Math.round(60.0 - selectedCamera.congestion_score * 0.5))} km/h`
                          : '0 km/h'}
                      </span>
                    </div>
                    <div className="flex justify-between text-slate-300 font-semibold">
                      <span>Last Record:</span>
                      <span className="text-slate-400 font-mono text-[10px]">
                        {selectedCamera.last_activity
                          ? new Date(selectedCamera.last_activity).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
                          : 'No activity'}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              <button
                onClick={() => {
                  if (setSelectedCameraId) setSelectedCameraId(selectedCamera.id);
                  if (setActiveTab) setActiveTab('live');
                }}
                disabled={selectedCamera.status !== 'active'}
                className="w-full bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-800 disabled:text-slate-500 text-white rounded-xl py-3 text-xs font-bold transition-all shadow shadow-indigo-600/20 mt-6"
              >
                Go to Live Stream Workstation
              </button>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center h-full text-center py-10 opacity-70">
              <MapPin size={32} className="text-slate-500 mb-3 animate-pulse" />
              <h3 className="text-xs font-bold text-white uppercase tracking-wider">Node Inspector</h3>
              <p className="text-[11px] text-slate-400 mt-1 max-w-[200px] leading-normal font-semibold">
                Click any camera marker on the map to display live statistics, health metrics, and vehicle flow telemetry.
              </p>
            </div>
          )}
        </div>
      </div>

      <style>{`
        .custom-leaflet-popup .leaflet-popup-content-wrapper {
          background: #0f172a !important;
          border: 1px solid rgba(255,255,255,0.08) !important;
          border-radius: 12px !important;
          padding: 0 !important;
        }
        .custom-leaflet-popup .leaflet-popup-tip {
          background: #0f172a !important;
          border: 1px solid rgba(255,255,255,0.08) !important;
        }
        .custom-leaflet-popup .leaflet-popup-content {
          margin: 0 !important;
        }
      `}</style>
    </div>
  );
};

export default SurveillanceMap;
