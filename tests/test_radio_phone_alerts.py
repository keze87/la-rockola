"""
Pruebas TDD para los avisos radiales de WhatsApp sin leer y llamadas perdidas en Android host.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.domain.radio.classification import CARPINCHO_PHRASES
from app.domain.radio.dialogue import build_radio_dialogue_plan
from app.domain.radio.linguistics import apply_rioplatense_tts_phonetics, format_fortune_for_speech
from app.domain.radio.phrase_banks.phone_alerts import (
	MISSED_CALL_ALERT_PHRASES,
	WHATSAPP_ALERT_PHRASES,
	WHATSAPP_AND_CALL_ALERT_PHRASES,
	select_phone_alert_phrase,
)
from app.domain.radio.preload import collect_preload_phrases
from app.domain.radio.service import RadioService
from app.domain.radio.voices import GenderVariant


def _all_text_variants(items: tuple[str | GenderVariant, ...]) -> list[str]:
	out: list[str] = []
	for item in items:
		if isinstance(item, GenderVariant):
			out.extend(item.all_variants())
		else:
			out.append(item)
	return out


class TestPhoneAlertPhraseBanks:
	def test_banks_are_non_empty_and_respect_fourth_wall(self) -> None:
		assert len(WHATSAPP_ALERT_PHRASES) >= 8
		assert len(MISSED_CALL_ALERT_PHRASES) >= 8
		assert len(WHATSAPP_AND_CALL_ALERT_PHRASES) >= 4

		forbidden_terms = ("whatsapp", "android", "notificación", "notificacion", "apk", "celular app")
		for phrase in (
			_all_text_variants(WHATSAPP_ALERT_PHRASES)
			+ _all_text_variants(MISSED_CALL_ALERT_PHRASES)
			+ _all_text_variants(WHATSAPP_AND_CALL_ALERT_PHRASES)
		):
			lowered = phrase.lower()
			for term in forbidden_terms:
				assert term not in lowered, f"Rompe la 4ta pared con '{term}': {phrase}"

	def test_phone_alert_phrases_are_not_in_random_carpincho_pool(self) -> None:
		random_texts = set()
		for p in CARPINCHO_PHRASES:
			if isinstance(p.text, GenderVariant):
				random_texts.update(p.text.all_variants())
			else:
				random_texts.add(p.text)

		for phrase in (
			_all_text_variants(WHATSAPP_ALERT_PHRASES)
			+ _all_text_variants(MISSED_CALL_ALERT_PHRASES)
			+ _all_text_variants(WHATSAPP_AND_CALL_ALERT_PHRASES)
		):
			assert phrase not in random_texts

	def test_phone_alert_phrases_are_included_in_preload(self) -> None:
		preload_texts = {text for _, text in collect_preload_phrases()}
		for phrase in _all_text_variants(WHATSAPP_ALERT_PHRASES):
			expected = apply_rioplatense_tts_phonetics(format_fortune_for_speech(phrase))
			assert expected in preload_texts, f"Falta precarga WhatsApp: {expected}"
		for phrase in _all_text_variants(MISSED_CALL_ALERT_PHRASES):
			expected = apply_rioplatense_tts_phonetics(format_fortune_for_speech(phrase))
			assert expected in preload_texts, f"Falta precarga llamada: {expected}"
		for phrase in _all_text_variants(WHATSAPP_AND_CALL_ALERT_PHRASES):
			expected = apply_rioplatense_tts_phonetics(format_fortune_for_speech(phrase))
			assert expected in preload_texts, f"Falta precarga ambos: {expected}"

	def test_select_phone_alert_phrase_returns_expected_type(self) -> None:
		wa = select_phone_alert_phrase("whatsapp")
		mc = select_phone_alert_phrase("missed_call")
		both = select_phone_alert_phrase("both")
		assert wa.category == "aviso"
		assert wa.subcategory == "aviso_telefono"
		assert mc.category == "aviso"
		assert mc.subcategory == "aviso_telefono"
		assert both.category == "aviso"
		assert both.subcategory == "aviso_telefono"
		assert select_phone_alert_phrase("unknown") is None


class TestPhoneAlertDialogueAndService:
	def test_dialogue_plan_uses_phone_alert_when_provided(self) -> None:
		alert = select_phone_alert_phrase("whatsapp")
		assert alert is not None
		plan = build_radio_dialogue_plan(
			fortuna=alert,
			dt=datetime(2026, 5, 1, 15, 0, tzinfo=UTC),
			dialogue_mode=True,
		)
		full_text = " ".join(seg[0] for seg in plan)
		variants = alert.text.all_variants() if isinstance(alert.text, GenderVariant) else (alert.text,)
		assert any(format_fortune_for_speech(v) in full_text for v in variants)

	@pytest.mark.asyncio
	async def test_radio_service_bypasses_pregeneration_when_phone_alert_pending(self, tmp_path: Path) -> None:
		service = RadioService(db_path=tmp_path / "test.db")
		service.announcement_path = tmp_path / "ann.mp3"
		service.pregenerated_announcement = {
			"path": str(tmp_path / "pre.mp3"),
			"display_title": "Pregenerado",
			"display_artist": "Carpincho",
			"script": "Texto viejo",
			"created_at": 9999999999.0,
		}

		fake_res = MagicMock(
			ok=True,
			display_title="Transmisión de Cabina",
			script="Llegó un mensaje tremendo a la radio.",
			error=None,
			display_artist="Carlos y Elena 🎙️",
		)

		with (
			patch.object(RadioService, "is_available", new_callable=lambda: property(lambda self: True)),
			patch("app.domain.radio.service.consume_pending_phone_alert", return_value="whatsapp"),
			patch(
				"app.domain.radio.service.create_radio_announcement", new=AsyncMock(return_value=fake_res)
			) as mock_create,
		):
			res = await service.get_or_synthesize(next_track_path=None)

		assert res[0] is True
		assert mock_create.await_count == 1
		assert mock_create.await_args.kwargs.get("phone_alert_type") == "whatsapp"
