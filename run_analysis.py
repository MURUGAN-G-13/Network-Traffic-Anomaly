import pandas as pd
import numpy as np
import joblib
import os
from pathlib import Path

# ──────────────────────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────────────────────
BASE_DIR     = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv"

IF_MODEL_PATH  = BASE_DIR / "if_model.pkl"
RF_MODEL_PATH  = BASE_DIR / "rf_model.pkl"
KNN_MODEL_PATH = BASE_DIR / "knn_model.pkl"
SCALER_PATH    = BASE_DIR / "scaler.pkl"
FEATURES_PATH  = BASE_DIR / "features.pkl"

# ──────────────────────────────────────────────────────────────
# STEP 1 – Load Models
# ──────────────────────────────────────────────────────────────
print("=" * 60)
print("  NETWORK TRAFFIC ANOMALY DETECTION")
print("  Machine Learning Analysis System")
print("=" * 60)

required = [IF_MODEL_PATH, RF_MODEL_PATH, KNN_MODEL_PATH, SCALER_PATH, FEATURES_PATH]
missing  = [str(p) for p in required if not p.exists()]

if missing:
    print("\n[ERROR] Missing model files. Please run train_model.py first.")
    for m in missing:
        print(f"  - {m}")
    exit(1)

print("\n[1/4] Loading models ...")
if_model      = joblib.load(IF_MODEL_PATH)
rf_model      = joblib.load(RF_MODEL_PATH)
knn_model     = joblib.load(KNN_MODEL_PATH)
scaler        = joblib.load(SCALER_PATH)
feature_names = joblib.load(FEATURES_PATH)
print(f"      Models loaded successfully.")
print(f"      Features used: {len(feature_names)}")

# ──────────────────────────────────────────────────────────────
# STEP 2 – Load Dataset
# ──────────────────────────────────────────────────────────────
if not DATASET_PATH.exists():
    print(f"\n[ERROR] Dataset not found: {DATASET_PATH}")
    exit(1)

print(f"\n[2/4] Loading dataset ...")
print(f"      File : {DATASET_PATH.name}")

df = pd.read_csv(DATASET_PATH)
df.columns = df.columns.str.strip()

total_raw = len(df)
print(f"      Rows (raw)     : {total_raw:,}")

# Clean
df.replace([np.inf, -np.inf], np.nan, inplace=True)
df.dropna(inplace=True)
total_clean = len(df)
dropped     = total_raw - total_clean
print(f"      Rows (cleaned) : {total_clean:,}  (dropped {dropped:,} rows with NaN/Inf)")

# Verify features
missing_cols = [c for c in feature_names if c not in df.columns]
if missing_cols:
    print(f"\n[ERROR] Dataset is missing required columns:")
    for c in missing_cols:
        print(f"  - {c}")
    exit(1)

# ──────────────────────────────────────────────────────────────
# STEP 3 – Run Prediction
# ──────────────────────────────────────────────────────────────
print(f"\n[3/4] Running predictions ...")

X        = df[feature_names]
X_scaled = scaler.transform(X.values)

# Individual model predictions
if_preds  = if_model.predict(X_scaled)     # -1 = anomaly, 1 = normal
rf_preds  = rf_model.predict(X_scaled)     #  1 = anomaly, 0 = normal
knn_preds = knn_model.predict(X_scaled)    #  1 = anomaly, 0 = normal

# Convert IF to same convention: 1 = anomaly, 0 = normal
if_binary  = np.where(if_preds == -1, 1, 0)
rf_binary  = rf_preds
knn_binary = knn_preds

# Ensemble: flag as anomaly if ANY model says anomaly
ensemble = np.where((if_binary == 1) | (rf_binary == 1) | (knn_binary == 1), -1, 1)

df['if_flag']       = if_binary
df['rf_flag']       = rf_binary
df['knn_flag']      = knn_binary
df['anomaly']       = ensemble
df['anomaly_label'] = np.where(ensemble == -1, 'Anomaly', 'Normal')

total     = len(df)
anomalies = int((df['anomaly'] == -1).sum())
normal    = total - anomalies

print(f"      Prediction complete.")

