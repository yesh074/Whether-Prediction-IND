import { useState, useEffect, useCallback } from 'react';
import { getHealth, predictWeather, trainWeatherModel } from './api';
import Sidebar from './components/Sidebar';
import Topbar from './components/Topbar';
import IndiaDashboard from './pages/IndiaDashboard';
import WeatherForecast from './pages/WeatherForecast';
import IndiaLocations from './pages/IndiaLocations';
import ModelPerformance from './pages/ModelPerformance';
import './index.css';

function getDefaultIstTargetTime() {
  const dt = new Date(Date.now() + 3600 * 1000);
  dt.setMinutes(0, 0, 0);
  const parts = new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(dt);
  const map = Object.fromEntries(parts.map((p) => [p.type, p.value]));
  return `${map.year}-${map.month}-${map.day}T${map.hour}:${map.minute}`;
}

const DEFAULT_INDIA_LOCATION = {
  location_key: 'new_delhi_28.61_77.21',
  name: 'New Delhi',
  state: 'Delhi',
  district: 'New Delhi',
  country: 'India',
  lat: 28.6139,
  lon: 77.2090,
  elevation: 216,
  display_name: 'New Delhi, Delhi, India',
};

function App() {
  const [page, setPage] = useState('dashboard');
  const [mongoStatus, setMongoStatus] = useState('checking');
  const [selectedLocation, setSelectedLocation] = useState(DEFAULT_INDIA_LOCATION);
  const [targetTime, setTargetTime] = useState(getDefaultIstTargetTime);
  const [horizon, setHorizon] = useState('24h');
  const [timeOfDay, setTimeOfDay] = useState('all');
  const [predictionData, setPredictionData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [training, setTraining] = useState(false);
  const [toast, setToast] = useState(null);

  const showToast = useCallback((msg, type = 'info') => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 4000);
  }, []);

  const checkHealth = useCallback(async () => {
    try {
      const r = await getHealth();
      setMongoStatus(r.data.mongodb === 'connected' ? 'connected' : 'disconnected');
    } catch {
      setMongoStatus('disconnected');
    }
  }, []);

  const runPrediction = useCallback(
    async (locOverride, timeOverride, horizonOverride, todOverride) => {
      const loc = locOverride || selectedLocation;
      const tTime = timeOverride !== undefined ? timeOverride : targetTime;
      const hor = horizonOverride || horizon;
      const tod = todOverride || timeOfDay;

      setLoading(true);
      try {
        const res = await predictWeather({
          place: loc?.name,
          lat: loc?.lat,
          lon: loc?.lon,
          horizon: hor,
          target_time: tTime || null,
          time_of_day: tod,
        });
        setPredictionData(res.data);
        if (res.data?.location) {
          setSelectedLocation(res.data.location);
        }
      } catch (e) {
        showToast(e.response?.data?.detail || 'Failed to predict India weather', 'error');
      } finally {
        setLoading(false);
      }
    },
    [selectedLocation, targetTime, horizon, timeOfDay, showToast]
  );

  useEffect(() => {
    checkHealth();
    const interval = setInterval(checkHealth, 30000);
    return () => clearInterval(interval);
  }, [checkHealth]);

  useEffect(() => {
    runPrediction(selectedLocation, targetTime, horizon, timeOfDay);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedLocation?.location_key, selectedLocation?.lat, selectedLocation?.lon, targetTime, horizon, timeOfDay]);

  const handleSelectLocation = (loc) => {
    setSelectedLocation(loc);
  };

  const handleTrainModel = async () => {
    setTraining(true);
    try {
      await trainWeatherModel({
        place: selectedLocation?.name,
        lat: selectedLocation?.lat,
        lon: selectedLocation?.lon,
      });
      await runPrediction();
      showToast(`Retrained ML weather model for ${selectedLocation?.name}!`, 'success');
    } catch (e) {
      showToast(e.response?.data?.detail || 'Training failed', 'error');
    } finally {
      setTraining(false);
    }
  };

  const pages = {
    dashboard: (
      <IndiaDashboard
        selectedLocation={selectedLocation}
        onSelectLocation={handleSelectLocation}
        predictionData={predictionData}
        loading={loading}
        targetTime={targetTime}
        onNavigateForecast={() => setPage('forecast')}
      />
    ),
    forecast: (
      <WeatherForecast
        selectedLocation={selectedLocation}
        onSelectLocation={handleSelectLocation}
        targetTime={targetTime}
        setTargetTime={setTargetTime}
        horizon={horizon}
        setHorizon={setHorizon}
        timeOfDay={timeOfDay}
        setTimeOfDay={setTimeOfDay}
        predictionData={predictionData}
        loading={loading}
        training={training}
        onRunPredict={() => runPrediction()}
        onTrainModel={handleTrainModel}
        showToast={showToast}
      />
    ),
    locations: (
      <IndiaLocations
        selectedLocation={selectedLocation}
        onSelectAndView={(loc) => {
          handleSelectLocation(loc);
          setPage('forecast');
        }}
        showToast={showToast}
      />
    ),
    model: (
      <ModelPerformance
        predictionData={predictionData}
        onTrainModel={handleTrainModel}
        training={training}
      />
    ),
  };

  return (
    <div className="layout">
      <Sidebar page={page} setPage={setPage} mongoStatus={mongoStatus} />
      <div className="main-content">
        <Topbar
          page={page}
          selectedLocation={selectedLocation}
          onSelectLocation={handleSelectLocation}
          targetTime={targetTime}
          setTargetTime={setTargetTime}
          onRefresh={() => {
            checkHealth();
            runPrediction();
          }}
        />
        <div className="page">{pages[page]}</div>
      </div>
      {toast && (
        <div className={`toast ${toast.type}`}>
          <span>{toast.type === 'success' ? '✓' : toast.type === 'error' ? '✕' : 'ℹ'}</span>
          {toast.msg}
        </div>
      )}
    </div>
  );
}

export default App;
