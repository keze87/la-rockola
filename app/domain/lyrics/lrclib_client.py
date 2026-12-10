"""
Cliente HTTP asíncrono para LRCLIB (lrclib.net/api).
Obtiene únicamente letras sincronizadas (.lrc) descartando letras planas sin marcas de tiempo.
"""

from __future__ import annotations

import hashlib
import logging
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger("RockolaCarpincho")

_LRCLIB_BASE_URL = "https://lrclib.net/api"
_LRCLIB_USER_AGENT = "LaRockolaDelCarpincho/1.0 (https://github.com/keze/Rockola)"
_DURATION_TOLERANCE_SEC = 8
_IGNORED_METADATA_TOKENS = frozenset(
	{
		"",
		"desconocido",
		"unknown",
		"unknown artist",
		"unknown title",
		"nadie",
		"sin título",
		"sin titulo",
		"transmisión de cabina",
		"transmision de cabina",
	}
)
_NOISE_SUFFIX_RE = re.compile(
	r"\s*[\(\[](?:official\s*(?:music\s*)?video|official\s*audio|lyric\s*video|lyrics|"
	r"remastered(?:\s*\d{4})?|audio|hd|4k|en\s*vivo|live)[\)\]]",
	re.IGNORECASE,
)


@dataclass(frozen=True)
class LrcLibResult:
	"""Resultado de letra sincronizada proveniente de LRCLIB."""

	synced_lyrics: str
	track_name: str
	artist_name: str
	album_name: str | None = None
	duration: int | None = None


def _normalize_text(value: str | None) -> str:
	if not value:
		return ""
	decomposed = unicodedata.normalize("NFKD", str(value))
	stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
	return " ".join(stripped.strip().lower().split())


def is_valid_lyrics_query(title: str | None, artist: str | None) -> bool:
	"""Valida que la pista tenga título y artista reales antes de consultar a LRCLIB."""
	norm_title = _normalize_text(title)
	norm_artist = _normalize_text(artist)
	return bool(
		norm_title
		and norm_artist
		and norm_title not in _IGNORED_METADATA_TOKENS
		and norm_artist not in _IGNORED_METADATA_TOKENS
	)


def build_lyrics_cache_key(artist: str, title: str, duration_sec: int | None = None) -> str:
	"""Genera una clave estable SHA-256 para la caché SQLite de letras."""
	dur = int(duration_sec) if duration_sec and duration_sec > 0 else 0
	raw = f"{_normalize_text(artist)}|{_normalize_text(title)}|{dur}"
	return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _clean_search_fragment(value: str) -> str:
	cleaned = _NOISE_SUFFIX_RE.sub("", value or "")
	return " ".join(cleaned.strip().split())


def _extract_synced_text(item: Any) -> str | None:
	if not isinstance(item, dict):
		return None
	raw = item.get("syncedLyrics")
	if not isinstance(raw, str):
		return None
	text = raw.strip()
	return text if text else None


