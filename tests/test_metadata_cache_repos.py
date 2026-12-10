"""Tests para la migración Rev 9 y los repositorios de caché de letras e imágenes de artistas."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from app.infrastructure.db.migrations import apply_migrations, get_current_schema_version
from app.infrastructure.db.repositories import ArtistImageCacheRepository, LyricsCacheRepository


def test_migration_rev_9_creates_cache_tables(tmp_path: Path) -> None:
	db_path = tmp_path / "rockola.db"
	version = apply_migrations(db_path)

	assert version >= 9
	assert get_current_schema_version(db_path) >= 9

	conn = sqlite3.connect(str(db_path))
	try:
		tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
		assert "artist_images_cache" in tables
		assert "lyrics_cache" in tables
	finally:
		conn.close()


def test_artist_image_cache_repository_roundtrip_merge_and_ttl(tmp_path: Path) -> None:
	db_path = tmp_path / "rockola.db"
	apply_migrations(db_path)
	repo = ArtistImageCacheRepository(db_path)

	now = 1_700_000_000.0
	repo.upsert(
		"charly garcia",
		artist_name="Charly García",
		deezer_checked=True,
		picture_small="https://dz/s.jpg",
		picture_medium="https://dz/m.jpg",
		picture_big="https://dz/b.jpg",
		picture_xl="https://dz/xl.jpg",
		updated_at=now,
	)

	cached = repo.get("charly garcia", now=now + 60)
	assert cached is not None
	assert cached["artist_name"] == "Charly García"
	assert cached["deezer_checked"] is True
	assert cached["theaudiodb_checked"] is False
	assert cached["picture_xl"] == "https://dz/xl.jpg"
	assert cached["fanart_url"] is None

	# Actualización parcial desde TheAudioDB no debe pisar las URLs de Deezer
	repo.upsert(
		"charly garcia",
		artist_name="Charly García",
		theaudiodb_checked=True,
		thumb_url="https://tadb/thumb.jpg",
		fanart_url="https://tadb/fanart.jpg",
		banner_url="https://tadb/banner.jpg",
		updated_at=now + 120,
	)

	merged = repo.get("charly garcia", now=now + 180)
	assert merged is not None
	assert merged["deezer_checked"] is True
	assert merged["theaudiodb_checked"] is True
	assert merged["picture_xl"] == "https://dz/xl.jpg"
	assert merged["fanart_url"] == "https://tadb/fanart.jpg"
	assert merged["banner_url"] == "https://tadb/banner.jpg"
	assert merged["thumb_url"] == "https://tadb/thumb.jpg"

	# Expiración de hit luego de 30 días
	assert repo.get("charly garcia", now=now + 120 + (31 * 86400)) is None

	# Entrada negativa (miss) expira antes (7 días)
	repo.upsert(
		"artista inexistente",
		artist_name="Artista Inexistente",
		deezer_checked=True,
		theaudiodb_checked=True,
		updated_at=now,
	)
	assert repo.get("artista inexistente", now=now + (2 * 86400)) is not None
	assert repo.get("artista inexistente", now=now + (8 * 86400)) is None


def test_lyrics_cache_repository_roundtrip_and_ttl(tmp_path: Path) -> None:
	db_path = tmp_path / "rockola.db"
	apply_migrations(db_path)
	repo = LyricsCacheRepository(db_path)

	now = time.time()
	repo.upsert(
		"key_1",
		artist="Soda Stereo",
		title="De Música Ligera",
		album="Canción Animal",
		duration_sec=212,
		synced_lrc="[00:10.00]Ella durmió al calor de las masas",
		source="lrclib",
		status="found",
		updated_at=now,
	)

	hit = repo.get("key_1", now=now + 3600)
	assert hit is not None
	assert hit["status"] == "found"
	assert hit["synced_lrc"] == "[00:10.00]Ella durmió al calor de las masas"
	assert "plain_lyrics" not in hit

	# Expiración de hit (30 días)
	assert repo.get("key_1", now=now + (31 * 86400)) is None

	# Miss cacheado expira a los 3 días
	repo.upsert(
		"key_miss",
		artist="Nadie",
		title="Instrumental",
		duration_sec=180,
		synced_lrc=None,
		source="lrclib",
		status="not_found",
		updated_at=now,
	)
	miss = repo.get("key_miss", now=now + 86400)
	assert miss is not None
	assert miss["status"] == "not_found"
	assert miss["synced_lrc"] is None
	assert repo.get("key_miss", now=now + (4 * 86400)) is None
