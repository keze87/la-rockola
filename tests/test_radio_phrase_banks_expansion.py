"""
Pruebas TDD para la expansión de bancos de frases radiales, resolución de GenderVariant
en bancos de contenido/clima y renderizado de placeholders en segmentos de radio.
"""

from __future__ import annotations

import re
from datetime import datetime

from app.domain.radio.classification import (
	CARPINCHO_PHRASES,
	RadioPhrase,
	resolve_segment_category,
	resolve_segment_subcategory,
)
from app.domain.radio.context import build_radio_context
from app.domain.radio.dialogue import build_radio_dialogue_plan
from app.domain.radio.phrase_banks.advertisements import (
	AVISOS_PARROQUIALES_Y_EXTRAVIOS,
	CARPINCHO_ADS,
)
from app.domain.radio.phrase_banks.artists import OUTROS_BY_ARTIST
from app.domain.radio.phrase_banks.fortunes import CARPINCHO_SABIDURIA
from app.domain.radio.phrase_banks.gossip import CHISMES_CARPINCHOS
from app.domain.radio.phrase_banks.listeners import (
	ALERTAS_INCOMODIDAD_CRIOLLA,
	DEDICATORIAS_OYENTES,
	SEPARADORES_Y_SLOGANS,
	TRANSITO_FLUVIAL_Y_CAMINOS,
)
from app.domain.radio.phrase_banks.soap_opera import NOVELA_VECINAL
from app.domain.radio.phrase_banks.weather import (
	RAIN_DESCRIPTIONS,
	WEATHER_DESC_PHRASES,
)
from app.domain.radio.preload import collect_preload_phrases
from app.domain.radio.templates import get_all_weather_desc_phrases, get_weather_desc_phrase
from app.domain.radio.validation import validate_radio_banks
from app.domain.radio.voices import VOICE_ELENA, VOICE_TOMAS, VOICE_VALENTINA, GenderVariant
from app.infrastructure.weather.client import describir_lluvias, get_all_rain_descriptions


