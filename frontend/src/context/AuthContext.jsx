import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const AuthContext = createContext(null);

export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:5000';
axios.defaults.baseURL = API_URL;

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('traffic_jwt'));
  const [loading, setLoading] = useState(true);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    localStorage.removeItem('traffic_jwt');
    delete axios.defaults.headers.common['Authorization'];
  }, []);

  // Global 401 interceptor to clear expired/invalid JWT sessions automatically
  useEffect(() => {
    const interceptorId = axios.interceptors.response.use(
      (response) => response,
      (error) => {
        const reqUrl = error.config?.url || '';
        if (error.response?.status === 401 && !reqUrl.includes('/api/auth/login')) {
          logout();
        }
        return Promise.reject(error);
      }
    );
    return () => axios.interceptors.response.eject(interceptorId);
  }, [logout]);

  useEffect(() => {
    if (token) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${token}`;
      localStorage.setItem('traffic_jwt', token);

      axios.get('/api/auth/me')
        .then((res) => {
          setUser(res.data.user);
          setLoading(false);
        })
        .catch(() => {
          logout();
          setLoading(false);
        });
    } else {
      delete axios.defaults.headers.common['Authorization'];
      localStorage.removeItem('traffic_jwt');
      setUser(null);
      setLoading(false);
    }
  }, [token, logout]);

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

  const value = {
    user,
    token,
    loading,
    login,
    logout,
    isOwner: user?.role === 'owner',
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
