# backend/main.py
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import sqlite3
import shutil
import os
from datetime import datetime
from multi_cam_garbage_event_detector import detect_garbage_from_video, detect_garbage_from_rtsp

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_FILE = "events.db"
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# DB Setup
conn = sqlite3.connect(DB_FILE)
c = conn.cursor()
c.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT,
            video_path TEXT,
            timestamp TEXT
            )""")
conn.commit()

# Add RTSP feed (manual)
CAMERAS = {}

@app.post("/add_camera")
def add_camera(name: str, rtsp_url: str):
    CAMERAS[name] = rtsp_url
    return {"status": "success", "cameras": CAMERAS}

@app.get("/cameras")
def get_cameras():
    return {"cameras": CAMERAS}

# Manual upload
@app.post("/upload")
async def upload_video(file: UploadFile = File(...)):
    save_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(save_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Run detection
    detect_garbage_from_video(save_path)
    
    # Store in history
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO events (source, video_path, timestamp) VALUES (?, ?, ?)",
              ("manual_upload", save_path, datetime.now().isoformat()))
    conn.commit()
    
    return {"status": "success", "file": file.filename}

# History
@app.get("/history")
def get_history():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM events ORDER BY timestamp DESC")
    rows = c.fetchall()
    return {"history": rows}

# Run detection for all cameras (can use background task / scheduler)
@app.get("/detect_live")
def detect_live():
    for name, rtsp in CAMERAS.items():
        detect_garbage_from_rtsp(rtsp, source_name=name)
        # Store event in DB inside detect_garbage_from_rtsp
    return {"status": "success"}
