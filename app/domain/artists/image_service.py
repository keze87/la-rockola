"""
Servicio de obtención y caché de fotos y fanart de artistas usando Deezer y TheAudioDB.
Sin dependencias nuevas: utiliza httpx (ya incluido en el proyecto) y SQLite (rockola.db).
"""

from __future__ import annotations

import asyncio
import logging
import re
import unicodedata
from pathlib import Path
from typing import Any

import httpx

from app.infrastructure.db.repositories import ArtistImageCacheRepository

logger = logging.getLogger("RockolaCarpincho")

_DEEZER_SEARCH_URL = "https://api.deezer.com/search/artist"
_THEAUDIODB_SEARCH_URL = "https://www.theaudiodb.com/api/v1/json/2/search.php"
_USER_AGENT = "LaRockolaDelCarpincho/1.0 (https://github.com/keze/Rockola)"

_IGNORED_ARTISTS = frozenset(
	{
		"",
		"desconocido",
		"unknown",
		"unknown artist",
		"nadie",
		"various artists",
		"varios artistas",
		"transmision de cabina",
	}
)
_FEAT_SPLIT_RE = re.compile(r"\s+(?:feat\.?|ft\.?|featuring|vs\.?|with)\s+|\s*[,;&/]\s*", re.IGNORECASE)


def normalize_artist_key(artist: str | None) -> str:
	"""Normaliza el nombre del artista quitando tildes, signos y espacios redundantes."""
	if not artist:
		return ""
	decomposed = unicodedata.normalize("NFKD", str(artist))
	stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
	cleaned = re.sub(r"[^\w\s]", " ", stripped.lower())
	return " ".join(cleaned.split())


def extract_primary_artist(artist: str | None) -> str:
	"""Extrae el artista principal cuando hay colaboraciones ('feat.', ',', '&', etc.)."""
	if not artist:
		return ""
	raw = " ".join(str(artist).strip().split())
	parts = _FEAT_SPLIT_RE.split(raw, maxsplit=1)
	return parts[0].strip() if parts and parts[0].strip() else raw


def _is_valid_image_url(url: Any) -> str | None:
	if not isinstance(url, str):
		return None
	trimmed = url.strip()
	if not trimmed.startswith(("http://", "https://")):
		return None
	# Evitar avatares vacíos de Deezer (/images/artist//500x500...)
	if "e-cdns-images.dzcdn.net/images/artist//" in trimmed or "cdn-images.dzcdn.net/images/artist//" in trimmed:
		return None
	return trimmed


def _empty_response(artist: str) -> dict[str, Any]:
	return {
		"artist": artist,
		"found": False,
		"source": "none",
		"profile_url": None,
		"backdrop_url": None,
		"sizes": {
			"small": None,
			"medium": None,
			"big": None,
			"xl": None,
		},
		"fanart_url": None,
		"banner_url": None,
	}


def _build_response_from_row(artist: str, row: dict[str, Any]) -> dict[str, Any]:
	pic_s = _is_valid_image_url(row.get("picture_small"))
	pic_m = _is_valid_image_url(row.get("picture_medium"))
	pic_b = _is_valid_image_url(row.get("picture_big"))
	pic_xl = _is_valid_image_url(row.get("picture_xl"))
	thumb = _is_valid_image_url(row.get("thumb_url"))
	fanart = _is_valid_image_url(row.get("fanart_url"))
	banner = _is_valid_image_url(row.get("banner_url"))

	profile_url = pic_xl or pic_b or pic_m or pic_s or thumb
	backdrop_url = fanart or banner or pic_xl or pic_b or thumb or pic_m

	has_deezer = any((pic_s, pic_m, pic_b, pic_xl))
	has_tadb = any((thumb, fanart, banner))
	if has_deezer and has_tadb:
		source = "deezer+theaudiodb"
	elif has_deezer:
		source = "deezer"
	elif has_tadb:
		source = "theaudiodb"
	else:
		source = "none"

	return {
		"artist": str(row.get("artist_name") or artist),
		"found": bool(profile_url or backdrop_url),
		"source": source,
		"profile_url": profile_url,
		"backdrop_url": backdrop_url,
		"sizes": {
			"small": pic_s,
			"medium": pic_m,
			"big": pic_b,
			"xl": pic_xl,
		},
		"fanart_url": fanart,
		"banner_url": banner,
	}


