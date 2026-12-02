import { useState, useEffect } from 'react';
import { Clock, RefreshCw } from 'lucide-react';
import LocationSearchInput from './LocationSearchInput';

const PAGE_TITLES = {
  dashboard: {
    title: 'India Weather Dashboard',
    desc: 'Live Indian weather & ML forecast by place, location, and time (IST)',
  },
  forecast: {
    title: 'Place, Location & Time Forecast',
    desc: 'Predict weather anywhere in India for any date, hour, or time of day',
  },
  locations: {
    title: 'India Locations & Regions',
    desc: 'Search Indian cities, districts, states, and compare regional weather',
  },
  model: {
    title: 'ML Model Performance',
    desc: 'Random Forest evaluation metrics (MAE, RMSE, R²) for India weather',
  },
};

function getCurrentIstString() {
  return new Date().toLocaleTimeString('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
  });
}

export default function Topbar({
  page,
  selectedLocation,
  onSelectLocation,
  targetTime,
  setTargetTime,
  onRefresh,
}) {
  const info = PAGE_TITLES[page] || PAGE_TITLES.dashboard;
  const [istClock, setIstClock] = useState(getCurrentIstString);

  useEffect(() => {
    const id = setInterval(() => setIstClock(getCurrentIstString()), 1000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="topbar">
      <div className="topbar-title">
        <h2>{info.title}</h2>
        <p>{info.desc}</p>
      </div>
      <div className="topbar-controls">
        <LocationSearchInput
          value={selectedLocation?.display_name || selectedLocation?.name || 'New Delhi'}
          onSelectLocation={onSelectLocation}
          placeholder="Search Indian place / city..."
          style={{ minWidth: 250 }}
        />
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <Clock size={14} color="#22d3ee" />
          <input
            type="datetime-local"
            className="input"
            value={targetTime}
            onChange={(e) => setTargetTime(e.target.value)}
            title="Select Target Date & Time (IST)"
          />
        </div>
        <span className="badge badge-blue" title="Current India Standard Time">
          IST {istClock}
        </span>
        <button className="btn btn-secondary" onClick={onRefresh} title="Refresh Prediction">
          <RefreshCw size={14} />
          Refresh
        </button>
      </div>
    </div>
  );
}
