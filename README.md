# Smart Building Energy Intelligence

ML-powered energy forecasting and anomaly detection dashboard using your existing `smart_building_energy_data.csv`.

## Data Flow

```
smart_building_energy_data.csv
    → CSV Validation & Preprocessing
    → MongoDB (energy_data collection)
    → FastAPI Backend
    → Random Forest Forecasting + Isolation Forest Anomaly Detection
    → Predictions & Anomalies stored in MongoDB
    → React Dashboard
```

## CSV Inspection Results

| Property | Value |
|----------|-------|
| File | `smart_building_energy_data.csv` |
| Records | 6,480 |
| Columns | timestamp, building_id, energy_consumption, temperature, humidity, occupancy, weather_condition |
| Buildings | BLD001, BLD002, BLD003 |
| Missing Values | None |
| Duplicates | None |
| Timestamp Format | `2026-01-01 00:00:00` |

## Quick Start

### 1. Start MongoDB
Make sure MongoDB is running on `localhost:27017`.

### 2. Backend Setup
```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

# Import CSV into MongoDB
python import_csv.py

# Start backend
uvicorn main:app --reload
```

Backend runs at: http://localhost:8000

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```

Frontend runs at: http://localhost:5173

## Usage

1. Go to **Data Management** → Click **Import CSV Data**
2. Go to **Energy Forecast** → Click **Train Forecasting Model**
3. Select a building and horizon → Click **Generate Forecast**
4. Go to **Anomaly Detection** → Click **Run Anomaly Detection**
5. View everything on the **Dashboard**

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | MongoDB connection status |
| GET | `/api/buildings` | List all buildings |
| GET | `/api/energy` | Energy records |
| POST | `/api/energy/import` | Import CSV |
| GET | `/api/forecast` | Stored forecasts |
| POST | `/api/forecast/train` | Train RF model |
| POST | `/api/forecast/predict` | Generate predictions |
| GET | `/api/forecast/metrics` | Model evaluation metrics |
| GET | `/api/anomalies` | Stored anomalies |
| POST | `/api/anomalies/detect` | Run Isolation Forest |
| GET | `/api/analytics/summary` | Dashboard summary |
| GET | `/api/analytics/alerts` | Active alerts |

## ML Models

- **Forecasting**: Random Forest Regressor with time features, lag features (1h, 2h, 24h), rolling means (3h, 24h)
- **Anomaly Detection**: Isolation Forest with rolling baseline deviation features
- **Train/Test Split**: Chronological 80/20 (no data leakage)

## Project Structure

```
ML forecast/
├── data/
│   └── smart_building_energy_data.csv   ← Primary data source
├── backend/
│   ├── main.py                          ← FastAPI app
│   ├── database.py                      ← MongoDB connection
│   ├── import_csv.py                    ← CSV → MongoDB importer
│   ├── models/
│   │   ├── forecasting.py               ← Random Forest model
│   │   └── anomaly_detection.py         ← Isolation Forest model
│   ├── services/
│   │   ├── data_service.py
│   │   ├── forecast_service.py
│   │   └── anomaly_service.py
│   ├── routes/
│   │   ├── buildings.py
│   │   ├── energy.py
│   │   ├── forecast.py
│   │   ├── anomaly.py
│   │   └── analytics.py
│   ├── ml_models/                       ← Saved model pickles
│   ├── requirements.txt
│   └── .env
├── frontend/                            ← React + Vite dashboard
│   └── src/
│       ├── pages/
│       └── components/
└── .gitignore
```
