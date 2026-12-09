"""
Bancos de frases de chismes del humedal y radiopasillo de fauna ribereña.
"""

from __future__ import annotations

from app.domain.radio.voices import GenderVariant

CHISMES_CARPINCHOS: tuple[str | GenderVariant, ...] = (
	"Los carpinchos de Nordelta no fueron a recuperar tierras: fueron porque el pasto sintético importado es más suave para rascarse el lomo en la siesta.",
	"Bajo los pilotes del Delta hay un túnel subacuático que conecta directo con una sala de masajes clandestina atendida por nutrias.",
	"Hacen como que mastican pasto todo el día, pero a la medianoche arman vaquita clandestina y le encargan empanadas fritas de carne cortada a cuchillo al carribar de la costa.",
	"Tienen un pacto secreto de no agresión con los yacarés: los carpinchos les prestan Netflix y los yacarés fingen ser una amenaza para espantar a los curiosos.",
	"Esa cara de paz espiritual y meditación zen que ponen en las fotos es puro teatro: en realidad están calculando cuántos metros cuadrados de jardín le van a afanar al vecino.",
	"Tienen anotada la clave del Wi-Fi de todos los countries de la zona ribereña y a la madrugada se bajan listas enteras de cumbia santafesina.",
	"El verdadero motivo por el que dejan que los patos y las garzas se les sienten en el lomo es porque les cobran peaje en lombrices y semillas seleccionadas.",
	"Los carpinchos tienen un torneo secreto de polo acuático que se juega entre los juncos y el árbitro siempre es un biguá comprado con mojarras.",
	"Dicen que toman agua del arroyo, pero en el fondo de las cuevas tienen un alambique artesanal donde destilan licor de ceibo y contrabandean fernet con cola.",
	"Practican natación sincronizada en las noches de luna llena, pero apenas se acerca una lancha se tiran de panza y fingen ser troncos a la deriva.",
	"No son vegetarianos por convicción filosófica: son vegetarianos porque perdieron una apuesta histórica contra los caranchos en el verano del noventa y siete.",
	"Tienen un grupo secreto de WhatsApp llamado 'Operación Pata Mojada' donde se pasan el mapa de las piletas climatizadas con menos cloro del barrio cerrado.",
	"Entienden el español a la perfección, pero fingen cara de nada cuando les hablás para que no les pidas que ayuden a empujar el bote encallado.",
	"El carpincho alfa de la manada no se elige por fuerza ni por tamaño: se elige al que mejor ceba los mates amargos sin lavar la yerba.",
	"Tienen guardada una colección clandestina de reposeras y sombrillas que los turistas se 'olvidaron' en la orilla, ordenadas por marca y comodidad.",
	"Hacen yoga acuático todas las mañanas a las cinco, pero juran ante la ley de la selva que son solo 'estiramientos involuntarios por el reuma'.",
	"Existe un sindicato secreto de carpinchos del humedal que regula estrictamente no hacer nada productivo entre las doce del mediodía y las cinco de la tarde.",
	"Se sabe de buena fuente que usan protector solar factor cincuenta disimulado con barro para que los demás animales no les digan coquetos.",
	"Tienen una red de espionaje montada con las ranas para enterarse con tres días de anticipación de cuándo van a prender el fuego para un asado en la isla.",
	"Fingen que no les importa la moda, pero entre ellos compiten a ver quién consigue la capa de arcilla ribereña con mejor brillo y exfoliación.",
	"En el fondo de la laguna hay un depósito secreto con todas las ojotas que la gente pierde en verano; las usan de pantuflas para andar por el juncal.",
	"El rumor más picante del Delta: los carpinchos no duermen la siesta porque tengan sueño, la duermen para que los humanos no sospechen que están planeando la toma definitiva del continente.",
	"Tienen un tratado secreto con los mosquitos: a cambio de que no los piquen en la panza, los carpinchos les marcan dónde acampan los turistas porteños.",
	"Se descubrió que los carpinchos más viejos tienen cuentas offshore en esteros del Iberá donde acumulan fajos de camalotes de alta pureza.",
	"Chisme en la botica: Se rumorea que Don Anselmo compró tres damajuanas de vino blanco y una carpa estructural, y nadie en el pago sabe para qué lado piensa arrancar.",
	"Se filtró en la peluquería de Gladys: Cacho el del taller anduvo averiguando discretamente cuánto sale teñirse las patillas para parecer diez años más joven.",
	"Radio pasillo ribereño: Pocho el botero jura que vio al comisario jubilado sacando un sábalo de diez kilos con una caña mojarrera y sin ponerle carnada.",
	"Radio pasillo ribereño: corre el rumor entre los boteros de que abajo del muelle viejo las nutrias armaron un club social clandestino con derecho de admisión, y rebotan sin piedad a cualquier perro de la orilla que no lleve corbata.",
	"Se filtró en la despensa: La maestra de la escuela rural y el jefe de la estafeta postal se mandan recados doblados en forma de barquito de papel.",
	"Radio pasillo ribereño: dicen que la señora del kiosco ya sabe quién se lleva todos los días el diario del vecino y lo devuelve con las palabras cruzadas resueltas.",
	"Se filtró en la fila de la panadería: el cura nuevo juega al truco mejor de lo que admite y anda desafiando a escondidas a los muchachos de la cooperativa.",
	"Chisme en la feria: aseguran que los dos puesteros de quesos que juran no hablarse se pasan recetas por debajo de la mesa y se ríen a escondidas.",
	"Radio pasillo: el farmacéutico habría descubierto que la mitad del pueblo viene por pastillas para la tos solo para charlar un rato en el mostrador.",
	"Se comenta en el muelle que el capitán de la lancha de las seis tiene una libreta secreta con los apodos de todos los pasajeros frecuentes. Nadie quiere ver qué dice el suyo.",
	"Chisme de peluquería: la dueña del local guarda en un cuaderno con tapa de hule las fechas de cumpleaños de cada clienta, por si algún día necesita cobrar un favor.",
	"Dicen en el almacén que las garzas del embarcadero conocen los horarios de la lancha mejor que los pasajeros, y por eso se acomodan siempre en la mejor baranda.",
	"Se filtró desde el club de pesca: el trofeo al pez más grande del año en realidad es un sábalo que compraron en la pescadería de al lado.",
	"Radio pasillo: el vecino del rancho azul lleva tres meses ensayando a escondidas una serenata y todavía no se decide a qué ventana cantarla.",
	"Chisme de la cooperadora: la torta que ganó el concurso de postres llevaba un ingrediente que su autora juró no revelar, pero algunos sospechan que viene en una caja de mezcla.",
	"Se rumorea que las nutrias de la dársena hacen reuniones nocturnas en el casco del barco abandonado y votan quién se queda con el mejor pedazo de pan que dejan los turistas.",
	"Radio pasillo ribereño: la profesora de guitarra del centro cultural cuenta que tiene un alumno con oído absoluto que se niega a tocar delante de nadie por pura timidez.",
	"Chisme fresco: el panadero se levanta a las tres y dice que es por la masa, pero algunos aseguran que lo hace para escuchar su programa favorito sin que nadie lo moleste.",
	GenderVariant(
		ma="Dicen que don Fermín compró un telescopio para mirar estrellas, pero yo, curioso como soy, sospecho que apunta a la ventana de la panadera.",
		fa="Dicen que don Fermín compró un telescopio para mirar estrellas, pero yo, curiosa como soy, sospecho que apunta a la ventana de la panadera.",
		aa="Dicen que don Fermín compró un telescopio para mirar estrellas, pero la curiosidad me dice que apunta a la ventana de la panadera.",
	),
	GenderVariant(
		ma="Me contaron en la feria, y no quiero ser chismoso, que el intendente ensaya pasos de tango a escondidas en su garaje.",
		fa="Me contaron en la feria, y no quiero ser chismosa, que el intendente ensaya pasos de tango a escondidas en su garaje.",
		aa="Me contaron en la feria, y que quede entre nosotros, que el intendente ensaya pasos de tango a escondidas en su garaje.",
	),
)
