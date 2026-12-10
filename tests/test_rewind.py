"""
Tests unitarios y de integración (TDD) para el Rewind anual de La Rockola.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from app.core.container import AppContainer, set_container
from app.domain.playback.orchestrator import PlaybackOrchestrator
from app.infrastructure.db.connection import init_db
from app.infrastructure.db.repositories import FavoritesRepository, HistoryRepository, TrackRepository
from app.main import create_app


def _ts(year: int, month: int, day: int, hour: int = 12, minute: int = 0) -> float:
	return datetime(year, month, day, hour, minute, 0).timestamp()


def _create_orchestrator(tmp_path: Path, dummy_audio_file: Path) -> PlaybackOrchestrator:
	db_path = tmp_path / "rewind_test.db"
	init_db(db_path)
	orch = PlaybackOrchestrator(
		initial_dir=str(dummy_audio_file.parent),
		open_browser=False,
		db_path=db_path,
	)
	orch.mpv = MagicMock()
	orch.mpv.is_running = True
	orch.mpv.has_display = True
	orch.mpv.start = AsyncMock()
	orch.mpv.stop = AsyncMock()
	orch.mpv.load_file = AsyncMock()
	orch.mpv.set_pause = AsyncMock()
	orch.mpv.set_volume = AsyncMock()
	orch.mpv.set_mute = AsyncMock()
	orch.mpv.stop_playback = AsyncMock()
	return orch


def test_history_repository_get_rewind_plays_filters_range_and_joins_tracks(temp_db: Path) -> None:
	"""Verifica filtro [since, until) y LEFT JOIN con metadatos de tracks."""
	track_repo = TrackRepository(temp_db)
	history_repo = HistoryRepository(temp_db)

	track_repo.save(
		{
			"track_id": "trk-1",
			"path": "/music/soda-musica-ligera.mp3",
			"title": "De Música Ligera",
			"album": "Canción Animal",
			"artist": "Soda Stereo",
			"duration_str": "03:30",
		}
	)

	# 31 de diciembre del año anterior (debe quedar afuera)
	history_repo.add_play("trk-1", played_at=_ts(2025, 12, 31, 23, 59))
	# 1 de enero del año corriente (debe entrar)
	history_repo.add_play("trk-1", played_at=_ts(2026, 1, 1, 0, 5))
	# Anuncio radial (se filtra en orquestador o repo si no está en tracks)
	history_repo.add_play("/tmp/radio_announcement.mp3", played_at=_ts(2026, 2, 10, 15, 0))
	# Año siguiente (debe quedar afuera)
	history_repo.add_play("trk-1", played_at=_ts(2027, 1, 1, 0, 0))

	rows = history_repo.get_rewind_plays(_ts(2026, 1, 1, 0, 0), _ts(2027, 1, 1, 0, 0))
	assert len(rows) == 1
	assert rows[0]["track_id"] == "trk-1"
	assert rows[0]["artist"] == "Soda Stereo"
	assert rows[0]["title"] == "De Música Ligera"
	assert rows[0]["duration_str"] == "03:30"


def test_orchestrator_get_rewind_stats_aggregates_artists_tracks_and_summary(
	tmp_path: Path, dummy_audio_file: Path
) -> None:
	"""Verifica agregación anual por artistas, temas, minutos, mes pico y favoritos."""
	orch = _create_orchestrator(tmp_path, dummy_audio_file)
	track_repo = TrackRepository(orch.db_path)
	history_repo = HistoryRepository(orch.db_path)
	fav_repo = FavoritesRepository(orch.db_path)

	song_a = tmp_path / "persiana.mp3"
	song_b = tmp_path / "profugos.mp3"
	song_c = tmp_path / "seminare.mp3"
	song_a.write_bytes(dummy_audio_file.read_bytes())
	song_b.write_bytes(dummy_audio_file.read_bytes())
	# song_c deliberadamente no existe en disco para probar available=False con metadatos en DB

	track_repo.save(
		{
			"track_id": "id-a",
			"path": str(song_a),
			"title": "Persiana Americana",
			"album": "Signos",
			"artist": "Soda Stereo",
			"duration_str": "04:00",
		}
	)
	track_repo.save(
		{
			"track_id": "id-b",
			"path": str(song_b),
			"title": "Prófugos",
			"album": "Signos",
			"artist": "Soda Stereo",
			"duration_str": "05:00",
		}
	)
	track_repo.save(
		{
			"track_id": "id-c",
			"path": str(song_c),
			"title": "Seminare",
			"album": "Bicicleta",
			"artist": "Serú Girán",
			"duration_str": "03:00",
		}
	)

	fav_repo.add("id-a")
	orch.favorites = {"id-a"}
	orch.id_to_current_path = {"id-a": str(song_a), "id-b": str(song_b)}
	orch.tracks_cache = [
		{
			"path": str(song_a),
			"display_title": "Persiana Americana",
			"display_artist": "Soda Stereo",
			"album": "Signos",
			"duration_str": "04:00",
		},
		{
			"path": str(song_b),
			"display_title": "Prófugos",
			"display_artist": "Soda Stereo",
			"album": "Signos",
			"duration_str": "05:00",
		},
	]

	# Año previo ignorado
	history_repo.add_play("id-c", played_at=_ts(2025, 11, 15))
	# Año 2026: id-a x4 (Marzo), id-b x2 (Marzo y Abril), id-c x3 (Julio), anuncio radial x5
	for _ in range(4):
		history_repo.add_play("id-a", played_at=_ts(2026, 3, 10))
	history_repo.add_play("id-b", played_at=_ts(2026, 3, 11))
	history_repo.add_play("id-b", played_at=_ts(2026, 4, 2))
	for _ in range(3):
		history_repo.add_play("id-c", played_at=_ts(2026, 7, 20))
	for _ in range(5):
		history_repo.add_play(orch.radio_announcement_path, played_at=_ts(2026, 3, 12))

	stats = orch.get_rewind_stats(year=2026)

	assert stats["year"] == 2026
	assert stats["total_plays"] == 9
	# (4 * 4.0) + (2 * 5.0) + (3 * 3.0) = 35 minutos
	assert stats["total_minutes"] == 35
	assert stats["unique_tracks"] == 3
	assert stats["unique_artists"] == 2
	assert stats["peak_month"] == {"month": 3, "plays": 5}
	assert stats["favorites_in_top_count"] == 1

	assert [t["title"] for t in stats["top_tracks"]] == ["Persiana Americana", "Seminare", "Prófugos"]
	assert stats["top_tracks"][0]["play_count"] == 4
	assert stats["top_tracks"][0]["available"] is True
	assert stats["top_tracks"][0]["is_favorite"] is True
	assert stats["top_tracks"][1]["available"] is False

	assert len(stats["top_artists"]) == 2
	assert stats["top_artists"][0]["artist"] == "Soda Stereo"
	assert stats["top_artists"][0]["play_count"] == 6
	assert stats["top_artists"][0]["track_count"] == 2
	assert stats["top_artists"][0]["top_track_title"] == "Persiana Americana"
	assert stats["top_artists"][0]["cover_path"] == str(song_a)
	assert stats["top_artists"][1]["artist"] == "Serú Girán"
	assert stats["top_artists"][1]["play_count"] == 3


def test_rewind_api_endpoint_returns_yearly_stats(tmp_path: Path, dummy_audio_file: Path) -> None:
	"""Verifica que GET /rewind y /api/v1/rewind devuelven las estadísticas del año solicitado."""
	orch = _create_orchestrator(tmp_path, dummy_audio_file)
	track_repo = TrackRepository(orch.db_path)
	history_repo = HistoryRepository(orch.db_path)

	track_repo.save(
		{
			"track_id": "id-link",
			"path": "https://youtu.be/demo",
			"title": "La Balada del Diablo y la Muerte",
			"album": "Despedazado",
			"artist": "La Renga",
			"duration_str": "05:30",
		}
	)
	history_repo.add_play("id-link", played_at=_ts(2026, 5, 25))
	history_repo.add_play("id-link", played_at=_ts(2026, 5, 26))

	container = AppContainer(db_path=orch.db_path, orchestrator=orch)
	set_container(container)
	client = TestClient(create_app())

	res = client.get("/rewind?year=2026")
	assert res.status_code == 200
	body = res.json()
	assert body["status"] == "ok"
	assert body["data"]["year"] == 2026
	assert body["data"]["total_plays"] == 2
	assert body["data"]["top_artists"][0]["artist"] == "La Renga"

	res_v1 = client.get("/api/v1/rewind?year=2025")
	assert res_v1.status_code == 200
	assert res_v1.json()["data"]["total_plays"] == 0
	assert res_v1.json()["data"]["top_tracks"] == []
	assert res_v1.json()["data"]["peak_month"] is None
