import { useState, useEffect } from 'react';
import { MapPin, History, Globe } from 'lucide-react';
import { compareIndiaCities, getIndiaPresets, getSearchHistory } from '../api';
import LocationSearchInput from '../components/LocationSearchInput';
import WeatherIcon from '../components/WeatherIcon';

const REGIONS = ['All', 'North', 'South', 'East', 'West', 'Central', 'Northeast', 'Islands'];

export default function IndiaLocations({ selectedLocation, onSelectAndView, showToast }) {
  const [region, setRegion] = useState('All');
  const [presets, setPresets] = useState([]);
  const [snapshots, setSnapshots] = useState([]);
  const [history, setHistory] = useState([]);
  const [loadingCompare, setLoadingCompare] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.allSettled([
      getIndiaPresets(),
      compareIndiaCities(),
      getSearchHistory(12),
    ])
      .then(([pRes, cRes, hRes]) => {
        if (!active) return;
        if (pRes.status === 'fulfilled') setPresets(pRes.value.data?.locations || []);
        if (cRes.status === 'fulfilled') setSnapshots(cRes.value.data?.cities || []);
        if (hRes.status === 'fulfilled') setHistory(hRes.value.data?.locations || []);
      })
      .catch(() => {
        if (active) showToast('Failed to load India locations', 'error');
      })
      .finally(() => {
        if (active) setLoadingCompare(false);
      });
    return () => {
      active = false;
    };
  }, [showToast]);

  const filteredPresets =
    region === 'All' ? presets : presets.filter((p) => p.region === region);

  return (
    <div>
      <div className="chart-card">
        <div className="chart-card-header">
          <div>
            <h3>Search Any Indian City, Town, District, or State</h3>
            <p>Click any place to immediately predict its weather in India</p>
          </div>
          <span className="badge badge-green">India Scope Only</span>
        </div>
        <LocationSearchInput
          value={selectedLocation?.display_name || ''}
          onSelectLocation={onSelectAndView}
          placeholder="Type any Indian place (e.g. Madurai, Shimla, Surat, Gangtok, Pune)..."
          style={{ width: '100%', maxWidth: 520 }}
        />
      </div>

      <div className="chart-card">
        <div className="chart-card-header">
          <div>
            <h3><Globe size={16} style={{ verticalAlign: 'middle', marginRight: 6 }} />Live Weather Across Major Indian Cities</h3>
            <p>Click any city card to run ML weather prediction</p>
          </div>
          {loadingCompare && <span className="spinner" />}
        </div>
        <div className="city-grid">
          {snapshots.map(({ location, current }) => (
            <button
              key={location.location_key}
              type="button"
              className={`city-card ${selectedLocation?.name === location.name ? 'active' : ''}`}
              onClick={() => onSelectAndView(location)}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 15 }}>{location.name}</div>
                  <div style={{ fontSize: 11, color: '#94a3b8' }}>{location.state}</div>
                </div>
                <WeatherIcon icon={current?.icon} size={26} />
              </div>
              <div style={{ fontSize: 24, fontWeight: 700, color: '#22d3ee' }}>
                {current?.temperature != null ? `${current.temperature.toFixed(1)}°C` : '—'}
              </div>
              <div style={{ fontSize: 12, color: '#cbd5e1', marginTop: 4 }}>
                {current?.weather_condition} • Humidity {current?.humidity ?? '—'}%
              </div>
            </button>
          ))}
        </div>
      </div>

      {history.length > 0 && (
        <div className="chart-card">
          <div className="chart-card-header">
            <div>
              <h3><History size={16} style={{ verticalAlign: 'middle', marginRight: 6 }} />Recently Searched Indian Places</h3>
              <p>Saved in MongoDB for quick access</p>
            </div>
          </div>
          <div className="chip-row">
            {history.map((loc) => (
              <button
                key={loc.location_key}
                type="button"
                className={`chip-btn ${selectedLocation?.location_key === loc.location_key ? 'active' : ''}`}
                onClick={() => onSelectAndView(loc)}
              >
                <MapPin size={11} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                {loc.display_name || loc.name}
                {loc.latest_weather?.temperature != null ? ` (${loc.latest_weather.temperature.toFixed(1)}°C)` : ''}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="chart-card">
        <div className="chart-card-header">
          <div>
            <h3>Browse Indian Places by Region</h3>
            <p>{filteredPresets.length} curated Indian cities &amp; hill/coastal stations</p>
          </div>
          <div className="chip-row">
            {REGIONS.map((r) => (
              <button
                key={r}
                type="button"
                className={`chip-btn ${region === r ? 'active' : ''}`}
                onClick={() => setRegion(r)}
              >
                {r}
              </button>
            ))}
          </div>
        </div>
        <div style={{ overflowX: 'auto' }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Place</th>
                <th>State</th>
                <th>Region</th>
                <th>Coordinates</th>
                <th>Elevation</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {filteredPresets.map((loc) => (
                <tr key={loc.location_key}>
                  <td><strong>{loc.name}</strong></td>
                  <td>{loc.state}</td>
                  <td><span className="badge badge-blue">{loc.region}</span></td>
                  <td>{loc.lat.toFixed(2)}°N, {loc.lon.toFixed(2)}°E</td>
                  <td>{Math.round(loc.elevation)} m</td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      style={{ padding: '4px 10px', fontSize: 11 }}
                      onClick={() => onSelectAndView(loc)}
                    >
                      Predict Weather
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
