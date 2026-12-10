"""Tests para la auditoría de frases y precarga en segundo plano de edge-tts."""

from __future__ import annotations

import asyncio
import contextlib
import sqlite3
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.domain.radio.segments import WEATHER_LEAD_INS
from app.infrastructure.media.tts_cache import get_cache_key, init_tts_cache_db


def test_collect_preload_phrases_excludes_unused_segments() -> None:
	"""Verifica que collect_preload_phrases no genere frases muertas (clima, minuto, horas sueltas ni weather lead-ins)."""
	from app.domain.radio.preload import collect_preload_phrases

	items = collect_preload_phrases()
	assert len(items) > 1000

	categories = {cat for cat, _ in items}
	assert "clima" not in categories
	assert "minuto" not in categories

	texts_by_cat: dict[str, set[str]] = {}
	for cat, txt in items:
		assert "{" not in txt and "}" not in txt, f"Placeholder sin resolver en [{cat}]: {txt}"
		texts_by_cat.setdefault(cat, set()).add(txt)

	# No debe incluir horas modulares sueltas sin minutos ni WEATHER_LEAD_INS
	assert "Las tres" not in texts_by_cat.get("hora", set())
	for wl in WEATHER_LEAD_INS:
		assert wl not in texts_by_cat.get("lead_in", set())

	# Sí debe incluir combinaciones reales de hora y categorías activas
	assert "Las tres y cinco." in texts_by_cat.get("hora", set())
	for expected_cat in ("intro", "lead_in", "salida", "hora", "pase", "reaccion", "fortuna", "chismes", "novela"):
		assert expected_cat in categories


@pytest.mark.asyncio
async def test_run_tts_preload_skips_cached_and_synthesizes_missing(tmp_path: Path) -> None:
	"""Verifica que run_tts_preload saltee claves ya cacheadas y solo sintetice las faltantes."""
	from app.domain.radio.preload import run_tts_preload

	db_path = tmp_path / "tts_cache.db"
	init_tts_cache_db(db_path)

	voice = "es-AR-TomasNeural"
	cached_item = ("intro", "Hola gente.")
	missing_item = ("intro", "Chau gente.")

	cached_key = get_cache_key(cached_item[0], voice, cached_item[1])
	with sqlite3.connect(db_path) as conn:
		conn.execute(
			"""
			INSERT INTO tts_cache (cache_key, category, voice, text, audio_blob, duration, created_at, last_used, use_count)
			VALUES (?, ?, ?, ?, ?, ?, 1000.0, 1000.0, 1)
			""",
			(cached_key, cached_item[0], voice, cached_item[1], b"MP3DATA", 1.0),
		)
		conn.commit()

	synth_mock = AsyncMock(return_value=b"NEW_MP3")

	with (
		patch("app.domain.radio.preload.HAS_EDGE_TTS", True),
		patch("app.domain.radio.preload.is_internet_available", return_value=True),
		patch("app.domain.radio.preload.collect_preload_phrases", return_value=[cached_item, missing_item]),
		patch("app.domain.radio.preload.synthesize_segment", synth_mock),
	):
		stats = await run_tts_preload(
			voices=[voice],
			concurrency=1,
			delay=0.0,
			max_retries=1,
			db_path=db_path,
		)

	assert stats["skipped"] == 1
	assert stats["synthesized"] == 1
	assert stats["failed"] == 0
	synth_mock.assert_awaited_once()
	assert synth_mock.await_args.kwargs["text"] == "Chau gente."