def test_new_phrases_added_to_all_banks() -> None:
	"""Verifica que todos los bancos incorporen las nuevas frases sin filtros, sin duplicados y con variantes de género."""
	assert len(AVISOS_PARROQUIALES_Y_EXTRAVIOS) >= 50
	assert len(CARPINCHO_ADS) >= 126
	assert len(CARPINCHO_SABIDURIA) >= 150
	assert len(CHISMES_CARPINCHOS) >= 60
	assert len(NOVELA_VECINAL) >= 70
	assert len(TRANSITO_FLUVIAL_Y_CAMINOS) >= 43
	assert len(ALERTAS_INCOMODIDAD_CRIOLLA) >= 48
	assert len(SEPARADORES_Y_SLOGANS) >= 54
	assert len(DEDICATORIAS_OYENTES) >= 76

	for key in ((False, False), (True, False), (False, True), (True, True)):
		assert len(RAIN_DESCRIPTIONS[key]) >= 14, f"Faltan frases en RAIN_DESCRIPTIONS[{key}]"

	for cond, phrases in WEATHER_DESC_PHRASES.items():
		assert len(phrases) >= 9, f"Faltan frases en WEATHER_DESC_PHRASES[{cond}]"

	# Artistas principales tienen al menos 6 outros y variedad picante/sin filtros
	for artist in ("epica", "charly garcia", "soda stereo", "gilda", "sandro", "shakira", "luis miguel", "dua lipa"):
		assert len(OUTROS_BY_ARTIST[artist]) >= 6, f"Faltan outros para {artist}"

	total_outros = sum(len(bank) for bank in OUTROS_BY_ARTIST.values())
	assert total_outros >= 2200, f"Falta variedad global en OUTROS_BY_ARTIST ({total_outros})"

	# Cobertura de frases atrevidas / sin filtros en los bancos nuevos
	all_ads_text = " ".join(str(x) for x in CARPINCHO_ADS).lower()
	# assert "telo flotante el camalote" in all_ads_text
	assert "lencería la nutria traviesa" in all_ads_text

	all_gossip_text = " ".join(str(x) for x in CHISMES_CARPINCHOS).lower()
	assert "club nocturno flotante" in all_gossip_text

	all_fortunes_text = " ".join(str(x) for x in CARPINCHO_SABIDURIA).lower()
	assert "sábanas en el piso" in all_fortunes_text

	# Nuevos artistas/bandas agregados desde la biblioteca y sus alias
	from app.domain.radio.phrase_banks.artists import resolve_outro_artist_key

	for artist in ("queen", "the beatles", "pink floyd", "ac dc", "nirvana", "bad bunny", "beabadoobee"):
		assert artist in OUTROS_BY_ARTIST, f"Falta artista nuevo: {artist}"
		assert len(OUTROS_BY_ARTIST[artist]) >= 3, f"Faltan outros para {artist}"

	assert resolve_outro_artist_key("AC/DC") == "ac dc"
	assert resolve_outro_artist_key("The Beatles") == "the beatles"
	assert resolve_outro_artist_key("Beatles") == "the beatles"
	assert resolve_outro_artist_key("Guns N' Roses") == "guns n roses"

	# Segundo lote de artistas (1-track / biblioteca) y sus alias
	for artist in (
		"2pac",
		"alejandro lerner",
		"luis alberto spinetta",
		"seru giran",
		"sumo",
		"metallica",
		"depeche mode",
		"ke personajes",
		"ruben rada",
		"chaqueno palavecino",
	):
		assert artist in OUTROS_BY_ARTIST, f"Falta artista nuevo: {artist}"
		assert len(OUTROS_BY_ARTIST[artist]) >= 3, f"Faltan outros para {artist}"

	assert resolve_outro_artist_key("Spinetta") == "luis alberto spinetta"
	assert resolve_outro_artist_key("Adrián Barilari") == "barilari"
	assert resolve_outro_artist_key("El Negro Rada") == "ruben rada"
	assert resolve_outro_artist_key("Tupac") == "2pac"
	assert resolve_outro_artist_key("Tupac Shakur") == "2pac"
	assert resolve_outro_artist_key("Macklemore & Ryan Lewis") == "macklemore"

	# Sin duplicados dentro de cada artista y con las nuevas frases de RKT, romanticismo y amperes
	for artist, bank in OUTROS_BY_ARTIST.items():
		assert len(set(bank)) == len(bank), f"Frases duplicadas en OUTROS_BY_ARTIST[{artist!r}]"

	assert any("RKT" in str(o) for o in OUTROS_BY_ARTIST["la joaqui"])
	assert any("amperes" in str(o).lower() for o in OUTROS_BY_ARTIST["metallica"])
	assert any("elegancia que te desarma" in str(o).lower() for o in OUTROS_BY_ARTIST["luis miguel"])

	# Sin fragmentos en inglés ni errores tipográficos ("y irónico")
	all_outros_text = " ".join(
		v
		for bank in OUTROS_BY_ARTIST.values()
		for item in bank
		for v in (item.all_variants() if isinstance(item, GenderVariant) else (item,))
	)
	assert "taking control" not in all_outros_text.lower()
	assert "y irónico" not in all_outros_text.lower()


def test_gender_variants_in_all_banks_are_well_formed_and_grammatical() -> None:
	"""Verifica que todo GenderVariant tenga ramas distintas y sin errores gramaticales como 'media + adjetivo'."""
	banks: list[tuple[str, tuple[str | GenderVariant, ...]]] = [
		("AVISOS_PARROQUIALES_Y_EXTRAVIOS", AVISOS_PARROQUIALES_Y_EXTRAVIOS),
		("CARPINCHO_ADS", CARPINCHO_ADS),
		("CARPINCHO_SABIDURIA", CARPINCHO_SABIDURIA),
		("CHISMES_CARPINCHOS", CHISMES_CARPINCHOS),
		("NOVELA_VECINAL", NOVELA_VECINAL),
		("TRANSITO_FLUVIAL_Y_CAMINOS", TRANSITO_FLUVIAL_Y_CAMINOS),
		("ALERTAS_INCOMODIDAD_CRIOLLA", ALERTAS_INCOMODIDAD_CRIOLLA),
		("SEPARADORES_Y_SLOGANS", SEPARADORES_Y_SLOGANS),
		("DEDICATORIAS_OYENTES", DEDICATORIAS_OYENTES),
		*((f"RAIN_DESCRIPTIONS_{k}", v) for k, v in RAIN_DESCRIPTIONS.items()),
		*((f"WEATHER_DESC_PHRASES_{k}", v) for k, v in WEATHER_DESC_PHRASES.items()),
		*((f"OUTROS_BY_ARTIST_{k}", v) for k, v in OUTROS_BY_ARTIST.items()),
	]

	bad_adverb_re = re.compile(r"\bmedia\s+(?:despistada|desconfiada|asustada|miedosa)\b", re.IGNORECASE)
	found_gv_banks: set[str] = set()

	for bank_name, bank in banks:
		for item in bank:
			if isinstance(item, GenderVariant):
				found_gv_banks.add(bank_name)
				matrix = {item.for_gender(s, l).strip() for s in ("m", "f") for l in ("m", "f")}
				assert len(matrix) >= 2, f"{bank_name}: GenderVariant sin variación real: {item}"
				for variant in item.all_variants():
					assert not bad_adverb_re.search(variant), f"{bank_name}: error 'media + adj' en: {variant}"

	assert "CARPINCHO_SABIDURIA" in found_gv_banks
	assert "NOVELA_VECINAL" in found_gv_banks
	assert "SEPARADORES_Y_SLOGANS" in found_gv_banks


