"""
Bancos de frases para avisos de mensajes privados sin leer y llamadas perdidas,
sin romper la cuarta pared radial.
"""

from __future__ import annotations

from pathlib import Path

from app.domain.radio.classification import RadioPhrase
from app.domain.radio.voices import GenderVariant

WHATSAPP_ALERT_PHRASES: tuple[str | GenderVariant, ...] = (
	"Llegó un mensaje tremendo a la radio, pero no lo podemos poner al aire. Revisá el teléfono.",
	"Aviso de cabina: entró un mensaje privado que no pasa el filtro del Ente Regulador. Mejor pegale una mirada al teléfono.",
	"Producción me hace señas desde el vidrio: cayó un mensaje picante en el teléfono de guardia. Fijate vos porque al aire no sale.",
	"Che, está titilando la línea privada de la radio. Alguien mandó un mensaje que conviene leer en silencio.",
	"Interferencia en la mesa de entradas: llegó un texto privado que el operador censuró por exceso de sinceridad. Revisá el teléfono.",
	"Radiopasillo urgente: entró un mensaje al aparato y el operador ya se puso colorado. Pegale una ojeada cuando puedas.",
	"Comunicado interno de cabina: hay un mensaje sin leer en la línea reservada. Por decoro radial, queda fuera de transmisión.",
	"Atención en consola: llegó un escrito comprometedor al teléfono de guardia. No lo leemos al aire para evitar cartas documento.",
	GenderVariant(
		ma="Me acaban de pasar un mensaje que llegó a tu teléfono y quedé helado. Leelo vos tranquilo porque yo al aire no me animo.",
		fa="Me acaban de pasar un mensaje que llegó a tu teléfono y quedé helada. Leelo vos tranquilo porque yo al aire no me animo.",
		aa="Acaba de llegar un mensaje privado al teléfono de la radio. Mejor leerlo en silencio que ponerlo al aire.",
	),
	"Dejaron un sobre cerrado en la recepción de La Rockola: tenés un mensaje sin leer esperando en el teléfono.",
	"Pará un cachito la oreja: titiló el teléfono de la cabina con un mensaje de esos que cambian el rumbo de la tarde.",
	"Edicto breve de producción: se retiene en archivo un mensaje recién llegado por alto voltaje emocional. Revisá el teléfono.",
	"¡Opa! Llegó un mensaje al teléfono de guardia que hizo transpirar al operador. Miralo vos antes de que se prenda fuego la pantalla.",
	"Titiló la línea privada con un mensaje de esos que empiezan con '¿estás despierto?'... Revisá el teléfono que acá no juzgamos.",
	"Entró un texto tan picante al aparato que casi salta el disyuntor de la cabina. Leelo en privado porque al aire nos clausuran.",
	"Atenti: cayó un mensaje reservado en el teléfono y el operador ya está buscando hielo. Pegale una mirada.",
	GenderVariant(
		mm="Me mostraron de reojo el mensaje que te llegó y me puse colorado hasta las orejas. Revisá el teléfono, compadre.",
		mf="Me mostraron de reojo el mensaje que te llegó y me puse colorado hasta las orejas. Revisá el teléfono, comadre.",
		fm="Me mostraron de reojo el mensaje que te llegó y me puse colorada hasta las orejas. Revisá el teléfono, compadre.",
		ff="Me mostraron de reojo el mensaje que te llegó y me puse colorada hasta las orejas. Revisá el teléfono, comadre.",
		ma="Me mostraron de reojo el mensaje que te llegó y me puse colorado hasta las orejas. Revisá el teléfono.",
		fa="Me mostraron de reojo el mensaje que te llegó y me puse colorada hasta las orejas. Revisá el teléfono.",
		aa="Me mostraron de reojo el mensaje que llegó y subió la temperatura de la cabina. Revisá el teléfono.",
	),
)

