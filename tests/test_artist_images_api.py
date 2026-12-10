"""Tests TDD para el servicio y endpoint de imágenes de artistas (Deezer + TheAudioDB)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.domain.artists.image_service import ArtistImageService
from app.infrastructure.db.migrations import apply_migrations
from app.main import create_app


def _make_mock_client(handler: Any) -> httpx.AsyncClient:
	return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.anyio
async def test_artist_image_service_uses_deezer_first_and_theaudiodb_for_fanart(tmp_path: Path) -> None:
	db_path = tmp_path / "rockola.db"
	apply_migrations(db_path)

	calls: list[str] = []

	def handler(request: httpx.Request) -> httpx.Response:
		calls.append(request.url.host)
		if request.url.host == "api.deezer.com":
			return httpx.Response(
				200,
				json={
					"data": [
						{
							"name": "Charly García Tribute",
							"picture_small": "https://dz/tribute_s.jpg",
							"picture_medium": "https://dz/tribute_m.jpg",
							"picture_big": "https://dz/tribute_b.jpg",
							"picture_xl": "https://dz/tribute_xl.jpg",
						},
						{
							"name": "Charly Garcia",
							"picture_small": "https://dz/charly_s.jpg",
							"picture_medium": "https://dz/charly_m.jpg",
							"picture_big": "https://dz/charly_b.jpg",
							"picture_xl": "https://dz/charly_xl.jpg",
						},
					]
				},
			)
		if request.url.host == "www.theaudiodb.com":
			return httpx.Response(
				200,
				json={
					"artists": [
						{
							"strArtist": "Charly García",
							"strArtistThumb": "https://tadb/thumb.jpg",
							"strArtistFanart": "https://tadb/fanart.jpg",
							"strArtistBanner": "https://tadb/banner.jpg",
						}
					]
				},
			)
		return httpx.Response(404)

	async with _make_mock_client(handler) as http_client:
		service = ArtistImageService(http_client=http_client)

		# 1. Rewind (include_fanart=False): solo pega a Deezer, no toca TheAudioDB
		res_profile = await service.get_artist_images("Charly García", include_fanart=False, db_path=db_path)
		assert res_profile["found"] is True
		assert res_profile["profile_url"] == "https://dz/charly_xl.jpg"
		assert res_profile["source"] == "deezer"
		assert calls == ["api.deezer.com"]

		# 2. Modo Fogón (include_fanart=True): reutiliza Deezer cacheado y consulta TheAudioDB solo por el fanart
		res_fanart = await service.get_artist_images("Charly García", include_fanart=True, db_path=db_path)
		assert res_fanart["found"] is True
		assert res_fanart["profile_url"] == "https://dz/charly_xl.jpg"
		assert res_fanart["backdrop_url"] == "https://tadb/fanart.jpg"
		assert res_fanart["source"] == "deezer+theaudiodb"
		assert calls == ["api.deezer.com", "www.theaudiodb.com"]

		# 3. Tercera consulta sale directo de SQLite sin llamadas HTTP
		res_cached = await service.get_artist_images("Charly García", include_fanart=True, db_path=db_path)
		assert res_cached["backdrop_url"] == "https://tadb/fanart.jpg"
		assert calls == ["api.deezer.com", "www.theaudiodb.com"]


@pytest.mark.anyio
async def test_artist_image_service_falls_back_to_theaudiodb_when_deezer_has_no_match(tmp_path: Path) -> None:
	db_path = tmp_path / "rockola.db"
	apply_migrations(db_path)

	def handler(request: httpx.Request) -> httpx.Response:
		if request.url.host == "api.deezer.com":
			return httpx.Response(200, json={"data": []})
		if request.url.host == "www.theaudiodb.com":
			return httpx.Response(
				200,
				json={
					"artists": [
						{
							"strArtist": "Banda Local",
							"strArtistThumb": "https://tadb/banda_thumb.jpg",
							"strArtistFanart": None,
							"strArtistBanner": None,
						}
					]
				},
			)
		return httpx.Response(404)

	async with _make_mock_client(handler) as http_client:
		service = ArtistImageService(http_client=http_client)
		res = await service.get_artist_images("Banda Local feat. Invitado", include_fanart=False, db_path=db_path)

	assert res["found"] is True
	assert res["profile_url"] == "https://tadb/banda_thumb.jpg"
	assert res["backdrop_url"] == "https://tadb/banda_thumb.jpg"
	assert res["source"] == "theaudiodb"


@pytest.mark.anyio
async def test_artist_image_service_skips_placeholder_artists(tmp_path: Path) -> None:
	db_path = tmp_path / "rockola.db"
	apply_migrations(db_path)

	called = False

	def handler(_request: httpx.Request) -> httpx.Response:
		nonlocal called
		called = True
		return httpx.Response(200, json={"data": []})

	async with _make_mock_client(handler) as http_client:
		service = ArtistImageService(http_client=http_client)
		res = await service.get_artist_images("Desconocido", include_fanart=True, db_path=db_path)

	assert res["found"] is False
	assert res["profile_url"] is None
	assert res["backdrop_url"] is None
	assert called is False


def test_artists_image_api_endpoint(tmp_path: Path, isolate_container: Any, monkeypatch: pytest.MonkeyPatch) -> None:
	db_path = tmp_path / "rockola.db"
	apply_migrations(db_path)
	isolate_container.db_path = db_path

	async def fake_get_artist_images(
		artist: str,
		*,
		include_fanart: bool = False,
		db_path: Any = None,
	) -> dict[str, Any]:
		return {
			"artist": artist,
			"found": True,
			"source": "deezer+theaudiodb" if include_fanart else "deezer",
			"profile_url": "https://dz/xl.jpg",
			"backdrop_url": "https://tadb/fanart.jpg" if include_fanart else "https://dz/xl.jpg",
			"sizes": {
				"small": "https://dz/s.jpg",
				"medium": "https://dz/m.jpg",
				"big": "https://dz/b.jpg",
				"xl": "https://dz/xl.jpg",
			},
			"fanart_url": "https://tadb/fanart.jpg" if include_fanart else None,
			"banner_url": None,
		}

	class FakeService:
		async def get_artist_images(
			self, artist: str, *, include_fanart: bool = False, db_path: Any = None
		) -> dict[str, Any]:
			return await fake_get_artist_images(artist, include_fanart=include_fanart, db_path=db_path)

	monkeypatch.setattr("app.api.artists.get_artist_image_service", lambda: FakeService())

	client = TestClient(create_app())
	res = client.get("/api/artists/image", params={"artist": "Gustavo Cerati", "include_fanart": "true"})
	assert res.status_code == 200
	data = res.json()
	assert data["found"] is True
	assert data["backdrop_url"] == "https://tadb/fanart.jpg"

	res_v1 = client.get("/api/v1/artists/image", params={"artist": "Gustavo Cerati"})
	assert res_v1.status_code == 200
	assert res_v1.json()["profile_url"] == "https://dz/xl.jpg"
