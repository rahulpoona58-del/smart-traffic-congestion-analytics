import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import {
  Video,
  Plus,
  Edit2,
  Trash2,
  X,
  ShieldAlert,
  Activity,
  Globe
} from 'lucide-react';

const ZONES = ['Central Zone', 'North Zone', 'South Zone', 'East Zone', 'West Zone'];

const CameraManagement = () => {
  const { isOwner } = useAuth();
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editingCamera, setEditingCamera] = useState(null);
  const [name, setName] = useState('');
  const [location, setLocation] = useState('');
  const [zone, setZone] = useState('Central Zone');
  const [streamUrl, setStreamUrl] = useState('');
  const [status, setStatus] = useState('active');
  const [latitude, setLatitude] = useState('');
  const [longitude, setLongitude] = useState('');
  const [ipAddress, setIpAddress] = useState('');

  const fetchCameras = async () => {
    try {
      const res = await axios.get('/api/cameras');
      setCameras(res.data);
      setLoading(false);
    } catch (err) {
      console.error("Failed to load camera indexes:", err);
      setError('Unable to retrieve surveillance directory.');
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCameras();
  }, []);

  const openAddModal = () => {
    setEditingCamera(null);
    setName('');
    setLocation('');
    setZone('Central Zone');
    setStreamUrl('rtsp://live-feed.agency/camera');
    setStatus('active');
    setLatitude('12.9716');
    setLongitude('77.5946');
    setIpAddress('192.168.10.');
    setModalOpen(true);
  };

  const openEditModal = (cam) => {
    setEditingCamera(cam);
    setName(cam.name);
    setLocation(cam.location);
    setZone(cam.zone || 'Central Zone');
    setStreamUrl(cam.stream_url || '');
    setStatus(cam.status);
    setLatitude(cam.latitude ? cam.latitude.toString() : '');
    setLongitude(cam.longitude ? cam.longitude.toString() : '');
    setIpAddress(cam.ip_address || '');
    setModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    const payload = {
      name,
      location,
      zone,
      stream_url: streamUrl,
      status,
      latitude: latitude ? parseFloat(latitude) : null,
      longitude: longitude ? parseFloat(longitude) : null,
      ip_address: ipAddress
    };

    try {
      if (editingCamera) {
        await axios.put(`/api/cameras/${editingCamera.id}`, payload);
        setSuccess('Surveillance node updated successfully.');
      } else {
        await axios.post('/api/cameras', payload);
        setSuccess('New surveillance node registered successfully.');
      }

      setModalOpen(false);
      fetchCameras();
    } catch (err) {
      setError(err.response?.data?.msg || 'Failed to submit camera records.');
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Are you sure you want to decommission this surveillance node?")) return;

    setError('');
    setSuccess('');

    try {
      await axios.delete(`/api/cameras/${id}`);
      setSuccess('Surveillance node decommissioned.');
      fetchCameras();
    } catch (err) {
      setError('Failed to decommission selected node.');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-bold uppercase tracking-wider">Loading Directory Index...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">

      <div className="flex items-center justify-between border-b border-brand-border/10 pb-5">
        <div className="flex items-center gap-3">
          <Video className="text-indigo-400" />
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">Camera Node Registry</h1>
            <p className="text-xs text-slate-400">Configure and manage cameras across municipal intersections</p>
          </div>
        </div>

        {isOwner ? (
          <button
            onClick={openAddModal}
            className="flex items-center gap-2 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white rounded-xl px-4 py-2.5 text-xs font-bold transition-all glow-indigo hover:scale-[1.01]"
          >
            <Plus size={14} />
            Register New Node
          </button>
        ) : (
          <div className="flex items-center gap-2 px-3.5 py-2.5 rounded-xl bg-slate-900/60 border border-brand-border/10 text-slate-400 text-xs font-semibold max-w-sm">
            <ShieldAlert size={14} className="text-indigo-400 shrink-0" />
            <span>Owner privileges required for modifications</span>
          </div>
        )}
      </div>

      {success && (
        <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs font-semibold flex items-center gap-2">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
          {success}
        </div>
      )}

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold flex items-center gap-2">
          <span className="w-1.5 h-1.5 rounded-full bg-rose-500"></span>
          {error}
        </div>
      )}

      <div className="glass-panel rounded-2xl overflow-hidden border border-white/5 shadow-xl">
        <div className="overflow-x-auto">
          {cameras.length > 0 ? (
            <table className="w-full text-left text-xs font-semibold border-collapse">
              <thead>
                <tr className="bg-slate-950/60 border-b border-brand-border/10 text-slate-400 font-bold uppercase tracking-wider">
                  <th className="p-4">Surveillance node</th>
                  <th className="p-4">Intersection Location</th>
                  <th className="p-4">Zone</th>
                  <th className="p-4">Network IP Mapping</th>
                  <th className="p-4">Map Coordinates</th>
                  <th className="p-4">Operating status</th>
                  {isOwner && <th className="p-4 text-right">Administrative</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-brand-border/5">
                {cameras.map((c) => (
                  <tr key={c.id} className="hover:bg-white/[0.01] transition-colors">
                    <td className="p-4 font-bold text-slate-200">
                      <div className="flex items-center gap-2.5">
                        <span className="p-2 rounded-lg bg-slate-900 border border-brand-border/10 text-indigo-400">
                          <Video size={14} />
                        </span>
                        <div>
                          <span className="block">{c.name}</span>
                          <span className="block text-[10px] text-slate-400 font-mono mt-0.5 truncate max-w-[200px]">{c.stream_url}</span>
                        </div>
                      </div>
                    </td>
                    <td className="p-4 text-slate-400">{c.location}</td>
                    <td className="p-4 text-slate-400">{c.zone}</td>
                    <td className="p-4 text-slate-400 font-mono">
                      <div className="flex items-center gap-1.5">
                        <Activity size={12} className="text-slate-500" />
                        {c.ip_address || 'Not mapped'}
                      </div>
                    </td>
                    <td className="p-4 text-slate-400 font-mono">
                      <div className="flex items-center gap-1.5">
                        <Globe size={12} className="text-slate-500" />
                        {c.latitude ? `${c.latitude.toFixed(4)}, ${c.longitude.toFixed(4)}` : 'N/A'}
                      </div>
                    </td>
                    <td className="p-4">
                      <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold capitalize ${c.status === 'active' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-slate-800 text-slate-400 border border-slate-700'}`}>
                        <span className={`w-1.5 h-1.5 rounded-full ${c.status === 'active' ? 'bg-emerald-400' : 'bg-slate-500'}`}></span>
                        {c.status}
                      </span>
                    </td>

                    {isOwner && (
                      <td className="p-4 text-right space-x-1 shrink-0">
                        <button
                          onClick={() => openEditModal(c)}
                          className="p-2 bg-slate-900 hover:bg-white/5 border border-brand-border/10 hover:border-indigo-500/30 text-indigo-400 rounded-lg transition-all"
                          title="Edit Node details"
                        >
                          <Edit2 size={12} />
                        </button>
                        <button
                          onClick={() => handleDelete(c.id)}
                          className="p-2 bg-slate-900 hover:bg-rose-500/10 border border-brand-border/10 hover:border-rose-500/30 text-rose-400 rounded-lg transition-all"
                          title="Decommission Node"
                        >
                          <Trash2 size={12} />
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="p-10 text-center text-xs text-slate-500">
              No surveillance nodes registered in database.
            </div>
          )}
        </div>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-brand-bg/85 backdrop-blur-sm">
          <div className="w-full max-w-lg glass-panel rounded-2xl p-6 shadow-2xl relative border border-white/5">

            <button
              onClick={() => setModalOpen(false)}
              className="absolute top-5 right-5 p-1 rounded-md text-slate-400 hover:bg-slate-800"
            >
              <X size={16} />
            </button>

            <h3 className="text-md font-bold text-white mb-4">
              {editingCamera ? `Modify Node: ${editingCamera.name}` : 'Register New Surveillance Node'}
            </h3>

            <form onSubmit={handleSubmit} className="space-y-4 font-semibold text-xs text-slate-300">

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block mb-1.5">Junction Node Name</label>
                  <input
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. Silk Board Junction"
                    className="w-full bg-[#0E1428] border border-brand-border/10 rounded-xl py-2 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50"
                    required
                  />
                </div>
                <div>
                  <label className="block mb-1.5">Location profile</label>
                  <input
                    type="text"
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="e.g. IT Corridor Link"
                    className="w-full bg-[#0E1428] border border-brand-border/10 rounded-xl py-2 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50"
                    required
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block mb-1.5">City Zone</label>
                  <select
                    value={zone}
                    onChange={(e) => setZone(e.target.value)}
                    className="w-full bg-[#0E1428] border border-brand-border/10 rounded-xl py-2.5 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50"
                  >
                    {ZONES.map((z) => (
                      <option key={z} value={z}>{z}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block mb-1.5">Operating status</label>
                  <select
                    value={status}
                    onChange={(e) => setStatus(e.target.value)}
                    className="w-full bg-[#0E1428] border border-brand-border/10 rounded-xl py-2.5 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50"
                  >
                    <option value="active">Active</option>
                    <option value="inactive">Inactive</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block mb-1.5">Surveillance Feed Link (RTSP/Mock)</label>
                <input
                  type="text"
                  value={streamUrl}
                  onChange={(e) => setStreamUrl(e.target.value)}
                  placeholder="rtsp://device-feed.traffic/cam-01"
                  className="w-full bg-[#0E1428] border border-brand-border/10 rounded-xl py-2 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50 font-mono"
                />
              </div>

              <div>
                <label className="block mb-1.5">Network IP mapping</label>
                <input
                  type="text"
                  value={ipAddress}
                  onChange={(e) => setIpAddress(e.target.value)}
                  placeholder="192.168.10.10"
                  className="w-full bg-[#0E1428] border border-brand-border/10 rounded-xl py-2 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50 font-mono"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block mb-1.5">Latitude coordinate</label>
                  <input
                    type="number"
                    step="0.000001"
                    value={latitude}
                    onChange={(e) => setLatitude(e.target.value)}
                    placeholder="12.9716"
                    className="w-full bg-[#0E1428] border border-brand-border/10 rounded-xl py-2 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50 font-mono"
                  />
                </div>
                <div>
                  <label className="block mb-1.5">Longitude coordinate</label>
                  <input
                    type="number"
                    step="0.000001"
                    value={longitude}
                    onChange={(e) => setLongitude(e.target.value)}
                    placeholder="77.5946"
                    className="w-full bg-[#0E1428] border border-brand-border/10 rounded-xl py-2 px-3 text-slate-200 focus:outline-none focus:border-indigo-500/50 font-mono"
                  />
                </div>
              </div>

              <div className="flex gap-3.5 pt-4">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="flex-1 bg-slate-900 border border-brand-border/10 text-slate-300 rounded-xl py-2.5 text-xs font-bold hover:bg-white/5 transition-all"
                >
                  Cancel changes
                </button>
                <button
                  type="submit"
                  className="flex-1 bg-gradient-to-r from-indigo-600 to-purple-600 text-white rounded-xl py-2.5 text-xs font-bold hover:from-indigo-500 hover:to-purple-500 transition-all shadow shadow-indigo-600/20"
                >
                  Save settings
                </button>
              </div>

            </form>

          </div>
        </div>
      )}

    </div>
  );
};

export default CameraManagement;
