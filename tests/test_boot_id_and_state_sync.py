"""Pruebas TDD para boot_id en backend, GET /state, estado en POST /command, ping/pong WS y resume tras restore."""

from __future__ import annotations

import json
import time
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.domain.playback.orchestrator import PlaybackOrchestrator
from app.main import app


def _make_orchestrator(tmp_path: Path) -> PlaybackOrchestrator:
	orch = PlaybackOrchestrator(
		initial_dir=str(tmp_path),
		open_browser=False,
		db_path=tmp_path / "test.db",
		use_mpv=False,
	)
	orch.mpv.load_file = AsyncMock()
	orch.mpv.set_pause = AsyncMock()
	orch.mpv.set_mute = AsyncMock()
	orch.mpv.set_force_window = AsyncMock()
	orch.mpv.seek_absolute = AsyncMock()
	orch.mpv.start = AsyncMock()
	orch.mpv.is_running = True
	return orch


def test_orchestrator_generates_unique_boot_id_in_state(tmp_path: Path) -> None:
	orch1 = _make_orchestrator(tmp_path)
	orch2 = _make_orchestrator(tmp_path)

	state1 = orch1.get_full_state_dict()
	state2 = orch2.get_full_state_dict()

	assert isinstance(state1.get("boot_id"), str) and len(state1["boot_id"]) > 0
	assert isinstance(state2.get("boot_id"), str) and len(state2["boot_id"]) > 0
	assert state1["boot_id"] != state2["boot_id"]


def test_get_state_and_command_return_current_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
	from app.core.container import get_container

	orch = _make_orchestrator(tmp_path)
	track_path = str(tmp_path / "tema.mp3")
	(tmp_path / "tema.mp3").write_bytes(b"fake")
	container = get_container()
	monkeypatch.setattr(container, "orchestrator", orch)

	with TestClient(app) as client:
		res_state = client.get("/state")
		assert res_state.status_code == 200
		body_state = res_state.json()
		assert body_state["status"] == "ok"
		assert body_state["state"]["boot_id"] == orch.boot_id

		res_cmd = client.post("/command", json={"cmd": "play", "path": track_path})
		assert res_cmd.status_code == 200
		body_cmd = res_cmd.json()
		assert body_cmd["status"] == "ok"
		assert body_cmd["state"]["current_track"] == track_path
		assert body_cmd["state"]["paused"] is False


def test_websocket_responds_pong_to_ping(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
	from app.core.container import get_container

	orch = _make_orchestrator(tmp_path)
	container = get_container()
	monkeypatch.setattr(container, "orchestrator", orch)

	with TestClient(app) as client:
		with client.websocket_connect("/ws") as ws:
			initial = ws.receive_json()
			assert initial["type"] == "state_update"
			ws.send_text(json.dumps({"type": "ping"}))
			pong = None
			for _ in range(5):
				msg = ws.receive_json()
				if msg.get("type") == "pong":
					pong = msg
					break
			assert pong == {"type": "pong"}


@pytest.mark.asyncio
async def test_set_pause_false_after_session_restore_loads_track(
	tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
	monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
	track_path = str(tmp_path / "restored.mp3")
	(tmp_path / "restored.mp3").write_bytes(b"fake")

	orch1 = _make_orchestrator(tmp_path)
	orch1.current_track = track_path
	orch1.time_pos = 42.0
	orch1.mpv_paused = False
	orch1.save_playback_session(force=True)

	orch2 = _make_orchestrator(tmp_path)
	assert orch2.restore_playback_session(max_age_sec=3600) is True
	assert orch2.current_track == track_path
	assert orch2.mpv_paused is True

	await orch2.set_pause(False)

	orch2.mpv.load_file.assert_awaited_once_with(track_path)
	orch2.mpv.set_pause.assert_awaited_with(False)
	orch2.mpv.seek_absolute.assert_awaited_once_with(42.0)
	assert orch2.mpv_paused is False


def test_expired_session_ttl_returns_false_and_changes_boot_id(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
	monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
	orch1 = _make_orchestrator(tmp_path)
	orch1.current_track = str(tmp_path / "old.mp3")
	orch1.save_playback_session(force=True)

	session_file = orch1._get_playback_session_path()
	data = json.loads(session_file.read_text(encoding="utf-8"))
	data["saved_at"] = time.time() - 99999
	session_file.write_text(json.dumps(data), encoding="utf-8")

	orch2 = _make_orchestrator(tmp_path)
	assert orch2.restore_playback_session(max_age_sec=3600) is False
	assert orch2.boot_id != orch1.boot_id
