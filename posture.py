from dataclasses import dataclass
from math import atan2, degrees
from typing import Any


@dataclass
class PostureAnalysis:
    score: int
    status: str
    feedback: list[str]
    metrics: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "status": self.status,
            "feedback": self.feedback,
            "metrics": self.metrics,
        }


def _visibility(landmark: dict[str, float]) -> float:
    return float(landmark.get("visibility", 0.0))


def _visible(landmark: dict[str, float]) -> bool:
    return _visibility(landmark) >= 0.5


def _angle_from_vertical(a: dict[str, float], b: dict[str, float]) -> float:
    dx = abs(float(b["x"]) - float(a["x"]))
    dy = abs(float(b["y"]) - float(a["y"]))
    return degrees(atan2(dx, dy)) if dy > 0 else 90.0


def analyze_pose(landmarks: list[dict[str, float]]) -> PostureAnalysis:
    if len(landmarks) < 29:
        return PostureAnalysis(
            score=0,
            status="no_pose",
            feedback=["Move into view so your full upper body is visible."],
            metrics={},
        )

    left_score = sum(
        _visibility(landmarks[index]) for index in (7, 11, 23)
    ) / 3
    right_score = sum(
        _visibility(landmarks[index]) for index in (8, 12, 24)
    ) / 3
    right_side = right_score > left_score
    ear_index = 8 if right_side else 7
    shoulder_index = 12 if right_side else 11
    hip_index = 24 if right_side else 23

    left_shoulder = landmarks[11]
    right_shoulder = landmarks[12]
    left_hip = landmarks[23]
    right_hip = landmarks[24]
    ear = landmarks[ear_index]
    shoulder = landmarks[shoulder_index]
    hip = landmarks[hip_index]

    shoulder_tilt = (
        abs(float(left_shoulder["y"]) - float(right_shoulder["y"]))
        if _visible(left_shoulder) and _visible(right_shoulder)
        else 0.0
    )
    hip_tilt = (
        abs(float(left_hip["y"]) - float(right_hip["y"]))
        if _visible(left_hip) and _visible(right_hip)
        else 0.0
    )
    forward_head_offset = (
        abs(float(ear["x"]) - float(shoulder["x"]))
        if _visible(ear) and _visible(shoulder)
        else 0.0
    )
    torso_angle = (
        _angle_from_vertical(shoulder, hip)
        if _visible(shoulder) and _visible(hip)
        else 0.0
    )

    score = 100
    feedback: list[str] = []

    if forward_head_offset > 0.065:
        score -= 25
        feedback.append("Bring your head back over your shoulders.")

    if torso_angle > 15:
        score -= 30
        feedback.append("Open your chest and straighten your torso.")

    if shoulder_tilt > 0.035:
        score -= 20
        feedback.append("Level your shoulders.")

    if hip_tilt > 0.035:
        score -= 15
        feedback.append("Keep your hips level.")

    if not feedback:
        feedback.append("Good posture. Keep it up!")

    score = max(0, score)
    status = "good" if score >= 80 else "adjust"

    return PostureAnalysis(
        score=score,
        status=status,
        feedback=feedback,
        metrics={
            "forward_head_offset": round(forward_head_offset, 3),
            "torso_angle": round(torso_angle, 1),
            "shoulder_tilt": round(shoulder_tilt, 3),
            "hip_tilt": round(hip_tilt, 3),
        },
    )
