"""
Pruebas de la arquitectura de variantes por género (any, m, f) y eliminación de placeholders obsoletos.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from app.domain.radio.context import build_radio_context
from app.domain.radio.dialogue import (
	build_radio_dialogue_plan,
)
from app.domain.radio.nlp import get_phrase_last_played, record_phrase_played
from app.domain.radio.segments import (
	BASE_RADIO_INTROS,
	get_intros_for_first_block,
	get_pases_for_weather_condition,
)
from app.domain.radio.templates import (
	expand_phrase_variants,
	render_phrase,
	resolve_bank_for_gender,
	resolve_phrase_for_gender,
)
from app.domain.radio.validation import ALLOWED_RADIO_PLACEHOLDERS, validate_radio_banks
from app.domain.radio.voices import (
	VOICE_ELENA,
	VOICE_MARIA,
	VOICE_TOMAS,
	VOICE_VALENTINA,
	GenderVariant,
	resolve_voice_gender,
)
from app.infrastructure.db.connection import init_db


def test_gender_variant_model() -> None:
	"""Verifica la resolución directa de GenderVariant según el género solicitado y que no sea tupla."""
	from app.domain.radio.classification import resolve_segment_category, resolve_segment_subcategory

	gv_speaker = GenderVariant(
		ma="Acá {host} el jefe de la mañana.",
		fa="Acá {host} la jefa de la mañana.",
	)
	assert not isinstance(gv_speaker, tuple), "GenderVariant debe ser dataclass, no NamedTuple/tuple"
	assert gv_speaker.for_gender("m", "m") == "Acá {host} el jefe de la mañana."
	assert gv_speaker.for_gender("m", "f") == "Acá {host} el jefe de la mañana."
	assert gv_speaker.for_gender("f", "m") == "Acá {host} la jefa de la mañana."
	assert gv_speaker.for_gender("f", "f") == "Acá {host} la jefa de la mañana."
	assert gv_speaker.for_gender("f", "a") == "Acá {host} la jefa de la mañana."
	assert gv_speaker.all_variants() == (
		"Acá {host} el jefe de la mañana.",
		"Acá {host} la jefa de la mañana.",
	)

	gv_listener = GenderVariant(
		am="Hola, compadre.",
		af="Hola, comadre.",
		aa="Hola, gente.",
	)
	assert gv_listener.for_gender("m", "m") == "Hola, compadre."
	assert gv_listener.for_gender("f", "m") == "Hola, compadre."
	assert gv_listener.for_gender("m", "f") == "Hola, comadre."
	assert gv_listener.for_gender("f", "f") == "Hola, comadre."
	assert gv_listener.for_gender("m", "a") == "Hola, gente."
	assert gv_listener.for_gender("f", "a") == "Hola, gente."

	gv_4way = GenderVariant(
		mm="Soy el mejor, compadre.",
		mf="Soy el mejor, comadre.",
		fm="Soy la mejor, compadre.",
		ff="Soy la mejor, comadre.",
	)
	assert gv_4way.for_gender("m", "m") == "Soy el mejor, compadre."
	assert gv_4way.for_gender("m", "f") == "Soy el mejor, comadre."
	assert gv_4way.for_gender("f", "m") == "Soy la mejor, compadre."
	assert gv_4way.for_gender("f", "f") == "Soy la mejor, comadre."
	assert gv_4way.for_gender("m", "a") == "Soy el mejor, compadre."
	assert gv_4way.for_gender("f", "a") == "Soy la mejor, compadre."
	assert gv_4way.all_variants() == (
		"Soy el mejor, compadre.",
		"Soy el mejor, comadre.",
		"Soy la mejor, compadre.",
		"Soy la mejor, comadre.",
	)

	import pytest

	with pytest.raises(ValueError):
		GenderVariant(mm="Solo mm", ff="Solo ff")

	# No debe confundirse con una tupla (texto, categoría)
	assert resolve_segment_category(gv_speaker) != gv_speaker.fa
	assert resolve_segment_subcategory(gv_speaker) != gv_speaker.fa


def test_resolve_phrase_and_bank_for_gender() -> None:
	"""Verifica la resolución de bancos mixtos (strings universales + GenderVariants de 1 y 2 ejes)."""
	bank: list[str | GenderVariant] = [
		"Frase universal para cualquiera.",
		GenderVariant(
			ma="Acá {host}, siempre listo.",
			fa="Acá {host}, siempre lista.",
		),
		GenderVariant(
			am="Qué grande, compadre.",
			af="Qué grande, comadre.",
		),
		GenderVariant(
			mm="Soy el mejor, compadre.",
			mf="Soy el mejor, comadre.",
			fm="Soy la mejor, compadre.",
			ff="Soy la mejor, comadre.",
		),
	]
	assert resolve_bank_for_gender(bank, "m", "f") == [
		"Frase universal para cualquiera.",
		"Acá {host}, siempre listo.",
		"Qué grande, comadre.",
		"Soy el mejor, comadre.",
	]
	assert resolve_bank_for_gender(bank, "f", "m") == [
		"Frase universal para cualquiera.",
		"Acá {host}, siempre lista.",
		"Qué grande, compadre.",
		"Soy la mejor, compadre.",
	]

	assert resolve_phrase_for_gender("Solo texto", "m", "f") == "Solo texto"
	assert resolve_phrase_for_gender("Solo texto", "f", "m") == "Solo texto"


def test_voice_gender_resolution() -> None:
	"""Verifica que las voces del sistema resuelvan su género gramatical correctamente."""
	assert resolve_voice_gender(VOICE_TOMAS) == "m"
	assert resolve_voice_gender(VOICE_ELENA) == "f"
	assert resolve_voice_gender(VOICE_MARIA) == "f"
	assert resolve_voice_gender(VOICE_VALENTINA) == "f"
	assert resolve_voice_gender(None) == "m"


def test_expand_phrase_variants_supports_gender_variant() -> None:
	"""Verifica que expand_phrase_variants expanda ambas ramas de un GenderVariant y combine {host} y {cohost} independientemente."""
	gv = GenderVariant(
		ma="Acá {host}, el jefe.",
		fa="Acá {host}, la jefa.",
	)
	variants = expand_phrase_variants(gv)
	assert len(variants) >= 4
	assert any("el jefe" in v for v in variants)
	assert any("la jefa" in v for v in variants)
	assert all("{" not in v and "}" not in v for v in variants)

	gv_4way = GenderVariant(
		mm="Acá {host} el mejor, compadre.",
		mf="Acá {host} el mejor, comadre.",
		fm="Acá {host} la mejor, compadre.",
		ff="Acá {host} la mejor, comadre.",
	)
	variants_4way = expand_phrase_variants(gv_4way)
	assert len(variants_4way) >= 16
	assert any("el mejor, comadre" in v for v in variants_4way)
	assert any("la mejor, compadre" in v for v in variants_4way)

	# Cuando una plantilla combina {host} y {cohost}, debe expandir solo pares distintos (4 x 3 = 12 combinaciones)
	dual_tpl = "Acá {host}, con {cohost}, acompañándote en La Rockola."
	dual_variants = expand_phrase_variants(dual_tpl)
	assert len(dual_variants) == 12
	assert "Acá Tomás, con Tomás, acompañándote en La Rockola." not in dual_variants
	assert "Acá Elena, con Elena, acompañándote en La Rockola." not in dual_variants
	assert "Acá Tomás, con Elena, acompañándote en La Rockola." in dual_variants
	assert "Acá Elena, con Valentina, acompañándote en La Rockola." in dual_variants
	assert "Acá Valentina, con Tomás, acompañándote en La Rockola." in dual_variants


def test_render_phrase_strict_signature() -> None:
	"""Verifica que render_phrase no trague kwargs desconocidos ni acepte parámetros obsoletos."""
	import pytest

	with pytest.raises(TypeError):
		render_phrase("Hola {host}", unknown_typo="valor")  # type: ignore[call-arg]

	with pytest.raises(TypeError):
		render_phrase("Hola {host}", addressee_voice=VOICE_ELENA)  # type: ignore[call-arg]


def test_legacy_gender_placeholders_removed() -> None:
	"""Verifica que los viejos placeholders rígidos ({vocativo}, {companero}, {filosofo}) hayan sido removidos."""
	assert "vocativo" not in ALLOWED_RADIO_PLACEHOLDERS
	assert "companero" not in ALLOWED_RADIO_PLACEHOLDERS
	assert "filosofo" not in ALLOWED_RADIO_PLACEHOLDERS
	assert ALLOWED_RADIO_PLACEHOLDERS == {"momento", "saludo", "cohost", "host"}


def test_radio_intros_contain_gender_variants() -> None:
	"""Verifica que BASE_RADIO_INTROS contenga variantes de género para presentaciones del locutor."""
	has_gv = any(isinstance(intro, GenderVariant) for intro in BASE_RADIO_INTROS)
	assert has_gv, "BASE_RADIO_INTROS debe contener elementos GenderVariant"

	# Verificamos que get_intros_for_first_block filtre por género si se solicita
	m_intros = get_intros_for_first_block("hora", speaker_gender="m")
	f_intros = get_intros_for_first_block("hora", speaker_gender="f")
	assert all(isinstance(i, str) for i in m_intros)
	assert all(isinstance(i, str) for i in f_intros)
	assert any("listo" in i for i in m_intros)
	assert any("lista" in i for i in f_intros)


def test_pases_and_reactions_use_gender_variants() -> None:
	"""Verifica que pases y reacciones usen GenderVariant según hablante y oyente."""
	pases_m = get_pases_for_weather_condition("frio", speaker_gender="f", listener_gender="m")
	pases_f = get_pases_for_weather_condition("frio", speaker_gender="m", listener_gender="f")
	assert any("compadre" in p for p in pases_m)
	assert any("comadre" in p for p in pases_f)
	assert not any("comadre" in p for p in pases_m)
	assert not any("compadre" in p for p in pases_f)


def test_dialogue_plan_uses_correct_gender_for_host_and_cohost(tmp_path: Path, monkeypatch) -> None:
	"""Verifica determinísticamente las 4 combinaciones (mm, mf, fm, ff) y variantes de 1 eje en diálogo."""
	import app.domain.radio.dialogue as dialogue_mod
	from app.domain.radio.classification import RadioPhrase

	db_file = tmp_path / "test_dialogue_gender.db"
	init_db(db_file)
	ctx = build_radio_context(datetime(2026, 11, 8, 10, 0))

	forced_intro_gv = GenderVariant(
		ma="Acá {host}, el jefe de la mañana.",
		fa="Acá {host}, la jefa de la mañana.",
	)
	forced_outro_gv = GenderVariant(
		ma="Me acomodo las bermudas y bailo.",
		fa="Me acomodo la pollera y bailo.",
	)
	forced_pase_gv = GenderVariant(
		am="A ver compadre {cohost}, cantame el clima.",
		af="A ver comadre {cohost}, cantame el clima.",
	)
	forced_react_gv = GenderVariant(
		mm="¡Soy el mejor filósofo, compadre!",
		mf="¡Soy el mejor filósofo, comadre!",
		fm="¡Soy la mejor filósofa, compadre!",
		ff="¡Soy la mejor filósofa, comadre!",
	)

	monkeypatch.setattr(
		dialogue_mod,
		"get_intros_for_first_block",
		lambda first_block=None, speaker_gender=None, listener_gender="a": (
			forced_intro_gv.for_gender(speaker_gender or "m", listener_gender),
		),
	)
	monkeypatch.setattr(
		dialogue_mod,
		"get_outros_for_category",
		lambda cat, mode="continue", speaker_gender=None, listener_gender="a", ctx=None, **_kwargs: (
			forced_outro_gv.for_gender(speaker_gender or "m", listener_gender),
		),
	)
	monkeypatch.setattr(
		dialogue_mod,
		"get_pases_for_weather_condition",
		lambda cond=None, speaker_gender=None, listener_gender="a": (
			forced_pase_gv.for_gender(speaker_gender or "m", listener_gender),
		),
	)
	monkeypatch.setattr(
		dialogue_mod,
		"get_reactions_for_category",
		lambda cat, subcategory=None, speaker_gender=None, listener_gender="a": (
			forced_react_gv.for_gender(speaker_gender or "m", listener_gender),
		),
	)

	# 1. Tomás (m) de host, Elena (f) de cohost (Elena lee la fortuna -> Tomás reacciona a Elena: mf)
	plan_tomas_elena = build_radio_dialogue_plan(
		host_voice=VOICE_TOMAS,
		cohost_voice=VOICE_ELENA,
		fortuna=RadioPhrase("Una reflexión profunda.", "fortuna"),
		weather_text="Cielo despejado",
		ctx=ctx,
		db_path=db_file,
		block_order=("hora", "clima", "contenido"),
	)
	assert plan_tomas_elena[0][0] == "Acá Tomás, el jefe de la mañana."
	assert plan_tomas_elena[-1][0] == "Me acomodo las bermudas y bailo."
	pase_tomas = next(turn[0] for turn in plan_tomas_elena if turn[2] == "pase")
	assert pase_tomas == "A ver comadre Elena, cantame el clima."
	react_mf = [turn[0] for turn in plan_tomas_elena if turn[2] == "reaccion"][-1]
	assert react_mf == "¡Soy el mejor filósofo, comadre!"

	# 2. Elena (f) de host, Tomás (m) de cohost (Tomás lee la fortuna -> Elena reacciona a Tomás: fm)
	plan_elena_tomas = build_radio_dialogue_plan(
		host_voice=VOICE_ELENA,
		cohost_voice=VOICE_TOMAS,
		fortuna=RadioPhrase("Una reflexión profunda.", "fortuna"),
		weather_text="Cielo despejado",
		ctx=ctx,
		db_path=db_file,
		block_order=("hora", "clima", "contenido"),
	)
	assert plan_elena_tomas[0][0] == "Acá Elena, la jefa de la mañana."
	assert plan_elena_tomas[-1][0] == "Me acomodo la pollera y bailo."
	pase_elena = next(turn[0] for turn in plan_elena_tomas if turn[2] == "pase")
	assert pase_elena == "A ver compadre Tomás, cantame el clima."
	react_fm = [turn[0] for turn in plan_elena_tomas if turn[2] == "reaccion"][-1]
	assert react_fm == "¡Soy la mejor filósofa, compadre!"

	# 3. Elena (f) de host, Valentina (f) de cohost (Valentina lee la fortuna -> Elena reacciona a Valentina: ff)
	plan_elena_val = build_radio_dialogue_plan(
		host_voice=VOICE_ELENA,
		cohost_voice=VOICE_VALENTINA,
		fortuna=RadioPhrase("Una reflexión profunda.", "fortuna"),
		weather_text="Cielo despejado",
		ctx=ctx,
		db_path=db_file,
		block_order=("hora", "clima", "contenido"),
	)
	react_ff = [turn[0] for turn in plan_elena_val if turn[2] == "reaccion"][-1]
	assert react_ff == "¡Soy la mejor filósofa, comadre!"


def test_real_banks_speaker_and_listener_gender_coherence(tmp_path: Path, monkeypatch) -> None:
	"""Verifica con bancos reales que Tomás (m) y Elena (f) nunca mezclen el género del hablante con el del oyente."""
	import app.domain.radio.dialogue as dialogue_mod
	from app.domain.radio.classification import RadioPhrase
	from app.domain.radio.segments import (
		RADIO_OUTROS_BREAK,
		RADIO_REACTIONS,
		REACCIONES_CHISMES,
		REACCIONES_NOVELA,
	)

	# 1. Frases que antes no tenían GenderVariant ahora deben tenerlo con ejes correctos
	loco_gv = next(
		r for r in REACCIONES_NOVELA if isinstance(r, GenderVariant) and "vuelvo loco" in r.for_gender("m", "f")
	)
	assert (
		loco_gv.for_gender("m", "f") == "¡Me vuelvo loco! ¡Esto es más turbio que mate de tres días! ¡Qué conventillo!"
	)
	assert (
		loco_gv.for_gender("f", "m") == "¡Me vuelvo loca! ¡Esto es más turbio que mate de tres días! ¡Qué conventillo!"
	)

	pancho_gv = next(
		r for r in REACCIONES_NOVELA if isinstance(r, GenderVariant) and "pancho" in r.for_gender("f", "m")
	)
	assert "quedarte tan pancha" in pancho_gv.for_gender("m", "f")
	assert "quedarte tan pancho" in pancho_gv.for_gender("f", "m")

	chisme_gv = next(
		r for r in REACCIONES_CHISMES if isinstance(r, GenderVariant) and "los tenía" in r.for_gender("m", "a")
	)
	assert "Y uno que los tenía" in chisme_gv.for_gender("m", "f")
	assert "Y una que los tenía" in chisme_gv.for_gender("f", "m")

	gata_gv = next(o for o in RADIO_OUTROS_BREAK if isinstance(o, GenderVariant) and "gata" in o.for_gender("m", "a"))
	assert "con mi gata" in gata_gv.for_gender("m", "a")
	assert "con mi gato" in gata_gv.for_gender("f", "a")

	break_compadre_gv = next(
		o for o in RADIO_OUTROS_BREAK if isinstance(o, GenderVariant) and "compadre" in o.for_gender("f", "m")
	)
	assert "comadre" in break_compadre_gv.for_gender("m", "f")
	assert "gente" in break_compadre_gv.for_gender("m", "a")
	assert "gente" in break_compadre_gv.for_gender("f", "a")

	# 2. Frase de 4 combinaciones reales en RADIO_REACTIONS
	amada_gv = next(r for r in RADIO_REACTIONS if isinstance(r, GenderVariant) and "amada" in r.for_gender("m", "m"))
	assert "a mi amada, compadre." in amada_gv.for_gender("m", "m")
	assert "a mi amada, comadre." in amada_gv.for_gender("m", "f")
	assert "a mi amado, compadre." in amada_gv.for_gender("f", "m")
	assert "a mi amado, comadre." in amada_gv.for_gender("f", "f")

	# 3. Ex novia / ocupado por otra deben depender del hablante, no del oyente
	ex_gv = next(r for r in RADIO_REACTIONS if isinstance(r, GenderVariant) and "ex novia" in r.for_gender("m", "f"))
	assert "ex novia" in ex_gv.for_gender("m", "f")
	assert "ex novio" in ex_gv.for_gender("f", "m")

	ocupado_gv = next(
		r for r in RADIO_REACTIONS if isinstance(r, GenderVariant) and "ocupado por otra" in r.for_gender("m", "f")
	)
	assert "ocupado por otra" in ocupado_gv.for_gender("m", "f")
	assert "ocupado por otro" in ocupado_gv.for_gender("f", "m")

	# 4. Integración en build_radio_dialogue_plan con frase real de 4 vías
	db_file = tmp_path / "test_real_4way.db"
	init_db(db_file)
	ctx = build_radio_context(datetime(2026, 11, 8, 10, 0))
	monkeypatch.setattr(
		dialogue_mod,
		"get_reactions_for_category",
		lambda cat, subcategory=None, speaker_gender=None, listener_gender="a": (
			amada_gv.for_gender(speaker_gender or "m", listener_gender),
		),
	)
	plan_tomas_to_elena = build_radio_dialogue_plan(
		host_voice=VOICE_TOMAS,
		cohost_voice=VOICE_ELENA,
		fortuna=RadioPhrase("Una reflexión.", "unknown"),
		ctx=ctx,
		db_path=db_file,
	)
	react_te = [t[0] for t in plan_tomas_to_elena if t[2] == "reaccion"][-1]
	assert "a mi amada, comadre." in react_te

	plan_elena_to_tomas = build_radio_dialogue_plan(
		host_voice=VOICE_ELENA,
		cohost_voice=VOICE_TOMAS,
		fortuna=RadioPhrase("Una reflexión.", "unknown"),
		ctx=ctx,
		db_path=db_file,
	)
	react_et = [t[0] for t in plan_elena_to_tomas if t[2] == "reaccion"][-1]
	assert "a mi amado, compadre." in react_et


def test_recency_anti_repetition_couples_gender_variants(tmp_path: Path) -> None:
	"""Verifica que registrar la reproducción de una variante femenina impida que la masculina se repita de inmediato."""
	db_file = tmp_path / "test_recency_coupling.db"
	init_db(db_file)

	# Buscamos una intro GenderVariant real de BASE_RADIO_INTROS
	gv = next(i for i in BASE_RADIO_INTROS if isinstance(i, GenderVariant) and "jefe" in (i.ma or ""))

	# Elena dice la versión femenina
	spoken_f = render_phrase(gv.for_gender("f", "a"), host_name="Elena", host_voice=VOICE_ELENA)
	record_phrase_played(spoken_f, category="intro", timestamp=50000.0, db_path=db_file)

	# La consulta sobre la versión masculina ("Acá Tomás, el jefe...") debe reflejar que ya fue reproducida
	last_m = get_phrase_last_played(gv.for_gender("m", "a"), category="intro", db_path=db_file)
	assert last_m == 50000.0


def test_build_content_block_has_no_unreachable_code() -> None:
	"""Verifica por AST que _build_content_block no tenga sentencias inalcanzables tras el return."""
	import ast

	dialogue_path = Path("app/domain/radio/dialogue.py")
	tree = ast.parse(dialogue_path.read_text(encoding="utf-8"))

	content_block_fn = None
	for node in ast.walk(tree):
		if isinstance(node, ast.FunctionDef) and node.name == "_build_content_block":
			content_block_fn = node
			break

	assert content_block_fn is not None, "No se encontró la función _build_content_block"
	returns = [stmt for stmt in content_block_fn.body if isinstance(stmt, ast.Return)]
	assert len(returns) == 1, f"Se esperaba exactamente 1 return en _build_content_block, pero hay {len(returns)}"
	assert isinstance(content_block_fn.body[-1], ast.Return), "La última sentencia debe ser el return"


def test_carpincho_gender_styling_phrases_in_banks() -> None:
	"""Verifica que los bancos contengan frases que retraten la feminidad y masculinidad carpincha (ropa, facha, looks)."""
	from app.domain.radio.segments import PASES_A_CLIMA, RADIO_OUTROS

	# 1. Intros con bermudas / mini / looks
	intros_gv = [i for i in BASE_RADIO_INTROS if isinstance(i, GenderVariant)]
	assert any("mini re cortita" in i.for_gender("f", "a") and "bermudas" in i.for_gender("m", "a") for i in intros_gv)
	assert any("congelan las patas" in i.for_gender("f", "a") for i in intros_gv)

	# 2. Outros con pollera / bermudas o calzado festivo
	outros_gv = [o for o in RADIO_OUTROS if isinstance(o, GenderVariant)]
	assert any("pollera" in o.for_gender("f", "a") and "bermudas" in o.for_gender("m", "a") for o in outros_gv)

	# 3. Pases al clima con looks de frío / calor
	pases_gv = [p for p in PASES_A_CLIMA if isinstance(p, GenderVariant)]
	assert any("mini re cortita" in p.for_gender("m", "f") or "solero" in p.for_gender("m", "f") for p in pases_gv)


def test_carpincho_dating_ex_and_levante_phrases() -> None:
	"""Verifica frases picantes separadas en bancos específicos y que las de noche no salgan a las 8 de la mañana."""
	from app.domain.radio.segments import (
		RADIO_OUTROS,
		RADIO_OUTROS_NIGHT,
		RADIO_OUTROS_PREVIA,
		RADIO_OUTROS_ROMANCE,
		RADIO_REACTIONS,
		get_outros_for_category,
	)

	# 1. Los cierres románticos, de previa y nocturnos están separados de RADIO_OUTROS general
	romance_gv = [o for o in RADIO_OUTROS_ROMANCE if isinstance(o, GenderVariant)]
	assert any(
		"dedico a una de mis novias" in o.for_gender("m", "a")
		and "dedico a uno de mis novios" in o.for_gender("f", "a")
		for o in romance_gv
	)
	assert any("de levante" in str(o) for o in RADIO_OUTROS_NIGHT)
	assert any("perreo" in str(o) for o in RADIO_OUTROS_NIGHT)
	assert any("previa" in str(o).lower() for o in RADIO_OUTROS_PREVIA)

	# RADIO_OUTROS general debe mantenerse neutral para cualquier horario
	assert not any("esta noche salgo de levante" in str(o).lower() for o in RADIO_OUTROS)
	assert not any("perreo lento" in str(o).lower() for o in RADIO_OUTROS)

	# A las 8:00 AM no deben seleccionarse cierres de noche ni de previa
	ctx_morning = build_radio_context(datetime(2026, 11, 8, 8, 0))
	morning_outros = get_outros_for_category("fortuna", "continue", speaker_gender="m", ctx=ctx_morning)
	assert not any("esta noche" in o.lower() or "perreo" in o.lower() or "levante" in o.lower() for o in morning_outros)

	# A las 22:00 (noche) sí están habilitados los cierres nocturnos y de previa
	ctx_night = build_radio_context(datetime(2026, 11, 8, 22, 0))
	night_outros = get_outros_for_category("fortuna", "continue", speaker_gender="m", ctx=ctx_night)
	assert any("levante" in o.lower() or "perreo" in o.lower() for o in night_outros)

	# 2. Reacciones a la canción anterior recordando al ex
	assert any("acordar a mi ex" in str(r) or "acordar de mi ex" in str(r) for r in RADIO_REACTIONS)

	# 3. Fin de cola (break): no debe contradecirse diciendo que terminó el programa o que se cierra la transmisión
	# Se puede permitir por humor
	# assert any("de levante" in str(b) for b in RADIO_OUTROS_BREAK)
	# for item in RADIO_OUTROS_BREAK:
	# 	variants = item.all_variants() if isinstance(item, GenderVariant) else (item,)
	# 	for text in variants:
	# 		low = text.lower()
	# 		assert "terminó el programa" not in low, f"Contradicción en RADIO_OUTROS_BREAK: {text}"
	# 		assert "cerramos la transmisión" not in low, f"Contradicción en RADIO_OUTROS_BREAK: {text}"
	# 		assert "apago el micrófono" not in low, f"Contradicción en RADIO_OUTROS_BREAK: {text}"
	# 		assert "cerramos el micrófono" not in low, f"Contradicción en RADIO_OUTROS_BREAK: {text}"


def test_carpincho_previa_romance_and_gender_habits() -> None:
	"""Verifica frases de previa, romance isleño y hábitos de carpinchos machos vs carpinchas."""
	from app.domain.radio.segments import (
		BASE_RADIO_INTROS,
		RADIO_OUTROS_PREVIA,
		RADIO_OUTROS_ROMANCE,
	)

	# 1. Previa en intros y banco de outros de previa
	assert any("previa" in str(i).lower() for i in BASE_RADIO_INTROS)
	assert any("previa" in str(o).lower() for o in RADIO_OUTROS_PREVIA)

	# 2. Romance y actos románticos carpinchos (camalotes, juncos, serenatas)
	assert any(
		"camalote" in str(o) and ("romance" in str(o) or "enamor" in str(o) or "ramo" in str(o))
		for o in RADIO_OUTROS_ROMANCE
	)

	# 3. Hábitos de machos (hacer fuerza con caranchos) vs carpinchas (pestañas y pintarse las garras)
	intros_gv = [i for i in BASE_RADIO_INTROS if isinstance(i, GenderVariant)]
	assert any(
		"fuerza con caranchos" in i.for_gender("m", "a")
		and ("pestañas" in i.for_gender("f", "a") or "garras" in i.for_gender("f", "a"))
		for i in intros_gv
	)
	assert any(
		"pintarme las garras" in i.for_gender("f", "a") or "pintarse las garras" in i.for_gender("f", "a")
		for i in intros_gv
	)


def test_static_validation_passes_with_gender_variants_and_rejects_identical_branches() -> None:
	"""Verifica que validate_radio_banks valide todos los bancos y que no existan GenderVariants redundantes."""
	from app.domain.radio.segments import (
		PASES_A_CLIMA,
		RADIO_INTROS,
		RADIO_OUTROS,
		RADIO_OUTROS_BREAK,
		RADIO_REACTIONS,
		REACCIONES_BY_CATEGORY,
		REACCIONES_CLIMA,
	)

	validate_radio_banks(strict=True)

	all_banks = [
		RADIO_INTROS,
		RADIO_OUTROS,
		RADIO_OUTROS_BREAK,
		PASES_A_CLIMA,
		RADIO_REACTIONS,
		*REACCIONES_BY_CATEGORY.values(),
		*REACCIONES_CLIMA.values(),
	]
	for bank in all_banks:
		for item in bank:
			if isinstance(item, GenderVariant):
				resolved = {item.for_gender(s, l).strip() for s in ("m", "f") for l in ("m", "f")}
				assert len(resolved) >= 2, f"GenderVariant sin variación real: {item}"


def test_all_tts_variants_expand_without_unresolved_placeholders() -> None:
	"""Verifica que todas las plantillas y variantes de género se expandan limpiamente para TTS sin placeholders huérfanos."""
	from app.domain.radio.segments import (
		LEAD_INS_BY_CATEGORY,
		OUTROS_BY_CATEGORY,
		PASES_A_CLIMA,
		RADIO_INTROS,
		RADIO_OUTROS,
		RADIO_OUTROS_BREAK,
		RADIO_OUTROS_DJ,
		RADIO_OUTROS_NIGHT,
		RADIO_OUTROS_PAUSE,
		RADIO_OUTROS_PREVIA,
		RADIO_OUTROS_ROMANCE,
		RADIO_REACTIONS,
		REACCIONES_BY_CATEGORY,
		REACCIONES_CLIMA,
	)

	collections = [
		RADIO_INTROS,
		RADIO_OUTROS,
		RADIO_OUTROS_ROMANCE,
		RADIO_OUTROS_PREVIA,
		RADIO_OUTROS_NIGHT,
		RADIO_OUTROS_PAUSE,
		RADIO_OUTROS_BREAK,
		RADIO_OUTROS_DJ,
		PASES_A_CLIMA,
		RADIO_REACTIONS,
		*LEAD_INS_BY_CATEGORY.values(),
		*OUTROS_BY_CATEGORY.values(),
		*REACCIONES_BY_CATEGORY.values(),
		*REACCIONES_CLIMA.values(),
	]
	for bank in collections:
		for item in bank:
			variants = expand_phrase_variants(item)
			assert variants, f"No se generaron variantes para {item}"
			for v in variants:
				assert "{" not in v and "}" not in v, f"Placeholder sin resolver en variante TTS: {v!r}"
