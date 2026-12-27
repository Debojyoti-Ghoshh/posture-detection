const video = document.getElementById("video");
const canvas = document.getElementById("canvas");
const context = canvas.getContext("2d");
const historyCanvas = document.getElementById("history");
const historyContext = historyCanvas ? historyCanvas.getContext("2d") : null;
const scoreElement = document.getElementById("score");
const statusElement = document.getElementById("status");
const feedbackElement = document.getElementById("feedback");
const messageElement = document.getElementById("message");
const startButton = document.getElementById("start");
const stopButton = document.getElementById("stop");

const connections = [
  [0, 1], [1, 2], [2, 3], [3, 7],
  [0, 4], [4, 5], [5, 6], [6, 8], [9, 10],
  [11, 12], [11, 13], [13, 15], [15, 17], [15, 19],
  [15, 21], [17, 19], [12, 14], [14, 16], [16, 18],
  [16, 20], [16, 22], [18, 20], [11, 23], [12, 24],
  [23, 24], [23, 25], [25, 27], [27, 29], [29, 31],
  [27, 31], [24, 26], [26, 28], [28, 30], [30, 32],
  [28, 32]
];

const captureCanvas = document.createElement("canvas");
captureCanvas.width = 640;
captureCanvas.height = 480;
const captureContext = captureCanvas.getContext("2d");

const scoreHistory = [];
let stream = null;
let socket = null;
let timer = null;
let processing = false;
let monitoring = false;

function setControls(isMonitoring) {
  startButton.disabled = isMonitoring;
  stopButton.disabled = !isMonitoring;
}

function clearHistoryGraph() {
  scoreHistory.length = 0;
  if (!historyContext || !historyCanvas) return;
  historyContext.clearRect(0, 0, historyCanvas.width, historyCanvas.height);
}

function drawScoreGraph(score) {
  if (!historyContext || !historyCanvas || typeof score !== "number" || Number.isNaN(score)) {
    return;
  }

  scoreHistory.push(Math.max(0, Math.min(100, score)));
  if (scoreHistory.length > 60) {
    scoreHistory.shift();
  }

  const { width, height } = historyCanvas;
  historyContext.clearRect(0, 0, width, height);

  // Subtle baseline guide at score 80
  const guideY = height - (80 / 100) * (height - 12) - 6;
  historyContext.strokeStyle = "rgba(159, 176, 197, 0.25)";
  historyContext.lineWidth = 1;
  historyContext.beginPath();
  historyContext.moveTo(0, guideY);
  historyContext.lineTo(width, guideY);
  historyContext.stroke();

  if (scoreHistory.length < 2) return;

  historyContext.strokeStyle = "#68d391";
  historyContext.lineWidth = 2;
  historyContext.beginPath();

  scoreHistory.forEach((value, idx) => {
    const x = (idx / (scoreHistory.length - 1)) * (width - 8) + 4;
    const y = height - (value / 100) * (height - 12) - 6;
    if (idx === 0) historyContext.moveTo(x, y);
    else historyContext.lineTo(x, y);
  });
  historyContext.stroke();
}

function resetMonitoringUI() {
  scoreElement.textContent = "--";
  statusElement.textContent = "Waiting";
  statusElement.style.background = "#26374c";
  feedbackElement.replaceChildren();

  const initialFeedback = document.createElement("li");
  initialFeedback.textContent = "Start monitoring to begin.";
  feedbackElement.append(initialFeedback);
  messageElement.textContent = "Monitoring stopped.";
  clearHistoryGraph();
  setControls(false);
}

function connectSocket() {
  const protocol = location.protocol === "https:" ? "wss:" : "ws:";
  const activeSocket = new WebSocket(`${protocol}//${location.host}/ws`);
  socket = activeSocket;

  activeSocket.onopen = () => {
    if (!monitoring || socket !== activeSocket) return;
    messageElement.textContent = "Camera ready.";
    timer = setInterval(sendFrame, 150);
  };

  activeSocket.onmessage = (event) => {
    if (!monitoring || socket !== activeSocket) return;
    const result = JSON.parse(event.data);
    processing = false;

    if (result.error) {
      messageElement.textContent = result.error;
      return;
    }

    updateResult(result);
  };

  activeSocket.onerror = () => {
    if (!monitoring || socket !== activeSocket) return;
    messageElement.textContent = "WebSocket connection failed.";
  };

  activeSocket.onclose = () => {
    if (socket !== activeSocket) return;
    processing = false;
    clearInterval(timer);
    timer = null;
    socket = null;
  };
}

function sendFrame() {
  if (!socket || socket.readyState !== WebSocket.OPEN || processing) return;
  if (!video.videoWidth || !video.videoHeight) return;

  processing = true;
  captureContext.drawImage(video, 0, 0, captureCanvas.width, captureCanvas.height);
  socket.send(JSON.stringify({
    frame: captureCanvas.toDataURL("image/jpeg", 0.7)
  }));
}

function updateResult(result) {
  scoreElement.textContent = result.score;
  statusElement.textContent =
    result.status === "good" ? "Good posture" : "Adjust posture";
  statusElement.style.background =
    result.status === "good" ? "#226a45" : "#7a5425";

  feedbackElement.replaceChildren(
    ...result.feedback.map((item) => {
      const li = document.createElement("li");
      li.textContent = item;
      return li;
    })
  );

  drawPose(result.landmarks);
  drawScoreGraph(result.score);
}

function drawPose(landmarks) {
  context.clearRect(0, 0, canvas.width, canvas.height);
  if (!Array.isArray(landmarks) || !landmarks.length) return;

  context.strokeStyle = "#6ee7b7";
  context.lineWidth = 3;

  for (const [start, end] of connections) {
    const a = landmarks[start];
    const b = landmarks[end];
    if (!a || !b) continue;
    if ((a.visibility ?? 1) < 0.2 || (b.visibility ?? 1) < 0.2) continue;

    context.beginPath();
    context.moveTo(a.x * canvas.width, a.y * canvas.height);
    context.lineTo(b.x * canvas.width, b.y * canvas.height);
    context.stroke();
  }

  for (let index = 0; index < landmarks.length; index += 1) {
    const point = landmarks[index];
    if (!point || (point.visibility ?? 1) < 0.2) continue;

    context.fillStyle =
      index <= 10 ? "#f472b6" : index <= 22 ? "#facc15" : "#60a5fa";
    context.beginPath();
    context.arc(
      point.x * canvas.width,
      point.y * canvas.height,
      5,
      0,
      Math.PI * 2
    );
    context.fill();
  }
}

async function startCamera() {
  if (monitoring) return;
  monitoring = true;
  setControls(true);
  clearHistoryGraph();
  messageElement.textContent = "Starting camera...";

  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 480, facingMode: "user" },
      audio: false
    });

    if (!monitoring) {
      stream.getTracks().forEach((track) => track.stop());
      stream = null;
      return;
    }

    video.srcObject = stream;
    await video.play();
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    connectSocket();
  } catch (error) {
    if (!monitoring) return;
    monitoring = false;
    setControls(false);
    messageElement.textContent = `Camera error: ${error.message}`;
  }
}

function stopMonitoring() {
  monitoring = false;
  clearInterval(timer);
  timer = null;
  processing = false;

  if (socket) {
    socket.close();
    socket = null;
  }

  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
    stream = null;
  }

  video.pause();
  video.srcObject = null;
  context.clearRect(0, 0, canvas.width, canvas.height);
  resetMonitoringUI();
}

startButton.addEventListener("click", startCamera);
stopButton.addEventListener("click", stopMonitoring);
