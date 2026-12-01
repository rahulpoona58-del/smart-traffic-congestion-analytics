import React, { useState, useEffect, useRef } from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import Login from './pages/Login';
import Overview from './pages/Overview';
import SurveillanceMap from './pages/SurveillanceMap';
import CameraHealth from './pages/CameraHealth';
import LiveAnalytics from './pages/LiveAnalytics';
import CameraManagement from './pages/CameraManagement';
import Predictions from './pages/Predictions';
import Reports from './pages/Reports';
import Settings from './pages/Settings';
import IncidentCommand from './pages/IncidentCommand';
import axiosReal from 'axios';

// Icon library imports from Lucide
import { 
  LayoutDashboard, 
  Tv2, 
  Video, 
  TrendingUp, 
  FilePieChart, 
  Settings2, 
  LogOut,
  Menu,
  X,
  User,
  ShieldAlert,
  Navigation,
  Activity,
  MessageSquare,
  Send,
  Sparkles
} from 'lucide-react';

const DashboardContent = () => {
  const { user, logout, isOwner } = useAuth();
  const [activeTab, setActiveTab] = useState('overview');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [selectedCameraId, setSelectedCameraId] = useState(null);
  
  // AI assistant drawer state
  const [chatOpen, setChatOpen] = useState(false);
  const [messages, setMessages] = useState([
    { role: 'assistant', text: "Hello! I am your conversational **TRAFFIC.AI Command Assistant**. I have live access to the PostgreSQL database. Ask me about bottlenecks, active alerts, average flow speed, or online cameras!" }
  ]);
  const [inputMessage, setInputMessage] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef(null);

  // Auto-scroll chat history
  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, chatOpen]);

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!inputMessage.trim() || chatLoading) return;

    const userText = inputMessage;
    setInputMessage('');
    setMessages(prev => [...prev, { role: 'user', text: userText }]);
    setChatLoading(true);

    try {
      const res = await axiosReal.post('/api/assistant/chat', { message: userText });
      setMessages(prev => [...prev, { role: 'assistant', text: res.data.response }]);
    } catch (err) {
      setMessages(prev => [...prev, { role: 'assistant', text: "I encountered an error connecting to the AI traffic analytics pool." }]);
    } finally {
      setChatLoading(false);
    }
  };

  // Render the current tab page dynamically
  const renderActivePage = () => {
    switch (activeTab) {
      case 'overview': return <Overview setActiveTab={setActiveTab} setSelectedCameraId={setSelectedCameraId} />;
      case 'map': return <SurveillanceMap setActiveTab={setActiveTab} setSelectedCameraId={setSelectedCameraId} />;
      case 'health': return <CameraHealth />;
      case 'live': return <LiveAnalytics selectedCameraId={selectedCameraId} setSelectedCameraId={setSelectedCameraId} />;
      case 'incidents': return <IncidentCommand />;
      case 'cameras': return <CameraManagement />;
      case 'predictions': return <Predictions />;
      case 'reports': return <Reports />;
      case 'settings': return <Settings />;
      default: return <Overview setActiveTab={setActiveTab} setSelectedCameraId={setSelectedCameraId} />;
    }
  };

  // Restrict core database edits to OWNER account
  const navItems = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'map', label: 'Surveillance Map', icon: Navigation },
    { id: 'health', label: 'Stream Node Health', icon: Activity },
    { id: 'live', label: 'Live Analytics', icon: Tv2 },
    { id: 'incidents', label: 'Incident Command', icon: ShieldAlert },
    ...(isOwner ? [
      { id: 'cameras', label: 'Cameras', icon: Video },
      { id: 'predictions', label: 'LSTM Predictions', icon: TrendingUp },
      { id: 'reports', label: 'PDF Reports', icon: FilePieChart },
      { id: 'settings', label: 'System Settings', icon: Settings2 }
    ] : [])
  ];

  return (
    <div className="flex h-screen bg-[#0A0F1D] overflow-hidden text-slate-100 font-sans relative">
      
      {/* 1. Mobile Sidebar Overlay */}
      {sidebarOpen && (
        <div 
          className="fixed inset-0 z-40 bg-brand-bg/80 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* 2. Sidebar Navigation */}
      <aside className={`
        fixed inset-y-0 left-0 z-50 flex flex-col w-64 glass-panel border-r border-brand-border/10 transition-transform duration-300 lg:translate-x-0 lg:static lg:z-auto
        ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}
      `}>
        
        {/* Brand Logo Header */}
        <div className="flex items-center justify-between h-20 px-6 border-b border-brand-border/10">
          <div className="flex items-center gap-2">
            <span className="p-2 text-white bg-indigo-600 rounded-lg glow-indigo">
              <ShieldAlert size={20} />
            </span>
            <div>
              <h1 className="text-md font-bold tracking-tight text-white leading-none">TRAFFIC.AI</h1>
              <span className="text-[10px] text-slate-400 font-medium">ENTERPRISE EDITION</span>
            </div>
          </div>
          <button 
            className="p-1 rounded-md hover:bg-slate-800 lg:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={18} />
          </button>
        </div>

        {/* Navigation list */}
        <nav className="flex-1 px-4 py-6 space-y-1.5 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setActiveTab(item.id);
                  setSidebarOpen(false);
                }}
                className={`
                  flex items-center w-full gap-3.5 px-4 py-3 rounded-xl text-sm font-medium transition-all duration-200
                  ${active 
                    ? 'bg-gradient-to-r from-indigo-600/90 to-purple-600/90 text-white shadow-lg shadow-indigo-600/20' 
                    : 'text-slate-400 hover:bg-white/5 hover:text-slate-100'}
                `}
              >
                <Icon size={18} className={active ? "text-white" : "text-slate-400 group-hover:text-slate-100"} />
                {item.label}
              </button>
            );
          })}
        </nav>

        {/* User Card & Logout Button */}
        <div className="p-4 border-t border-brand-border/10 bg-white/[0.01]">
          <div className="flex items-center gap-3 px-2 py-3 rounded-xl">
            <div className="flex items-center justify-center w-10 h-10 rounded-full bg-slate-800 text-slate-200 border border-slate-700">
              <User size={18} />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold text-slate-200 truncate">{user?.name}</p>
              <p className="text-[10px] font-medium text-slate-400 truncate capitalize">{user?.role} Portal</p>
            </div>
          </div>
          <button
            onClick={logout}
            className="flex items-center justify-center w-full gap-2 px-4 py-2.5 mt-3 text-xs font-semibold text-rose-400 hover:text-white hover:bg-rose-500/10 rounded-xl transition-all duration-200"
          >
            <LogOut size={14} />
            Log Out Session
          </button>
        </div>
      </aside>

      {/* 3. Main Workspace Container */}
      <div className="flex flex-col flex-1 min-w-0 overflow-hidden">
        
        {/* Dynamic Header Navbar */}
        <header className="flex items-center justify-between h-20 px-6 lg:px-8 border-b border-brand-border/10 glass-panel">
          <div className="flex items-center gap-4">
            <button 
              onClick={() => setSidebarOpen(true)}
              className="p-2 rounded-lg text-slate-400 hover:bg-white/5 lg:hidden"
            >
              <Menu size={20} />
            </button>
            <div className="hidden sm:block">
              <h2 className="text-lg font-bold tracking-tight text-white capitalize">{activeTab} Workstation</h2>
              <p className="text-xs text-slate-400">Intelligent system telemetry in real-time</p>
            </div>
          </div>

          <div className="flex items-center gap-6">
            <div className="hidden md:flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 font-medium text-xs">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-ping"></span>
              Live Grid Feed Active
            </div>
            
            {/* Display profile indicator badge */}
            <div className="flex items-center gap-2.5">
              <div className="text-right">
                <span className="block text-xs font-medium text-slate-300">Welcome, {user?.name.split(' ')[0]}</span>
                <span className="block text-[9px] text-indigo-400 font-semibold tracking-wider uppercase">{user?.role}</span>
              </div>
            </div>
          </div>
        </header>

        {/* Active sub-page content body */}
        <main className="flex-1 overflow-y-auto bg-[#070B16] p-6 lg:p-8">
          <PageErrorBoundary resetKey={activeTab}>
            {renderActivePage()}
          </PageErrorBoundary>
        </main>
      </div>

      {/* 4. Floating AI chat bubble */}
      <button 
        onClick={() => setChatOpen(true)}
        className="fixed bottom-6 right-6 z-40 p-4 bg-indigo-600 hover:bg-indigo-500 rounded-full text-white shadow-lg shadow-indigo-600/30 hover:scale-105 transition-all glow-indigo"
      >
        <MessageSquare size={20} />
      </button>

      {/* 5. AI Assistant Side Drawer */}
      {chatOpen && (
        <>
          <div 
            className="fixed inset-0 z-40 bg-black/45 backdrop-blur-xs"
            onClick={() => setChatOpen(false)}
          />
          <aside className="fixed inset-y-0 right-0 z-50 flex flex-col w-96 bg-[#0E1528] border-l border-brand-border/10 shadow-2xl animate-slide-in">
            
            {/* Chat Header */}
            <div className="flex items-center justify-between h-20 px-6 border-b border-brand-border/10 bg-slate-950/40">
              <div className="flex items-center gap-2">
                <span className="p-2 text-indigo-400 bg-indigo-500/10 rounded-lg">
                  <Sparkles size={16} />
                </span>
                <div>
                  <h3 className="text-sm font-bold text-white leading-none">AI Command Assistant</h3>
                  <span className="text-[10px] text-slate-400">SQL Data-Agent Online</span>
                </div>
              </div>
              
              <button 
                onClick={() => setChatOpen(false)}
                className="p-1.5 rounded-lg bg-slate-900 border border-brand-border/10 text-slate-400 hover:text-white"
              >
                <X size={16} />
              </button>
            </div>

            {/* Messages Stream */}
            <div className="flex-1 p-6 overflow-y-auto space-y-4 text-xs font-semibold scrollbar-thin">
              {messages.map((m, idx) => (
                <div 
                  key={idx} 
                  className={`flex flex-col max-w-[85%] ${m.role === 'user' ? 'ml-auto items-end' : 'mr-auto items-start'}`}
                >
                  <span className="text-[9px] text-slate-500 uppercase tracking-wider mb-1 block">
                    {m.role === 'user' ? user?.name.split(' ')[0] : 'Traffic Agent'}
                  </span>
                  
                  <div className={`p-3.5 rounded-2xl border leading-relaxed whitespace-pre-line ${m.role === 'user' ? 'bg-indigo-600 border-indigo-500 text-white rounded-tr-none' : 'bg-slate-900 border-brand-border/10 text-slate-200 rounded-tl-none'}`}>
                    {m.text}
                  </div>
                </div>
              ))}
              
              {chatLoading && (
                <div className="flex flex-col items-start mr-auto max-w-[85%]">
                  <span className="text-[9px] text-slate-500 uppercase tracking-wider mb-1 block">Traffic Agent</span>
                  <div className="p-3.5 rounded-2xl border bg-slate-900 border-brand-border/10 text-slate-400 rounded-tl-none flex items-center gap-2">
                    <div className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce"></div>
                    <div className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce [animation-delay:0.2s]"></div>
                    <div className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-bounce [animation-delay:0.4s]"></div>
                  </div>
                </div>
              )}
              
              <div ref={chatEndRef} />
            </div>

            {/* Input Form Footer */}
            <form 
              onSubmit={handleSendMessage}
              className="p-4 border-t border-brand-border/10 bg-slate-950/20 flex gap-2"
            >
              <input
                type="text"
                placeholder="Ask about alerts, bottlenecks, flow speed..."
                value={inputMessage}
                onChange={(e) => setInputMessage(e.target.value)}
                className="flex-1 px-4 py-2.5 rounded-xl bg-slate-900 border border-brand-border/10 text-xs font-semibold text-white placeholder-slate-500 focus:outline-none focus:border-indigo-500/50"
              />
              <button 
                type="submit"
                disabled={chatLoading}
                className="p-2.5 bg-indigo-600 hover:bg-indigo-500 rounded-xl text-white shadow shadow-indigo-600/20 disabled:opacity-40"
              >
                <Send size={15} />
              </button>
            </form>

          </aside>
        </>
      )}

    </div>
  );
};

class PageErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: '' };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || 'Unexpected rendering error' };
  }

  componentDidUpdate(prevProps) {
    if (prevProps.resetKey !== this.props.resetKey && this.state.hasError) {
      this.setState({ hasError: false, message: '' });
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="glass-panel p-8 rounded-2xl border border-rose-500/20 text-center max-w-lg mx-auto mt-12">
          <h3 className="text-sm font-bold text-rose-400 uppercase tracking-wider">View Error</h3>
          <p className="text-xs text-slate-400 mt-2">{this.state.message}</p>
          <button
            onClick={() => this.setState({ hasError: false, message: '' })}
            className="mt-4 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold"
          >
            Retry View
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

const App = () => {
  return (
    <AuthProvider>
      <div className="min-h-screen">
        <AuthWrapper />
      </div>
    </AuthProvider>
  );
};

const AuthWrapper = () => {
  const { user } = useAuth();

  useEffect(() => {
    if (user) {
      if (window.location.pathname !== '/dashboard') {
        window.history.pushState({}, '', '/dashboard');
      }
    } else {
      if (window.location.pathname !== '/') {
        window.history.pushState({}, '', '/');
      }
    }
  }, [user]);
  
  if (!user) {
    return <Login />;
  }
  
  return <DashboardContent />;
};

export default App;