@pytest.mark.asyncio
async def test_run_tts_preload_skips_when_offline(tmp_path: Path) -> None:
	"""Verifica que run_tts_preload aborte sin errores ni llamadas si no hay internet."""
	from app.domain.radio.preload import run_tts_preload

	db_path = tmp_path / "tts_cache.db"
	synth_mock = AsyncMock()

	with (
		patch("app.domain.radio.preload.HAS_EDGE_TTS", True),
		patch("app.domain.radio.preload.is_internet_available", return_value=False),
		patch("app.domain.radio.preload.synthesize_segment", synth_mock),
	):
		stats = await run_tts_preload(
			voices=["es-AR-TomasNeural"],
			delay=0.0,
			db_path=db_path,
		)

	assert stats["synthesized"] == 0
	assert stats["offline"] == 1
	synth_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_run_tts_preload_handles_cancellation(tmp_path: Path) -> None:
	"""Verifica que la tarea de precarga propague CancelledError limpiamente al apagarse el servidor."""
	from app.domain.radio.preload import run_tts_preload

	db_path = tmp_path / "tts_cache.db"

	async def slow_synth(**_kwargs: object) -> bytes:
		await asyncio.sleep(5.0)
		return b"MP3"

	with (
		patch("app.domain.radio.preload.HAS_EDGE_TTS", True),
		patch("app.domain.radio.preload.is_internet_available", return_value=True),
		patch("app.domain.radio.preload.collect_preload_phrases", return_value=[("intro", "Lento.")]),
		patch("app.domain.radio.preload.synthesize_segment", side_effect=slow_synth),
	):
		task = asyncio.create_task(run_tts_preload(voices=["es-AR-TomasNeural"], delay=0.0, db_path=db_path))
		await asyncio.sleep(0.05)
		task.cancel()
		with pytest.raises(asyncio.CancelledError):
			await task


@pytest.mark.asyncio
async def test_run_tts_preload_skips_when_metered_or_non_wifi(tmp_path: Path) -> None:
	"""En modo Wi-Fi no medido obligatorio, omite precarga si la red es móvil o medida."""
	from app.domain.radio.preload import run_tts_preload

	db_path = tmp_path / "tts_cache.db"
	synth_mock = AsyncMock()

	with (
		patch("app.domain.radio.preload.HAS_EDGE_TTS", True),
		patch("app.domain.radio.preload.is_unmetered_wifi_available", return_value=False),
		patch("app.domain.radio.preload.synthesize_segment", synth_mock),
	):
		stats = await run_tts_preload(
			voices=["es-AR-TomasNeural"],
			delay=0.0,
			db_path=db_path,
			require_unmetered_wifi=True,
		)

	assert stats["synthesized"] == 0
	assert stats["metered"] == 1
	synth_mock.assert_not_awaited()


def test_prune_tts_cache_db_enforces_max_mb_cap(tmp_path: Path) -> None:
	"""prune_tts_cache_db poda los audios más viejos cuando los blobs superan max_mb."""
	import time

	from app.infrastructure.media.tts_cache import prune_tts_cache_db

	db_path = tmp_path / "tts_cache.db"
	init_tts_cache_db(db_path)

	now = time.time()
	blob_600 = b"A" * 600
	with sqlite3.connect(db_path) as conn:
		for idx, ts in enumerate((now - 300.0, now - 200.0, now - 100.0)):
			key = get_cache_key("intro", "v1", f"frase {idx}")
			conn.execute(
				"""
				INSERT INTO tts_cache (cache_key, category, voice, text, audio_blob, duration, created_at, last_used, use_count)
				VALUES (?, 'intro', 'v1', ?, ?, 1.0, ?, ?, 1)
				""",
				(key, f"frase {idx}", blob_600, ts, ts),
			)
		conn.commit()

	# 3 * 600 = 1800 bytes; con tope ~0.001 MB (~1048 bytes) debe borrar los 2 más viejos o al menos 2 para quedar <= 1048
	deleted = prune_tts_cache_db(max_entries=9000, max_mb=0.001, db_path=db_path)
	assert deleted >= 2

	with sqlite3.connect(db_path) as conn:
		rows = conn.execute("SELECT text, LENGTH(audio_blob) FROM tts_cache ORDER BY last_used ASC").fetchall()
		total_bytes = sum(r[1] for r in rows)
		assert total_bytes <= int(0.001 * 1024 * 1024)
		assert rows[-1][0] == "frase 2"


