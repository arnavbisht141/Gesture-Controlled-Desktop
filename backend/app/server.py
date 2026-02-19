from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import threading
import asyncio
import os
import shutil
import time

from gesture_engine import GestureEngine
from trainer import train_model


# -------------------------------------------------------
# Request Models
# -------------------------------------------------------

class MappingRequest(BaseModel):
    gesture_name: str
    action_name: str

class HoldTimeRequest(BaseModel):
    gesture_name: str
    hold_time: float


class DeleteRequest(BaseModel):
    gesture_name: str


class RecordRequest(BaseModel):
    gesture_name: str
    samples: int = 300


# -------------------------------------------------------
# App Setup
# -------------------------------------------------------

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))          # backend/app
PROJECT_ROOT = os.path.dirname(BASE_DIR)                       # backend
STATIC_DIR = os.path.join(BASE_DIR, "static")                  # backend/app/static
DATA_DIR = os.path.join(PROJECT_ROOT, "data")                  # backend/data


# 🔥 Correct static mount
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def root():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


# -------------------------------------------------------
# Engine Initialization
# -------------------------------------------------------

engine = GestureEngine()
engine_thread = None
mapping_manager = engine.mapping_manager


@app.on_event("startup")
def start_engine():
    global engine_thread
    engine_thread = threading.Thread(target=engine.run)
    engine_thread.daemon = True
    engine_thread.start()


# -------------------------------------------------------
# Helper: Sample Counts
# -------------------------------------------------------

def get_sample_counts():
    counts = {}

    if not os.path.exists(DATA_DIR):
        return counts

    for folder in os.listdir(DATA_DIR):
        folder_path = os.path.join(DATA_DIR, folder)

        if os.path.isdir(folder_path) and not folder.startswith("_deleted_"):
            counts[folder] = len([
                f for f in os.listdir(folder_path)
                if f.endswith(".npy")
            ])

    return counts


# -------------------------------------------------------
# Helper: Model Status
# -------------------------------------------------------

def get_model_status():

    model_path = os.path.join(BASE_DIR, "gesture_model.pth")

    if not os.path.exists(model_path):
        return "no_model"

    dataset_labels = sorted([
        folder for folder in os.listdir(DATA_DIR)
        if os.path.isdir(os.path.join(DATA_DIR, folder))
        and not folder.startswith("_deleted_")
    ])

    model_labels = engine.predictor.class_labels if engine.predictor else []

    if dataset_labels != model_labels:
        return "needs_retrain"

    return "ready"


# -------------------------------------------------------
# Status Endpoint
# -------------------------------------------------------

@app.get("/status")
def get_status():
    return {
        "stable_predictions": engine.stable_predictions,
        "raw_predictions": engine.raw_predictions,
        "record_mode": engine.record_mode,
        "collected": engine.collected_count,
        "target": engine.samples_to_collect,
        "classes": engine.predictor.class_labels if engine.predictor else []
    }


# -------------------------------------------------------
# Recording Endpoints
# -------------------------------------------------------

@app.post("/start-record")
def start_record(req: RecordRequest):
    engine.start_recording(req.gesture_name, req.samples)
    return {"message": f"Recording {req.gesture_name}"}


@app.post("/stop-record")
def stop_record():
    engine.stop_recording()
    return {"message": "Recording stopped"}


# -------------------------------------------------------
# Retrain
# -------------------------------------------------------

@app.post("/retrain")
def retrain():

    accuracy, labels = train_model()

    engine.reload_model()

    mapping_manager.sync_with_labels(
        engine.predictor.class_labels if engine.predictor else []
    )

    return {
        "accuracy": accuracy if accuracy else 0.0,
        "classes": labels
    }


# -------------------------------------------------------
# Delete Gesture
# -------------------------------------------------------

@app.post("/delete-gesture")
def delete_gesture(req: DeleteRequest):

    gesture_name = req.gesture_name
    data_path = os.path.join(DATA_DIR, gesture_name)

    if not os.path.exists(data_path):
        return {"message": "Gesture not found"}

    # Rename folder (safe on Windows)
    timestamp = int(time.time())
    renamed_path = os.path.join(DATA_DIR, f"_deleted_{gesture_name}_{timestamp}")

    try:
        os.rename(data_path, renamed_path)
    except Exception as e:
        return {"message": f"Could not rename folder: {str(e)}"}

    # Remove mapping
    mapping_manager.remove_gesture(gesture_name)

    # Retrain model
    accuracy, labels = train_model()
    engine.reload_model()

    mapping_manager.sync_with_labels(
        engine.predictor.class_labels if engine.predictor else []
    )

    # Try permanent delete (best effort)
    try:
        shutil.rmtree(renamed_path)
    except:
        pass

    return {
        "accuracy": accuracy if accuracy else 0.0,
        "classes": labels
    }

@app.post("/set-hold-time")
def set_hold_time(req: HoldTimeRequest):
    mapping_manager.set_hold_time(req.gesture_name, req.hold_time)
    return {"message": "Hold time updated"}



# -------------------------------------------------------
# Mapping Endpoints
# -------------------------------------------------------

@app.get("/mappings")
def get_mappings():
    return mapping_manager.get_all_mappings()


@app.post("/set-mapping")
def set_mapping(req: MappingRequest):
    mapping_manager.set_action(req.gesture_name, req.action_name)
    return {"message": "Mapping updated"}


# -------------------------------------------------------
# WebSocket Streaming
# -------------------------------------------------------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()

    try:
        while True:
            frame = engine.get_encoded_frame()

            status = get_model_status()
            engine.execution_enabled = (status == "ready")

            await websocket.send_json({
                "stable_predictions": engine.stable_predictions,
                "raw_predictions": engine.raw_predictions,
                "record_mode": engine.record_mode,
                "collected": engine.collected_count,
                "target": engine.samples_to_collect,
                "classes": engine.predictor.class_labels if engine.predictor else [],
                "sample_counts": get_sample_counts(),
                "model_status": status,
                "frame": frame
            })

            await asyncio.sleep(0.1)

    except WebSocketDisconnect:
        pass

