from fastapi import FastAPI, File, UploadFile, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import numpy as np
import joblib
import io
import os
import uvicorn
from pathlib import Path
from contextlib import asynccontextmanager
from datetime import datetime, timezone

# Resolve the directory where app.py lives
BASE_DIR = Path(__file__).resolve().parent

@asynccontextmanager
async def lifespan(app: FastAPI):
    load_models()
    yield

app = FastAPI(title="Network Traffic Analysis", lifespan=lifespan)

# --------- CORS (allow browser-side requests) ---------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------- Setup Template and Static Directories ---------
STATIC_DIR    = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

os.makedirs(STATIC_DIR / "css", exist_ok=True)
os.makedirs(STATIC_DIR / "js",  exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# --------- Model Loading ---------
MODEL_LOADED  = False
if_model      = None
rf_model      = None
knn_model     = None
scaler        = None
feature_names = None

IF_MODEL_PATH  = BASE_DIR / "if_model.pkl"
RF_MODEL_PATH  = BASE_DIR / "rf_model.pkl"
KNN_MODEL_PATH = BASE_DIR / "knn_model.pkl"
SCALER_PATH    = BASE_DIR / "scaler.pkl"
FEATURES_PATH  = BASE_DIR / "features.pkl"

def load_models():
    global if_model, rf_model, knn_model, scaler, feature_names, MODEL_LOADED
    try:
        required = [IF_MODEL_PATH, RF_MODEL_PATH, KNN_MODEL_PATH, SCALER_PATH, FEATURES_PATH]
        missing  = [str(p) for p in required if not p.exists()]
        if missing:
            print(f"[WARNING] Missing model files: {missing}")
            print("Run: py train_model.py")
            return

        if_model      = joblib.load(IF_MODEL_PATH)
        rf_model      = joblib.load(RF_MODEL_PATH)
        knn_model     = joblib.load(KNN_MODEL_PATH)
        scaler        = joblib.load(SCALER_PATH)
        feature_names = joblib.load(FEATURES_PATH)
        MODEL_LOADED  = True
        print(f"[OK] All models loaded. Features: {len(feature_names)}")
    except Exception as e:
        print(f"[ERROR] Failed to load models: {e}")



# --------- Routes ---------

@app.get("/", response_class=HTMLResponse)
async def serve_root(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"request": request, "model_loaded": MODEL_LOADED}
    )

@app.get("/health")
async def health_check():
    return {"status": "ok", "model_loaded": MODEL_LOADED, "timestamp": datetime.now(timezone.utc).isoformat()}

@app.post("/api/analyze")
async def analyze_traffic(file: UploadFile = File(...)):
    # --- Validate file type ---
    if not file.filename.lower().endswith('.csv'):
        return {"success": False, "error": "Invalid file type. Only CSV files are supported."}

    if not MODEL_LOADED:
        return {"success": False, "error": "Models are not loaded. Run 'py train_model.py' first."}

    try:
        contents = await file.read()

        # Try UTF-8 first, fall back to latin-1
        try:
            df = pd.read_csv(io.StringIO(contents.decode('utf-8')))
        except UnicodeDecodeError:
            df = pd.read_csv(io.StringIO(contents.decode('latin-1')))

        # Normalize column names
        df.columns = df.columns.str.strip()

        total_raw = len(df)

        # Clean infinities and NaN
        df.replace([np.inf, -np.inf], np.nan, inplace=True)
        df.dropna(subset=feature_names, inplace=True)
        total_clean = len(df)

        if total_clean == 0:
            return {"success": False, "error": "No valid rows found after cleaning (all rows contained NaN or Inf)."}

        # Verify required feature columns
        missing_cols = [col for col in feature_names if col not in df.columns]
        if missing_cols:
            return {"success": False, "error": f"CSV is missing required columns: {missing_cols}"}

        X        = df[feature_names]
        X_scaled = scaler.transform(X.values)

        # --- Predictions ---
        if_preds  = if_model.predict(X_scaled)   # -1=anomaly, 1=normal
        rf_preds  = rf_model.predict(X_scaled)    #  1=anomaly, 0=normal
        knn_preds = knn_model.predict(X_scaled)   #  1=anomaly, 0=normal

        # Ensemble: flag as anomaly if ANY model says anomaly
        ensemble = np.where(
            (if_preds == -1) | (rf_preds == 1) | (knn_preds == 1), -1, 1
        )

        df = df.copy()
        df['anomaly']       = ensemble
        df['anomaly_label'] = np.where(ensemble == -1, 'Anomaly', 'Normal')

        total_records  = len(df)
        anomalies_count = int((df['anomaly'] == -1).sum())
        normal_count    = total_records - anomalies_count

        # --- Column aliases ---
        dst_port_col = 'Destination Port'  if 'Destination Port'         in df.columns else df.columns[0]
        src_port_col = 'Source Port'        if 'Source Port'              in df.columns else dst_port_col
        duration_col = 'Flow Duration'      if 'Flow Duration'            in df.columns else df.columns[1]
        pkt_size_col = 'Fwd Packet Length Mean' if 'Fwd Packet Length Mean' in df.columns else df.columns[2]
        protocol_col = 'Protocol'           if 'Protocol'                 in df.columns else None
        fwd_pkts_col = 'Total Fwd Packets'  if 'Total Fwd Packets'        in df.columns else None
        pps_col      = 'Flow Packets/s'     if 'Flow Packets/s'           in df.columns else None

        # --- Anomaly sample (top 15) ---
        anomaly_df      = df[df['anomaly'] == -1].head(15)
        anomalies_sample = []
        for _, row in anomaly_df.iterrows():
            anomalies_sample.append({
                "source_port":      int(row.get(src_port_col, 0)),
                "destination_port": int(row.get(dst_port_col, 0)),
                "duration":         float(row.get(duration_col, 0)),
                "packet_size":      float(row.get(pkt_size_col, 0)),
                "protocol_type":    int(row.get(protocol_col, 0)) if protocol_col else 0,
            })

        # --- Chart data (random sample of 500 rows) ---
        sample_n  = min(total_clean, 500)
        sample_df = df.sample(n=sample_n, random_state=42) if total_clean > sample_n else df

        def safe_col(col):
            return sample_df[col].tolist() if col and col in sample_df.columns else [0] * len(sample_df)

        chart_data = {
            "packet_sizes":  safe_col(pkt_size_col),
            "labels":        sample_df['anomaly_label'].tolist(),
            "durations":     safe_col(duration_col),
            "total_pkts":    safe_col(fwd_pkts_col),
            "packets_per_s": safe_col(pps_col),
        }

        return {
            "success": True,
            "summary": {
                "total":     total_records,
                "normal":    normal_count,
                "anomalies": anomalies_count,
                "dropped":   total_raw - total_clean,
            },
            "anomalies_sample": anomalies_sample,
            "chart_data":       chart_data,
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": f"Processing failed: {str(e)}"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)
