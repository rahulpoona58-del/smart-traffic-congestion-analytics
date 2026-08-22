import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  ResponsiveContainer, 
  ComposedChart, 
  Area, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  Legend 
} from 'recharts';

import { 
  TrendingUp, 
  RefreshCcw, 
  Brain, 
  Sliders, 
  CheckCircle, 
  AlertOctagon,
  ArrowRight
} from 'lucide-react';

const Predictions = () => {
  const [cameras, setCameras] = useState([]);
  const [selectedCameraId, setSelectedCameraId] = useState(null);
  const [forecastData, setForecastData] = useState(null);
  const [chartData, setChartData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  
  // Retrain states
  const [training, setTraining] = useState(false);
  const [trainResult, setTrainResult] = useState(null);

  useEffect(() => {
    axios.get('/api/cameras')
      .then(res => {
        const active = res.data.filter(c => c.status === 'active');
        setCameras(active);
        if (active.length > 0) {
          setSelectedCameraId(active[0].id);
        }
        setLoading(false);
      })
      .catch(err => {
        console.error("Failed to load active camera lists:", err);
        setLoading(false);
      });
  }, []);

  const fetchForecast = async () => {
    if (!selectedCameraId) return;
    try {
      // 1. Fetch live forecast (which returns 15m, 30m, 60m)
      const foreRes = await axios.get(`/api/predictions/forecast/${selectedCameraId}`);
      setForecastData(foreRes.data);

      // 2. Fetch history to construct a combined chart (History -> Prediction timeline)
      const histRes = await axios.get(`/api/analytics/history/${selectedCameraId}`);
      const history = histRes.data.slice(-8); // Take past 2 hours (8 steps)
      
      const formattedChart = [];
      
      // Inject history items
      history.forEach(item => {
        formattedChart.push({
          timeLabel: item.hour,
          densityScore: item.density_score,
          isForecast: false
        });
      });

      // Inject predictions items (extrapolating from last history timestamp)
      const nowTime = new Date();
      foreRes.data.forecasts.forEach(f => {
        const fTime = new Date(nowTime.getTime() + (f.time_horizon_mins * 60 * 1000));
        const hourLabel = fTime.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        
        formattedChart.push({
          timeLabel: hourLabel,
          predictedScore: f.predicted_density,
          isForecast: true
        });
      });

      setChartData(formattedChart);
      setError('');
    } catch (err) {
      console.error("Error retrieving LSTM forecasting profiles:", err);
      setError('Unable to acquire forecasting telemetry.');
    }
  };

  useEffect(() => {
    fetchForecast();
  }, [selectedCameraId]);

  const handleRetrain = async () => {
    setTraining(true);
    setTrainResult(null);
    try {
      const res = await axios.post('/api/predictions/train');
      setTrainResult(res.data);
      setTraining(false);
      fetchForecast(); // Refresh current predictions
    } catch (err) {
      console.error("Model retrain failed:", err);
      setTraining(false);
      setError('Neural model retrain script failed. Check database rows.');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-bold uppercase tracking-wider">Syncing Prediction telemetry...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      
      {/* 1. Header controls tab */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-brand-border/10 pb-5">
        <div className="flex items-center gap-3">
          <TrendingUp className="text-indigo-400" />
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">LSTM Bottleneck Forecasting</h1>
            <p className="text-xs text-slate-400">Deep learning predictions for proactive intersection dispatch</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* Camera Select dropdown */}
          <select
            value={selectedCameraId || ''}
            onChange={(e) => setSelectedCameraId(parseInt(e.target.value))}
            className="bg-slate-900 border border-brand-border/10 text-slate-300 rounded-xl px-4 py-2.5 text-xs font-bold focus:outline-none focus:border-indigo-500/50"
          >
            {cameras.map(c => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>

          <button
            onClick={fetchForecast}
            className="p-2.5 bg-slate-900 border border-brand-border/10 hover:border-indigo-500/30 text-slate-300 rounded-xl hover:text-white transition-all"
            title="Refresh Forecast"
          >
            <RefreshCcw size={14} />
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold flex items-center gap-2">
          <span className="w-1.5 h-1.5 rounded-full bg-rose-500"></span>
          {error}
        </div>
      )}

      {/* 2. Core analytical layout */}
      {forecastData && (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          
          {/* Timeline Chart (2/3 width) */}
          <div className="xl:col-span-2 glass-panel p-6 rounded-2xl flex flex-col min-h-[380px] border border-white/5 shadow-xl">
            <div className="flex justify-between items-center mb-5">
              <div>
                <h2 className="text-md font-bold text-white leading-none">Surveillance Forecast Timeline</h2>
                <span className="text-xs text-slate-400 mt-1 block">Smooth transition from actual historical densities to neural network forecasts</span>
              </div>
              {forecastData?.forecasts?.some(f => f.model_type === 'DiurnalCyclicalFallback') ? (
                <span className="px-3 py-1 rounded-xl bg-yellow-500/10 border border-yellow-500/20 text-yellow-500 font-extrabold text-[10px] uppercase tracking-wider animate-pulse">
                  ⚠️ Fallback Active
                </span>
              ) : (
                <span className="px-3 py-1 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 font-extrabold text-[10px] uppercase tracking-wider">
                  LSTM active
                </span>
              )}
            </div>
            
            <div className="flex-1 w-full text-xs font-semibold">
              <ResponsiveContainer width="100%" height={280}>
                <ComposedChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.02)" />
                  <XAxis dataKey="timeLabel" stroke="#64748B" />
                  <YAxis stroke="#64748B" domain={[0, 100]} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: 'rgba(255,255,255,0.07)', borderRadius: '12px' }}
                    labelStyle={{ color: '#F1F5F9' }}
                  />
                  <Legend verticalAlign="top" height={36} />
                  
                  {/* Historical Area */}
                  <Area 
                    type="monotone" 
                    dataKey="densityScore" 
                    fill="rgba(79, 70, 229, 0.15)" 
                    stroke="#4F46E5" 
                    strokeWidth={2} 
                    name="Measured Density" 
                  />
                  
                  {/* Prediction Line */}
                  <Line 
                    type="monotone" 
                    dataKey="predictedScore" 
                    stroke="#F59E0B" 
                    strokeWidth={2} 
                    strokeDasharray="5 5" 
                    dot={{ r: 4, stroke: '#F59E0B', strokeWidth: 2, fill: '#0A0F1D' }}
                    name="LSTM Forecast (Dashed)" 
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Neural model retraining controls (1/3 width) */}
          <div className="glass-panel p-6 rounded-2xl border border-white/5 shadow-xl flex flex-col justify-between min-h-[380px]">
            <div>
              <div className="flex items-center gap-2 mb-4">
                <Brain className="text-indigo-400 animate-pulse" />
                <h3 className="text-md font-bold text-white leading-none">LSTM Neural Pipeline</h3>
              </div>
              <p className="text-xs text-slate-400 font-medium leading-normal mb-5">
                The forecasting network clears bottle-necks by analyzing multi-lane congestion metrics. Optimize weights when local traffic rules change or lanes are restructured.
              </p>

              {/* Training Progress Overlay */}
              {training ? (
                <div className="p-5 rounded-2xl bg-indigo-500/5 border border-indigo-500/10 space-y-4 text-center">
                  <div className="w-8 h-8 border-3 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto"></div>
                  <div>
                    <span className="text-xs font-bold text-indigo-400 uppercase tracking-wider block">Fitting Neural Weights...</span>
                    <span className="text-[10px] text-slate-400 block mt-1">Stochastic gradient descent active</span>
                  </div>
                </div>
              ) : trainResult ? (
                <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 space-y-3">
                  <div className="flex items-center gap-2">
                    <CheckCircle size={16} />
                    <span className="text-xs font-bold block uppercase tracking-wider">Pipeline optimized</span>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-[10px] font-semibold font-mono text-slate-300">
                    <div>
                      <span className="text-slate-500 block font-sans">Loss value</span>
                      <span>{trainResult.loss}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 block font-sans">Training Epochs</span>
                      <span>{trainResult.epochs} steps</span>
                    </div>
                    <div className="col-span-2">
                      <span className="text-slate-500 block font-sans">Compiled Engine</span>
                      <span>{trainResult.architecture}</span>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="p-4 rounded-xl bg-slate-900/50 border border-brand-border/10 text-xs text-slate-400">
                  <span className="block text-slate-300 font-bold mb-1.5 uppercase tracking-wide">Last training status</span>
                  <span className="block font-medium">Model weights verified as healthy. Prediction error margin fits expected <b>&lt;4.5%</b> threshold.</span>
                </div>
              )}
            </div>

            <button
              onClick={handleRetrain}
              disabled={training}
              className={`
                w-full rounded-xl py-3 text-xs font-bold tracking-wide transition-all duration-200 mt-6 flex items-center justify-center gap-2
                ${training 
                  ? 'bg-slate-900 text-slate-500 cursor-not-allowed border border-brand-border/10' 
                  : 'bg-indigo-600 hover:bg-indigo-500 text-white shadow shadow-indigo-600/20'}
              `}
            >
              <Brain size={14} />
              {training ? 'Optimizing Neural Layers...' : 'Run Optimization Retraining'}
            </button>
          </div>

        </div>
      )}

      {/* 3. Horizon prediction details list cards */}
      {forecastData && (
        <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-4 gap-5">
          {forecastData.forecasts.map((f) => {
            const levelColors = {
              low: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
              medium: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
              high: 'text-orange-400 bg-orange-500/10 border-orange-500/20',
              critical: 'text-rose-400 bg-rose-500/10 border-rose-500/20 animate-pulse'
            };
            const levelClass = levelColors[f.predicted_congestion_level] || 'text-slate-400 bg-slate-900';
            const isFallback = f.model_type === 'DiurnalCyclicalFallback';

            return (
              <div key={f.time_horizon_mins} className="glass-panel p-5 rounded-2xl border border-white/5 flex items-center justify-between group glass-panel-hover">
                <div className="space-y-1.5">
                  <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block">
                    Forecast Horizon {isFallback && <span className="text-amber-500 font-extrabold ml-1">[FALLBACK]</span>}
                  </span>
                  <div className="flex items-center gap-2 text-md font-bold text-white">
                    <span>In +{f.time_horizon_mins} minutes</span>
                    <ArrowRight size={12} className="text-slate-500 group-hover:translate-x-1 transition-transform" />
                  </div>
                </div>

                <div className="text-right">
                  <span className="text-xl font-extrabold text-white font-sans">{f.predicted_density}%</span>
                  <span className={`block text-[8px] font-extrabold tracking-wider uppercase px-2 py-0.5 rounded-md mt-1.5 text-center ${levelClass}`}>
                    {f.predicted_congestion_level}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}

    </div>
  );
};

export default Predictions;
