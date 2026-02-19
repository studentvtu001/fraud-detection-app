# Fraud Detection System

An AI-powered fraud detection web app with 6-checkpoint analysis for:
- **Payment Fraud** — transaction verification (SAFE / SUSPICIOUS / FRAUDULENT)
- **URL Fraud** — domain & link scanning (SAFE / SUSPICIOUS / FRAUDULENT)

## Live Demo
> Deployed on [Render.com](https://render.com)

## Features
- 6-checkpoint payment fraud analysis (TXN consistency, AML, KYC, sanctions, replay attack detection)
- 6-checkpoint URL fraud analysis (SSL, reputation, brand spoofing, phishing patterns)
- ML model (Random Forest) integrated into fraud risk scoring
- Dark glassmorphism UI served directly from FastAPI

## Tech Stack
- **Backend**: FastAPI + Uvicorn (Python)
- **ML**: scikit-learn (Random Forest)
- **Frontend**: Vanilla HTML/CSS/JS (served by FastAPI)
- **Database**: SQLite (transaction history)

## Run Locally
```bash
# Windows
.\run_app.bat

# Manual
cd backend
venv\Scripts\activate       # or: source venv/bin/activate
uvicorn main:app --port 8001 --reload
```
Open http://localhost:8001

## Deploy to Render.com
1. Push this repo to GitHub
2. Go to [render.com](https://render.com) → **New → Web Service**
3. Connect your GitHub repo
4. Render auto-detects `render.yaml` — click **Deploy**

## Project Structure
```
fraud-detection-app/
├── backend/
│   ├── main.py              # FastAPI app (all endpoints)
│   ├── requirements.txt
│   ├── model/
│   │   ├── fraud_model.pkl
│   │   └── model_features.pkl
│   └── fraud_data.csv
├── frontend/
│   └── index.html           # UI (served by backend)
├── render.yaml              # Render deployment config
└── .gitignore
```

## API Endpoints
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/check-payment` | 6-checkpoint payment fraud analysis |
| POST | `/scan-url` | 6-checkpoint URL fraud analysis |
| GET | `/history` | Recent transaction history |
| GET | `/stats` | Fraud/safe counts |
