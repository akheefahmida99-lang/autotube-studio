from datetime import datetime, timezone
from pathlib import Path
import json
import uuid
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


DEFAULT_CHANNEL = {
    "name": "My YouTube Channel",
    "handle": "@mychannel",
    "niche": "Tech, AI & Creator Tips",
    "audience": "Bangla & English speaking learners",
    "language": "Bangla + English (Bilingual)",
    "goals": "Grow consistent views, high retention, and viral packaging",
    "voice_notes": "Friendly, practical, direct, no fake claims.",
}


class MeetingStore:
    """In-memory + best-effort JSON store for Zoom Meeting feed, channel profile, and agent states."""

    def __init__(self, root: Path, agent_ids: list[str]):
        self.state_file = root / "data" / "studio_state.json"
        self.channel: dict[str, str] = dict(DEFAULT_CHANNEL)
        self.feed: list[dict[str, Any]] = []
        self.agent_states: dict[str, dict[str, Any]] = {
            aid: {"status": "idle", "last_task": "Ready in meeting", "updated_at": _now_iso()}
            for aid in agent_ids
        }
        self._load()
        if not self.feed:
            self.add_message(
                sender_id="director",
                sender_name="Meeting Director",
                sender_role="AutoTube Lead",
                text=(
                    "স্বাগতম AutoTube AI Zoom মিটিং রুমে! এখানে ১১ জন AI এজেন্ট বাংলা ও ইংরেজিতে "
                    "আপনার চ্যানেল নিয়ে কাজ করার জন্য প্রস্তুত। মাইক বাটনে ট্যাপ করে ভয়েসে অথবা লিখে কমান্ড দিন।"
                ),
                spoken_text="স্বাগতম অটোটিউব এআই মিটিং রুমে। আমি মিটিং ডিরেক্টর, আপনার কমান্ডের জন্য প্রস্তুত।",
                kind="director",
            )

    def _load(self) -> None:
        try:
            if self.state_file.exists():
                raw = json.loads(self.state_file.read_text(encoding="utf-8"))
                if isinstance(raw.get("channel"), dict):
                    self.channel.update(raw["channel"])
                if isinstance(raw.get("feed"), list):
                    self.feed = raw["feed"][-80:]
        except Exception:
            pass

    def _save(self) -> None:
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            payload = {"channel": self.channel, "feed": self.feed[-80:]}
            self.state_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_channel(self) -> dict[str, str]:
        return dict(self.channel)

    def update_channel(self, data: dict[str, Any]) -> dict[str, str]:
        for k in DEFAULT_CHANNEL:
            if k in data and isinstance(data[k], str):
                self.channel[k] = data[k].strip()
        self._save()
        return self.get_channel()

    def set_agent_state(self, agent_id: str, status: str, last_task: str = "") -> None:
        if agent_id in self.agent_states:
            self.agent_states[agent_id] = {
                "status": status,
                "last_task": (last_task or self.agent_states[agent_id].get("last_task", ""))[:140],
                "updated_at": _now_iso(),
            }

    def add_message(
        self,
        sender_id: str,
        sender_name: str,
        sender_role: str,
        text: str,
        spoken_text: str = "",
        kind: str = "agent",
    ) -> dict[str, Any]:
        msg = {
            "id": str(uuid.uuid4())[:8],
            "timestamp": _now_iso(),
            "sender_id": sender_id,
            "sender_name": sender_name,
            "sender_role": sender_role,
            "text": text,
            "spoken_text": spoken_text or text[:280],
            "kind": kind,
        }
        self.feed.append(msg)
        self.feed = self.feed[-80:]
        self._save()
        return msg

    def clear_feed(self) -> None:
        self.feed = []
        self._save()
