import { CloudSun, Compass, MapPinned, BarChart2 } from 'lucide-react';

const NAV = [
  { id: 'dashboard', label: 'India Dashboard', icon: CloudSun },
  { id: 'forecast', label: 'Place & Time Forecast', icon: Compass },
  { id: 'locations', label: 'India Locations', icon: MapPinned },
  { id: 'model', label: 'Model Performance', icon: BarChart2 },
];

export default function Sidebar({ page, setPage, mongoStatus }) {
  return (
    <nav className="sidebar">
      <div className="sidebar-logo">
        <h1>BharatWeather AI<br />India Forecast</h1>
        <span>India-Only ML Weather Prediction</span>
      </div>
      <div className="sidebar-nav">
        {NAV.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            className={`nav-item ${page === id ? 'active' : ''}`}
            onClick={() => setPage(id)}
          >
            <Icon size={16} />
            {label}
          </button>
        ))}
      </div>
      <div className="status-badge">
        <span
          className={`status-dot ${mongoStatus === 'connected' ? 'connected' : 'disconnected'}`}
        />
        MongoDB:{' '}
        <strong style={{ color: mongoStatus === 'connected' ? '#4ade80' : '#f87171' }}>
          {mongoStatus === 'checking' ? 'Checking...' : mongoStatus === 'connected' ? 'Connected' : 'Disconnected'}
        </strong>
      </div>
    </nav>
  );
}
