"""
Enrutador de la API para imágenes y fanart de artistas (/api/artists).
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Response

from app.core.container import get_container
from app.domain.artists.image_service import get_artist_image_service

router = APIRouter(prefix="/artists", tags=["artists"])


@router.get("/image")
async def get_artist_image(
	response: Response,
	artist: str = Query(..., description="Nombre del artista o banda"),
	include_fanart: bool = Query(False, description="Incluir búsqueda de fanart panorámico en TheAudioDB"),
) -> dict:
	"""Obtiene foto de perfil y fanart del artista desde caché SQLite, Deezer y TheAudioDB."""
	container = get_container()
	db_path = getattr(container, "db_path", None)
	service = get_artist_image_service()
	result = await service.get_artist_images(
		artist,
		include_fanart=include_fanart,
		db_path=db_path,
	)
	response.headers["Cache-Control"] = "public, max-age=86400" if result.get("found") else "no-store"
	return result
