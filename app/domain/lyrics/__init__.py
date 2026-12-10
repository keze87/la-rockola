"""
Dominio de letras sincronizadas y subtítulos ASS.
"""

from app.domain.lyrics.converter import LyricsAssConverter
from app.domain.lyrics.lrclib_client import LrcLibClient, LrcLibResult
from app.domain.lyrics.service import BetterLyricsService, get_lyrics_service, resolve_playback_lrc

__all__ = [
	"BetterLyricsService",
	"LrcLibClient",
	"LrcLibResult",
	"LyricsAssConverter",
	"get_lyrics_service",
	"resolve_playback_lrc",
]
