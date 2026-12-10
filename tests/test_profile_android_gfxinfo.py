"""
Pruebas unitarias para el parser y evaluación de salud de `scripts/profile_android_gfxinfo.py`.
"""

from __future__ import annotations

from scripts.profile_android_gfxinfo import GfxMetrics, _find_center, parse_gfxinfo_output

SAMPLE_GFXINFO = """
** Graphics info for pid 14750 [ar.carpincho.rockola] **

Stats since: 636282444572221ns
Total frames rendered: 1353
Janky frames: 35 (2.59%)
Janky frames (legacy): 255 (18.85%)
50th percentile: 11ms
90th percentile: 18ms
95th percentile: 21ms
99th percentile: 31ms
Number Missed Vsync: 3
Number High input latency: 2527
Number Slow UI thread: 13
Number Slow bitmap uploads: 0
Number Slow issue draw commands: 27
50th gpu percentile: 4ms
90th gpu percentile: 6ms
95th gpu percentile: 6ms
99th gpu percentile: 9ms
"""


def test_parse_gfxinfo_output_extracts_all_metrics() -> None:
	"""Verifica que el parser extraiga correctamente las métricas principales de dumpsys gfxinfo."""
	metrics = parse_gfxinfo_output(SAMPLE_GFXINFO)
	assert isinstance(metrics, GfxMetrics)
	assert metrics.total_frames == 1353
	assert metrics.janky_frames == 35
	assert metrics.janky_pct == 2.59
	assert metrics.p50_ms == 11
	assert metrics.p90_ms == 18
	assert metrics.p95_ms == 21
	assert metrics.p99_ms == 31
	assert metrics.gpu_p50_ms == 4
	assert metrics.gpu_p90_ms == 6
	assert metrics.gpu_p99_ms == 9
	assert metrics.missed_vsync == 3
	assert metrics.slow_ui_thread == 13
	assert metrics.slow_bitmap_uploads == 0
	assert metrics.slow_issue_draw == 27
	assert metrics.is_acceptable is True


def test_find_center_finds_clear_search_button() -> None:
	"""Verifica que el buscador de nodos UI encuentre el botón 'Limpiar búsqueda'."""
	import xml.etree.ElementTree as ET

	root = ET.fromstring('<hierarchy><node content-desc="Limpiar búsqueda" bounds="[940,280][1020,360]" /></hierarchy>')
	pt = _find_center(list(root.iter("node")), desc="Limpiar búsqueda")
	assert pt == (980, 320)
