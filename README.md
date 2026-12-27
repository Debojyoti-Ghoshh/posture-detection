# Posture Detector

A small full-stack posture MVP using a browser webcam, FastAPI WebSockets, and
MediaPipe Tasks pose landmarks.

## Run locally

1. Install Python dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

2. Download the MediaPipe pose model:

   ```powershell
   python download_model.py
   ```

3. Start the server:

   ```powershell
   python -m uvicorn app:app --reload
   ```

4. Open `http://127.0.0.1:8000` and allow camera access.

## Run with Docker

Docker builds the image, installs the Python dependencies, and downloads the
MediaPipe model.

```powershell
docker compose up --build
```

Open `http://127.0.0.1:8000` and allow camera access.

To stop and remove the container:

```powershell
docker compose down
```

For the clearest result, stand sideways to the camera with your upper body
visible. The MVP reports shoulder/hip level, torso lean, and forward-head
offset. It is a posture aid, not a medical diagnosis.
