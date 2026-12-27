import asyncio
import base64
import binascii
from contextlib import asynccontextmanager
import json
from pathlib import Path
import threading

import cv2
import mediapipe as mp
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
#from __future__ import annotations
from posture import analyze_pose


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "pose_landmarker_full.task"
STATIC_DIR = BASE_DIR / "static"
MAX_DECODED_BYTES = 2 * 1024 * 1024

landmarker_lock = threading.Lock()


def create_pose_landmarker() -> vision.PoseLandmarker:
    if not MODEL_PATH.exists():
        raise RuntimeError(
            f"Pose model not found at {MODEL_PATH}. "
            "Run `python download_model.py` first."
        )

    options = vision.PoseLandmarkerOptions(
        base_options=python.BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=vision.RunningMode.IMAGE,
        num_poses=1,
        min_pose_detection_confidence=0.3,
        min_pose_presence_confidence=0.3,
        min_tracking_confidence=0.3,
    )
    return vision.PoseLandmarker.create_from_options(options)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pose_landmarker = create_pose_landmarker()
    try:
        yield
    finally:
        landmarker = getattr(app.state, "pose_landmarker", None)
        if landmarker is not None:
            landmarker.close()


app = FastAPI(title="Posture Detector", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def decode_frame(data_url: str) -> cv2.typing.MatLike:
    if "," not in data_url:
        raise ValueError("Frame must be a base64 data URL.")

    encoded = data_url.split(",", 1)[1].strip()
    # Rough upper-bound guard before decoding
    if len(encoded) > int(MAX_DECODED_BYTES * 1.4) + 16:
        raise ValueError("Frame exceeds the 2 MB size limit.")

    try:
        frame_bytes = base64.b64decode(encoded, validate=True)
    except binascii.Error as error:
        raise ValueError("Frame contains invalid base64 data.") from error

    if len(frame_bytes) > MAX_DECODED_BYTES:
        raise ValueError("Frame exceeds the 2 MB size limit.")

    frame = cv2.imdecode(np.frombuffer(frame_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Frame could not be decoded.")
    return frame


def detect_pose(
    landmarker: vision.PoseLandmarker, frame: cv2.typing.MatLike
) -> list[dict[str, float]]:
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

    with landmarker_lock:
        result = landmarker.detect(mp_image)

    if not result.pose_landmarks:
        return []

    return [
        {
            "x": float(landmark.x),
            "y": float(landmark.y),
            "z": float(landmark.z),
            "visibility": float(getattr(landmark, "visibility", 1.0)),
        }
        for landmark in result.pose_landmarks[0]
    ]


@app.get("/", response_class=FileResponse)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health() -> dict[str, bool]:
    return {"model_available": MODEL_PATH.exists()}


@app.websocket("/ws")
async def posture_socket(websocket: WebSocket) -> None:
    await websocket.accept()
    landmarker: vision.PoseLandmarker = websocket.app.state.pose_landmarker

    try:
        while True:
            message = await websocket.receive_text()
            try:
                payload = json.loads(message)
                frame = decode_frame(payload["frame"])
            except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
                await websocket.send_json({"error": str(error)})
                continue

            landmarks = await asyncio.to_thread(detect_pose, landmarker, frame)
            analysis = analyze_pose(landmarks)
            await websocket.send_json(
                {
                    "landmarks": landmarks,
                    "score": analysis.score,
                    "status": analysis.status,
                    "feedback": analysis.feedback,
                    "metrics": analysis.metrics,
                }
            )
    except WebSocketDisconnect:
        pass
