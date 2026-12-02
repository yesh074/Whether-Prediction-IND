import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts';
import { Cpu, CheckCircle2 } from 'lucide-react';

function fmt(val, d = 3) {
  if (val == null || Number.isNaN(val)) return '—';
  return typeof val === 'number' ? val.toFixed(d) : val;
}

export default function ModelPerformance({ predictionData, onTrainModel, training }) {
  const metrics = predictionData?.metrics;
  const targetMetrics = metrics?.target_metrics || {};
  const importances = metrics?.feature_importances || [];

  return (
    <div>
      <div className="chart-card">
        <div className="chart-card-header">
          <div>
            <h3>Random Forest Multi-Target Weather Model</h3>
            <p>{metrics?.location_name || 'Select an Indian place to inspect model performance'}</p>
          </div>
          <button className="btn btn-primary" onClick={onTrainModel} disabled={training}>
            <Cpu size={14} />
            {training ? 'Retraining...' : 'Retrain on Latest Data'}
          </button>
        </div>

        {metrics ? (
          <>
            <div className="stats-grid" style={{ marginBottom: 18 }}>
              <div className="stat-item">
                <div className="label">Algorithm</div>
                <div className="value" style={{ fontSize: 13 }}>{metrics.model}</div>
              </div>
              <div className="stat-item">
                <div className="label">Train Observations</div>
                <div className="value">{metrics.training_records?.toLocaleString()}</div>
              </div>
              <div className="stat-item">
                <div className="label">Test Observations (20%)</div>
                <div className="value">{metrics.testing_records?.toLocaleString()}</div>
              </div>
              <div className="stat-item">
                <div className="label">Validation Split</div>
                <div className="value green" style={{ fontSize: 14 }}>
                  <CheckCircle2 size={14} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                  Chronological 80/20
                </div>
              </div>
            </div>

            <div style={{ overflowX: 'auto' }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Weather Variable</th>
                    <th>MAE</th>
                    <th>RMSE</th>
                    <th>R² Score</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(targetMetrics).map(([name, m]) => (
                    <tr key={name}>
                      <td style={{ textTransform: 'capitalize', fontWeight: 600 }}>{name.replace('_', ' ')}</td>
                      <td style={{ color: '#4ade80' }}>{fmt(m.mae, 3)}</td>
                      <td style={{ color: '#60a5fa' }}>{fmt(m.rmse, 3)}</td>
                      <td style={{ color: '#22d3ee', fontWeight: 700 }}>{fmt(m.r2, 4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <div className="empty-state">
            <p>Predict weather for any Indian place to view chronological evaluation metrics.</p>
          </div>
        )}
      </div>

      {importances.length > 0 && (
        <div className="chart-card">
          <div className="chart-card-header">
            <div>
              <h3>Top Temperature Feature Importances</h3>
              <p>Cyclical IST time features, hourly lags, and rolling averages</p>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={importances} layout="vertical" margin={{ left: 30, right: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(59,130,246,0.1)" />
              <XAxis type="number" tick={{ fontSize: 10, fill: '#64748b' }} />
              <YAxis type="category" dataKey="feature" tick={{ fontSize: 11, fill: '#cbd5e1' }} width={110} />
              <Tooltip
                contentStyle={{ background: '#0a1628', border: '1px solid rgba(59,130,246,0.35)', borderRadius: 8 }}
              />
              <Bar dataKey="importance" fill="#22d3ee" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
