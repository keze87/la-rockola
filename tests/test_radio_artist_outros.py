"""
Pruebas para la nueva categoría de outros por artista/banda (modo normal + continue).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.domain.radio.classification import RadioPhrase
from app.domain.radio.context import build_radio_context
from app.domain.radio.dialogue import build_radio_dialogue_plan
from app.domain.radio.preload import collect_preload_phrases
from app.domain.radio.validation import validate_radio_banks
from app.domain.radio.voices import VOICE_ELENA, VOICE_TOMAS
from app.infrastructure.db.connection import init_db


def test_normalize_artist_key_and_lookup() -> None:
	"""Verifica la normalización de artistas y que solo existan los pronunciables por TTS en español."""
	from app.domain.radio.segments import (
		OUTROS_BY_ARTIST,
		get_outros_for_artist,
		normalize_artist_key,
	)

	assert normalize_artist_key("Soda Stereo") == "soda stereo"
	assert normalize_artist_key("María Becerra") == "maria becerra"
	assert normalize_artist_key("Maria Becerra") == "maria becerra"
	assert normalize_artist_key("Miranda!") == "miranda"
	assert normalize_artist_key("Épica") == "epica"
	assert normalize_artist_key("Epica") == "epica"

	assert len(OUTROS_BY_ARTIST) >= 80
	assert len(get_outros_for_artist("Soda Stereo")) >= 3
	assert len(get_outros_for_artist("Maria Becerra")) >= 3
	assert len(get_outros_for_artist("Epica")) >= 3
	for expected_artist in (
		"La Oreja de Van Gogh",
		"Attaque 77",
		"Banda XXI",
		"Calle 13",
		"Catupecu Machu",
		"Intoxicados",
		"Los Abuelos de la Nada",
		"Los Tipitos",
		"Los Enanitos Verdes",
		"La Delio Valdez",
		"Gilda",
		"Sandro",
		"Carlos Gardel",
		"Astor Piazzolla",
		"Mercedes Sosa",
		"Wisin & Yandel",
		"Los Pibes Chorros",
		"Pibes Chorros",
		"Yerba Brava",
		"Amar Azul",
		"Supermerk2",
		"Viejas Locas",
		"Walter Olmos",
	):
		assert len(get_outros_for_artist(expected_artist)) >= 3, f"Falta banco para {expected_artist}"

	# Artistas desconocidos o inexistentes no deben tener banco
	for skipped in ("Desconocido", "Artista Inventado XYZ"):
		assert get_outros_for_artist(skipped) == ()

	# Artistas en inglés ahora tienen banco y cuando se nombran se fonetizan automáticamente para el TTS
	from app.domain.radio.linguistics import apply_rioplatense_tts_phonetics

	for english_artist in ("Nightwish", "Evanescence", "The Beatles", "AC/DC", "Queen"):
		outros = get_outros_for_artist(english_artist, speaker_gender="m", listener_gender="a")
		assert len(outros) >= 3
		assert all(english_artist.lower() not in apply_rioplatense_tts_phonetics(o).lower() for o in outros)


def test_artist_outros_active_in_continue_and_dj_mode() -> None:
	"""Verifica que las outros de artista apliquen tanto en modo normal como en modo DJ Bara (continue y dj)."""
	from app.domain.radio.segments import (
		RADIO_OUTROS_ARTIST,
		RADIO_OUTROS_BREAK,
		RADIO_OUTROS_DJ,
		RADIO_OUTROS_PAUSE,
		get_outros_for_artist,
		get_outros_for_category,
	)

	ctx = build_radio_context(datetime(2026, 11, 8, 15, 0))
	soda_outros = set(get_outros_for_artist("Soda Stereo", speaker_gender="m", listener_gender="a"))
	assert soda_outros

	# Modo normal + continue + artista conocido -> devuelve outros del artista cuando aplica la probabilidad
	res_normal = get_outros_for_category(
		"fortuna",
		outro_mode="continue",
		speaker_gender="m",
		listener_gender="a",
		ctx=ctx,
		next_artist="Soda Stereo",
		normal_mode=True,
		artist_outro_prob=1.0,
	)
	assert set(res_normal) == soda_outros

	# Con probabilidad 0.0, devuelve outros normales de continue
	res_skipped_by_prob = get_outros_for_category(
		"fortuna",
		outro_mode="continue",
		speaker_gender="m",
		listener_gender="a",
		ctx=ctx,
		next_artist="Soda Stereo",
		normal_mode=True,
		artist_outro_prob=0.0,
	)
	assert set(res_skipped_by_prob).isdisjoint(set(RADIO_OUTROS_ARTIST))

	# En modo DJ Bara (normal_mode=False) con outro_mode='dj' o 'continue' también debe usar outros de artista
	res_dj_hit = get_outros_for_category(
		"fortuna",
		outro_mode="dj",
		speaker_gender="m",
		listener_gender="a",
		ctx=ctx,
		next_artist="Soda Stereo",
		normal_mode=False,
		artist_outro_prob=1.0,
	)
	assert set(res_dj_hit) == soda_outros

	res_dj_continue_hit = get_outros_for_category(
		"fortuna",
		outro_mode="continue",
		speaker_gender="m",
		listener_gender="a",
		ctx=ctx,
		next_artist="Soda Stereo",
		normal_mode=False,
		artist_outro_prob=1.0,
	)
	assert set(res_dj_continue_hit) == soda_outros

	# En modo DJ Bara cuando no sale sorteado (prob=0.0) o no hay artista conocido, cae a RADIO_OUTROS_DJ
	assert get_outros_for_category(
		"fortuna",
		outro_mode="dj",
		speaker_gender="m",
		ctx=ctx,
		next_artist="Soda Stereo",
		normal_mode=False,
		artist_outro_prob=0.0,
	) == tuple(RADIO_OUTROS_DJ)
	assert get_outros_for_category(
		"fortuna",
		outro_mode="dj",
		speaker_gender="m",
		ctx=ctx,
		next_artist=None,
		normal_mode=False,
	) == tuple(RADIO_OUTROS_DJ)

	# En pause / break tampoco debe usar outros de artista aunque se pase next_artist
	assert get_outros_for_category(
		"fortuna",
		outro_mode="pause",
		speaker_gender="m",
		ctx=ctx,
		next_artist="Soda Stereo",
		normal_mode=True,
	) == tuple(RADIO_OUTROS_PAUSE)
	assert set(
		get_outros_for_category(
			"fortuna",
			outro_mode="break",
			speaker_gender="m",
			ctx=ctx,
			next_artist="Soda Stereo",
			normal_mode=True,
		)
	).issubset({v for o in RADIO_OUTROS_BREAK for v in (o.all_variants() if hasattr(o, "all_variants") else (o,))})


def test_artist_outro_default_probability_is_66_percent(monkeypatch: pytest.MonkeyPatch) -> None:
	"""Por defecto, cuando existe el artista en modo normal + continue, se anuncia con 66% de probabilidad."""
	from app.domain.radio import segments as segments_mod
	from app.domain.radio.segments import ARTIST_OUTRO_PROBABILITY, RADIO_OUTROS_ARTIST, get_outros_for_category

	assert ARTIST_OUTRO_PROBABILITY == pytest.approx(0.66)
	ctx = build_radio_context(datetime(2026, 11, 8, 15, 0))

	monkeypatch.setattr(segments_mod.random, "random", lambda: 0.65)
	res_hit = get_outros_for_category(
		"fortuna",
		outro_mode="continue",
		speaker_gender="m",
		ctx=ctx,
		next_artist="Soda Stereo",
		normal_mode=True,
	)
	assert set(res_hit).issubset(
		{v for o in RADIO_OUTROS_ARTIST for v in (o.all_variants() if hasattr(o, "all_variants") else (o,))}
	)

	monkeypatch.setattr(segments_mod.random, "random", lambda: 0.66)
	res_miss = get_outros_for_category(
		"fortuna",
		outro_mode="continue",
		speaker_gender="m",
		ctx=ctx,
		next_artist="Soda Stereo",
		normal_mode=True,
	)
	assert set(res_miss).isdisjoint(set(RADIO_OUTROS_ARTIST))


def test_dialogue_plan_announces_next_artist_in_continue_and_dj_mode(tmp_path: Path) -> None:
	"""build_radio_dialogue_plan anuncia el próximo artista en modo normal ('continue') y en modo DJ Bara ('dj' / 'continue')."""
	from app.domain.radio.segments import get_outros_for_artist

	db_file = tmp_path / "artist_dialogue.db"
	init_db(db_file)
	ctx = build_radio_context(datetime(2026, 11, 8, 16, 0))
	charly_variants = set(get_outros_for_artist("Charly García", speaker_gender="m", listener_gender="f"))
	charly_variants |= set(get_outros_for_artist("Charly García", speaker_gender="f", listener_gender="m"))

	plan_normal = build_radio_dialogue_plan(
		host_voice=VOICE_TOMAS,
		cohost_voice=VOICE_ELENA,
		fortuna=RadioPhrase("Una reflexión.", "fortuna"),
		ctx=ctx,
		db_path=db_file,
		outro_mode="continue",
		next_artist="Charly García",
		normal_mode=True,
		artist_outro_prob=1.0,
	)
	assert plan_normal[-1][2] == "salida"
	assert plan_normal[-1][0] in charly_variants

	plan_dj_mode = build_radio_dialogue_plan(
		host_voice=VOICE_TOMAS,
		cohost_voice=VOICE_ELENA,
		fortuna=RadioPhrase("Una reflexión.", "fortuna"),
		ctx=ctx,
		db_path=db_file,
		outro_mode="dj",
		next_artist="Charly García",
		normal_mode=False,
		artist_outro_prob=1.0,
	)
	assert plan_dj_mode[-1][2] == "salida"
	assert plan_dj_mode[-1][0] in charly_variants

	plan_pause = build_radio_dialogue_plan(
		host_voice=VOICE_TOMAS,
		cohost_voice=VOICE_ELENA,
		fortuna=RadioPhrase("Una reflexión.", "fortuna"),
		ctx=ctx,
		db_path=db_file,
		outro_mode="pause",
		next_artist="Charly García",
		normal_mode=True,
		artist_outro_prob=1.0,
	)
	assert plan_pause[-1][0] not in charly_variants


def test_preload_and_validation_include_artist_outros() -> None:
	"""Los outros de artista se validan sin errores y forman parte de collect_preload_phrases."""
	from app.domain.radio.segments import RADIO_OUTROS_ARTIST

	validate_radio_banks(strict=True)
	assert len(RADIO_OUTROS_ARTIST) >= 75

	items = collect_preload_phrases()
	categories = {cat for cat, _ in items}
	assert "salida_artista" in categories
	artist_texts = {txt for cat, txt in items if cat == "salida_artista"}
	assert any("Soda Stereo" in t for t in artist_texts)
	assert any("Épica" in t for t in artist_texts)


@pytest.mark.asyncio
async def test_pregenerated_swaps_outro_when_next_artist_changes(tmp_path: Path) -> None:
	"""Si el anuncio se pregeneró sin artista (o con otro), _consume_pregenerated reemplaza la salida."""
	from app.domain.radio.service import RadioAnnouncementResult, RadioService

	mp3_pre = tmp_path / "pre.mp3"
	mp3_pre.write_bytes(b"ID3" + b"\x00" * 512)
	mp3_out = tmp_path / "out.mp3"

	svc = RadioService(db_path=tmp_path / "radio.db")
	pre = {
		"path": str(mp3_pre),
		"display_title": "Transmisión de Cabina",
		"display_artist": "Tomás y Elena 🎙️",
		"script": "Guion viejo.",
		"created_at": 9999999999.0,
		"outro_mode": "continue",
		"next_artist_key": None,
		"host_voice": VOICE_TOMAS,
		"stem_segments": [(b"MP3", "intro", VOICE_TOMAS, "Hola", None)],
		"seg_cat": "fortuna",
	}

	swap_mock = AsyncMock(
		return_value=RadioAnnouncementResult(
			ok=True,
			display_title="Transmisión de Cabina",
			script="Hola. Se viene Soda Stereo.",
			outro_mode="continue",
			display_artist="Tomás y Elena 🎙️",
			next_artist_key="soda stereo",
		)
	)

	with (
		patch("app.infrastructure.media.mixer.is_valid_mp3_file", return_value=True),
		patch("app.domain.radio.service.replace_announcement_outro", swap_mock),
	):
		ok, _title, script = await svc._consume_pregenerated(
			pre,
			mp3_out,
			next_track_path=None,
			bg_offset=0.0,
			outro_mode="continue",
			next_artist="Soda Stereo",
			normal_mode=True,
		)

	assert ok is True
	assert "Soda Stereo" in script
	swap_mock.assert_awaited_once()
	assert swap_mock.await_args.kwargs["next_artist"] == "Soda Stereo"
	assert swap_mock.await_args.kwargs["normal_mode"] is True


@pytest.mark.asyncio
async def test_orchestrator_passes_next_artist_and_normal_mode(tmp_path: Path) -> None:
	"""PlaybackOrchestrator envía next_artist y normal_mode según dj_carpincho_enabled."""
	from app.domain.playback.orchestrator import PlaybackOrchestrator

	db_path = tmp_path / "orch.db"
	init_db(db_path)
	orch = PlaybackOrchestrator(db_path=db_path)
	orch.radio_mode_enabled = True
	orch.dj_carpincho_enabled = False
	orch.tracks_cache = [
		{"path": "/music/prev.mp3", "artist": "Virus", "title": "Luna de miel", "duration_str": "03:30"},
		{"path": "/music/next.mp3", "artist": "Soda Stereo", "title": "De música ligera", "duration_str": "03:30"},
	]
	orch.current_track = "/music/prev.mp3"
	orch.queue = ["/music/next.mp3"]
	orch.last_radio_time = 0.0
	orch.radio_time_until_next = 0.0

	with (
		patch.object(orch.radio_service, "start_pregeneration") as start_mock,
		patch.object(type(orch.radio_service), "is_available", property(lambda _s: True)),
	):
		orch._start_radio_pregeneration("/music/prev.mp3", track_duration=210.0)

	start_mock.assert_called_once()
	assert start_mock.call_args.kwargs["outro_mode"] == "continue"
	assert start_mock.call_args.kwargs["next_artist"] == "Soda Stereo"
	assert start_mock.call_args.kwargs["normal_mode"] is True
