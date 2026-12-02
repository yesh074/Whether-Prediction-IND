import { useState, useEffect, useRef } from 'react';
import { MapPin, Search } from 'lucide-react';
import { searchIndiaLocations } from '../api';

export default function LocationSearchInput({
  value,
  onSelectLocation,
  placeholder = 'Search Indian city, place, or state...',
  style,
}) {
  const [draft, setDraft] = useState('');
  const [editing, setEditing] = useState(false);
  const [results, setResults] = useState([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const wrapRef = useRef(null);

  const displayValue = editing ? draft : (value || '');

  useEffect(() => {
    const handleOutside = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) {
        setOpen(false);
        setEditing(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  useEffect(() => {
    if (!open) return;
    let active = true;
    const searchTerm = editing ? draft.trim() : '';
    const timer = setTimeout(async () => {
      if (!active) return;
      setLoading(true);
      try {
        const res = await searchIndiaLocations(searchTerm, 10);
        if (active) setResults(res.data?.locations || []);
      } catch {
        if (active) setResults([]);
      } finally {
        if (active) setLoading(false);
      }
    }, 220);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [draft, editing, open]);

  const pick = (loc) => {
    setEditing(false);
    setDraft(loc.display_name || loc.name);
    setOpen(false);
    onSelectLocation(loc);
  };

  const handleKeyDown = async (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      if (results.length > 0) {
        pick(results[0]);
      } else if (displayValue.trim()) {
        try {
          const res = await searchIndiaLocations(displayValue.trim(), 1);
          const first = res.data?.locations?.[0];
          if (first) pick(first);
        } catch {
          // ignore
        }
      }
    }
  };

  return (
    <div className="search-box-wrap" ref={wrapRef} style={style}>
      <div className="search-input-row">
        <Search size={14} className="search-input-icon" />
        <input
          type="text"
          className="input search-input-with-icon"
          value={displayValue}
          placeholder={placeholder}
          onFocus={() => {
            setDraft('');
            setEditing(true);
            setOpen(true);
          }}
          onChange={(e) => {
            setEditing(true);
            setDraft(e.target.value);
            setOpen(true);
          }}
          onKeyDown={handleKeyDown}
        />
      </div>

      {open && (
        <div className="search-dropdown">
          {loading && (
            <div style={{ padding: '10px 14px', fontSize: 12, color: '#94a3b8' }}>
              Searching India locations...
            </div>
          )}
          {!loading && results.length === 0 && (
            <div style={{ padding: '10px 14px', fontSize: 12, color: '#94a3b8' }}>
              No Indian place found for "{displayValue}".
            </div>
          )}
          {!loading &&
            results.map((loc) => (
              <button
                key={loc.location_key}
                type="button"
                className="search-option"
                onClick={() => pick(loc)}
              >
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6 }}>
                    <MapPin size={12} color="#22d3ee" />
                    {loc.name}
                  </div>
                  <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>
                    {[loc.district, loc.state, 'India'].filter(Boolean).join(', ')}
                  </div>
                </div>
                <span style={{ fontSize: 10, color: '#60a5fa', whiteSpace: 'nowrap' }}>
                  {loc.lat.toFixed(2)}°N, {loc.lon.toFixed(2)}°E
                </span>
              </button>
            ))}
        </div>
      )}
    </div>
  );
}