class ArtistImageService:
	"""Orquesta la búsqueda de fotos de artistas en Deezer y TheAudioDB con caché en SQLite."""

	def __init__(self, http_client: httpx.AsyncClient | None = None, timeout: float = 6.0) -> None:
		self._http_client = http_client
		self._timeout = timeout
		self._in_flight: dict[tuple[int, str, bool], asyncio.Task[dict[str, Any]]] = {}

	async def _get_json(self, url: str, params: dict[str, str]) -> tuple[Any, bool]:
		"""Ejecuta GET devolviendo (payload_json, is_transient_error)."""
		headers = {"User-Agent": _USER_AGENT}
		try:
			if self._http_client is not None:
				resp = await self._http_client.get(url, params=params, headers=headers)
			else:
				async with httpx.AsyncClient(timeout=self._timeout) as client:
					resp = await client.get(url, params=params, headers=headers)

			if resp.status_code == 404:
				return None, False
			if resp.status_code == 429 or resp.status_code >= 500:
				logger.warning(f"API externa devolvió HTTP {resp.status_code} para {url}")
				return None, True
			resp.raise_for_status()
			return resp.json(), False
		except (httpx.TimeoutException, httpx.RequestError) as exc:
			logger.debug(f"Fallo de red consultando {url}: {exc}")
			return None, True
		except Exception as exc:
			logger.debug(f"Error procesando respuesta de {url}: {exc}")
			return None, False

	async def _fetch_deezer(self, search_name: str, target_key: str) -> tuple[dict[str, str | None], bool]:
		data, transient = await self._get_json(_DEEZER_SEARCH_URL, {"q": search_name, "limit": "5"})
		if transient:
			return {}, True
		items = data.get("data") if isinstance(data, dict) else None
		if not isinstance(items, list) or not items:
			return {}, False

		# Priorizamos match exacto por nombre normalizado; si no, el primer resultado válido
		chosen: dict[str, Any] | None = None
		for item in items:
			if not isinstance(item, dict):
				continue
			if not any(
				_is_valid_image_url(item.get(k))
				for k in ("picture_xl", "picture_big", "picture_medium", "picture_small")
			):
				continue
			if normalize_artist_key(item.get("name")) == target_key:
				chosen = item
				break
			if chosen is None:
				chosen = item

		if not chosen:
			return {}, False

		return (
			{
				"picture_small": _is_valid_image_url(chosen.get("picture_small")),
				"picture_medium": _is_valid_image_url(chosen.get("picture_medium")),
				"picture_big": _is_valid_image_url(chosen.get("picture_big")),
				"picture_xl": _is_valid_image_url(chosen.get("picture_xl")),
			},
			False,
		)

	async def _fetch_theaudiodb(self, search_name: str, target_key: str) -> tuple[dict[str, str | None], bool]:
		data, transient = await self._get_json(_THEAUDIODB_SEARCH_URL, {"s": search_name})
		if transient:
			return {}, True
		artists = data.get("artists") if isinstance(data, dict) else None
		if not isinstance(artists, list) or not artists:
			return {}, False

		chosen: dict[str, Any] | None = None
		for item in artists:
			if not isinstance(item, dict):
				continue
			if normalize_artist_key(item.get("strArtist")) == target_key:
				chosen = item
				break
			if chosen is None:
				chosen = item

		if not chosen:
			return {}, False

		fanart = (
			_is_valid_image_url(chosen.get("strArtistFanart"))
			or _is_valid_image_url(chosen.get("strArtistFanart2"))
			or _is_valid_image_url(chosen.get("strArtistFanart3"))
		)
		return (
			{
				"thumb_url": _is_valid_image_url(chosen.get("strArtistThumb")),
				"fanart_url": fanart,
				"banner_url": _is_valid_image_url(chosen.get("strArtistBanner")),
			},
			False,
		)

	async def _resolve_artist_images(
		self,
		artist_display: str,
		primary_name: str,
		artist_key: str,
		*,
		include_fanart: bool,
		db_path: Path | str | None,
	) -> dict[str, Any]:
		repo = ArtistImageCacheRepository(db_path) if db_path else None
		cached = await asyncio.to_thread(repo.get, artist_key) if repo else None

		row_state: dict[str, Any] = dict(cached) if cached else {"artist_name": primary_name}
		deezer_checked = bool(row_state.get("deezer_checked"))
		theaudiodb_checked = bool(row_state.get("theaudiodb_checked"))

		if not deezer_checked:
			dz_urls, dz_transient = await self._fetch_deezer(primary_name, artist_key)
			if not dz_transient:
				row_state.update(dz_urls)
				row_state["deezer_checked"] = True
				if repo:
					await asyncio.to_thread(
						repo.upsert,
						artist_key,
						artist_name=primary_name,
						deezer_checked=True,
						**dz_urls,
					)

		has_deezer_pic = any(
			bool(row_state.get(k)) for k in ("picture_xl", "picture_big", "picture_medium", "picture_small")
		)
		needs_theaudiodb = (include_fanart or not has_deezer_pic) and not theaudiodb_checked
		if needs_theaudiodb:
			tadb_urls, tadb_transient = await self._fetch_theaudiodb(primary_name, artist_key)
			if not tadb_transient:
				row_state.update(tadb_urls)
				row_state["theaudiodb_checked"] = True
				if repo:
					await asyncio.to_thread(
						repo.upsert,
						artist_key,
						artist_name=primary_name,
						theaudiodb_checked=True,
						**tadb_urls,
					)

		return _build_response_from_row(artist_display, row_state)

	async def get_artist_images(
		self,
		artist: str | None,
		*,
		include_fanart: bool = False,
		db_path: Path | str | None = None,
	) -> dict[str, Any]:
		"""Resuelve foto de perfil y fanart de un artista con deduplicación y caché SQLite."""
		raw_artist = " ".join(str(artist or "").strip().split())
		primary_name = extract_primary_artist(raw_artist)
		artist_key = normalize_artist_key(primary_name)
		if not artist_key or artist_key in _IGNORED_ARTISTS:
			return _empty_response(raw_artist)

		loop_id = id(asyncio.get_running_loop())
		flight_key = (loop_id, artist_key, bool(include_fanart))
		existing_task = self._in_flight.get(flight_key)
		if existing_task is not None and not existing_task.done():
			return await asyncio.shield(existing_task)

		task = asyncio.create_task(
			self._resolve_artist_images(
				raw_artist,
				primary_name,
				artist_key,
				include_fanart=include_fanart,
				db_path=db_path,
			)
		)
		self._in_flight[flight_key] = task
		try:
			return await task
		finally:
			if self._in_flight.get(flight_key) is task:
				self._in_flight.pop(flight_key, None)


_global_artist_image_service: ArtistImageService | None = None


def get_artist_image_service() -> ArtistImageService:
	"""Devuelve la instancia singleton del servicio de imágenes de artistas."""
	global _global_artist_image_service
	if _global_artist_image_service is None:
		_global_artist_image_service = ArtistImageService()
	return _global_artist_image_service
