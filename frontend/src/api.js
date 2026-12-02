import axios from 'axios';

const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const api = axios.create({ baseURL: BASE, timeout: 120000 });

// Health
export const getHealth = () => api.get('/api/health');

// India Locations & Presets
export const searchIndiaLocations = (q = '', limit = 12) =>
  api.get('/api/weather/locations', { params: { q, limit } });

export const getIndiaPresets = () => api.get('/api/weather/presets');

export const getSearchHistory = (limit = 15) =>
  api.get('/api/weather/history', { params: { limit } });

export const compareIndiaCities = () => api.get('/api/weather/compare');

// Live Weather & ML Prediction
export const getCurrentWeather = ({ place, lat, lon }) =>
  api.get('/api/weather/current', { params: { place, lat, lon } });

export const trainWeatherModel = ({ place, lat, lon }) =>
  api.post('/api/weather/train', { place, lat, lon });

export const predictWeather = ({
  place,
  lat,
  lon,
  horizon = '24h',
  target_time = null,
  time_of_day = 'all',
}) =>
  api.post('/api/weather/predict', {
    place,
    lat,
    lon,
    horizon,
    target_time,
    time_of_day,
  });

export const getWeatherMetrics = (location_key) =>
  api.get('/api/weather/metrics', { params: { location_key } });