class LrcLibClient:
	"""Cliente asíncrono liviano para consultar letras sincronizadas en LRCLIB."""

	def __init__(self, http_client: httpx.AsyncClient | None = None, timeout: float = 8.0) -> None:
		self._http_client = http_client
		self._timeout = timeout

	async def _get_json(self, path: str, params: dict[str, Any]) -> tuple[Any, int | None, bool]:
		"""Ejecuta GET contra LRCLIB devolviendo (payload, status_code, is_transient_error)."""
		headers = {"User-Agent": _LRCLIB_USER_AGENT}
		try:
			if self._http_client is not None:
				resp = await self._http_client.get(f"{_LRCLIB_BASE_URL}{path}", params=params, headers=headers)
			else:
				async with httpx.AsyncClient(timeout=self._timeout) as client:
					resp = await client.get(f"{_LRCLIB_BASE_URL}{path}", params=params, headers=headers)

			if resp.status_code == 404:
				return None, 404, False
			if resp.status_code == 429 or resp.status_code >= 500:
				logger.warning(f"LRCLIB devolvió HTTP {resp.status_code} en {path}")
				return None, resp.status_code, True
			resp.raise_for_status()
			return resp.json(), resp.status_code, False
		except (httpx.TimeoutException, httpx.RequestError) as exc:
			logger.debug(f"Fallo de red consultando LRCLIB {path}: {exc}")
			return None, None, True
		except Exception as exc:
			logger.debug(f"Error inesperado procesando LRCLIB {path}: {exc}")
			return None, None, False

	@staticmethod
	def _pick_best_search_match(candidates: Any, duration: int | None) -> dict[str, Any] | None:
		if not isinstance(candidates, list):
			return None

		synced_items = [item for item in candidates if _extract_synced_text(item) is not None]
		if not synced_items:
			return None

		if not duration or duration <= 0:
			return synced_items[0]

		within_tolerance: list[tuple[float, dict[str, Any]]] = []
		for item in synced_items:
			item_dur = item.get("duration")
			if isinstance(item_dur, (int, float)) and item_dur > 0:
				diff = abs(float(item_dur) - float(duration))
				if diff <= _DURATION_TOLERANCE_SEC:
					within_tolerance.append((diff, item))

		if not within_tolerance:
			return None

		within_tolerance.sort(key=lambda pair: pair[0])
		return within_tolerance[0][1]

	async def fetch_synced_lyrics_with_status(
		self,
		*,
		title: str,
		artist: str,
		album: str | None = None,
		duration: int | None = None,
	) -> tuple[LrcLibResult | None, bool]:
		"""
		Busca letra sincronizada en LRCLIB usando /api/get y respaldo /api/search.
		Devuelve (resultado, is_transient_error) para evitar cachear fallos de red como miss.
		"""
		if not is_valid_lyrics_query(title, artist):
			return None, False

		params_get: dict[str, Any] = {
			"artist_name": artist.strip(),
			"track_name": title.strip(),
		}
		if album and album.strip():
			params_get["album_name"] = album.strip()
		if duration and duration > 0:
			params_get["duration"] = int(duration)

		data_get, _, err_get = await self._get_json("/get", params_get)
		synced = _extract_synced_text(data_get)
		if synced and isinstance(data_get, dict):
			return (
				LrcLibResult(
					synced_lyrics=synced,
					track_name=str(data_get.get("trackName") or title),
					artist_name=str(data_get.get("artistName") or artist),
					album_name=data_get.get("albumName") or album,
					duration=int(data_get["duration"])
					if isinstance(data_get.get("duration"), (int, float))
					else duration,
				),
				False,
			)
		if err_get:
			return None, True

		# Fallback flexible por búsqueda, limpiando etiquetas de video/remaster si hace falta
		clean_title = _clean_search_fragment(title) or title.strip()
		clean_artist = _clean_search_fragment(artist) or artist.strip()
		params_search: dict[str, Any] = {
			"track_name": clean_title,
			"artist_name": clean_artist,
		}
		data_search, _, err_search = await self._get_json("/search", params_search)
		if err_search:
			return None, True

		best = self._pick_best_search_match(data_search, duration)
		best_synced = _extract_synced_text(best)
		if best and best_synced:
			return (
				LrcLibResult(
					synced_lyrics=best_synced,
					track_name=str(best.get("trackName") or title),
					artist_name=str(best.get("artistName") or artist),
					album_name=best.get("albumName") or album,
					duration=int(best["duration"]) if isinstance(best.get("duration"), (int, float)) else duration,
				),
				False,
			)

		return None, False

	async def fetch_synced_lyrics(
		self,
		*,
		title: str,
		artist: str,
		album: str | None = None,
		duration: int | None = None,
	) -> LrcLibResult | None:
		"""Atajo conveniente que retorna solo el LrcLibResult o None."""
		res, _ = await self.fetch_synced_lyrics_with_status(
			title=title,
			artist=artist,
			album=album,
			duration=duration,
		)
		return res
