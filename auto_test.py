import subprocess
import time
import requests
import os
import sys

def run_test():
    print("=== AUTOMATED PROJECT OUTPUT TESTING ===")
    
    # 1. Check for models, train if missing
    if not os.path.exists('if_model.pkl'):
        print("[1/4] Training models...")
        subprocess.run(['py', 'train_model.py'], check=True)
    else:
        print("[1/4] Models already trained.")

    # 2. Start FastAPI server
    print("[2/4] Starting FastAPI server...")
    server_proc = subprocess.Popen(['py', 'app.py'], 
                                   stdout=subprocess.PIPE, 
                                   stderr=subprocess.PIPE)
    
    # Wait for server to start
    max_retries = 10
    url = "http://127.0.0.1:8000/api/analyze"
    print("Waiting for server at 127.0.0.1:8000...")
    
    for i in range(max_retries):
        try:
            # Check root first
            requests.get("http://127.0.0.1:8000/", timeout=1)
            print("Server is UP!")
            break
        except requests.exceptions.ConnectionError:
            if i == max_retries - 1:
                print("Error: Server failed to start.")
                server_proc.terminate()
                return
            time.sleep(2)

    # 3. Perform Analysis Test
    print("[3/4] Performing Analysis Test...")
    csv_file = 'Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv'
    
    try:
        with open(csv_file, 'rb') as f:
            files = {'file': (csv_file, f, 'text/csv')}
            response = requests.post(url, files=files)
            
        if response.status_code == 200:
            data = response.json()
            if "success" in data and data["success"]:
                print("\n[PASS] TEST SUCCESSFUL")
                print(f"Total Records Processed: {data['summary']['total']}")
                print(f"Normal Traffic: {data['summary']['normal']}")
                print(f"Anomalies Detected: {data['summary']['anomalies']}")
                print(f"Anomaly Sample Count: {len(data['anomalies_sample'])}")
            else:
                print(f"\n[FAIL] TEST FAILED: {data.get('error', 'Unknown error')}")
        else:
            print(f"\n[FAIL] HTTP ERROR: {response.status_code}")
            
    except Exception as e:
        print(f"\n[ERROR] EXCEPTION DURING TESTING: {str(e)}")

    # 4. Shutdown
    print("\n[4/4] Shutting down server...")
    server_proc.terminate()
    print("Done.")

if __name__ == "__main__":
    run_test()
