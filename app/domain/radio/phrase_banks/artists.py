"""
Bancos de cierres (outros) personalizados para anunciar el próximo artista o banda
en modo normal y reproducción continua, curados a partir de los artistas con más temas
en la biblioteca cuyo nombre se pronuncia naturalmente con TTS en español.
"""

from __future__ import annotations

import re
import unicodedata

from app.domain.radio.voices import GenderVariant

_NON_ALNUM_SPACE_RE = re.compile(r"[^a-z0-9\s]+")
_MULTI_SPACE_RE = re.compile(r"\s+")


def normalize_artist_key(artist: str | None) -> str:
	"""Normaliza el nombre de un artista o banda para buscarlo de forma insensible a tildes, mayúsculas y signos."""
	if not artist:
		return ""
	decomposed = unicodedata.normalize("NFKD", str(artist))
	stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()
	cleaned = _NON_ALNUM_SPACE_RE.sub(" ", stripped)
	return _MULTI_SPACE_RE.sub(" ", cleaned).strip()


OUTROS_BY_ARTIST: dict[str, tuple[str | GenderVariant, ...]] = {
	"epica": (
		"Subile al parlante porque lo que se viene ahora es puro metal sinfónico de Épica. ¡Mandale play!",
		"Preparamos los oídos para viajar bien alto: se viene un temazo de Épica en La Rockola.",
		"Dejamos la charla de cabina y le damos paso a la potencia de Épica. ¡Subí el volumen!",
	),
	"luis miguel": (
		"Acomodate en la silla que ahora llega todo el romanticismo y la voz de Luis Miguel. ¡Mandale play!",
		"Bajamos un cambio las luces del estudio porque lo que suena ahora es puro Luis Miguel.",
		"Para cantar a todo pulmón desde la ribera: se viene un clásico de Luis Miguel en La Rockola.",
	),
	"shakira": (
		"A mover las caderas en el barro porque se viene un temazo de Shakira. ¡Subile al parlante!",
		"Se acaba el parloteo y arranca el ritmo con todo el sello de Shakira. ¡Mandale play!",
		"Preparate para no quedarte quieto: lo que suena ahora lleva la firma de Shakira.",
	),
	"charly garcia": (
		"Nos ponemos de pie en la cabina porque se viene el maestro Charly García. ¡Subile al volumen!",
		"Puro rock nacional de alto vuelo: lo que suena ahora en La Rockola es de Charly García.",
		"Dejamos que hable el piano y el genio de Charly García. ¡Mandale play sin miedo!",
	),
	"soda stereo": (
		"Afinamos las antenas del dial porque lo que viene es historia pura de Soda Stereo. ¡Subile!",
		"No hay reposera que aguante quieta cuando suena Soda Stereo en La Rockola. ¡Mandale play!",
		"Preparamos el aire para un viaje eterno con la música de Soda Stereo.",
	),
	"ramones": (
		"¡Un, dos, tres, cuatro! Agarrate de la borda porque entran los Ramones al palo en La Rockola.",
		"Sin rodeos y con la guitarra al frente: lo que se viene ahora es puro punk de los Ramones.",
		"Dejamos la pava a un costado y metemos pogo isleño con los Ramones. ¡Mandale play!",
	),
	"patricio rey y sus redonditos de ricota": (
		"¡Atenti ricoteros de la cuenca! Se viene un himno de Patricio Rey y sus Redonditos de Ricota.",
		"Subile dos rayitas al parlante que ahora toma la cabina Patricio Rey y sus Redonditos de Ricota.",
		"Nadie se queda sentado en la orilla cuando suena Patricio Rey y sus Redonditos de Ricota. ¡Mandale play!",
	),
	"fito paez": (
		"Directo desde Rosario hasta nuestra orilla: se viene un temazo de Fito Páez en La Rockola.",
		"Acomodá el mate que el próximo tema viene con toda la poesía y el rock de Fito Páez.",
		"Dejamos que el piano tome el mando con la música de Fito Páez. ¡Subile al parlante!",
	),
	"dua lipa": (
		"Nos ponemos a tirar pasos en la consola porque se viene un temazo de Dua Lipa. ¡Mandale play!",
		"Brillo, bajo al palo y pista encendida: lo que suena ahora en La Rockola es de Dua Lipa.",
		"Subile al volumen que el ritmo de Dua Lipa te levanta cualquier jornada.",
	),
	"babasonicos": (
		"Puro estilo y descaro nacional: lo que viene ahora en el dial es de Babasónicos. ¡Mandale play!",
		"Acomodate en la reposera con actitud porque llega un tema de Babasónicos a La Rockola.",
		"Dejamos la charla de lado y le damos paso al sonido inconfundible de Babasónicos.",
	),
	"don omar": (
		"¡Subile a los graves del parlante! Lo que se viene ahora es puro ritmo y fuego de Don Omar.",
		"Sacudite la fiaca de encima porque entra Don Omar a prender la pista de La Rockola.",
		GenderVariant(
			am="A mover el esqueleto sin excusas, compadre: se viene un clásico de Don Omar. ¡Mandale play!",
			af="A mover el esqueleto sin excusas, comadre: se viene un clásico de Don Omar. ¡Mandale play!",
			aa="A mover el esqueleto sin excusas: se viene un clásico de Don Omar. ¡Mandale play!",
		),
	),
	"virus": (
		"Elegancia ochentosa y ritmo irresistible en el aire: lo que suena ahora es de Virus.",
		"Nos ponemos coquetos en el estudio para recibir a Virus en La Rockola. ¡Mandale play!",
		"Puro pop y rock argentino de primera: se viene un temazo de Virus para alegrar el dial.",
	),
	"paulina rubio": (
		"¡A cantar con toda la garra! Lo que se viene ahora en La Rockola es de Paulina Rubio.",
		"Subile al volumen y dejate llevar por la energía pop de Paulina Rubio. ¡Mandale play!",
		"Se termina la charla y arranca la fiesta con un tema de Paulina Rubio.",
	),
	"miranda": (
		"¡Es la guitarra de Lolo! Puro pop y dramatismo hermoso con Miranda en La Rockola.",
		"A cantar a los gritos en la orilla porque lo que suena ahora es de Miranda. ¡Mandale play!",
		"Dejamos la consola bien arriba para recibir todo el brillo de Miranda.",
	),
	"maria becerra": (
		"¡La Nena de Argentina dice presente en el dial! Se viene un temazo de María Becerra.",
		"Subile al parlante que ahora suena todo el ritmo urbano de María Becerra. ¡Mandale play!",
		"A bailar en la ribera porque el próximo tema lleva el sello de María Becerra.",
	),
	"los rodriguez": (
		"Entre Madrid y Buenos Aires, con el corazón bien rockero: se viene un tema de Los Rodríguez.",
		"Acomodate con un buen mate que ahora suenan Los Rodríguez en La Rockola. ¡Mandale play!",
		"Guitarra al frente y estribillo para cantar juntos: llega lo mejor de Los Rodríguez.",
	),
	"karina": (
		"¡La Princesita toma el micrófono del dial! Se viene un temazo de Karina para cantar con el alma.",
		"Preparamos la garganta y el corazón porque ahora suena Karina en La Rockola. ¡Mandale play!",
		"Pura cumbia sentimental de primera: lo que viene ahora es de Karina.",
	),
	"julieta venegas": (
		"Acordeón en mano y melodía que te abraza: se viene un tema de Julieta Venegas.",
		"Bajamos un cambio la charla y disfrutamos de la dulzura musical de Julieta Venegas. ¡Mandale play!",
		"Sonido fresco y estribillo pegadizo para la orilla: ahora suena Julieta Venegas en La Rockola.",
	),
	"hermetica": (
		"¡Atenti metaleros del pago! A ajustarse los cinturones porque suena la fuerza de Hermética.",
		"Sin vueltas ni adornos: lo que entra ahora en La Rockola es puro metal argentino de Hermética.",
		"Subile dos rayitas más al parlante que llega el rugido de Hermética. ¡Mandale play!",
	),
	"bersuit vergarabat": (
		"¡Se pica el pogo en el bañado! Se viene toda la locura y el aguante de Bersuit Vergarabat.",
		"Piyama, bandera y música al palo: lo que suena ahora es de Bersuit Vergarabat. ¡Mandale play!",
		"Mezcla criolla, rock y fiesta popular en la cabina con Bersuit Vergarabat.",
	),
	"porta": (
		"Versos rápidos y base bien plantada: lo que suena ahora en La Rockola es de Porta.",
		"Preparamos la oreja para el ritmo y la rima de Porta. ¡Mandale play!",
		"Se corta el palabrerío de cabina y entra el rap de Porta al dial.",
	),
	"amaral": (
		"Voz potente y guitarras con historia: lo que viene ahora en el aire es de Amaral.",
		"Para cantar de punta a punta en la orilla, se viene un temazo de Amaral. ¡Mandale play!",
		"Subile al parlante que la próxima canción lleva todo el sello de Amaral.",
	),
	"rodrigo": (
		"¡El Potro cordobés galopa en el dial! Subile al cuarteto de Rodrigo en La Rockola.",
		"A bailar y a brindar en la orilla porque lo que suena ahora es puro Rodrigo. ¡Mandale play!",
		"De Córdoba para toda la cuenca: se viene un clásico inolvidable de Rodrigo.",
	),
	"los angeles azules": (
		"¡De Iztapalapa para el humedal! A sacar a bailar a todo el mundo con Los Ángeles Azules.",
		"Cumbia sonidera de la buena para alegrar el rancho: ahora suenan Los Ángeles Azules.",
		"¡Que no falte el ritmo! Lo que viene ahora en La Rockola es de Los Ángeles Azules. ¡Mandale play!",
	),
	"laura pausini": (
		"Para cantar a todo pulmón y con el corazón en la mano: se viene Laura Pausini en La Rockola.",
		"Voz enorme y melodía que emociona hasta a los carpinchos: ahora suena Laura Pausini.",
		"Subile un poquito al volumen para disfrutar este temazo de Laura Pausini. ¡Mandale play!",
	),
	"cristian castro": (
		"¡Afiná la garganta porque llega un clásico melódico de Cristian Castro! Mandale play.",
		"Puro sentimiento y agudos imposibles en el aire de La Rockola: ahora suena Cristian Castro.",
		"Acomodate en la orilla que la próxima canción viene con la voz de Cristian Castro.",
	),
	"cazzu": (
		"¡La Jefa toma el control de la consola! Se viene un temazo de Cazzu en La Rockola.",
		"Pura actitud norteña y ritmo al palo: lo que suena ahora es de Cazzu. ¡Mandale play!",
		"Subile al parlante que entra Cazzu a marcar terreno en el dial.",
	),
	"ratones paranoicos": (
		"¡Puro rocanrol de la calle! Se vienen los Ratones Paranoicos en La Rockola.",
		"Guitarras bien sucias y espíritu callejero: lo que suena ahora es de Ratones Paranoicos.",
		"A mover el pie al compás de Ratones Paranoicos. ¡Mandale play sin miedo!",
	),
	"los pericos": (
		"Relajá los hombros y prepará la buena vibra porque se vienen Los Pericos al dial.",
		"Reggae criollo de primera para flotar tranqui en el agua: ahora suenan Los Pericos.",
		"Subile al parlante y dejate llevar por el ritmo soleado de Los Pericos. ¡Mandale play!",
	),
	"la renga": (
		"¡Atenti los mismos de siempre! Ruge el bajo en el bañado porque se viene La Renga.",
		"Rock nacional con nafta de alto octanaje: lo que suena ahora en La Rockola es de La Renga.",
		"Subile al máximo al parlante para recibir toda la potencia de La Renga. ¡Mandale play!",
	),
	"la quinta estacion": (
		"Estribillo gigante para cantar en el auto o en la canoa: se viene La Quinta Estación.",
		"Pura fuerza pop y melodía pegadiza en el aire: ahora suena La Quinta Estación. ¡Mandale play!",
		"A subir el volumen que el próximo tema lleva el sello de La Quinta Estación.",
	),
	"andres calamaro": (
		"¡El Salmón nada directo hacia La Rockola! Se viene un temazo de Andrés Calamaro.",
		"Poética rockera, mate y ruta: lo que suena ahora en el dial es de Andrés Calamaro.",
		"Dejamos que suene la guitarra y el genio de Andrés Calamaro. ¡Mandale play!",
	),
	"tan bionica": (
		"¡Puro piberío biónico en la frecuencia! Se viene un tema de Tan Biónica en La Rockola.",
		"Melodía contagiosa y energía arriba: lo que suena ahora es de Tan Biónica. ¡Mandale play!",
		"A cantar con todo el estribillo porque llega Tan Biónica al control.",
	),
	"rata blanca": (
		"¡Que vuelen los solos de guitarra sobre la laguna! Se viene Rata Blanca en La Rockola.",
		"Clásico indiscutido del metal melódico argentino: lo que suena ahora es de Rata Blanca.",
		"Subile al parlante que llega toda la épica de Rata Blanca. ¡Mandale play!",
	),
	"los piojos": (
		"¡Armónica al frente y ritual en la orilla! Lo que suena ahora es de Los Piojos.",
		"Rock barrial con corazón y aguante: se viene un temazo de Los Piojos en La Rockola.",
		"Sacudite el barro y metele ritmo porque llegan Los Piojos. ¡Mandale play!",
	),
	"los autenticos decadentes": (
		"¡Se arma el carnaval carioca en pleno humedal! Llega la alegría de Los Auténticos Decadentes.",
		"Prohibido estar serio cuando suenan Los Auténticos Decadentes en La Rockola. ¡Mandale play!",
		"Trompetas, fiesta y cero drama: lo que viene ahora es de Los Auténticos Decadentes.",
	),
	"gustavo cerati": (
		"¡Gracias totales! Nos ponemos de pie para escuchar la magia eterna de Gustavo Cerati.",
		"Sonido elegante y guitarra inmortal: lo que suena ahora en La Rockola es de Gustavo Cerati.",
		"Subile con respeto y pasión porque se viene una obra maestra de Gustavo Cerati.",
	),
	"almafuerte": (
		"¡Puro metal pesado nacional y criollo! Lo que ruge ahora en La Rockola es Almafuerte.",
		"Fuerza, ruta y guitarra bien pesada: se viene un tema de Almafuerte. ¡Mandale play!",
		"A apretar los dientes y subir el volumen porque suena Almafuerte en el dial.",
	),
}

ARTIST_OUTRO_ALIASES: dict[str, str] = {
	"los redondos": "patricio rey y sus redonditos de ricota",
	"patricio rey": "patricio rey y sus redonditos de ricota",
	"los ramones": "ramones",
	"el potro rodrigo": "rodrigo",
	"rodrigo bueno": "rodrigo",
	"la princesita": "karina",
	"karina la princesita": "karina",
}

RADIO_OUTROS_ARTIST: tuple[str | GenderVariant, ...] = tuple(
	item for bank in OUTROS_BY_ARTIST.values() for item in bank
)


def resolve_outro_artist_key(artist: str | None) -> str | None:
	"""Devuelve la clave canónica en OUTROS_BY_ARTIST si el artista es compatible con locución en español, o None."""
	key = normalize_artist_key(artist)
	if not key:
		return None
	canonical = ARTIST_OUTRO_ALIASES.get(key, key)
	return canonical if canonical in OUTROS_BY_ARTIST else None
