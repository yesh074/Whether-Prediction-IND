import { useState } from 'react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts';
import { Clock, Compass, MapPin, Search, Cpu } from 'lucide-react';
import LocationSearchInput from '../components/LocationSearchInput';
import WeatherIcon from '../components/WeatherIcon';

function fmt(val, d = 1) {
  if (val == null || Number.isNaN(val)) return '—';
  return typeof val === 'number' ? val.toFixed(d) : val;
}

function fmtDate(ts) {
  if (!ts) return '';
  return new Date(ts).toLocaleString('en-IN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

function toIstInputString(date) {
  const parts = new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(date);
  const map = Object.fromEntries(parts.map((p) => [p.type, p.value]));
  return `${map.year}-${map.month}-${map.day}T${map.hour}:${map.minute}`;
}

const CustomTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null;
  const row = payload[0]?.payload;
  return (
    <div style={{ background: '#0a1628', border: '1px solid rgba(59,130,246,0.3)', borderRadius: 8, padding: '10px 14px', fontSize: 12 }}>
      <div style={{ color: '#94a3b8', marginBottom: 4 }}>{fmtDate(row?.timestamp)} IST</div>
      {payload.map((p, i) => (
        <p key={i} style={{ color: p.color }}>{p.name}: <strong>{fmt(p.value, 1)}</strong></p>
      ))}
      {row?.weather_condition && <div style={{ color: '#22d3ee', marginTop: 4 }}>{row.weather_condition}</div>}
    </div>
  );
};

export default function WeatherForecast({
  selectedLocation,
  onSelectLocation,
  targetTime,
  setTargetTime,
  horizon,
  setHorizon,
  timeOfDay,
  setTimeOfDay,
  predictionData,
  loading,
  training,
  onRunPredict,
  onTrainModel,
  showToast,
}) {
  const [coordMode, setCoordMode] = useState(false);
  const [latInput, setLatInput] = useState(String(selectedLocation?.lat ?? 28.6139));
  const [lonInput, setLonInput] = useState(String(selectedLocation?.lon ?? 77.2090));

  const historical = predictionData?.historical || [];
  const predictions = predictionData?.predictions || [];
  const targetPred = predictionData?.target_prediction;
  const loc = predictionData?.location || selectedLocation;

  const handleCoordinateSearch = () => {
    const lat = parseFloat(latInput);
    const lon = parseFloat(lonInput);
    if (Number.isNaN(lat) || Number.isNaN(lon)) {
      showToast('Enter valid numeric latitude and longitude inside India.', 'error');
      return;
    }
    if (lat < 6.0 || lat > 37.8 || lon < 68.0 || lon > 97.6) {
      showToast('Coordinates must be inside India (Lat 6.0–37.8°N, Lon 68.0–97.6°E).', 'error');
      return;
    }
    onSelectLocation({
      name: `India (${lat.toFixed(2)}°N, ${lon.toFixed(2)}°E)`,
      display_name: `India (${lat.toFixed(2)}°N, ${lon.toFixed(2)}°E)`,
      lat,
      lon,
    });
  };

  const setQuickOffsetHours = (hours) => {
    const dt = new Date(Date.now() + hours * 3600 * 1000);
    dt.setMinutes(0, 0, 0);
    setTargetTime(toIstInputString(dt));
  };

  const tsMap = {};
  historical.slice(-24).forEach((h) => {
    tsMap[h.timestamp] = { timestamp: h.timestamp, historical: h.temperature, weather_condition: h.weather_condition };
  });
  predictions.slice(0, 120).forEach((p) => {
    tsMap[p.timestamp] = {
      ...tsMap[p.timestamp],
      timestamp: p.timestamp,
      forecast: p.temperature,
      humidity: p.humidity,
      weather_condition: p.weather_condition,
    };
  });
  const chartData = Object.values(tsMap).sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));

  return (
    <div>
      {/* Place, Location & Time Search Controls */}
      <div className="chart-card">
        <div className="chart-card-header">
          <div>
            <h3>India Place, Location &amp; Time Search</h3>
            <p>Search any city, town, district, state, or coordinate inside India + pick any target date &amp; time (IST)</p>
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setCoordMode((v) => !v)}
          >
            <Compass size={14} />
            {coordMode ? 'Switch to Place Search' : 'Search by Lat / Lon'}
          </button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14, marginBottom: 14 }}>
          {!coordMode ? (
            <div>
              <label style={{ display: 'block', fontSize: 11, color: '#94a3b8', marginBottom: 6 }}>
                PLACE / CITY / STATE (INDIA ONLY)
              </label>
              <LocationSearchInput
                value={selectedLocation?.display_name || selectedLocation?.name || ''}
                onSelectLocation={onSelectLocation}
                placeholder="e.g. Kochi, Pune, Leh, Varanasi..."
                style={{ width: '100%' }}
              />
            </div>
          ) : (
            <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end' }}>
              <div style={{ flex: 1 }}>
                <label style={{ display: 'block', fontSize: 11, color: '#94a3b8', marginBottom: 6 }}>LATITUDE (6.0–37.8)</label>
                <input className="input" style={{ width: '100%' }} value={latInput} onChange={(e) => setLatInput(e.target.value)} />
              </div>
              <div style={{ flex: 1 }}>
                <label style={{ display: 'block', fontSize: 11, color: '#94a3b8', marginBottom: 6 }}>LONGITUDE (68.0–97.6)</label>
                <input className="input" style={{ width: '100%' }} value={lonInput} onChange={(e) => setLonInput(e.target.value)} />
              </div>
              <button type="button" className="btn btn-secondary" onClick={handleCoordinateSearch}>
                <MapPin size={14} /> Go
              </button>
            </div>
          )}

          <div>
            <label style={{ display: 'block', fontSize: 11, color: '#94a3b8', marginBottom: 6 }}>
              TARGET DATE &amp; TIME (IST)
            </label>
            <input
              type="datetime-local"
              className="input"
              style={{ width: '100%' }}
              value={targetTime}
              onChange={(e) => setTargetTime(e.target.value)}
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: 11, color: '#94a3b8', marginBottom: 6 }}>
              FORECAST HORIZON
            </label>
            <select className="select" style={{ width: '100%' }} value={horizon} onChange={(e) => setHorizon(e.target.value)}>
              <option value="24h">Next 24 Hours</option>
              <option value="3d">Next 3 Days (72h)</option>
              <option value="7d">Next 7 Days</option>
              <option value="14d">Next 14 Days</option>
            </select>
          </div>

          <div>
            <label style={{ display: 'block', fontSize: 11, color: '#94a3b8', marginBottom: 6 }}>
              TIME OF DAY FILTER
            </label>
            <select className="select" style={{ width: '100%' }} value={timeOfDay} onChange={(e) => setTimeOfDay(e.target.value)}>
              <option value="all">All Hours (24h)</option>
              <option value="morning">Morning (06:00 – 11:59)</option>
              <option value="afternoon">Afternoon (12:00 – 17:59)</option>
              <option value="evening">Evening (18:00 – 21:59)</option>
              <option value="night">Night (22:00 – 05:59)</option>
            </select>
          </div>
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
          <div className="chip-row">
            <span style={{ fontSize: 11, color: '#94a3b8', alignSelf: 'center' }}>Quick Time:</span>
            <button type="button" className="chip-btn" onClick={() => setQuickOffsetHours(1)}>+1 Hour</button>
            <button type="button" className="chip-btn" onClick={() => setQuickOffsetHours(6)}>+6 Hours</button>
            <button type="button" className="chip-btn" onClick={() => setQuickOffsetHours(12)}>+12 Hours</button>
            <button type="button" className="chip-btn" onClick={() => setQuickOffsetHours(24)}>+24 Hours</button>
            <button type="button" className="chip-btn" onClick={() => setQuickOffsetHours(72)}>+3 Days</button>
            <button type="button" className="chip-btn" onClick={() => setQuickOffsetHours(168)}>+7 Days</button>
          </div>

          <div style={{ display: 'flex', gap: 10 }}>
            <button type="button" className="btn btn-secondary" onClick={onTrainModel} disabled={training}>
              <Cpu size={14} />
              {training ? 'Training ML...' : 'Retrain ML Model'}
            </button>
            <button type="button" className="btn btn-primary" onClick={onRunPredict} disabled={loading}>
              <Search size={14} />
              {loading ? 'Predicting...' : 'Predict India Weather'}
            </button>
          </div>
        </div>
      </div>

      {/* Exact Target Time Prediction Card */}
      {targetPred && (
        <div className="target-highlight">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 16 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
              <WeatherIcon icon={targetPred.icon} size={42} />
              <div>
                <div style={{ fontSize: 11, color: '#22d3ee', fontWeight: 700, textTransform: 'uppercase' }}>
                  <Clock size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                  {loc?.display_name} • {fmtDate(targetPred.timestamp)} IST
                </div>
                <div style={{ fontSize: 22, fontWeight: 700, marginTop: 2 }}>
                  {targetPred.weather_condition} — {fmt(targetPred.temperature, 1)}°C
                </div>
                <div style={{ fontSize: 12, color: '#94a3b8', marginTop: 2 }}>
                  Source: {targetPred.lookup_type === 'historical_observation' ? 'Historical Observation' : 'Random Forest ML Prediction'}
                </div>
              </div>
            </div>
            <div className="stats-grid" style={{ minWidth: 320, flex: 1, maxWidth: 520 }}>
              <div className="stat-item">
                <div className="label">Humidity</div>
                <div className="value">{fmt(targetPred.humidity, 0)}%</div>
              </div>
              <div className="stat-item">
                <div className="label">Wind Speed</div>
                <div className="value green">{fmt(targetPred.wind_speed, 1)} km/h</div>
              </div>
              <div className="stat-item">
                <div className="label">Rain Prob</div>
                <div className="value">{targetPred.rain_probability ?? 0}%</div>
              </div>
              <div className="stat-item">
                <div className="label">Precipitation</div>
                <div className="value orange">{fmt(targetPred.precipitation, 2)} mm</div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Temperature Forecast Chart */}
      <div className="chart-card">
        <div className="chart-card-header">
          <div>
            <h3>Hourly Temperature Forecast — {loc?.name}</h3>
            <p>Observed recent hours (solid) vs ML predicted timeline (dashed)</p>
          </div>
          <div className="chart-legend">
            <div className="legend-item"><div className="legend-dot" style={{ background: '#fb923c' }} />Observed</div>
            <div className="legend-item"><div className="legend-dot" style={{ background: '#22d3ee' }} />Predicted</div>
          </div>
        </div>
        {chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(59,130,246,0.1)" />
              <XAxis dataKey="timestamp" tickFormatter={fmtDate} tick={{ fontSize: 10, fill: '#64748b' }} interval="preserveStartEnd" />
              <YAxis tick={{ fontSize: 10, fill: '#64748b' }} unit="°C" />
              <Tooltip content={<CustomTooltip />} />
              <Line type="monotone" dataKey="historical" name="Observed (°C)" stroke="#fb923c" strokeWidth={2} dot={false} connectNulls />
              <Line type="monotone" dataKey="forecast" name="Predicted (°C)" stroke="#22d3ee" strokeWidth={2} strokeDasharray="6 3" dot={false} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="empty-state"><p>Click "Predict India Weather" to generate predictions.</p></div>
        )}
      </div>

      {/* Hourly Breakdown Table */}
      <div className="chart-card">
        <div className="chart-card-header">
          <div>
            <h3>Hourly Weather Predictions ({predictions.length} entries)</h3>
            <p>Filtered by Time of Day: {timeOfDay.toUpperCase()} • India Standard Time (IST)</p>
          </div>
        </div>
        {predictions.length > 0 ? (
          <div style={{ overflowX: 'auto', maxHeight: 380 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date &amp; Time (IST)</th>
                  <th>Condition</th>
                  <th>Temp (°C)</th>
                  <th>Humidity (%)</th>
                  <th>Wind (km/h)</th>
                  <th>Rain Prob</th>
                  <th>Precip (mm)</th>
                </tr>
              </thead>
              <tbody>
                {predictions.slice(0, 72).map((row) => (
                  <tr key={row.timestamp}>
                    <td>{fmtDate(row.timestamp)}</td>
                    <td style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      <WeatherIcon icon={row.icon} size={14} />
                      {row.weather_condition}
                    </td>
                    <td><strong>{fmt(row.temperature, 1)}°C</strong></td>
                    <td>{fmt(row.humidity, 0)}%</td>
                    <td>{fmt(row.wind_speed, 1)}</td>
                    <td><span className="badge badge-blue">{row.rain_probability}%</span></td>
                    <td>{fmt(row.precipitation, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="empty-state"><p>No hourly predictions match this time filter.</p></div>
        )}
      </div>
    </div>
  );
}
