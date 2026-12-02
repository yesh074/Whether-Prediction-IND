import {
  LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts';
import { Thermometer, Droplets, Wind, CloudRain, MapPin, Clock, Sparkles } from 'lucide-react';
import WeatherIcon from '../components/WeatherIcon';

function fmt(v, d = 1) {
  if (v == null || Number.isNaN(v)) return '—';
  return typeof v === 'number' ? v.toFixed(d) : v;
}

function fmtIstAxis(ts) {
  if (!ts) return '';
  const d = new Date(ts);
  return d.toLocaleString('en-IN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

const ChartTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null;
  const row = payload[0]?.payload;
  return (
    <div style={{ background: '#0a1628', border: '1px solid rgba(59,130,246,0.35)', borderRadius: 8, padding: '10px 14px', fontSize: 12 }}>
      <div style={{ color: '#94a3b8', marginBottom: 4 }}>{fmtIstAxis(row?.timestamp)} IST</div>
      {payload.map((p, i) => (
        <p key={i} style={{ color: p.color, margin: '2px 0' }}>
          {p.name}: <strong>{fmt(p.value, 1)}</strong>
        </p>
      ))}
      {row?.weather_condition && (
        <div style={{ color: '#22d3ee', marginTop: 4 }}>{row.weather_condition}</div>
      )}
    </div>
  );
};

const QUICK_CITIES = [
  { name: 'New Delhi', state: 'Delhi', display_name: 'New Delhi, Delhi, India', lat: 28.6139, lon: 77.2090 },
  { name: 'Mumbai', state: 'Maharashtra', display_name: 'Mumbai, Maharashtra, India', lat: 19.0760, lon: 72.8777 },
  { name: 'Bengaluru', state: 'Karnataka', display_name: 'Bengaluru, Karnataka, India', lat: 12.9716, lon: 77.5946 },
  { name: 'Chennai', state: 'Tamil Nadu', display_name: 'Chennai, Tamil Nadu, India', lat: 13.0827, lon: 80.2707 },
  { name: 'Kolkata', state: 'West Bengal', display_name: 'Kolkata, West Bengal, India', lat: 22.5726, lon: 88.3639 },
  { name: 'Hyderabad', state: 'Telangana', display_name: 'Hyderabad, Telangana, India', lat: 17.3850, lon: 78.4867 },
  { name: 'Jaipur', state: 'Rajasthan', display_name: 'Jaipur, Rajasthan, India', lat: 26.9124, lon: 75.7873 },
  { name: 'Srinagar', state: 'Jammu and Kashmir', display_name: 'Srinagar, Jammu and Kashmir, India', lat: 34.0837, lon: 74.7973 },
];

export default function IndiaDashboard({
  selectedLocation,
  onSelectLocation,
  predictionData,
  loading,
  targetTime,
  onNavigateForecast,
}) {
  const loc = predictionData?.location || selectedLocation;
  const current = predictionData?.current;
  const targetPred = predictionData?.target_prediction;
  const historical = predictionData?.historical || [];
  const predictions = predictionData?.predictions || [];
  const metrics = predictionData?.metrics;

  // Merge historical + ML predicted series for the temperature & humidity chart
  const tsMap = {};
  historical.slice(-24).forEach((h) => {
    tsMap[h.timestamp] = {
      timestamp: h.timestamp,
      histTemp: h.temperature,
      histHumidity: h.humidity,
      weather_condition: h.weather_condition,
    };
  });
  predictions.slice(0, 48).forEach((p) => {
    tsMap[p.timestamp] = {
      ...tsMap[p.timestamp],
      timestamp: p.timestamp,
      predTemp: p.temperature,
      predHumidity: p.humidity,
      precipitation: p.precipitation,
      rain_probability: p.rain_probability,
      weather_condition: p.weather_condition,
    };
  });
  const chartData = Object.values(tsMap).sort(
    (a, b) => new Date(a.timestamp) - new Date(b.timestamp)
  );

  return (
    <div>
      {/* Quick Indian Cities Strip */}
      <div className="env-bar" style={{ alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, flex: 1 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <MapPin size={16} color="#22d3ee" />
            <strong style={{ fontSize: 16 }}>{loc?.display_name || 'New Delhi, Delhi, India'}</strong>
            <span className="badge badge-blue">
              {loc?.lat?.toFixed(2)}°N, {loc?.lon?.toFixed(2)}°E
            </span>
            {loc?.elevation ? <span className="badge badge-gray">Elev: {Math.round(loc.elevation)} m</span> : null}
            <span className="badge badge-green">
              {predictionData?.source === 'open_meteo' ? 'Live India Weather + ML' : 'Climatology + ML'}
            </span>
          </div>
          <div className="chip-row">
            {QUICK_CITIES.map((c) => (
              <button
                key={c.name}
                type="button"
                className={`chip-btn ${loc?.name === c.name ? 'active' : ''}`}
                onClick={() => onSelectLocation(c)}
              >
                {c.name}
              </button>
            ))}
          </div>
        </div>
        <button className="btn btn-primary" onClick={onNavigateForecast}>
          <Sparkles size={14} />
          Time &amp; Place Search
        </button>
      </div>

      {/* Target Time Prediction Highlight */}
      {targetPred && (
        <div className="target-highlight">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <WeatherIcon icon={targetPred.icon} size={36} />
              <div>
                <div style={{ fontSize: 11, color: '#22d3ee', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em' }}>
                  <Clock size={11} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                  Predicted Weather for Selected Time ({fmtIstAxis(targetPred.timestamp || targetTime)} IST)
                </div>
                <div style={{ fontSize: 20, fontWeight: 700, marginTop: 2 }}>
                  {targetPred.weather_condition} • {fmt(targetPred.temperature, 1)}°C
                </div>
              </div>
            </div>
            <div style={{ display: 'flex', gap: 20, flexWrap: 'wrap' }}>
              <div>
                <div style={{ fontSize: 11, color: '#94a3b8' }}>Humidity</div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>{fmt(targetPred.humidity, 0)}%</div>
              </div>
              <div>
                <div style={{ fontSize: 11, color: '#94a3b8' }}>Wind</div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>{fmt(targetPred.wind_speed, 1)} km/h</div>
              </div>
              <div>
                <div style={{ fontSize: 11, color: '#94a3b8' }}>Rain Prob</div>
                <div style={{ fontSize: 16, fontWeight: 700, color: '#38bdf8' }}>{targetPred.rain_probability ?? 0}%</div>
              </div>
              <div>
                <div style={{ fontSize: 11, color: '#94a3b8' }}>Precipitation</div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>{fmt(targetPred.precipitation, 2)} mm</div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Current Weather KPI Cards */}
      <div className="cards-grid">
        <div className="card card-orange">
          <Thermometer className="card-icon" size={40} color="#fb923c" />
          <div className="card-label">Current Temperature</div>
          <div className="card-value">{loading ? '...' : `${fmt(current?.temperature, 1)}°C`}</div>
          <div className="card-unit">{current?.weather_condition || 'Loading...'}</div>
        </div>
        <div className="card card-blue">
          <Droplets className="card-icon" size={40} color="#60a5fa" />
          <div className="card-label">Relative Humidity</div>
          <div className="card-value">{loading ? '...' : `${fmt(current?.humidity, 0)}%`}</div>
          <div className="card-unit">Cloud Cover: {fmt(current?.cloud_cover, 0)}%</div>
        </div>
        <div className="card card-green">
          <Wind className="card-icon" size={40} color="#4ade80" />
          <div className="card-label">Wind Speed</div>
          <div className="card-value">{loading ? '...' : fmt(current?.wind_speed, 1)}</div>
          <div className="card-unit">km/h • {fmt(current?.surface_pressure, 0)} hPa</div>
        </div>
        <div className="card card-red">
          <CloudRain className="card-icon" size={40} color="#38bdf8" />
          <div className="card-label">ML Model Accuracy (R²)</div>
          <div className="card-value">{metrics ? fmt(metrics.r2, 3) : '—'}</div>
          <div className="card-unit">
            Temp MAE: {metrics ? `${fmt(metrics.mae, 2)}°C` : 'Auto-training...'}
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="two-col">
        <div className="chart-card">
          <div className="chart-card-header">
            <div>
              <h3>Temperature Forecast (°C)</h3>
              <p>Observed 24h (solid) + Random Forest ML Prediction (dashed)</p>
            </div>
            <div className="chart-legend">
              <div className="legend-item"><div className="legend-dot" style={{ background: '#fb923c' }} />Observed</div>
              <div className="legend-item"><div className="legend-dot" style={{ background: '#22d3ee' }} />ML Predicted</div>
            </div>
          </div>
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(59,130,246,0.1)" />
                <XAxis dataKey="timestamp" tickFormatter={fmtIstAxis} tick={{ fontSize: 10, fill: '#64748b' }} interval="preserveStartEnd" />
                <YAxis tick={{ fontSize: 10, fill: '#64748b' }} unit="°C" />
                <Tooltip content={<ChartTooltip />} />
                <Line type="monotone" dataKey="histTemp" name="Observed Temp (°C)" stroke="#fb923c" strokeWidth={2} dot={false} connectNulls />
                <Line type="monotone" dataKey="predTemp" name="ML Predicted Temp (°C)" stroke="#22d3ee" strokeWidth={2} strokeDasharray="6 3" dot={false} connectNulls />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="empty-state"><p>Loading Indian weather chart...</p></div>
          )}
        </div>

        <div className="chart-card">
          <div className="chart-card-header">
            <div>
              <h3>Rain Probability &amp; Humidity Forecast</h3>
              <p>Upcoming hourly precipitation risk (%) and humidity (%)</p>
            </div>
            <div className="chart-legend">
              <div className="legend-item"><div className="legend-dot" style={{ background: '#38bdf8' }} />Rain Prob (%)</div>
              <div className="legend-item"><div className="legend-dot" style={{ background: '#a855f7' }} />Humidity (%)</div>
            </div>
          </div>
          {predictions.length > 0 ? (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={predictions.slice(0, 24)}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(59,130,246,0.1)" />
                <XAxis dataKey="timestamp" tickFormatter={fmtIstAxis} tick={{ fontSize: 10, fill: '#64748b' }} interval="preserveStartEnd" />
                <YAxis tick={{ fontSize: 10, fill: '#64748b' }} domain={[0, 100]} unit="%" />
                <Tooltip content={<ChartTooltip />} />
                <Bar dataKey="rain_probability" name="Rain Probability (%)" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="humidity" name="Humidity (%)" fill="rgba(168, 85, 247, 0.55)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="empty-state"><p>Generating rainfall &amp; humidity forecast...</p></div>
          )}
        </div>
      </div>
    </div>
  );
}
