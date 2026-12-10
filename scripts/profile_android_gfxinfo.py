#!/usr/bin/env python3
"""
Perfilador de rendimiento gráfico (`dumpsys gfxinfo`) para La Rockola del Carpincho en Android.

Ejecuta un recorrido reproducible de scroll, cambio de pestañas (Temazos, Ronda, Clásicos, Perillas)
y cambio de modos (ordenamiento, Carpincho locutor, DJ Bara) en dos escenarios:
1. Con canciones (biblioteca/cola activa).
2. Sin canciones (reproducción pausada y lista filtrada vacía sin alterar la biblioteca real).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass

DEFAULT_PACKAGE = "ar.carpincho.rockola"
BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


@dataclass(frozen=True, slots=True)
class GfxMetrics:
	"""Métricas clave extraídas de `dumpsys gfxinfo`."""

	total_frames: int
	janky_frames: int
	janky_pct: float
	p50_ms: int
	p90_ms: int
	p95_ms: int
	p99_ms: int
	gpu_p50_ms: int
	gpu_p90_ms: int
	gpu_p99_ms: int
	missed_vsync: int
	slow_ui_thread: int
	slow_bitmap_uploads: int
	slow_issue_draw: int

	@property
	def is_acceptable(self) -> bool:
		"""Umbral práctico para un reproductor a 60 Hz: jank <= 5% y p90 <= 20ms."""
		return self.janky_pct <= 5.0 and self.p90_ms <= 20


def _extract_int(pattern: str, text: str) -> int:
	match = re.search(pattern, text)
	return int(match.group(1)) if match else 0


def parse_gfxinfo_output(raw: str) -> GfxMetrics:
	"""Parsea la salida de `adb shell dumpsys gfxinfo <package>` (último bloque si hay varios)."""
	blocks = raw.split("** Graphics info for pid ")
	section = blocks[-1] if len(blocks) > 1 else raw

	jank_match = re.search(r"Janky frames:\s*(\d+)\s*\(([\d.]+)%\)", section)
	janky_frames = int(jank_match.group(1)) if jank_match else 0
	janky_pct = float(jank_match.group(2)) if jank_match else 0.0

	return GfxMetrics(
		total_frames=_extract_int(r"Total frames rendered:\s*(\d+)", section),
		janky_frames=janky_frames,
		janky_pct=janky_pct,
		p50_ms=_extract_int(r"50th percentile:\s*(\d+)ms", section),
		p90_ms=_extract_int(r"90th percentile:\s*(\d+)ms", section),
		p95_ms=_extract_int(r"95th percentile:\s*(\d+)ms", section),
		p99_ms=_extract_int(r"99th percentile:\s*(\d+)ms", section),
		gpu_p50_ms=_extract_int(r"50th gpu percentile:\s*(\d+)ms", section),
		gpu_p90_ms=_extract_int(r"90th gpu percentile:\s*(\d+)ms", section),
		gpu_p99_ms=_extract_int(r"99th gpu percentile:\s*(\d+)ms", section),
		missed_vsync=_extract_int(r"Number Missed Vsync:\s*(\d+)", section),
		slow_ui_thread=_extract_int(r"Number Slow UI thread:\s*(\d+)", section),
		slow_bitmap_uploads=_extract_int(r"Number Slow bitmap uploads:\s*(\d+)", section),
		slow_issue_draw=_extract_int(r"Number Slow issue draw commands:\s*(\d+)", section),
	)


def _adb(serial: str, *args: str, capture: bool = False) -> str:
	cmd = ["adb", "-s", serial, *args]
	if capture:
		return subprocess.check_output(cmd, text=True)
	subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
	return ""


def _pick_device_serial(requested: str | None) -> str:
	if requested:
		return requested
	out = subprocess.check_output(["adb", "devices"], text=True)
	for line in out.splitlines()[1:]:
		parts = line.strip().split()
		if len(parts) >= 2 and parts[1] == "device":
			return parts[0]
	raise RuntimeError("No hay ningún dispositivo Android conectado por adb.")


def _get_screen_size(serial: str) -> tuple[int, int]:
	out = _adb(serial, "shell", "wm", "size", capture=True)
	match = re.search(r"(\d+)x(\d+)", out)
	if not match:
		return (1080, 2400)
	return int(match.group(1)), int(match.group(2))


def _dump_ui_nodes(serial: str) -> list[ET.Element]:
	_adb(serial, "shell", "uiautomator", "dump", "/sdcard/rockola_gfx_ui.xml")
	xml_text = _adb(serial, "shell", "cat", "/sdcard/rockola_gfx_ui.xml", capture=True)
	root = ET.fromstring(xml_text)
	return list(root.iter("node"))


def _center_from_bounds(bounds: str) -> tuple[int, int] | None:
	m = BOUNDS_RE.match(bounds or "")
	if not m:
		return None
	x1, y1, x2, y2 = map(int, m.groups())
	if x2 <= x1 or y2 <= y1:
		return None
	return ((x1 + x2) // 2, (y1 + y2) // 2)


def _find_center(
	nodes: list[ET.Element], *, desc: str | None = None, text_contains: str | None = None
) -> tuple[int, int] | None:
	for node in nodes:
		c_desc = node.attrib.get("content-desc", "")
		c_text = node.attrib.get("text", "")
		if desc is not None and c_desc == desc:
			return _center_from_bounds(node.attrib.get("bounds", ""))
		if text_contains is not None and text_contains in c_text:
			return _center_from_bounds(node.attrib.get("bounds", ""))
	return None


def _tap(serial: str, pt: tuple[int, int], wait: float = 0.4) -> None:
	_adb(serial, "shell", "input", "tap", str(pt[0]), str(pt[1]))
	time.sleep(wait)


def _swipe(serial: str, x1: int, y1: int, x2: int, y2: int, dur_ms: int = 220, wait: float = 0.25) -> None:
	_adb(serial, "shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(dur_ms))
	time.sleep(wait)


def _clear_search_filter(serial: str, width: int, height: int) -> None:
	"""Limpia el filtro de búsqueda en Temazos si está activo."""
	nodes = _dump_ui_nodes(serial)
	tab_temazos = _find_center(nodes, desc="Temazos") or (int(width * 0.14), int(height * 0.97))
	_tap(serial, tab_temazos, 0.35)
	nodes = _dump_ui_nodes(serial)
	clear_btn = _find_center(nodes, desc="Limpiar búsqueda")
	if clear_btn is not None:
		_tap(serial, clear_btn, 0.35)


def _run_ui_tour(serial: str, pkg: str, width: int, height: int) -> GfxMetrics:
	nodes = _dump_ui_nodes(serial)
	tab_temazos = _find_center(nodes, desc="Temazos") or (int(width * 0.14), int(height * 0.97))
	tab_ronda = _find_center(nodes, desc="Ronda") or (int(width * 0.38), int(height * 0.97))
	tab_clasicos = _find_center(nodes, desc="Clásicos") or (int(width * 0.62), int(height * 0.97))
	tab_perillas = _find_center(nodes, desc="Perillas") or (int(width * 0.86), int(height * 0.97))

	mid_x = width // 2
	y_bot = int(height * 0.73)
	y_top = int(height * 0.23)

	# Descubrimos controles de Perillas ANTES del reset para no contaminar gfxinfo con uiautomator
	_tap(serial, tab_perillas, 0.45)
	p_nodes = _dump_ui_nodes(serial)
	sort_arrival = _find_center(p_nodes, text_contains="Como llegaron") or (mid_x, int(height * 0.34))
	sort_artist = _find_center(p_nodes, text_contains="Por el que canta") or (mid_x, int(height * 0.39))
	sort_random = _find_center(p_nodes, text_contains="Mezcladito") or (mid_x, int(height * 0.44))
	radio_toggle = (int(width * 0.86), int(height * 0.57))
	dj_toggle = (int(width * 0.86), int(height * 0.65))
	_tap(serial, tab_temazos, 0.45)

	# Reiniciamos contadores antes del recorrido limpio
	_adb(serial, "shell", "dumpsys", "gfxinfo", pkg, "reset")
	time.sleep(0.4)

	# 1. Temazos + scroll
	_tap(serial, tab_temazos, 0.45)
	for _ in range(5):
		_swipe(serial, mid_x, y_bot, mid_x, y_top)
	for _ in range(3):
		_swipe(serial, mid_x, y_top, mid_x, y_bot)

	# 2. Ronda + scroll
	_tap(serial, tab_ronda, 0.45)
	for _ in range(3):
		_swipe(serial, mid_x, y_bot, mid_x, y_top)
	for _ in range(2):
		_swipe(serial, mid_x, y_top, mid_x, y_bot)

	# 3. Clásicos + scroll
	_tap(serial, tab_clasicos, 0.45)
	for _ in range(3):
		_swipe(serial, mid_x, y_bot, mid_x, y_top)
	for _ in range(2):
		_swipe(serial, mid_x, y_top, mid_x, y_bot)

	# 4. Perillas + cambio de modos + scroll
	_tap(serial, tab_perillas, 0.5)

	_tap(serial, sort_arrival, 0.35)
	_tap(serial, sort_artist, 0.35)
	_tap(serial, sort_random, 0.35)
	_tap(serial, radio_toggle, 0.35)
	_tap(serial, radio_toggle, 0.35)
	_tap(serial, dj_toggle, 0.35)
	_tap(serial, dj_toggle, 0.35)
	_swipe(serial, mid_x, y_bot, mid_x, int(height * 0.30))
	_swipe(serial, mid_x, int(height * 0.30), mid_x, y_bot)

	# Volver a Temazos
	_tap(serial, tab_temazos, 0.45)

	raw_gfx = _adb(serial, "shell", "dumpsys", "gfxinfo", pkg, capture=True)
	return parse_gfxinfo_output(raw_gfx)


def _print_comparison(results: dict[str, GfxMetrics]) -> None:
	print("\n📊 Resultado gfxinfo (scroll + pestañas + modos)")
	print("-" * 74)
	print(f"{'Escenario':<20} {'Frames':>7} {'Jank':>12} {'p50/p90/p99':>16} {'GPU p99':>9} {'Estado':>8}")
	print("-" * 74)
	for label, m in results.items():
		jank_str = f"{m.janky_frames} ({m.janky_pct:.2f}%)"
		pct_str = f"{m.p50_ms}/{m.p90_ms}/{m.p99_ms}ms"
		status = "OK" if m.is_acceptable else "REVISAR"
		print(f"{label:<20} {m.total_frames:>7} {jank_str:>12} {pct_str:>16} {m.gpu_p99_ms:>7}ms {status:>8}")
	print("-" * 74)


def main() -> int:
	parser = argparse.ArgumentParser(description="Mide dumpsys gfxinfo de La Rockola con y sin canciones.")
	parser.add_argument("--serial", help="Serial ADB del dispositivo (por defecto el primero disponible).")
	parser.add_argument("--package", default=DEFAULT_PACKAGE, help="ApplicationId de la app.")
	parser.add_argument("--skip-empty", action="store_true", help="Omitir el escenario sin canciones.")
	parser.add_argument("--json", action="store_true", help="Imprimir métricas en formato JSON.")
	args = parser.parse_args()

	serial = _pick_device_serial(args.serial)
	width, height = _get_screen_size(serial)

	_adb(serial, "shell", "input", "keyevent", "KEYCODE_WAKEUP")
	_adb(serial, "shell", "monkey", "-p", args.package, "-c", "android.intent.category.LAUNCHER", "1")
	time.sleep(1.5)

	# Limpiamos cualquier filtro previo antes de iniciar la corrida con canciones
	_clear_search_filter(serial, width, height)

	results: dict[str, GfxMetrics] = {}
	results["con_canciones"] = _run_ui_tour(serial, args.package, width, height)

	if not args.skip_empty:
		_adb(serial, "shell", "input", "keyevent", "KEYCODE_MEDIA_PAUSE")
		time.sleep(0.3)
		search_box = (int(width * 0.67), int(height * 0.14))
		_tap(serial, search_box, 0.4)
		_adb(serial, "shell", "input", "text", "zzzzzz")
		time.sleep(0.4)
		_adb(serial, "shell", "input", "keyevent", "KEYCODE_BACK")
		time.sleep(0.4)

		try:
			results["sin_canciones"] = _run_ui_tour(serial, args.package, width, height)
		finally:
			_clear_search_filter(serial, width, height)

	if args.json:
		payload = {k: {**asdict(v), "acceptable": v.is_acceptable} for k, v in results.items()}
		print(json.dumps(payload, indent=2, ensure_ascii=False))
	else:
		_print_comparison(results)
	return 0


if __name__ == "__main__":
	sys.exit(main())
