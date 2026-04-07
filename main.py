from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pickle
import numpy as np

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load the trained model and data
with open('model.pkl', 'rb') as f:
    data = pickle.load(f)

model = data['model']
bssids = data['bssids']
coordinates = data['coordinates']

class ScanData(BaseModel):
    signals: dict

@app.post("/locate")
def locate(scan: ScanData):
    # Map incoming signals to the exact order the model expects. 
    # Unseen APs are assigned -100
    feature = [scan.signals.get(bssid, -100) for bssid in bssids]
    feature = np.array(feature).reshape(1, -1)
    
    predicted_label = model.predict(feature)[0]
    probabilities = model.predict_proba(feature)[0]
    confidence = max(probabilities)
    coords = coordinates.get(predicted_label, (0, 0))
    
    return {
        "location": predicted_label,
        "x": coords[0],
        "y": coords[1],
        "confidence": round(confidence * 100, 1)
    }

@app.get("/locate-and-scan")
def locate_and_scan():
    # Fallback for Windows local testing
    import subprocess
    result = subprocess.run(
        ["netsh", "wlan", "show", "networks", "mode=Bssid"],
        capture_output=True, text=True
    )
    networks = {}
    current_bssid = None
    for line in result.stdout.split('\n'):
        line = line.strip()
        if 'BSSID' in line and ':' in line[6:]:
            current_bssid = line.split(':', 1)[1].strip()
        if 'Signal' in line and current_bssid:
            signal_percent = int(line.split(':')[1].strip().replace('%',''))
            networks[current_bssid] = (signal_percent / 2) - 100
    
    feature = [networks.get(bssid, -100) for bssid in bssids]
    feature = np.array(feature).reshape(1, -1)
    predicted_label = model.predict(feature)[0]
    probabilities = model.predict_proba(feature)[0]
    confidence = max(probabilities)
    coords = coordinates.get(predicted_label, (0, 0))
    
    return {
        "location": predicted_label,
        "x": coords[0],
        "y": coords[1],
        "confidence": round(confidence * 100, 1),
        "networks": [{"BSSID": k, "level": v} for k, v in networks.items()]
    }

@app.get("/health")
def health():
    return {"status": "running"}