MISSED_CALL_ALERT_PHRASES: tuple[str | GenderVariant, ...] = (
	"Atención en control central: quedó una llamada sin atender en el teléfono de guardia. Fijate quién buscaba aire.",
	"Sonó el tubo de la línea privada y nadie llegó a levantarlo a tiempo. Pegale una mirada al teléfono por si era urgente.",
	"Aviso de secretaría: hay una llamada perdida registrada en el aparato. Conviene devolver el llamado antes de que corten la balsa.",
	"Se cortó justo cuando íbamos a atender: quedó una llamada perdida en el teléfono. Revisalo tranquilo entre tema y tema.",
	"Parte de telefonía interna: alguien insistió por la línea directa mientras sonaba la música y quedó la llamada sin contestar.",
	"Boletín de recepción: anotamos una llamada perdida en la planilla de cabina. Fijate en el teléfono quién estuvo llamando.",
	"Don Anselmo de la centralita avisa que sonó el teléfono y no atendió nadie. Pegale una vichada a las llamadas perdidas.",
	"Quedó el tubo descolgado de milagro: tenés una llamada perdida esperando respuesta en el teléfono.",
	"Transmisión interrumpida en la línea privada: alguien llamó a la radio y se cansó de esperar el tono. Revisá el teléfono.",
	"Alguien llamó a la línea privada con demasiada insistencia mientras sonaba la música. Fijate quién te anda buscando con tanto apuro.",
	"Quedó una llamada perdida en el teléfono de guardia: por el horario y la insistencia, parece que alguien no aguanta las ganas de escucharte.",
	"Sonó el tubo privado y se cortó justo antes de atender. Revisá el teléfono antes de que te pasen factura después.",
)

WHATSAPP_AND_CALL_ALERT_PHRASES: tuple[str | GenderVariant, ...] = (
	"Se juntó todo en la mesa de entradas: hay un mensaje que no se puede leer al aire y encima quedó una llamada perdida. Revisá el teléfono.",
	"Alerta doble en cabina: titila un mensaje sin leer y además tenés una llamada perdida en el teléfono de guardia.",
	"Producción está a las corridas: entró un mensaje privado impublicable y quedó una llamada sin atender. Pegale una mirada al teléfono.",
	"Parte urgente de secretaría: tenés novedades acumuladas en el teléfono, entre un mensaje guardado bajo llave y una llamada perdida.",
	"Se calentó la línea privada de la radio: cayó un mensaje que no sale al aire y también quedó una llamada perdida esperando.",
	"¡Se prendió fuego la línea privada! Tenés un mensaje subido de tono y encima una llamada perdida. Fijate vos porque acá ya estamos transpirando.",
	"Doble alerta roja en el teléfono de guardia: mensaje impublicable y llamada sin atender. Alguien te busca con urgencia y cero paciencia.",
)

LEAD_INS_AVISO_TELEFONO: tuple[str, ...] = (
	"Pará un segundo la música que me hacen señas desde control:",
	"Antes de seguir con el próximo tema, un dato de cabina:",
	"Che, me pasan un papelito por debajo de la puerta del estudio:",
	"Atenti que titila la luz roja en la mesa de entradas:",
	"Bajá un segundo el volumen que se encendió la luz prohibida de la cabina:",
	"Che, frená el mate que me pasan un chisme urgente desde el vidrio:",
)

REACCIONES_AVISO_TELEFONO: tuple[str | GenderVariant, ...] = (
	"Listo, ya cumplimos con pasar el parte. Que siga la música.",
	"Después no digan que en esta radio no avisamos a tiempo.",
	"Nosotros nos lavamos las manos y volvemos a los discos.",
	"Yo no quiero saber nada de ese chisme, mejor sigo poniendo música.",
	"Yo aviso y me doy vuelta para mirar el río. Arreglate vos con tu conciencia.",
	"Acá no vimos nada y no escuchamos nada. Que siga sonando La Rockola.",
)


def select_phone_alert_phrase(
	alert_type: str,
	db_path: Path | str | None = None,
) -> RadioPhrase | None:
	"""Elige una frase radial acorde al tipo de aviso telefónico pendiente sin romper la cuarta pared."""
	from app.domain.radio.nlp import weighted_choice_by_recency

	if alert_type == "whatsapp":
		pool = WHATSAPP_ALERT_PHRASES
	elif alert_type == "missed_call":
		pool = MISSED_CALL_ALERT_PHRASES
	elif alert_type == "both":
		pool = WHATSAPP_AND_CALL_ALERT_PHRASES
	else:
		return None

	chosen = weighted_choice_by_recency(pool, category="aviso_telefono", db_path=db_path)
	return RadioPhrase(chosen, "aviso", "aviso_telefono")
