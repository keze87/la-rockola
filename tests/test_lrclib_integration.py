"""Tests TDD para la integración de LRCLIB (solo letras sincronizadas) y el fallback de /lrc."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.domain.lyrics.lrclib_client import LrcLibClient
from app.domain.lyrics.service import resolve_playback_lrc
from app.infrastructure.db.migrations import apply_migrations
from app.infrastructure.db.repositories import LyricsCacheRepository
from app.main import create_app


def _make_mock_client(handler: Any) -> httpx.AsyncClient:
	return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.anyio
async def test_lrclib_client_exact_get_returns_synced_lyrics_and_sends_user_agent() -> None:
	seen_headers: dict[str, str] = {}
	seen_params: dict[str, str] = {}

	def handler(request: httpx.Request) -> httpx.Response:
		seen_headers.update(dict(request.headers))
		seen_params.update(dict(request.url.params))
		assert request.url.path == "/api/get"
		return httpx.Response(
			200,
			json={
				"id": 42,
				"trackName": "De Música Ligera",
				"artistName": "Soda Stereo",
				"albumName": "Canción Animal",
				"duration": 212,
				"syncedLyrics": "[00:12.00]Ella durmió al calor de las masas",
				"plainLyrics": "Ella durmió al calor de las masas",
			},
		)

	async with _make_mock_client(handler) as http_client:
		client = LrcLibClient(http_client=http_client)
		res = await client.fetch_synced_lyrics(
			title="De Música Ligera",
			artist="Soda Stereo",
			album="Canción Animal",
			duration=212,
		)

	assert res is not None
	assert res.synced_lyrics == "[00:12.00]Ella durmió al calor de las masas"
	assert "LaRockolaDelCarpincho" in seen_headers.get("user-agent", "")
	assert seen_params["artist_name"] == "Soda Stereo"
	assert seen_params["track_name"] == "De Música Ligera"
	assert seen_params["duration"] == "212"


@pytest.mark.anyio
async def test_lrclib_client_ignores_plain_lyrics_only_and_uses_search_fallback_by_duration() -> None:
	calls: list[str] = []

	def handler(request: httpx.Request) -> httpx.Response:
		calls.append(request.url.path)
		if request.url.path == "/api/get":
			# Devuelve solo plainLyrics (debe descartarse y pasar a /api/search)
			return httpx.Response(
				200,
				json={
					"trackName": "Seminare",
					"artistName": "Serú Girán",
					"duration": 200,
					"syncedLyrics": None,
					"plainLyrics": "Quiero ver quiero entrar",
				},
			)
		if request.url.path == "/api/search":
			return httpx.Response(
				200,
				json=[
					{"id": 1, "duration": 260, "syncedLyrics": "[00:01.00]En vivo larga"},
					{"id": 2, "duration": 201, "syncedLyrics": "[00:05.00]Estudio exacta"},
					{"id": 3, "duration": 200, "syncedLyrics": None, "plainLyrics": "Solo texto plano"},
				],
			)
		return httpx.Response(404)

	async with _make_mock_client(handler) as http_client:
		client = LrcLibClient(http_client=http_client)
		res = await client.fetch_synced_lyrics(title="Seminare", artist="Serú Girán", duration=200)

	assert calls == ["/api/get", "/api/search"]
	assert res is not None
	assert res.synced_lyrics == "[00:05.00]Estudio exacta"


@pytest.mark.anyio
async def test_lrclib_client_returns_none_when_only_plain_lyrics_exist_everywhere() -> None:
	def handler(request: httpx.Request) -> httpx.Response:
		if request.url.path == "/api/get":
			return httpx.Response(404)
		return httpx.Response(
			200,
			json=[{"id": 1, "duration": 180, "syncedLyrics": "   ", "plainLyrics": "Solo letra plana"}],
		)

	async with _make_mock_client(handler) as http_client:
		client = LrcLibClient(http_client=http_client)
		res, is_transient_error = await client.fetch_synced_lyrics_with_status(
			title="Tema", artist="Artista", duration=180
		)

	assert res is None
	assert is_transient_error is False


@pytest.mark.anyio
async def test_resolve_playback_lrc_caches_hit_in_sqlite_and_does_not_cache_transient_errors(tmp_path: Path) -> None:
	db_path = tmp_path / "rockola.db"
	apply_migrations(db_path)

	call_count = 0

	def ok_handler(request: httpx.Request) -> httpx.Response:
		nonlocal call_count
		call_count += 1
		return httpx.Response(
			200,
			json={"syncedLyrics": "[00:02.00]Río Paraná", "duration": 180},
		)

	async with _make_mock_client(ok_handler) as http_client:
		lrc1 = await resolve_playback_lrc(
			title="Orilla",
			artist="Carpincho",
			duration=180,
			db_path=db_path,
			lrclib_client=LrcLibClient(http_client=http_client),
		)
		lrc2 = await resolve_playback_lrc(
			title="Orilla",
			artist="Carpincho",
			duration=180,
			db_path=db_path,
			lrclib_client=LrcLibClient(http_client=http_client),
		)

	assert lrc1 == "[00:02.00]Río Paraná"
	assert lrc2 == "[00:02.00]Río Paraná"
	assert call_count == 1

	# Error transitorio de red NO debe quedar cacheado como not_found
	def err_handler(_request: httpx.Request) -> httpx.Response:
		raise httpx.ConnectTimeout("timeout")

	async with _make_mock_client(err_handler) as err_http:
		lrc_err = await resolve_playback_lrc(
			title="SinRed",
			artist="Artista",
			duration=190,
			db_path=db_path,
			lrclib_client=LrcLibClient(http_client=err_http),
		)

	assert lrc_err is None
	repo = LyricsCacheRepository(db_path)
	# Ninguna entrada cacheada para SinRed
	from app.domain.lyrics.lrclib_client import build_lyrics_cache_key

	assert repo.get(build_lyrics_cache_key("Artista", "SinRed", 190)) is None


def test_lrc_endpoint_prioritizes_local_file_and_falls_back_to_lrclib(
	tmp_path: Path, clean_state: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
	music_dir = tmp_path / "music"
	music_dir.mkdir()
	track_local = music_dir / "con_local.mp3"
	track_remote = music_dir / "sin_local.mp3"
	track_local.write_bytes(b"MP3")
	track_remote.write_bytes(b"MP3")
	(music_dir / "con_local.lrc").write_text("[00:01.00]Letra local prioritaria", encoding="utf-8")

	clean_state.tracks_cache = [
		{
			"path": str(track_local),
			"title": "Con Local",
			"artist": "Los Piojos",
			"album": "Tercer Arco",
			"duration_str": "03:20",
		},
		{
			"path": str(track_remote),
			"title": "Mariposa Tecknicolor",
			"artist": "Fito Páez",
			"album": "Circo Beat",
			"duration_str": "03:43",
		},
	]
	clean_state.path_to_id = {str(track_local): "id1", str(track_remote): "id2"}

	lrclib_calls = 0

	async def fake_resolve(
		title: str,
		artist: str,
		*,
		album: str | None = None,
		duration: int | None = None,
		db_path: Any = None,
		lrclib_client: Any = None,
	) -> str | None:
		nonlocal lrclib_calls
		lrclib_calls += 1
		assert title == "Mariposa Tecknicolor"
		assert artist == "Fito Páez"
		assert duration == 223
		return "[00:08.50]Todas las mañanas que viví"

	monkeypatch.setattr("app.domain.lyrics.service.resolve_playback_lrc", fake_resolve)

	client = TestClient(create_app())

	# 1. Con archivo local no consulta LRCLIB
	res_local = client.get("/lrc", params={"path": str(track_local)})
	assert res_local.status_code == 200
	assert "Letra local prioritaria" in res_local.text
	assert lrclib_calls == 0

	# 2. Sin archivo local cae a LRCLIB
	res_remote = client.get("/lrc", params={"path": str(track_remote)})
	assert res_remote.status_code == 200
	assert "Todas las mañanas que viví" in res_remote.text
	assert lrclib_calls == 1

	# 3. Ruta desconocida sigue devolviendo 404 sin consultar LRCLIB
	res_unknown = client.get("/lrc", params={"path": str(music_dir / "no_existe.mp3")})
	assert res_unknown.status_code == 404
	assert lrclib_calls == 1