def test_dialogue_plan_resolves_gender_variant_and_placeholders_in_radio_phrase() -> None:
	"""Verifica que build_radio_dialogue_plan resuelva GenderVariant y placeholders dentro de RadioPhrase."""
	gv = GenderVariant(
		mm="Hoy me levanté perezoso, {host}, pero {momento} se disfruta igual, compadre.",
		mf="Hoy me levanté perezoso, {host}, pero {momento} se disfruta igual, comadre.",
		fm="Hoy me levanté perezosa, {host}, pero {momento} se disfruta igual, compadre.",
		ff="Hoy me levanté perezosa, {host}, pero {momento} se disfruta igual, comadre.",
		ma="Hoy me levanté perezoso, pero {momento} se disfruta igual.",
		fa="Hoy me levanté perezosa, pero {momento} se disfruta igual.",
		aa="Hoy la fiaca ganó la partida, pero {momento} se disfruta igual.",
	)
	rp = RadioPhrase(gv, "fortuna", "fortuna_reflexiva")
	ctx = build_radio_context(datetime(2026, 12, 9, 10, 0))

	# En diálogo: host=Tomás ('m'), cohost=Valentina ('f') habla la fortuna mirando a Tomás ('m') -> 'fm'
	plan_fm = build_radio_dialogue_plan(
		fortuna=rp,
		host_voice=VOICE_TOMAS,
		cohost_voice=VOICE_VALENTINA,
		dialogue_mode=True,
		ctx=ctx,
		block_order=("hora", "contenido"),
	)
	content_fm = next(t[0] for t in plan_fm if t[2] == "fortuna")
	assert "perezosa" in content_fm
	assert "compadre" in content_fm
	assert "Tomás" in content_fm
	assert "{" not in content_fm

	# En solo: host=Elena ('f') habla la fortuna con oyente neutro ('a') -> 'fa'
	plan_solo = build_radio_dialogue_plan(
		fortuna=rp,
		host_voice=VOICE_ELENA,
		dialogue_mode=False,
		ctx=ctx,
		block_order=("hora", "contenido"),
	)
	content_solo = next(t[0] for t in plan_solo if t[2] == "fortuna")
	assert "perezosa" in content_solo
	assert "{" not in content_solo


def test_weather_gender_variant_resolution_and_preload() -> None:
	"""Verifica resolución de GenderVariant en clima y expansión completa para precarga."""
	rain_all = get_all_rain_descriptions()
	assert rain_all
	assert all(isinstance(x, str) and "GenderVariant" not in x for x in rain_all)

	desc_all = get_all_weather_desc_phrases()
	assert desc_all
	assert all(isinstance(x, str) and "GenderVariant" not in x for x in desc_all)

	# Si existe GenderVariant en RAIN_DESCRIPTIONS[(False, False)], resolver por género debe devolver str
	for idx, item in enumerate(RAIN_DESCRIPTIONS[(False, False)]):
		if isinstance(item, GenderVariant):
			m_res = describir_lluvias(False, False, variant_idx=idx, speaker_gender="f", listener_gender="m")
			f_res = describir_lluvias(False, False, variant_idx=idx, speaker_gender="m", listener_gender="f")
			assert isinstance(m_res, str)
			assert isinstance(f_res, str)
			assert m_res != f_res

	for idx, item in enumerate(WEATHER_DESC_PHRASES["thunderstorm"]):
		if isinstance(item, GenderVariant):
			res_f = get_weather_desc_phrase(
				code=200,
				variant_idx=idx,
				speaker_gender="f",
				listener_gender="m",
			)
			res_m = get_weather_desc_phrase(
				code=200,
				variant_idx=idx,
				speaker_gender="m",
				listener_gender="f",
			)
			assert isinstance(res_f, str)
			assert isinstance(res_m, str)
			assert res_f != res_m