@pytest.mark.asyncio
async def test_run_tts_preload_stops_batches_when_max_mb_reached(tmp_path: Path) -> None:
	"""La precarga debe revisar max_mb por tandas y frenar antes de sintetizar toda la cola."""
	from app.domain.radio.preload import run_tts_preload

	db_path = tmp_path / "tts_cache.db"
	init_tts_cache_db(db_path)

	phrases = [("intro", f"Frase larga número {i}") for i in range(12)]

	async def _fake_synth_and_store(*, text: str, voice: str, category: str, **_kwargs: object) -> bytes:
		key = get_cache_key(category, voice, text)
		with sqlite3.connect(db_path) as conn:
			conn.execute(
				"""
				INSERT INTO tts_cache (cache_key, category, voice, text, audio_blob, duration, created_at, last_used, use_count)
				VALUES (?, ?, ?, ?, ?, 1.0, 1000.0, 1000.0, 1)
				""",
				(key, category, voice, text, b"X" * 600),
			)
			conn.commit()
		return b"X" * 600

	synth_mock = AsyncMock(side_effect=_fake_synth_and_store)

	with (
		patch("app.domain.radio.preload.HAS_EDGE_TTS", True),
		patch("app.domain.radio.preload.is_internet_available", return_value=True),
		patch("app.domain.radio.preload.collect_preload_phrases", return_value=phrases),
		patch("app.domain.radio.preload.synthesize_segment", synth_mock),
	):
		stats = await run_tts_preload(
			voices=["es-AR-TomasNeural"],
			concurrency=1,
			delay=0.0,
			max_retries=1,
			db_path=db_path,
			max_mb=0.001,  # ~1048 bytes -> con 1 tanda de <=4 ya supera el tope y frena antes de las 12
		)

	assert stats["synthesized"] < len(phrases)
	assert synth_mock.await_count < len(phrases)


def test_preload_script_passes_max_mb_flag(monkeypatch: pytest.MonkeyPatch) -> None:
	"""scripts/preload_tts_cache.py debe aceptar --max-mb y reenviarlo a run_preload."""
	import sys

	from scripts import preload_tts_cache

	captured: dict[str, object] = {}

	async def _fake_run_preload(**kwargs: object) -> None:
		captured.update(kwargs)

	monkeypatch.setattr(preload_tts_cache, "run_preload", _fake_run_preload)
	monkeypatch.setattr(sys, "argv", ["preload_tts_cache.py", "--voices", "tomas", "--max-mb", "512"])

	preload_tts_cache.main()
	assert captured.get("max_mb") == 512.0


