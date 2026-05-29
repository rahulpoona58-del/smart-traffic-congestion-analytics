import React, { createContext, useContext, useState, useEffect } from 'react';
import axios from 'axios';

const AuthContext = createContext(null);

// Configure backend API base URL
// Bridge to Flask port 5000 or relative paths in production
export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:5000';
axios.defaults.baseURL = API_URL;

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('traffic_jwt'));
  const [loading, setLoading] = useState(true);

  // Apply authorization headers globally on token changes
  useEffect(() => {
    if (token) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${token}`;
      localStorage.setItem('traffic_jwt', token);
      
      // Query profile state validation
      axios.get('/api/auth/me')
        .then(res => {
          setUser(res.data.user);
          setLoading(false);
        })
        .catch(err => {
          console.error("Session verification failed:", err);
          logout();
          setLoading(false);
        });
    } else {
      delete axios.defaults.headers.common['Authorization'];
      localStorage.removeItem('traffic_jwt');
      setUser(null);
      setLoading(false);
    }
  }, [token]);

  // Request credentials check
  const login = async (email, password) => {
    try {
      const res = await axios.post('/api/auth/login', { email, password });
      setToken(res.data.access_token);
      setUser(res.data.user);
      return { success: true };
    } catch (err) {
      const errMsg = err.response?.data?.msg || 'Connection to server failed';
      return { success: false, error: errMsg };
    }
  };

  const logout = () => {
    setToken(null);
    setUser(null);
    localStorage.removeItem('traffic_jwt');
  };

  const value = {
    user,
    token,
    loading,
    login,
    logout,
    isOwner: user?.role === 'owner'
  };

  return (
    <AuthContext.Provider value={value}>
      {!loading && children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be nested within an AuthProvider');
  }
  return context;
};
export default AuthContext;
