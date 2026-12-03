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
	"la oreja de van gogh": (
		"Melodía pop de esas que se cantan de punta a punta: se viene La Oreja de Van Gogh en La Rockola.",
		"Acomodate con el mate que ahora suena una historia cantada por La Oreja de Van Gogh. ¡Mandale play!",
		"Estribillo inolvidable y dulzura en el aire: lo que viene ahora es de La Oreja de Van Gogh.",
	),
	"wisin yandel": (
		"¡Subile a los bajos del parlante! Entra el dúo de la historia, Wisin y Yandel, en La Rockola.",
		"Se corta el palabrerío y arranca el perreo con Wisin y Yandel. ¡Mandale play!",
		"A mover las caderas en la orilla porque lo que suena ahora es de Wisin y Yandel.",
	),
	"madonna": (
		"¡La reina del pop pisa fuerte el dial! Se viene un clásico de Madonna en La Rockola.",
		"A tirar unos pasos frente a la consola porque ahora suena Madonna. ¡Mandale play!",
		"Brillo ochentoso y ritmo irresistible: lo que viene ahora es puro Madonna.",
	),
	"la joaqui": (
		"¡Turreo y actitud al cien por ciento en la cabina! Se viene un temazo de La Joaqui.",
		"Subile al parlante que ahora suena todo el ritmo de La Joaqui en La Rockola. ¡Mandale play!",
		"A sacudirse el barro porque la próxima canción lleva el sello de La Joaqui.",
	),
	"los fabulosos cadillacs": (
		"¡Vientos al frente y fiesta rioplatense! Se vienen Los Fabulosos Cadillacs en La Rockola.",
		"Ska, rock y carnaval en el humedal: lo que suena ahora es de Los Fabulosos Cadillacs. ¡Mandale play!",
		"Nadie se queda quieto en la reposera cuando entran Los Fabulosos Cadillacs al dial.",
	),
	"nicki nicole": (
		"Desde Rosario para el mundo y para el río: se viene un temazo de Nicki Nicole en La Rockola.",
		"Flujo urbano, dulzura y beat bien plantado: lo que suena ahora es de Nicki Nicole. ¡Mandale play!",
		"Subile un poquito al volumen para disfrutar lo mejor de Nicki Nicole.",
	),
	"axel": (
		"Para cantar con el corazón abierto desde la ribera: se viene un tema de Axel en La Rockola.",
		"Melodía romántica y piano al frente: lo que suena ahora lleva la voz de Axel. ¡Mandale play!",
		"Bajamos un cambio la charla y nos dejamos llevar por la música de Axel.",
	),
	"banda xxi": (
		"¡Puro cuarteto de Río Cuarto para alegrar el rancho! Se viene Banda Veintiuno en La Rockola.",
		"A mover los pies sin descanso porque ahora suena Banda Veintiuno. ¡Mandale play!",
		"Trompetas, acordeón y fiesta asegurada: lo que viene ahora es de Banda Veintiuno.",
	),
	"chayanne": (
		"¡A bailar pegadito en el living o en el muelle! Se viene un clásico de Chayanne en La Rockola.",
		"Energía pura y sonrisa garantizada: lo que suena ahora es de Chayanne. ¡Mandale play!",
		"Subile al parlante que llega todo el carisma de Chayanne al dial.",
	),
	"eros ramazzotti": (
		"Romanticismo italiano con alma latina en el dial: se viene Eros Ramazzotti en La Rockola.",
		"Para cantar a todo pulmón junto al río: lo que suena ahora es de Eros Ramazzotti. ¡Mandale play!",
		"Voz inconfundible y balada de las grandes: llega Eros Ramazzotti a la consola.",
	),
	"eugenia quevedo": (
		"¡La Muela dice presente con todo el cuarteto! Se viene un temazo de Eugenia Quevedo en La Rockola.",
		"Pura potencia cordobesa en la frecuencia: lo que suena ahora es de Eugenia Quevedo. ¡Mandale play!",
		"A levantar los vasos y bailar en la orilla con Eugenia Quevedo.",
	),
	"pibes chorros": (
		"¡Teclado y cumbia villera clásica al palo! Se vienen Los Pibes Chorros en La Rockola.",
		"Sin filtro y con ritmo de barrio: lo que suena ahora es de Los Pibes Chorros. ¡Mandale play!",
		"Subile dos rayitas al parlante que entran Los Pibes Chorros a agitar el humedal.",
	),
	"los tipitos": (
		"Melodías que te acompañan en cualquier ruta: se vienen Los Tipitos en La Rockola.",
		"Rock argentino con estribillos de esos que no se olvidan: ahora suenan Los Tipitos. ¡Mandale play!",
		"Acomodá el mate y disfrutá de este temazo de Los Tipitos.",
	),
	"miguel alejandro": (
		"¡Cuarteto clásico del bueno para la audiencia! Se viene Miguel Alejandro en La Rockola.",
		"Ritmo alegre y sabor cordobés en el dial: lo que suena ahora es de Miguel Alejandro. ¡Mandale play!",
		"A mover el esqueleto en la ribera con un tema de Miguel Alejandro.",
	),
	"alejandro sanz": (
		"Poesía, guitarra y voz rasgada de primera: se viene Alejandro Sanz en La Rockola.",
		"Bajamos un poco la charla de cabina para escuchar a Alejandro Sanz. ¡Mandale play!",
		"Para cantar con el corazón en la mano: lo que suena ahora es de Alejandro Sanz.",
	),
	"amar azul": (
		"¡Yo tomo vino y cerveza... y pongo Amar Azul al palo en La Rockola!",
		"Cumbia romántica y bailanta de la buena: lo que suena ahora es de Amar Azul. ¡Mandale play!",
		"A sacudirse las patas en la orilla porque llegan los clásicos de Amar Azul.",
	),
	"andrea bocelli": (
		"¡Elegancia y voz monumental sobre el río! Se viene Andrea Bocelli en La Rockola.",
		"Nos ponemos de gala en la cabina para recibir a Andrea Bocelli. ¡Mandale play!",
		"Melodía que emociona hasta a los juncos: lo que suena ahora es de Andrea Bocelli.",
	),
	"attaque 77": (
		"¡Punk rock argentino con el corazón en la garganta! Se viene Attaque Setenta y Siete en La Rockola.",
		"Guitarras al frente y aguante de barrio: lo que suena ahora es de Attaque Setenta y Siete. ¡Mandale play!",
		"Subile al volumen que entra toda la fuerza de Attaque Setenta y Siete.",
	),
	"belinda": (
		"Pop brillante y estribillo pegadizo para el dial: se viene Belinda en La Rockola.",
		"A cantar sin vergüenza porque lo que suena ahora lleva la voz de Belinda. ¡Mandale play!",
		"Dejamos la charla de lado y le damos paso a un tema de Belinda.",
	),
	"bizarrap": (
		"¡El productor del momento toma los controles! Se viene una sesión de Bizarrap en La Rockola.",
		"Base pesada y ritmo urbano al palo: lo que suena ahora lleva la firma de Bizarrap. ¡Mandale play!",
		"Subile a los graves del parlante que entra Bizarrap a romper el dial.",
	),
	"calle 13": (
		"Rima afilada, percusión y fiesta latinoamericana: se viene Calle Trece en La Rockola.",
		"Sin pelos en la lengua y con ritmo de primera: lo que suena ahora es de Calle Trece. ¡Mandale play!",
		"Subile al parlante que llega toda la energía de Calle Trece.",
	),
	"catupecu machu": (
		"¡Poder sónico y batería que hace temblar el muelle! Se viene Catupecu Machu en La Rockola.",
		"Rock argentino experimental y arrollador: lo que suena ahora es de Catupecu Machu. ¡Mandale play!",
		"Agarrate de la silla porque entra Catupecu Machu al palo.",
	),
	"intoxicados": (
		"¡Rock de barrio, humo y vereda! Se viene un clásico de Intoxicados en La Rockola.",
		"Guitarras crónicas y espíritu callejero: lo que suena ahora es de Intoxicados. ¡Mandale play!",
		"Subile al parlante que llega el Pity con todo el aguante de Intoxicados.",
	),
	"juan gabriel": (
		"¡El Divo de Juárez ilumina la ribera! Se viene un temazo de Juan Gabriel en La Rockola.",
		"Para cantar con dramatismo hermoso y copa en mano: ahora suena Juan Gabriel. ¡Mandale play!",
		"Pura emoción y fiesta mexicana en el dial con Juan Gabriel.",
	),
	"los abuelos de la nada": (
		"¡Alegría ochentosa y poesía eterna! Se vienen Los Abuelos de la Nada en La Rockola.",
		"Rock nacional luminoso y con saxo al frente: ahora suenan Los Abuelos de la Nada. ¡Mandale play!",
		"A sonreír y cantar juntos porque llegan Los Abuelos de la Nada.",
	),
	"los changos": (
		"¡Aroma a peña, bombo legüero y guitarra! Se vienen Los Changos en La Rockola.",
		"Folclore argentino bien sentido para acompañar el mate: ahora suenan Los Changos. ¡Mandale play!",
		"De la tierra al corazón del dial: lo que viene ahora es de Los Changos.",
	),
	"natalia jimenez": (
		"Voz poderosa y sentimiento a flor de piel: se viene Natalia Jiménez en La Rockola.",
		"Para cantar a los cuatro vientos en la orilla: lo que suena ahora es de Natalia Jiménez. ¡Mandale play!",
		"Subile al parlante que entra toda la fuerza vocal de Natalia Jiménez.",
	),
	"pantera": (
		"¡Atenti los que buscan volumen pesado! Ruge el metal de Pantera en La Rockola.",
		"Riffs demoledores para despertar a todo el bañado: lo que suena ahora es de Pantera. ¡Mandale play!",
		"Agarrate fuerte que se viene una descarga pesada de Pantera.",
	),
	"rosalia": (
		"¡Tra-trá en la consola! Se viene todo el arte y el ritmo de Rosalía en La Rockola.",
		"Palmas, vanguardia y fuego en el dial: lo que suena ahora es de Rosalía. ¡Mandale play!",
		"Subile al parlante que entra Rosalía a darle estilo al humedal.",
	),
	"ricardo montaner": (
		"Balada romántica de las que llegan hondo: se viene Ricardo Montaner en La Rockola.",
		"Acomodate tranquilo que ahora suena la voz de Ricardo Montaner. ¡Mandale play!",
		"Puro sentimiento en la frecuencia con un clásico de Ricardo Montaner.",
	),
	"santana": (
		"¡Guitarra mágica y percusión latina en el aire! Se viene Santana en La Rockola.",
		"Solo inolvidable y ritmo caliente para la ribera: lo que suena ahora es de Santana. ¡Mandale play!",
		"Dejamos que hable la guitarra inconfundible de Santana.",
	),
	"supermerk2": (
		"¡Cumbia villera de la vieja escuela en el dial! Se viene Supermerca dos en La Rockola.",
		"Teclado bien arriba y fiesta de barrio: lo que suena ahora es de Supermerca dos. ¡Mandale play!",
		"A mover los hombros en la orilla con un tema de Supermerca dos.",
	),
	"thalia": (
		"¡Pura energía pop y alegría latina! Se viene Thalía en La Rockola.",
		"A cantar y bailar sin parar porque lo que suena ahora es de Thalía. ¡Mandale play!",
		"Subile al parlante que entra Thalía a encender la transmisión.",
	),
	"yerba brava": (
		"¡Cumbia con aguante para toda la barra! Se viene Yerba Brava en La Rockola.",
		"Ritmo popular y estribillo para cantar en ronda: lo que suena ahora es de Yerba Brava. ¡Mandale play!",
		"Subile al volumen que entra Yerba Brava a ponerle sabor al dial.",
	),
	"ana gabriel": (
		"Voz inmensa y pura pasión mexicana: se viene Ana Gabriel en La Rockola.",
		"Para cantar con el alma en la mano: lo que suena ahora es de Ana Gabriel. ¡Mandale play!",
		"Acomodate con el mate que llega un clásico de Ana Gabriel.",
	),
	"angela leiva": (
		"¡La Reina de la Canción toma el micrófono! Se viene Ángela Leiva en La Rockola.",
		"Cumbia romántica con una voz gigante: lo que suena ahora es de Ángela Leiva. ¡Mandale play!",
		"Subile al parlante que entra Ángela Leiva a emocionar al humedal.",
	),
	"astor piazzolla": (
		"¡Bandoneón eterno y genio porteño! Se viene Astor Piazzolla en La Rockola.",
		"Tango de vanguardia que cruza el río: lo que suena ahora es de Astor Piazzolla. ¡Mandale play!",
		"Nos ponemos de pie en la cabina para escuchar la música de Astor Piazzolla.",
	),
	"bahiano": (
		"Voz grave, reggae y buena vibra en la orilla: se viene el Bahiano en La Rockola.",
		"Relajá los hombros y disfrutá el ritmo del Bahiano. ¡Mandale play!",
		"Sonido cálido para flotar tranquilo en el agua con el Bahiano.",
	),
	"camila": (
		"Melodía romántica y armonías que abrazan: se viene Camila en La Rockola.",
		"Para cantar a dúo desde la ribera: lo que suena ahora es de Camila. ¡Mandale play!",
		"Bajamos un cambio la charla y escuchamos un tema de Camila.",
	),
	"carlos gardel": (
		"¡El Zorzal Criollo canta desde la eternidad! Se viene Carlos Gardel en La Rockola.",
		"Tango del alma y guitarra criolla: lo que suena ahora es de Carlos Gardel. ¡Mandale play!",
		"Cada día canta mejor: nos rendimos ante la voz de Carlos Gardel.",
	),
	"el polaco": (
		"¡Cumbia con carisma y sabor popular! Se viene El Polaco en La Rockola.",
		"A mover las patas y cantar fuerte porque ahora suena El Polaco. ¡Mandale play!",
		"Subile al parlante que entra El Polaco a animar la transmisión.",
	),
	"fuerte apache": (
		"¡Rap de barrio con mensaje directo y real! Se viene Fuerte Apache en La Rockola.",
		"Rima pesada y base firme en la consola: lo que suena ahora es de Fuerte Apache. ¡Mandale play!",
		"Pará la oreja que llega la fuerza de Fuerte Apache al dial.",
	),
	"gilda": (
		"¡No me arrepiento de este amor... ni de poner a Gilda al palo en La Rockola!",
		"Cumbia inmortal y alegría pura para el corazón: lo que suena ahora es de Gilda. ¡Mandale play!",
		"Flores, ritmo y emoción en el humedal con la música eterna de Gilda.",
	),
	"grupo sombras": (
		"¡Cumbia norteña de colección en el dial! Se viene Grupo Sombras en La Rockola.",
		"Clásico inolvidable de la bailanta argentina: lo que suena ahora es de Grupo Sombras. ¡Mandale play!",
		"A bailar apretadito en la orilla con un tema de Grupo Sombras.",
	),
	"indios": (
		"Pop rock rosarino fresco y elegante en el aire: se viene Indios en La Rockola.",
		"Melodía suave y guitarra con onda: lo que suena ahora es de Indios. ¡Mandale play!",
		"Subile un poquito al volumen para disfrutar la música de Indios.",
	),
	"juanes": (
		"Guitarra colombiana y rock latino en la consola: se viene Juanes en La Rockola.",
		"Ritmo alegre para despejar la mente: lo que suena ahora es de Juanes. ¡Mandale play!",
		"A cantar el estribillo porque llega un temazo de Juanes.",
	),
	"kudai": (
		"¡Nostalgia dosmilera para cantar a los gritos! Se viene Kudai en La Rockola.",
		"Pop rock chileno con toda la emoción: lo que suena ahora es de Kudai. ¡Mandale play!",
		"Subile al parlante que llega un clásico de Kudai al dial.",
	),
	"la delio valdez": (
		"¡Orquesta de cumbia y vientos al palo! Se arma la fiesta con La Delio Valdez en La Rockola.",
		"Prohibido quedarse sentado cuando suena La Delio Valdez. ¡Mandale play!",
		"Sabor cooperativo y ritmo arrollador: lo que viene ahora es de La Delio Valdez.",
	),
	"los cafres": (
		"¡Reggae argentino de pura cepa para bajar las revoluciones! Se vienen Los Cafres en La Rockola.",
		"Bajo profundo, mate y paz en la orilla: lo que suena ahora es de Los Cafres. ¡Mandale play!",
		"Dejate llevar por la cadencia tranquila de Los Cafres.",
	),
	"los enanitos verdes": (
		"¡Clásico mendocino que cruzó todas las fronteras! Se vienen Los Enanitos Verdes en La Rockola.",
		"Rock en español para cantar de memoria: ahora suenan Los Enanitos Verdes. ¡Mandale play!",
		"Subile al volumen que llegan Los Enanitos Verdes con un temazo.",
	),
	"luciano pavarotti": (
		"¡Una voz gigante retumba sobre el humedal! Se viene Luciano Pavarotti en La Rockola.",
		"Ópera y emoción pura en la frecuencia: lo que suena ahora es de Luciano Pavarotti. ¡Mandale play!",
		"Silencio en la cabina para disfrutar del arte de Luciano Pavarotti.",
	),
	"malon": (
		"¡Metal pesado nacional sin concesiones! Se viene Malón en La Rockola.",
		"Fuerza, doble bombo y pogo en el bañado: lo que suena ahora es de Malón. ¡Mandale play!",
		"Subile al máximo al parlante que llega el rugido de Malón.",
	),
	"mercedes sosa": (
		"¡La Negra ilumina el aire con su voz eterna! Se viene Mercedes Sosa en La Rockola.",
		"Folclore argentino que abraza el alma: lo que suena ahora es de Mercedes Sosa. ¡Mandale play!",
		"Nos sacamos el sombrero en la cabina para escuchar a Mercedes Sosa.",
	),
	"sandro": (
		"¡Dame fuego, dame el Sandro de América en La Rockola!",
		"Rosa roja, terciopelo y rock gitano: lo que suena ahora es de Sandro. ¡Mandale play!",
		"Para suspirar y cantar con estilo: llega el gran Sandro al dial.",
	),
	"selena": (
		"¡La reina del tex-mex pone a bailar a todo el río! Se viene Selena en La Rockola.",
		"Ritmo contagioso y sonrisa garantizada: lo que suena ahora es de Selena. ¡Mandale play!",
		"Subile al parlante que entra la magia de Selena.",
	),
	"tini": (
		"¡La Triple T dice presente en el dial! Se viene un temazo de Tini en La Rockola.",
		"Pop argentino con toda la energía y el brillo: lo que suena ahora es de Tini. ¡Mandale play!",
		"A bailar en la orilla porque llega un hit de Tini.",
	),
	"viejas locas": (
		"¡Puro rocanrol stone de vereda y esquina! Se vienen Viejas Locas en La Rockola.",
		"Guitarras sucias y espíritu barrial: lo que suena ahora es de Viejas Locas. ¡Mandale play!",
		"Subile al parlante que entra el aguante de Viejas Locas.",
	),
	"walter olmos": (
		"¡La locomotora catamarqueña acelera en el dial! Se viene Walter Olmos en La Rockola.",
		"Cuarteto con garra y corazón para bailar sin parar: ahora suena Walter Olmos. ¡Mandale play!",
		"A levantar el ánimo en la ribera con la voz inolvidable de Walter Olmos.",
	),
	"alex ubago": (
		"Balada pop de las que se cantan con lluvia o con sol: se viene Álex Ubago en La Rockola.",
		"Melodía íntima y piano suave en la consola: lo que suena ahora es de Álex Ubago. ¡Mandale play!",
		"Bajamos un cambio la charla para escuchar un clásico de Álex Ubago.",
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
	"los pibes chorros": "pibes chorros",
	"wisin and yandel": "wisin yandel",
	"attaque setenta y siete": "attaque 77",
	"banda veintiuno": "banda xxi",
	"calle trece": "calle 13",
	"supermercados": "supermerk2",
	"la negra sosa": "mercedes sosa",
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