def test_lifespan_starts_tts_preload_with_unmetered_wifi_on_android(
	tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
	"""En Android la precarga TTS arranca automáticamente pero exigiendo Wi-Fi/red no medida."""
	import asyncio

	from fastapi.testclient import TestClient

	import app.main as main_mod
	from app.core import config as config_mod

	captured: list[dict[str, object]] = []

	async def _fake_run_tts_preload(**kwargs: object) -> dict[str, int]:
		captured.append(dict(kwargs))
		await asyncio.sleep(0)
		return {"skipped": 0, "synthesized": 0, "failed": 0, "offline": 0, "metered": 0}

	monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
	monkeypatch.setenv("ROCKOLA_DATA_DIR", str(tmp_path))
	config_mod.set_settings(config_mod.Settings(music_dir="", music_dir_configured=False))
	monkeypatch.setattr("app.infrastructure.binaries.manager.is_android", lambda: True)
	monkeypatch.setattr(main_mod, "run_tts_preload", _fake_run_tts_preload)

	with TestClient(main_mod.create_app()):
		pass

	assert len(captured) == 1
	assert captured[0]["require_unmetered_wifi"] is True
	assert captured[0]["max_mb"] == 512.0
	assert captured[0]["max_entries"] >= 25000


def test_tts_preload_endpoint_returns_zero_when_db_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
	"""GET /api/system/tts-preload devuelve total=0 y recent=[] sin error si aún no existe tts_cache.db."""
	from fastapi.testclient import TestClient

	import app.main as main_mod
	from app.core import config as config_mod

	monkeypatch.setenv("ROCKOLA_DATA_DIR", str(tmp_path))
	config_mod.set_settings(config_mod.Settings(music_dir="", music_dir_configured=False))

	with TestClient(main_mod.create_app()) as client:
		res = client.get("/api/system/tts-preload")

	assert res.status_code == 200
	data = res.json()
	assert data["total"] == 0
	assert data["total_bytes"] == 0
	assert data["recent"] == []


def test_tts_preload_endpoint_returns_count_and_latest_entries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
	"""GET /api/system/tts-preload devuelve la cantidad total y los últimos audios generados ordenados por created_at DESC."""
	from fastapi.testclient import TestClient

	import app.main as main_mod
	from app.core import config as config_mod

	monkeypatch.setenv("ROCKOLA_DATA_DIR", str(tmp_path))
	config_mod.set_settings(config_mod.Settings(music_dir="", music_dir_configured=False))

	db_path = tmp_path / "tts_cache.db"
	init_tts_cache_db(db_path)
	with contextlib.closing(sqlite3.connect(db_path)) as conn:
		rows = [
			("k1", "intro", "es-AR-TomasNeural", "Primer saludo", b"ID3aaa", 1.2, 100.0, 100.0, 1),
			("k2", "hora", "es-AR-ElenaNeural", "Las nueve", b"ID3bbbb", 1.5, 200.0, 200.0, 2),
			("k3", "fortuna", "es-AR-TomasNeural", "Carpincho sabio", b"ID3ccccc", 2.1, 300.0, 300.0, 1),
		]
		conn.executemany(
			"""
			INSERT INTO tts_cache (cache_key, category, voice, text, audio_blob, duration, created_at, last_used, use_count)
			VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
			""",
			rows,
		)
		conn.commit()

	with TestClient(main_mod.create_app()) as client:
		res = client.get("/api/system/tts-preload?limit=2")

	assert res.status_code == 200
	data = res.json()
	assert data["total"] == 3
	assert data["total_bytes"] == len(b"ID3aaa") + len(b"ID3bbbb") + len(b"ID3ccccc")
	assert len(data["recent"]) == 2
	assert data["recent"][0]["text"] == "Carpincho sabio"
	assert data["recent"][0]["category"] == "fortuna"
	assert data["recent"][0]["voice"] == "es-AR-TomasNeural"
	assert data["recent"][1]["text"] == "Las nueve"


def test_should_run_startup_tts_preload_respects_disable_env(monkeypatch: pytest.MonkeyPatch) -> None:
	"""En builds debug con ROCKOLA_DISABLE_TTS_PRELOAD=1 se omite la precarga automática."""
	from app.main import should_run_startup_tts_preload

	monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
	monkeypatch.delenv("ROCKOLA_DISABLE_TTS_PRELOAD", raising=False)
	assert should_run_startup_tts_preload() is True

	monkeypatch.setenv("ROCKOLA_DISABLE_TTS_PRELOAD", "1")
	assert should_run_startup_tts_preload() is False


def test_collect_preload_entries_filters_unreachable_voice_and_low_hit_artist_outros() -> None:
	"""collect_preload_entries evita combinaciones imposibles por voz/género/host y excluye salida_artista por defecto."""
	from app.domain.radio.preload import collect_preload_entries
	from app.domain.radio.voices import VOICE_ELENA, VOICE_TOMAS

	core_entries = collect_preload_entries(include_artist_outros=False)
	assert core_entries
	categories = {c for c, _, _ in core_entries}
	assert "salida_artista" not in categories
	assert {"intro", "hora", "pase", "reaccion", "fortuna", "salida"}.issubset(categories)

	# Ninguna voz femenina debe recibir la rama masculina, ni Tomás la femenina
	for cat, voice, text in core_entries:
		if cat == "intro":
			if voice == VOICE_TOMAS:
				assert "Soy Elena" not in text
				assert "Soy Valentina" not in text
				assert "Soy María" not in text
			if voice == VOICE_ELENA:
				assert "Soy Tomás" not in text
		if cat == "pase" and voice == VOICE_TOMAS:
			assert "Tomás?" not in text and "Tomás," not in text

	# Con include_artist_outros=True se agregan al final solo variantes alcanzables
	with_artists = collect_preload_entries(include_artist_outros=True)
	assert len(with_artists) > len(core_entries)
	assert with_artists[0][0] != "salida_artista"
	assert with_artists[-1][0] == "salida_artista"


def test_resolve_tts_cache_db_path_maps_rockola_db_to_sibling_tts_cache_db(tmp_path: Path) -> None:
	"""RadioService pasando rockola.db debe leer y escribir sobre el mismo tts_cache.db hermano."""
	from app.infrastructure.media.tts_cache import resolve_tts_cache_db_path

	app_db = tmp_path / "rockola.db"
	resolved = resolve_tts_cache_db_path(app_db)
	assert resolved == tmp_path / "tts_cache.db"

	custom_db = tmp_path / "custom_test.db"
	assert resolve_tts_cache_db_path(custom_db) == custom_db


def test_prune_tts_cache_db_protects_reused_entries_and_has_expanded_capacity(tmp_path: Path) -> None:
	"""La poda prioriza borrar 1-use y salida_artista antes que frases reutilizadas, con tope >= 25000."""
	import inspect
	import time

	from app.infrastructure.media.tts_cache import (
		DEFAULT_TTS_CACHE_MAX_ENTRIES,
		DEFAULT_TTS_CACHE_MAX_MB_DESKTOP,
		prune_tts_cache_db,
	)

	assert DEFAULT_TTS_CACHE_MAX_ENTRIES >= 25000
	assert DEFAULT_TTS_CACHE_MAX_MB_DESKTOP >= 1024.0
	assert inspect.signature(prune_tts_cache_db).parameters["max_entries"].default == DEFAULT_TTS_CACHE_MAX_ENTRIES

	db_path = tmp_path / "tts_cache.db"
	init_tts_cache_db(db_path)
	now = time.time()
	with sqlite3.connect(db_path) as conn:
		rows = [
			# Frase muy reutilizada aunque sea la más vieja en timestamp
			(
				get_cache_key("intro", "es-AR-TomasNeural", "Hola frecuente"),
				"intro",
				"es-AR-TomasNeural",
				"Hola frecuente",
				b"A" * 600,
				1.0,
				now - 500,
				now - 500,
				8,
			),
			# Frase especulativa de salida_artista con 1 solo uso y más reciente
			(
				get_cache_key("salida_artista", "es-AR-TomasNeural", "Artista raro"),
				"salida_artista",
				"es-AR-TomasNeural",
				"Artista raro",
				b"B" * 600,
				1.0,
				now - 10,
				now - 10,
				1,
			),
		]
		conn.executemany(
			"INSERT INTO tts_cache (cache_key, category, voice, text, audio_blob, duration, created_at, last_used, use_count) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
			rows,
		)
		conn.commit()

	deleted = prune_tts_cache_db(max_entries=1, db_path=db_path)
	assert deleted == 1
	with sqlite3.connect(db_path) as conn:
		remaining = [r[0] for r in conn.execute("SELECT text FROM tts_cache").fetchall()]
	assert remaining == ["Hola frecuente"]


def test_purge_unreachable_tts_cache_removes_dead_preloads_but_keeps_dynamic_entries(tmp_path: Path) -> None:
	"""purge_unreachable_tts_cache borra combinaciones imposibles/obsoletas y conserva clima y entradas vivas."""
	from app.infrastructure.media.tts_cache import purge_unreachable_tts_cache

	db_path = tmp_path / "tts_cache.db"
	init_tts_cache_db(db_path)

	live_key = get_cache_key("intro", "es-AR-TomasNeural", "Hola vivo.")
	dead_key = get_cache_key("intro", "es-AR-ElenaNeural", "Soy Tomás en cabina.")
	clima_key = get_cache_key("clima", "es-AR-ElenaNeural", "Veinte grados ahora.")

	with sqlite3.connect(db_path) as conn:
		conn.executemany(
			"INSERT INTO tts_cache (cache_key, category, voice, text, audio_blob, duration, created_at, last_used, use_count) VALUES (?, ?, ?, ?, ?, 1.0, 100.0, 100.0, 1)",
			[
				(live_key, "intro", "es-AR-TomasNeural", "Hola vivo.", b"L"),
				(dead_key, "intro", "es-AR-ElenaNeural", "Soy Tomás en cabina.", b"D"),
				(clima_key, "clima", "es-AR-ElenaNeural", "Veinte grados ahora.", b"C"),
			],
		)
		conn.commit()

	purged = purge_unreachable_tts_cache({live_key}, db_path=db_path)
	assert purged == 1
	with sqlite3.connect(db_path) as conn:
		keys = {r[0] for r in conn.execute("SELECT cache_key FROM tts_cache").fetchall()}
	assert keys == {live_key, clima_key}


def test_prune_tts_cache_db_protects_fresh_entries_over_stale_low_reuse(tmp_path: Path) -> None:
	"""Una frase recién creada (use_count=1) no debe podarse antes que una vieja con use_count=2."""
	import time

	from app.infrastructure.media.tts_cache import prune_tts_cache_db

	db_path = tmp_path / "tts_cache.db"
	init_tts_cache_db(db_path)
	now = time.time()
	with sqlite3.connect(db_path) as conn:
		rows = [
			# Vieja de hace 180 días aunque tenga use_count=2
			(
				get_cache_key("intro", "es-AR-TomasNeural", "Frase fósil"),
				"intro",
				"es-AR-TomasNeural",
				"Frase fósil",
				b"A" * 500,
				1.0,
				now - 180 * 86400,
				now - 180 * 86400,
				2,
			),
			# Recién generada hoy con use_count=1
			(
				get_cache_key("salida_artista", "es-AR-TomasNeural", "Artista recién escuchado"),
				"salida_artista",
				"es-AR-TomasNeural",
				"Artista recién escuchado",
				b"B" * 500,
				1.0,
				now - 60,
				now - 60,
				1,
			),
		]
		conn.executemany(
			"INSERT INTO tts_cache (cache_key, category, voice, text, audio_blob, duration, created_at, last_used, use_count) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
			rows,
		)
		conn.commit()

	deleted = prune_tts_cache_db(max_entries=1, db_path=db_path)
	assert deleted == 1
	with sqlite3.connect(db_path) as conn:
		remaining = [r[0] for r in conn.execute("SELECT text FROM tts_cache").fetchall()]
	assert remaining == ["Artista recién escuchado"]


def test_migration_rev_10_drops_legacy_tts_cache_from_rockola_db(tmp_path: Path) -> None:
	"""apply_migrations debe eliminar la tabla huérfana tts_cache de rockola.db sin migrarla."""
	from app.infrastructure.db.migrations import apply_migrations, get_current_schema_version

	db_path = tmp_path / "rockola.db"
	apply_migrations(db_path)
	with sqlite3.connect(db_path) as conn:
		conn.execute("CREATE TABLE IF NOT EXISTS tts_cache (cache_key TEXT PRIMARY KEY, text TEXT)")
		conn.execute("INSERT INTO tts_cache (cache_key, text) VALUES ('k1', 'huérfana')")
		conn.execute("DELETE FROM schema_version WHERE version >= 10")
		conn.commit()

	version = apply_migrations(db_path)
	assert version >= 10
	assert get_current_schema_version(db_path) >= 10
	with sqlite3.connect(db_path) as conn:
		tbl = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='tts_cache'").fetchone()
	assert tbl is None