def test_classification_preload_and_validation_with_gender_variants() -> None:
	"""Verifica que clasificación, precarga y validación estática soporten GenderVariant sin errores."""
	for rp in CARPINCHO_PHRASES:
		cat = resolve_segment_category(rp)
		subcat = resolve_segment_subcategory(rp, category=cat)
		assert cat in {"fortuna", "aviso", "alerta_criolla", "oyentes", "chismes", "novela"}
		assert subcat

	preload_items = collect_preload_phrases()
	assert preload_items
	for _cat, txt in preload_items:
		assert isinstance(txt, str)
		assert "{" not in txt, f"Placeholder sin resolver en precarga: {txt}"
		assert "GenderVariant" not in txt, f"GenderVariant sin expandir en precarga: {txt}"

	issues = validate_radio_banks(strict=True)
	assert issues == [], f"validate_radio_banks reportó errores: {issues}"


def test_host_nicknames_and_personal_artist_stories_are_reachable_and_gender_safe() -> None:
	"""Apodos de locutores/cohost y vivencias personales de artistas deben ser alcanzables y respetar género."""
	from app.domain.radio.phrase_banks import APODOS_COHOST, APODOS_LOCUTOR
	from app.domain.radio.preload import collect_preload_entries
	from app.domain.radio.segments import RADIO_INTROS, get_intros_for_first_block
	from app.domain.radio.voices import VOICE_ELENA, VOICE_TOMAS

	assert len(APODOS_LOCUTOR) >= 10
	assert len(APODOS_COHOST) >= 10

	# Apodos del locutor deben estar en RADIO_INTROS (alcanzables en solo y diálogo)
	for item in APODOS_LOCUTOR:
		assert item in RADIO_INTROS

	# Apodos de cohost NO deben entrar en intros de modo solo, pero SÍ cuando include_cohost_intros=True
	solo_intros = get_intros_for_first_block(
		"contenido", speaker_gender="m", listener_gender="a", include_cohost_intros=False
	)
	assert not any("ladrón oficial de mis facturas" in x for x in solo_intros)
	duo_intros = get_intros_for_first_block(
		"contenido", speaker_gender="m", listener_gender="f", include_cohost_intros=True
	)
	assert any("ladrona oficial de mis facturas" in x for x in duo_intros)

	# Precarga debe incluir ambos apodos con placeholders resueltos y sin fuga de género
	entries = collect_preload_entries(include_artist_outros=True)
	intro_elena = [txt for cat, voice, txt in entries if cat == "intro" and voice == VOICE_ELENA]
	intro_tomas = [txt for cat, voice, txt in entries if cat == "intro" and voice == VOICE_TOMAS]
	assert any("jefa indiscutida del micrófono" in txt for txt in intro_elena)
	assert any("carpincho alfa del micrófono" in txt for txt in intro_tomas)
	assert any(
		"Y acá a mi lado está Tomás, mi cómplice en el delito radial y el ladrón oficial de mis facturas." == txt
		for txt in intro_elena
	)
	assert not any("{" in txt or "}" in txt for _, _, txt in entries)

	# Vivencias personales de locutores en artistas y género correcto para voces femeninas
	assert any("Con esta banda me caso" in str(o) for o in OUTROS_BY_ARTIST["la oreja de van gogh"])
	assert any("Eugenia Quevedo" in str(o) for o in OUTROS_BY_ARTIST["eugenia quevedo"])
	artist_elena = [txt for cat, voice, txt in entries if cat == "salida_artista" and voice == VOICE_ELENA]
	assert not any("hecho un poeta" in txt for txt in artist_elena)
	assert not any("abrazado a desconocidos" in txt for txt in artist_elena)
	assert not any("sonriendo solo" in txt for txt in artist_elena)
	assert not any("modo serio de locutor." in txt for txt in artist_elena)

	# Bandas en inglés también deben poder nombrarse directo en OUTROS_BY_ARTIST (el TTS usa fonética)
	assert any("AC/DC" in str(o) for o in OUTROS_BY_ARTIST["ac dc"])
	assert any("Bad Bunny" in str(o) for o in OUTROS_BY_ARTIST["bad bunny"])
	assert any("Guns" in str(o) for o in OUTROS_BY_ARTIST["guns n roses"])
	assert any("Queen" in str(o) for o in OUTROS_BY_ARTIST["queen"])
	assert any("Pink Floyd" in str(o) for o in OUTROS_BY_ARTIST["pink floyd"])
	assert any("The Beatles" in str(o) for o in OUTROS_BY_ARTIST["the beatles"])
