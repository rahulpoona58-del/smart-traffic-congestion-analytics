import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  FilePieChart, 
  Download, 
  Calendar, 
  Plus, 
  CheckCircle, 
  AlertTriangle,
  RefreshCw,
  Clock
} from 'lucide-react';

const Reports = () => {
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [reportType, setReportType] = useState('daily');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const fetchReports = async () => {
    try {
      const res = await axios.get('/api/reports');
      setReports(res.data);
      setLoading(false);
    } catch (err) {
      console.error("Failed to load historical reports:", err);
      setError('Unable to fetch audit report registries.');
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports();
  }, []);

  const handleGenerateReport = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    setGenerating(true);

    try {
      await axios.post('/api/reports/generate', { type: reportType });
      setSuccess(`${reportType.toUpperCase()} traffic performance audit PDF compiled successfully.`);
      setGenerating(false);
      fetchReports(); // Reload lists
    } catch (err) {
      console.error("Report compilation failed:", err);
      setError(err.response?.data?.msg || 'Failed to generate PDF report document.');
      setGenerating(false);
    }
  };

  const handleDownload = (reportId, filename) => {
    // Direct link to backend file download endpoint
    const downloadUrl = `${axios.defaults.baseURL}/api/reports/download/${reportId}`;
    
    // Authenticate download request via iframe / window open or download link
    // Standard secure way: fetch with auth header, create blob, and download in JS!
    // This handles JWT authentication flawlessly!
    axios({
      url: `/api/reports/download/${reportId}`,
      method: 'GET',
      responseType: 'blob', // Important
    }).then((response) => {
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename || `traffic_report_${reportId}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.parentNode.removeChild(link);
    }).catch(err => {
      console.error("PDF download fetch error:", err);
      setError('Download failed. Physical report might be cleared from disk.');
    });
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-[60vh]">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-500/20 border-t-indigo-500 rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-xs text-slate-400 font-bold uppercase tracking-wider">Syncing Audit ledgers...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      
      {/* Header bar */}
      <div className="flex items-center justify-between border-b border-brand-border/10 pb-5">
        <div className="flex items-center gap-3">
          <FilePieChart className="text-indigo-400" />
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">Analytical Audits & PDF Reports</h1>
            <p className="text-xs text-slate-400">Export high-fidelity PDF documentation of city traffic performance and bottlenecks</p>
          </div>
        </div>

        <button 
          onClick={fetchReports}
          className="p-2.5 bg-slate-900 border border-brand-border/10 hover:border-indigo-500/30 text-slate-300 rounded-xl hover:text-white transition-all"
        >
          <RefreshCw size={14} />
        </button>
      </div>

      {/* Dynamic banners */}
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

      {/* Main Grid: Create Report on Left, List on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Left Column: Generator Form (1/3 width) */}
        <div className="glass-panel p-6 rounded-2xl border border-white/5 shadow-xl flex flex-col justify-between min-h-[300px]">
          <div>
            <h2 className="text-md font-bold text-white leading-none mb-1">Generate PDF Audit</h2>
            <span className="text-xs text-slate-400 mb-5 block">Select performance scope window</span>

            <form onSubmit={handleGenerateReport} className="space-y-4 font-semibold text-xs text-slate-300">
              <div>
                <label className="block mb-1.5">Reporting Time Scope</label>
                <div className="grid grid-cols-3 gap-2">
                  {['daily', 'weekly', 'monthly'].map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setReportType(t)}
                      className={`
                        py-2 rounded-xl border capitalize text-center transition-all duration-200
                        ${reportType === t 
                          ? 'bg-indigo-600/90 border-indigo-500 text-white shadow shadow-indigo-600/20' 
                          : 'bg-slate-900 border-brand-border/10 text-slate-400 hover:text-slate-200'}
                      `}
                    >
                      {t}
                    </button>
                  ))}
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-900/50 border border-brand-border/10 leading-relaxed text-slate-400">
                <span className="block text-slate-300 font-bold mb-1 text-[11px] uppercase tracking-wide">Included parameters</span>
                Compilation pulls camera configurations, peak hourly densities, safety incident logs, and vehicle split percentages.
              </div>

              <button
                type="submit"
                disabled={generating}
                className="w-full bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white rounded-xl py-3 text-xs font-bold tracking-wide transition-all shadow shadow-indigo-600/20 flex items-center justify-center gap-2 mt-4"
              >
                {generating ? (
                  <>
                    <span className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin"></span>
                    Compiling ReportLab PDF...
                  </>
                ) : (
                  <>
                    <Plus size={14} />
                    Compile Audit PDF
                  </>
                )}
              </button>
            </form>
          </div>
        </div>

        {/* Right Column: Historical Ledger table (2/3 width) */}
        <div className="lg:col-span-2 glass-panel p-6 rounded-2xl border border-white/5 shadow-xl flex flex-col max-h-[420px]">
          <h2 className="text-md font-bold text-white leading-none mb-1">Generated Audits Ledger</h2>
          <span className="text-xs text-slate-400 mb-5 block">History log of generated analytical files</span>
          
          <div className="flex-1 overflow-y-auto pr-1">
            {reports.length > 0 ? (
              <table className="w-full text-left text-xs font-semibold border-collapse">
                <thead>
                  <tr className="border-b border-brand-border/10 text-slate-400 font-bold uppercase tracking-wider pb-3">
                    <th className="py-2">Report Document</th>
                    <th>Interval Type</th>
                    <th>Created By</th>
                    <th className="text-right">Export</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-brand-border/5">
                  {reports.map((r) => (
                    <tr key={r.id} className="hover:bg-white/[0.01] transition-colors">
                      <td className="py-3 font-bold text-slate-200">
                        <div className="flex items-center gap-2.5">
                          <span className="p-2 rounded-lg bg-slate-900 border border-brand-border/10 text-slate-400">
                            <Calendar size={14} />
                          </span>
                          <div>
                            <span className="block">{r.title}</span>
                            <span className="block text-[9.5px] text-slate-500 font-mono mt-0.5">{r.filepath.split(/[\\/]/).pop()}</span>
                          </div>
                        </div>
                      </td>
                      <td>
                        <span className="inline-block font-extrabold uppercase text-[9px] tracking-wide bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 rounded px-2 py-0.5">
                          {r.type}
                        </span>
                      </td>
                      <td className="text-slate-400">{r.author}</td>
                      <td className="text-right">
                        <button
                          onClick={() => handleDownload(r.id, r.filepath.split(/[\\/]/).pop())}
                          className="px-3 py-1.5 bg-slate-900 border border-brand-border/10 hover:border-indigo-500/30 text-indigo-400 hover:text-white rounded-xl text-[10px] font-bold transition-all flex items-center gap-1.5 ml-auto"
                        >
                          <Download size={11} />
                          Download PDF
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="flex flex-col items-center justify-center h-full text-slate-500 text-xs py-10">
                <Clock size={28} className="text-slate-600 mb-2 opacity-50" />
                <span>Zero generated performance reports. Click left panel to compile.</span>
              </div>
            )}
          </div>
        </div>

      </div>

    </div>
  );
};

export default Reports;
