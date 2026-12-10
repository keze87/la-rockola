"""
Módulo de precarga en segundo plano para la caché de edge-tts.
Recolecta únicamente los segmentos de locución realmente utilizados por RadioService
con allow_cache=True, evitando generar frases muertas o combinaciones descartadas.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import random
import sqlite3
from collections.abc import Sequence
from pathlib import Path

from app.domain.radio.classification import CARPINCHO_PHRASES
from app.domain.radio.context import MOMENTO_POR_FRANJA, SALUDOS_UNICOS
from app.domain.radio.dialogue import (
	get_all_fortune_reaction_segments,
	get_all_intro_segments,
	get_all_reaction_segments,
	get_all_time_segments,
	get_all_weather_handoff_segments,
	get_all_weather_reaction_segments,
)
from app.domain.radio.linguistics import (
	apply_rioplatense_tts_phonetics,
	format_fortune_for_speech,
)
from app.domain.radio.phrase_banks.listeners import APODOS_COHOST
from app.domain.radio.phrase_banks.phone_alerts import (
	LEAD_INS_AVISO_TELEFONO,
	MISSED_CALL_ALERT_PHRASES,
	WHATSAPP_ALERT_PHRASES,
	WHATSAPP_AND_CALL_ALERT_PHRASES,
)
from app.domain.radio.segments import (
	LEAD_INS_BY_SUBCATEGORY,
	OUTROS_BY_CATEGORY,
	PASES_A_CLIMA,
	RADIO_INTROS,
	RADIO_LEAD_INS,
	RADIO_OUTROS,
	RADIO_OUTROS_ARTIST,
	RADIO_OUTROS_BREAK,
	RADIO_OUTROS_DJ,
	RADIO_OUTROS_NIGHT,
	RADIO_OUTROS_PAUSE,
	RADIO_OUTROS_PREVIA,
	RADIO_OUTROS_ROMANCE,
	RADIO_REACTIONS,
	REACCIONES_BY_CATEGORY,
	REACCIONES_BY_SUBCATEGORY,
	REACCIONES_CLIMA,
	REACCIONES_FORTUNA,
)
from app.domain.radio.templates import _PLACEHOLDER_RE, expand_phrase_variants, resolve_phrase_for_gender
from app.domain.radio.voices import (
	DEFAULT_COHOST_NAME,
	DEFAULT_TTS_TIMEOUT,
	FALLBACK_HOST_NAME,
	VOICE_ELENA,
	VOICE_NAMES,
	VOICES,
	GenderVariant,
	resolve_voice_gender,
)
from app.infrastructure.binaries.manager import is_android, is_internet_available
from app.infrastructure.media.tts_cache import (
	DEFAULT_TTS_CACHE_MAX_ENTRIES,
	DEFAULT_TTS_CACHE_MAX_MB_DESKTOP,
	HAS_EDGE_TTS,
	get_cache_key,
	init_tts_cache_db,
	prune_tts_cache_db,
	purge_unreachable_tts_cache,
	synthesize_segment,
)

logger = logging.getLogger("RockolaCarpincho")


def collect_preload_phrases() -> list[tuple[str, str]]:
	"""
	Recolecta todas las frases activas a precargar estructuradas en tuplas (categoría, texto).
	Incluye solo segmentos que se sintetizan con allow_cache=True en RadioService:
	- Intros radiales y separadores (con saludo y nombres expandidos)
	- Lead-ins de contenido (RADIO_LEAD_INS)
	- Frases carpinchas y fortunas catalogadas (CARPINCHO_PHRASES)
	- Salidas radiales (continuas, pausas, recreos, DJ y por categoría)
	- Locuciones horarias completas (SPECIAL_HOURS + HOUR_NAMES x MINUTE_SEGMENTS)
	- Pases a clima dirigidos al cohost (PASES_A_CLIMA)
	- Reacciones de cabina, de clima y de fortuna
	"""
	items: list[tuple[str, str]] = []

	for intro in get_all_intro_segments():
		items.append(("intro", intro))

	for lead in RADIO_LEAD_INS:
		for variant in expand_phrase_variants(lead):
			items.append(("lead_in", variant))

	for phrase in CARPINCHO_PHRASES:
		for variant in expand_phrase_variants(phrase.text):
			speech_phrase = format_fortune_for_speech(variant)
			items.append((phrase.category, speech_phrase))

	for alert_pool in (
		WHATSAPP_ALERT_PHRASES,
		MISSED_CALL_ALERT_PHRASES,
		WHATSAPP_AND_CALL_ALERT_PHRASES,
	):
		for alert_item in alert_pool:
			for variant in expand_phrase_variants(alert_item):
				items.append(("aviso", format_fortune_for_speech(variant)))

	for lead in LEAD_INS_AVISO_TELEFONO:
		for variant in expand_phrase_variants(lead):
			items.append(("lead_in", variant))

	outro_groups: list[tuple[str, Sequence[str]]] = [
		("salida", RADIO_OUTROS),
		("salida", RADIO_OUTROS_ROMANCE),
		("salida", RADIO_OUTROS_PREVIA),
		("salida", RADIO_OUTROS_NIGHT),
		("salida_pause", RADIO_OUTROS_PAUSE),
		("salida_break", RADIO_OUTROS_BREAK),
		("salida_dj", RADIO_OUTROS_DJ),
		("salida_artista", RADIO_OUTROS_ARTIST),
		*(("salida", cat_outros) for cat_outros in OUTROS_BY_CATEGORY.values()),
	]
	for outro_cat, outro_pool in outro_groups:
		for outro in outro_pool:
			for variant in expand_phrase_variants(outro):
				items.append((outro_cat, variant))

	for time_str in get_all_time_segments():
		items.append(("hora", time_str))

	for handoff_weather in get_all_weather_handoff_segments():
		items.append(("pase", handoff_weather))

	for reaction in get_all_reaction_segments():
		items.append(("reaccion", reaction))

	for reaction_weather in get_all_weather_reaction_segments():
		items.append(("reaccion", reaction_weather))

	for reaction_fortune in get_all_fortune_reaction_segments():
		items.append(("reaccion", reaction_fortune))

	seen: set[tuple[str, str]] = set()
	unique_items: list[tuple[str, str]] = []
	for cat, txt in items:
		phonetic_txt = apply_rioplatense_tts_phonetics(txt)
		key = (cat, phonetic_txt)
		if key not in seen:
			seen.add(key)
			unique_items.append((cat, phonetic_txt))

	return unique_items


_DEFAULT_COLLECT_PRELOAD_PHRASES = collect_preload_phrases

_MOMENTOS_CACHE: tuple[str, ...] = tuple(dict.fromkeys(MOMENTO_POR_FRANJA.values()))
_SALUDOS_CACHE: tuple[str, ...] = tuple(SALUDOS_UNICOS)


def _expand_for_partner_pairs(
	template: str | GenderVariant,
	speaker_gender: str,
	partner_pairs: Sequence[tuple[str, str | None, str | None]],
) -> list[str]:
	"""
	Expande una plantilla o GenderVariant únicamente para las duplas exactas
	(listener_gender, host_name, cohost_name) alcanzables por la voz emisora.
	Evita combinaciones imposibles de género o locutor hablando consigo mismo.
	"""
	results: list[str] = []
	seen: set[str] = set()

	for listener_gender, host_name, cohost_name in partner_pairs:
		if host_name is not None and cohost_name is not None and host_name == cohost_name:
			continue
		tpl = resolve_phrase_for_gender(template, speaker_gender, listener_gender)
		needs = set(_PLACEHOLDER_RE.findall(tpl))
		if not needs:
			if tpl not in seen:
				seen.add(tpl)
				results.append(tpl)
			continue

		m_opts = _MOMENTOS_CACHE if "momento" in needs else ("",)
		s_opts = _SALUDOS_CACHE if "saludo" in needs else ("",)
		resolved_host = host_name or FALLBACK_HOST_NAME
		resolved_cohost = cohost_name or DEFAULT_COHOST_NAME
		for momento in m_opts:
			for saludo in s_opts:
				values = {
					"momento": momento,
					"saludo": saludo,
					"host": resolved_host,
					"cohost": resolved_cohost,
				}
				rendered = _PLACEHOLDER_RE.sub(lambda m, v=values: v[m.group(1)], tpl)
				if rendered not in seen:
					seen.add(rendered)
					results.append(rendered)

	return results


def collect_preload_entries(
	voices: Sequence[str] | None = None,
	include_artist_outros: bool = False,
) -> list[tuple[str, str, str]]:
	"""
	Recolecta únicamente los segmentos (categoría, voz, texto_fonético) realmente alcanzables
	en RadioService/dialogue, filtrando ramas de género y nombres de {host}/{cohost} imposibles.
	Excluye por defecto ``salida_artista`` para no saturar la caché con bajas probabilidades de hit.
	"""
	target_voices = list(voices) if voices else list(VOICES)
	entries: list[tuple[str, str, str]] = []
	seen: set[tuple[str, str, str]] = set()

	def _append(cat: str, voice: str, raw_text: str) -> None:
		phonetic_txt = apply_rioplatense_tts_phonetics(raw_text)
		key = (cat, voice, phonetic_txt)
		if key not in seen:
			seen.add(key)
			entries.append(key)

	time_segments = get_all_time_segments()

	lead_in_templates: list[str | GenderVariant] = list(RADIO_LEAD_INS)
	for sub_leads in LEAD_INS_BY_SUBCATEGORY.values():
		for lead in sub_leads:
			if lead not in lead_in_templates:
				lead_in_templates.append(lead)

	core_outro_groups: list[tuple[str, Sequence[str | GenderVariant]]] = [
		("salida", RADIO_OUTROS),
		("salida", RADIO_OUTROS_ROMANCE),
		("salida", RADIO_OUTROS_PREVIA),
		("salida", RADIO_OUTROS_NIGHT),
		("salida_pause", RADIO_OUTROS_PAUSE),
		("salida_break", RADIO_OUTROS_BREAK),
		("salida_dj", RADIO_OUTROS_DJ),
		*(("salida", cat_outros) for cat_outros in OUTROS_BY_CATEGORY.values()),
	]

	content_reaction_templates: list[str | GenderVariant] = list(RADIO_REACTIONS)
	for bank in (
		*REACCIONES_BY_CATEGORY.values(),
		*REACCIONES_BY_SUBCATEGORY.values(),
		REACCIONES_FORTUNA,
	):
		for item in bank:
			if item not in content_reaction_templates:
				content_reaction_templates.append(item)

	for voice in target_voices:
		speaker_gender = resolve_voice_gender(voice)
		voice_name = VOICE_NAMES.get(voice, FALLBACK_HOST_NAME)
		other_voices = [v for v in VOICES if v != voice]

		# 1. Intros (solo sin cohost + diálogos con otros locutores y apodos de cohost)
		intro_solo_pairs: list[tuple[str, str | None, str | None]] = [("a", voice_name, None)]
		intro_duo_pairs: list[tuple[str, str | None, str | None]] = [
			(resolve_voice_gender(o), voice_name, VOICE_NAMES.get(o)) for o in other_voices
		]
		for intro in RADIO_INTROS:
			for txt in _expand_for_partner_pairs(intro, speaker_gender, [*intro_solo_pairs, *intro_duo_pairs]):
				_append("intro", voice, txt)
		for cohost_intro in APODOS_COHOST:
			for txt in _expand_for_partner_pairs(cohost_intro, speaker_gender, intro_duo_pairs):
				_append("intro", voice, txt)

		# 2. Lead-ins (sin género/cohost específico en dialogue.py)
		lead_pairs: list[tuple[str, str | None, str | None]] = [("a", FALLBACK_HOST_NAME, None)]
		for lead in lead_in_templates:
			for txt in _expand_for_partner_pairs(lead, speaker_gender, lead_pairs):
				_append("lead_in", voice, txt)

		# 3. Hora modular
		for time_str in time_segments:
			_append("hora", voice, time_str)

		# 4. Pases a clima (solo diálogo, host=FALLBACK si aplica, cohost=otro locutor)
		pase_pairs = [(resolve_voice_gender(o), FALLBACK_HOST_NAME, VOICE_NAMES.get(o)) for o in other_voices]
		for pase in PASES_A_CLIMA:
			for txt in _expand_for_partner_pairs(pase, speaker_gender, pase_pairs):
				_append("pase", voice, txt)

		# 5. Reacciones climáticas y de contenido (solo diálogo entre voces distintas)
		reaction_pairs = [(resolve_voice_gender(o), FALLBACK_HOST_NAME, None) for o in other_voices]
		for clim_bank in REACCIONES_CLIMA.values():
			for r in clim_bank:
				for txt in _expand_for_partner_pairs(r, speaker_gender, reaction_pairs):
					_append("reaccion", voice, txt)
		for r in content_reaction_templates:
			for txt in _expand_for_partner_pairs(r, speaker_gender, reaction_pairs):
				_append("reaccion", voice, txt)

		# 6. Frases carpinchas y fortunas (solo 'a' o co-conducción donde el otro actúa de host)
		fortune_pairs: list[tuple[str, str | None, str | None]] = [("a", voice_name, None)]
		fortune_pairs.extend((resolve_voice_gender(o), VOICE_NAMES.get(o), voice_name) for o in other_voices)
		if voice == VOICE_ELENA:
			fortune_pairs.extend(("a", VOICE_NAMES.get(o), None) for o in other_voices)
		for phrase in CARPINCHO_PHRASES:
			for txt in _expand_for_partner_pairs(phrase.text, speaker_gender, fortune_pairs):
				_append(phrase.category, voice, format_fortune_for_speech(txt))

		# 7. Salidas radiales centrales (host siempre emite; solo 'a' + diálogos con otros)
		outro_pairs: list[tuple[str, str | None, str | None]] = [("a", voice_name, None)]
		outro_pairs.extend((resolve_voice_gender(o), voice_name, VOICE_NAMES.get(o)) for o in other_voices)
		for outro_cat, outro_pool in core_outro_groups:
			for outro in outro_pool:
				for txt in _expand_for_partner_pairs(outro, speaker_gender, outro_pairs):
					_append(outro_cat, voice, txt)

	# 8. Opcionalmente al final: salidas por artista (baja probabilidad de acierto)
	if include_artist_outros:
		for voice in target_voices:
			speaker_gender = resolve_voice_gender(voice)
			voice_name = VOICE_NAMES.get(voice, FALLBACK_HOST_NAME)
			other_voices = [v for v in VOICES if v != voice]
			outro_pairs = [("a", voice_name, None)]
			outro_pairs.extend((resolve_voice_gender(o), voice_name, VOICE_NAMES.get(o)) for o in other_voices)
			for artist_outro in RADIO_OUTROS_ARTIST:
				for txt in _expand_for_partner_pairs(artist_outro, speaker_gender, outro_pairs):
					_append("salida_artista", voice, txt)

	return entries


def _load_existing_cache_keys(db_path: Path) -> set[str]:
	"""Obtiene todas las cache_key ya presentes en tts_cache en una única consulta."""
	if not db_path.exists():
		return set()
	with contextlib.closing(sqlite3.connect(db_path, timeout=5.0)) as conn:
		rows = conn.execute("SELECT cache_key FROM tts_cache").fetchall()
		return {row[0] for row in rows if row and row[0]}


async def _synthesize_one(
	semaphore: asyncio.Semaphore,
	category: str,
	text: str,
	voice: str,
	db_path: Path,
	delay: float,
	max_retries: int,
	stats: dict[str, int],
	quiet: bool,
) -> None:
	"""Sintetiza un segmento individual con límite de concurrencia y reintentos."""
	voice_display = VOICE_NAMES.get(voice, voice)
	async with semaphore:
		success = False
		for attempt in range(1, max_retries + 1):
			try:
				await synthesize_segment(
					text=text,
					voice=voice,
					category=category,
					allow_cache=True,
					timeout=DEFAULT_TTS_TIMEOUT,
					db_path=db_path,
				)
				stats["synthesized"] += 1
				if not quiet:
					short_text = text if len(text) <= 50 else f"{text[:47]}..."
					logger.info(
						f"✨ [{stats['synthesized'] + stats['skipped']}] Guardado [{category}] ({voice_display}): {short_text}"
					)
				success = True
				break
			except asyncio.CancelledError:
				raise
			except Exception as e:
				if attempt < max_retries:
					wait_time = (2**attempt) + random.uniform(0.5, 1.5)
					if not quiet:
						logger.warning(
							f"⚠️ Reintentando [{attempt}/{max_retries}] para ({voice_display}) '{text[:30]}...' en {wait_time:.1f}s ({e})"
						)
					await asyncio.sleep(wait_time)
				else:
					logger.warning(f"❌ Falló preload ({voice_display}) '{text[:30]}...': {e}")
					stats["failed"] += 1

		if success and delay > 0:
			await asyncio.sleep(delay)


def is_unmetered_wifi_available() -> bool:
	"""En Android verifica Wi-Fi/Ethernet no medido; en escritorio permite precarga si hay red."""
	if not is_android():
		return True
	try:
		from java import jclass

		bridge = jclass("ar.carpincho.rockola.AndroidStorageBridge")
		return bool(bridge.isUnmeteredWifiAvailable())
	except Exception:
		return False


def _get_cache_size_bytes(db_path: Path) -> int:
	"""Devuelve el tamaño acumulado en bytes de los blobs cacheados en tts_cache."""
	if not db_path.exists():
		return 0
	with contextlib.closing(sqlite3.connect(db_path, timeout=5.0)) as conn:
		row = conn.execute("SELECT COALESCE(SUM(LENGTH(audio_blob)), 0) FROM tts_cache").fetchone()
		return int((row or (0,))[0] or 0)


async def run_tts_preload(
	voices: Sequence[str] | None = None,
	concurrency: int = 2,
	delay: float = 0.25,
	max_retries: int = 3,
	db_path: Path | str | None = None,
	max_entries: int = DEFAULT_TTS_CACHE_MAX_ENTRIES,
	max_mb: float | None = DEFAULT_TTS_CACHE_MAX_MB_DESKTOP,
	require_unmetered_wifi: bool = False,
	include_artist_outros: bool = False,
	quiet: bool = False,
) -> dict[str, int]:
	"""
	Orquesta la precarga de todos los segmentos activos en segundo plano.
	Depura combinaciones inalcanzables y salta los elementos ya cacheados para minimizar E/S.
	"""
	stats: dict[str, int] = {"skipped": 0, "synthesized": 0, "failed": 0, "offline": 0, "metered": 0}

	if not HAS_EDGE_TTS:
		if not quiet:
			logger.warning("⚠️ 'edge-tts' no está instalado; omitiendo precarga de caché TTS.")
		return stats

	if require_unmetered_wifi:
		has_wifi = await asyncio.to_thread(is_unmetered_wifi_available)
		if not has_wifi:
			stats["metered"] = 1
			logger.info("📶 Red móvil o medida detectada; omitiendo precarga TTS automática.")
			return stats

	has_net = await asyncio.to_thread(is_internet_available)
	if not has_net:
		stats["offline"] = 1
		logger.info("📡 Sin conexión a internet; omitiendo precarga TTS en segundo plano.")
		return stats

	target_voices = list(voices) if voices else list(VOICES)
	target_db = init_tts_cache_db(db_path)

	using_default_collector = collect_preload_phrases is _DEFAULT_COLLECT_PRELOAD_PHRASES
	if using_default_collector:
		candidate_entries = collect_preload_entries(
			voices=target_voices,
			include_artist_outros=include_artist_outros,
		)
		if voices is None:
			reachable_keys = {
				get_cache_key(cat, voice, text) for cat, voice, text in candidate_entries if cat != "salida_artista"
			}
			valid_artist_keys = {
				get_cache_key(cat, voice, text)
				for cat, voice, text in collect_preload_entries(include_artist_outros=True)
				if cat == "salida_artista"
			}
			purged = await asyncio.to_thread(
				purge_unreachable_tts_cache,
				reachable_keys,
				valid_artist_keys=valid_artist_keys,
				db_path=target_db,
			)
			if purged > 0 and not quiet:
				logger.info(f"🧹 Depuradas {purged} entradas TTS inalcanzables u obsoletas antes de precargar.")
	else:
		phrases = collect_preload_phrases()
		candidate_entries = [(category, voice, text) for voice in target_voices for category, text in phrases]

	if max_mb is not None and max_mb > 0:
		current_bytes = await asyncio.to_thread(_get_cache_size_bytes, target_db)
		if current_bytes >= int(max_mb * 1024 * 1024):
			logger.info("🎙️ Caché TTS alcanzó el tope de %.1f MB; omitiendo nuevas descargas.", max_mb)
			return stats

	existing_keys = await asyncio.to_thread(_load_existing_cache_keys, target_db)

	pending: list[tuple[str, str, str]] = []
	for category, voice, text in candidate_entries:
		key = get_cache_key(category, voice, text)
		if key in existing_keys:
			stats["skipped"] += 1
		else:
			pending.append((category, text, voice))

	if not pending:
		logger.info(f"🎙️ Caché TTS al día ({stats['skipped']} segmentos ya precargados).")
		return stats

	logger.info(
		f"🎙️ Precarga TTS en segundo plano: {len(pending)} segmentos nuevos por sintetizar ({stats['skipped']} ya en caché)."
	)

	semaphore = asyncio.Semaphore(max(1, concurrency))
	batch_size = max(1, concurrency * 4)
	max_bytes = int(max_mb * 1024 * 1024) if (max_mb is not None and max_mb > 0) else None

	for idx in range(0, len(pending), batch_size):
		batch = pending[idx : idx + batch_size]
		tasks = [
			asyncio.create_task(
				_synthesize_one(
					semaphore=semaphore,
					category=category,
					text=text,
					voice=voice,
					db_path=target_db,
					delay=delay,
					max_retries=max_retries,
					stats=stats,
					quiet=quiet,
				)
			)
			for category, text, voice in batch
		]
		try:
			await asyncio.gather(*tasks)
		except asyncio.CancelledError:
			for t in tasks:
				t.cancel()
			await asyncio.gather(*tasks, return_exceptions=True)
			raise

		if max_bytes is not None:
			current_bytes = await asyncio.to_thread(_get_cache_size_bytes, target_db)
			if current_bytes >= max_bytes:
				if not quiet:
					logger.info("🎙️ Caché TTS alcanzó el tope de %.1f MB durante la precarga; deteniendo.", max_mb)
				break

	if stats["synthesized"] > 0:
		await asyncio.to_thread(prune_tts_cache_db, max_entries=max_entries, max_mb=max_mb, db_path=target_db)

	logger.info(
		f"🎙️ Precarga TTS finalizada -> nuevos: {stats['synthesized']}, en caché: {stats['skipped']}, fallidos: {stats['failed']}."
	)
	return stats
