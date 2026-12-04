"""
Tests unitarios para el soporte in-process de yt-dlp + QuickJS en Android (sin ffmpeg).
"""

from __future__ import annotations

import sys
from types import SimpleNamespace
from typing import Self
from unittest.mock import AsyncMock, MagicMock

import pytest


def test_ytdlp_adapter_available_via_python_module(monkeypatch: pytest.MonkeyPatch) -> None:
	"""Si no hay binario CLI pero el módulo yt_dlp es importable, is_available debe ser True."""
	from app.infrastructure.binaries import manager, ytdlp

	monkeypatch.setattr(manager, "find_binary", lambda _name: None)
	monkeypatch.setitem(sys.modules, "yt_dlp", SimpleNamespace(YoutubeDL=MagicMock()))

	adapter = ytdlp.YtDlpAdapter()
	assert adapter.is_available is True


def test_ensure_and_update_ytdlp_noop_on_android(monkeypatch: pytest.MonkeyPatch) -> None:
	"""En Android no debe intentar descargar ni actualizar binarios desde GitHub Releases."""
	from app.infrastructure.binaries import manager, ytdlp

	monkeypatch.setattr(manager, "is_android", lambda: True)
	monkeypatch.setattr(manager, "find_binary", lambda _name: None)

	assert ytdlp.ensure_ytdlp() is None
	assert ytdlp.update_ytdlp() is False


@pytest.mark.asyncio
async def test_ytdlp_adapter_get_stream_url_uses_python_module_and_quickjs(
	monkeypatch: pytest.MonkeyPatch,
) -> None:
	"""En modo módulo Python debe usar format='ba/b' y js_runtimes={'quickjs': {'path': ...}}."""
	from app.infrastructure.binaries import manager, ytdlp

	monkeypatch.setattr(manager, "find_binary", lambda _name: None)
	monkeypatch.setenv("ROCKOLA_QJS_BIN", "/data/app/lib/arm64/libqjs.so")

	captured_opts: dict[str, object] = {}

	class FakeYdl:
		def __init__(self, opts: dict[str, object]) -> None:
			captured_opts.update(opts)

		def __enter__(self) -> Self:
			return self

		def __exit__(self, *_args: object) -> None:
			return None

		def extract_info(self, url: str, download: bool = False) -> dict[str, object]:
			assert download is False
			assert url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
			return {"url": "https://rr1---sn.googlevideo.com/videoplayback?mime=audio/webm"}

	monkeypatch.setitem(sys.modules, "yt_dlp", SimpleNamespace(YoutubeDL=FakeYdl))

	adapter = ytdlp.YtDlpAdapter()
	direct = await adapter.get_stream_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

	assert direct == "https://rr1---sn.googlevideo.com/videoplayback?mime=audio/webm"
	assert captured_opts.get("format") == "ba/b"
	assert captured_opts.get("noplaylist") is True
	assert captured_opts.get("js_runtimes") == {"quickjs": {"path": "/data/app/lib/arm64/libqjs.so"}}


@pytest.mark.asyncio
async def test_ytdlp_adapter_fetch_metadata_uses_python_module(monkeypatch: pytest.MonkeyPatch) -> None:
	"""fetch_metadata debe extraer título, artista y duración usando yt_dlp cuando no hay CLI."""
	from app.infrastructure.binaries import manager, ytdlp

	monkeypatch.setattr(manager, "find_binary", lambda _name: None)
	monkeypatch.delenv("ROCKOLA_QJS_BIN", raising=False)

	class FakeYdl:
		def __init__(self, _opts: dict[str, object]) -> None:
			pass

		def __enter__(self) -> Self:
			return self

		def __exit__(self, *_args: object) -> None:
			return None

		def extract_info(self, _url: str, download: bool = False) -> dict[str, object]:
			assert download is False
			return {
				"title": "Tema de Prueba",
				"uploader": "Carpincho Band",
				"duration": 185,
			}

	monkeypatch.setitem(sys.modules, "yt_dlp", SimpleNamespace(YoutubeDL=FakeYdl))

	adapter = ytdlp.YtDlpAdapter()
	meta = await adapter.fetch_metadata("https://www.youtube.com/watch?v=abc123")

	assert meta is not None
	assert meta["title"] == "Tema de Prueba"
	assert meta["artist"] == "Carpincho Band"
	assert meta["duration_str"] == "3:05"
	assert meta["duration"] == 185


@pytest.mark.asyncio
async def test_android_controller_load_file_resolves_http_url_via_ytdlp(monkeypatch: pytest.MonkeyPatch) -> None:
	"""AndroidPlayerController.load_file debe resolver URLs externas vía ytdlp_service antes de pasarlas a ExoPlayer."""
	from app.infrastructure.mpv import android_controller

	kotlin_player = MagicMock()
	monkeypatch.setattr(android_controller, "resolve_native_android_player", lambda: kotlin_player)

	fake_ytdlp = MagicMock()
	fake_ytdlp.get_stream_url = AsyncMock(return_value="https://rr1---sn.googlevideo.com/audio.webm")
	fake_state = SimpleNamespace(ytdlp_service=fake_ytdlp)

	ctrl = android_controller.AndroidPlayerController(state_ref=fake_state, native_player=kotlin_player)
	await ctrl.load_file("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

	fake_ytdlp.get_stream_url.assert_awaited_once_with("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
	kotlin_player.loadFile.assert_called_once_with("https://rr1---sn.googlevideo.com/audio.webm")