# ──────────────────────────────────────────────────────────────
# STEP 4 – Print Full Results
# ──────────────────────────────────────────────────────────────
print(f"\n[4/4] Results")
print("=" * 60)
print("  ANALYSIS SUMMARY")
print("=" * 60)
print(f"  Total Records Processed  : {total:,}")
print(f"  Normal Traffic           : {normal:,}  ({normal/total*100:.2f}%)")
print(f"  Anomalies Detected       : {anomalies:,}  ({anomalies/total*100:.2f}%)")
print(f"  Dropped (NaN/Inf rows)   : {dropped:,}")

print()
print("-" * 60)
print("  PER-MODEL DETECTION BREAKDOWN")
print("-" * 60)
if_detected  = int(if_binary.sum())
rf_detected  = int(rf_binary.sum())
knn_detected = int(knn_binary.sum())
print(f"  Isolation Forest         : {if_detected:,} anomalies  ({if_detected/total*100:.2f}%)")
print(f"  Random Forest            : {rf_detected:,} anomalies  ({rf_detected/total*100:.2f}%)")
print(f"  K-Nearest Neighbors      : {knn_detected:,} anomalies  ({knn_detected/total*100:.2f}%)")
print(f"  Ensemble (OR logic)      : {anomalies:,} anomalies  ({anomalies/total*100:.2f}%)")

# ──────────────────────────────────────────────────────────────
# STEP 5 – Anomaly Sample Table
# ──────────────────────────────────────────────────────────────
anomaly_df = df[df['anomaly'] == -1].head(15)

dst_port_col  = 'Destination Port'
duration_col  = 'Flow Duration'
pkt_size_col  = 'Fwd Packet Length Mean'
protocol_col  = 'Protocol'
src_port_col  = 'Source Port' if 'Source Port' in df.columns else dst_port_col

print()
print("-" * 60)
print(f"  ANOMALY SAMPLE (first {len(anomaly_df)} records)")
print("-" * 60)

# Header
header = f"  {'#':<4} {'Src Port':>9} {'Dst Port':>9} {'Duration':>14} {'Pkt Size':>12} {'Protocol':>10}"
print(header)
print("  " + "-" * (len(header) - 2))

for i, (_, row) in enumerate(anomaly_df.iterrows(), 1):
    src_p  = int(row.get(src_port_col, 0))
    dst_p  = int(row.get(dst_port_col, 0))
    dur    = float(row.get(duration_col, 0))
    psize  = float(row.get(pkt_size_col, 0))
    proto  = int(row.get(protocol_col, 0))
    print(f"  {i:<4} {src_p:>9} {dst_p:>9} {dur:>14.2f} {psize:>12.4f} {proto:>10}")

# ──────────────────────────────────────────────────────────────
# STEP 6 – Feature Stats for Anomalies vs Normal
# ──────────────────────────────────────────────────────────────
print()
print("-" * 60)
print("  FEATURE STATISTICS  (Anomaly vs Normal)")
print("-" * 60)

key_features = [
    ('Flow Duration',          'Flow Duration'),
    ('Fwd Packet Length Mean', 'Fwd Pkt Len Mean'),
    ('Total Fwd Packets',      'Total Fwd Pkts'),
    ('Total Backward Packets', 'Total Bwd Pkts'),
]

norm_df  = df[df['anomaly'] == 1]
anom_df2 = df[df['anomaly'] == -1]

col_w = 20
header2 = f"  {'Feature':<{col_w}} {'Normal Mean':>14} {'Anomaly Mean':>14} {'Normal Std':>12} {'Anomaly Std':>12}"
print(header2)
print("  " + "-" * (len(header2) - 2))

for col, label in key_features:
    if col in df.columns:
        n_mean = norm_df[col].mean()
        a_mean = anom_df2[col].mean()
        n_std  = norm_df[col].std()
        a_std  = anom_df2[col].std()
        print(f"  {label:<{col_w}} {n_mean:>14.2f} {a_mean:>14.2f} {n_std:>12.2f} {a_std:>12.2f}")

# ──────────────────────────────────────────────────────────────
# DONE
# ──────────────────────────────────────────────────────────────
print()
print("=" * 60)
print("  ANALYSIS COMPLETE")
print("=" * 60)
