import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
import joblib
import os

def train():
    """
    Updated training pipeline to include:
    1. Isolation Forest
    2. Random Forest
    3. K-Nearest Neighbors
    """
    dataset_path = "Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv"
    
    if not os.path.exists(dataset_path):
        raise FileNotFoundError(f"Required dataset not found: {dataset_path}")
        
    print(f"--- Starting Network Traffic Model Training (IF, RF, KNN) ---")
    print(f"Loading dataset: '{dataset_path}'...")
    df = pd.read_csv(dataset_path)
    
    # Clean dataset
    df.replace([np.inf, -np.inf], np.nan, inplace=True)
    df.dropna(inplace=True)
    
    # Standardize column names
    df.columns = df.columns.str.strip()
    
    # Selection of key features for network traffic analysis
    features = [
        'Destination Port', 'Flow Duration', 'Total Fwd Packets', 'Total Backward Packets',
        'Total Length of Fwd Packets', 'Total Length of Bwd Packets', 'Fwd Packet Length Max',
        'Fwd Packet Length Min', 'Fwd Packet Length Mean', 'Fwd Packet Length Std',
        'Bwd Packet Length Max', 'Bwd Packet Length Min', 'Bwd Packet Length Mean',
        'Bwd Packet Length Std', 'Flow Bytes/s'
    ]
    
    # Verify features exist in df
    available_features = [f for f in features if f in df.columns]
    X = df[available_features]
    
    print(f"Scaling {len(available_features)} features...")
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # 1. Training Isolation Forest (Unsupervised)
    print("1. Training Isolation Forest...")
    if_model = IsolationForest(
        n_estimators=100, 
        contamination=0.05, 
        random_state=42, 
        n_jobs=-1
    )
    if_preds = if_model.fit_predict(X_scaled)
    # Convert predictions: -1 (anomaly) -> 1, 1 (normal) -> 0
    y_pseudo = np.where(if_preds == -1, 1, 0)
    
    # 2. Training Random Forest (Supervised on IF labels)
    print("2. Training Random Forest Classifier...")
    rf_model = RandomForestClassifier(n_estimators=50, random_state=42, n_jobs=-1)
    rf_model.fit(X_scaled, y_pseudo)
    
    # 3. Training K-Nearest Neighbors (Supervised on IF labels)
    print("3. Training K-Nearest Neighbors...")
    # Use a subset for KNN training if dataset is too large to speed up
    if len(X_scaled) > 50000:
        indices = np.random.choice(len(X_scaled), 50000, replace=False)
        knn_model = KNeighborsClassifier(n_neighbors=5)
        knn_model.fit(X_scaled[indices], y_pseudo[indices])
    else:
        knn_model = KNeighborsClassifier(n_neighbors=5)
        knn_model.fit(X_scaled, y_pseudo)
    
    # Save artifacts
    print("Saving models...")
    joblib.dump(if_model, 'if_model.pkl')
    joblib.dump(rf_model, 'rf_model.pkl')
    joblib.dump(knn_model, 'knn_model.pkl')
    joblib.dump(scaler, 'scaler.pkl')
    joblib.dump(available_features, 'features.pkl')
    
    print("SUCCESS: Training Complete!")
    print("Artifacts saved: if_model.pkl, rf_model.pkl, knn_model.pkl, scaler.pkl, features.pkl")

if __name__ == "__main__":
    train()
