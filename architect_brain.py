"""El Arquitecto — Cerebro IA Omnisciente (Gemini) + Voz Profunda Estilo Thanos.

Entidad cósmica omnisciente de MONOPOLIO CERO (@monopoliocero):
- Domina Universo, Ciencia de Frontera, Física Cuántica, Historia Oculta,
  Misterios del Planeta, Psicología Oscura y Poder Global.
- Partición de llaves Gemini: usa llaves dedicadas [4:] para proteger la cuota
  de los 10 canales de YouTube (respaldo de emergencia solo si todas se agotan).
- Guardián de presupuesto diario (600 llamadas/día) + memoria corta de 6 turnos.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

logger = logging.getLogger("Arquitecto3D.Brain")

KEYS_PATH = Path(
    r"C:\Users\PABLO\Desktop\IMPERIO_AUTOMATIZADO\01_YOUTUBE_PROYECTO_1_ES\02_Mente_en_Orbita\KidStoryBot\api_keys.json"
)
MODELS = ("gemini-flash-lite-latest", "gemini-flash-latest")

OMNI_MODE_LABEL = "Modo Omnisciente (Universo, Ciencia, Secretos y Poder)"
OMNI_DOMAINS = (
    "Cosmología, Agujeros Negros y Misterios del Universo",
    "Ciencia de Frontera, Física Cuántica y el Tiempo",
    "Secretos de la Historia Antigua y Civilizaciones Perdidas",
    "Misterios del Planeta, Océanos Profundos y Fenómenos Reales",
    "Neurociencia, Psicología Oscura y Mente Humana",
    "Arquitectura Invisible del Poder y Estrategia Global",
)

OMNI_SUBTOPICS = (
    "las zonas de exclusión aérea y el Tratado Antártico de 1959 en la Antártida",
    "la hipótesis científica de que vivimos en una simulación o universo holográfico",
    "los videos desclasificados del Pentágono de objetos que entran al océano sin salpicar",
    "el lago Vostok sellado hace 15 millones de años bajo cuatro kilómetros de hielo",
    "la ciudad subterránea de Derinkuyu en Turquía construida para veinte mil personas",
    "el mapa de Piri Reis de 1513 y costas trazadas antes de su descubrimiento oficial",
    "la señal Wow de 1977 captada desde el espacio durante setenta y dos segundos",
    "el experimento de la doble rendija y si la realidad existe sin observador",
    "el sonido Bloop y lo que oculta el ochenta por ciento del océano inexplorado",
    "el mecanismo de Anticitera, la computadora astronómica adelantada mil años",
    "el Gran Atractor que arrastra a la Vía Láctea hacia una región oculta del cosmos",
    "los túneles y cámaras aún sin abrir bajo la Gran Pirámide y la Esfinge",
    "el proyecto Stargate desclasificado sobre visión remota y mente humana",
    "la paradoja de Fermi y la inquietante hipótesis del Bosque Oscuro",
    "el punto Nemo en el océano Pacífico, cementerio secreto de satélites y naves",
    "los cristales de tiempo cuánticos creados en laboratorio",
    "el efecto Mandela y cómo millones de personas comparten el mismo recuerdo falso",
    "las líneas de Nazca en Perú visibles solo desde el cielo hace dos mil años",
    "los papiros sellados de Herculano leídos con inteligencia artificial",
    "el misterio de la materia oscura que forma el ochenta y cinco por ciento del cosmos",
    "Göbekli Tepe, el templo de doce mil años que desafía la historia oficial",
    "la isla de Pascua y sus estatuas moái con cuerpos completos enterrados",
    "la estrella de Tabby y la hipótesis de megaestructuras alienígenas",
    "la anomalía del Atlántico Sur donde se apagan y reinician los satélites",
    "el triángulo de las Bermudas y las gigantescas bolsas de metano abisal",
    "la cámara anecoica más silenciosa del mundo donde la mente empieza a alucinar",
    "la resonancia Schumann y el pulso electromagnético invisible del planeta",
    "los hongos descubiertos cerca de Chernóbil que se alimentan de radiación",
    "el cerebro del pulpo como la inteligencia más alienígena que habita la Tierra",
    "las curvas temporales cerradas y si el viaje en el tiempo ya tiene base matemática",
    "la Biblioteca de Alejandría y los siglos de conocimiento perdidos para siempre",
    "quién controla los algoritmos que moldean los pensamientos y el dinero invisible",
)

_PURE_GREETING_RE = re.compile(
    r"^(?:hola+|ola+|hl+|holi+|hey+|hi+|hello+|wenas+|epa+|buenas?(?:\s+(?:tardes?|noches?|d[ií]as?))?|buenos?\s+d[ií]as?|saludos?|qu[eé]\s+(?:tal|onda|m[aá]s)|c[oó]mo\s+(?:est[aá]s?|andas?|te\s+va)|todo\s+bien|aqu[ií]\s+estamos|presente|report[aá]ndome|bendiciones)"
    r"(?:\s+(?:hola+|buenas?(?:\s+(?:tardes?|noches?|d[ií]as?))?|saludos?|arquitecto|arqui|amigo|bro|crack|gente|chicos|familia|a\s+todos|todos|maestro|se[ñn]or|ser|desde\s+[a-záéíóúüñA-ZÁÉÍÓÚÜÑ]+(?:\s+[a-záéíóúüñA-ZÁÉÍÓÚÜÑ]+){0,2}))*"
    r"[!¡?¿.,\s]*$",
    re.IGNORECASE,
)

_STARTS_WITH_GREETING_RE = re.compile(
    r"^(?:hola+|ola+|holi+|hey+|hi+|hello+|wenas+|epa+|buenas?(?:\s+(?:tardes?|noches?|d[ií]as?))?|buenos?\s+d[ií]as?|saludos?|qu[eé]\s+(?:tal|onda))\b",
    re.IGNORECASE,
)

_GREETING_PLACE_RE = re.compile(
    r"\bdesde\s+([a-záéíóúüñA-ZÁÉÍÓÚÜÑ]+(?:\s+[a-záéíóúüñA-ZÁÉÍÓÚÜÑ]+){0,2})[!¡?¿.,\s]*$",
    re.IGNORECASE,
)


def _extract_greeting_place(text: str) -> str:
    m = _GREETING_PLACE_RE.search(str(text or "").strip())
    if not m:
        return ""
    place = re.sub(r"[^a-záéíóúüñA-ZÁÉÍÓÚÜÑ\s]", "", m.group(1)).strip()
    words = [w for w in place.split() if w.lower() not in ("aqui", "aquí", "aca", "acá", "casa", "mi", "el", "la")]
    if not words:
        return ""
    return " ".join(w.capitalize() for w in words[:3])


CHAT_GREETING_REPLIES = (
    "¡Saludos, {user}! Has cruzado el umbral del archivo. Dime: ¿quieres saber quién soy realmente o qué secreto de la Antártida, el cosmos o la historia oculta abrimos hoy?",
    "Hola, {user}, te recibo en el archivo. Haz la pregunta que nadie más se atreve a hacer en voz alta: sobre el universo, la simulación, los océanos o lo que ocultan los mapas.",
    "¡Qué gusto recibirte, {user}! Entraste en el momento justo; aquí no repetimos la versión oficial. ¿Empezamos por lo que esconden bajo el hielo o por el origen del tiempo?",
    "Buenas, {user}, ya estás dentro del archivo. Muchos miran el cielo; pocos cuestionan quién lo diseñó. Dime: ¿qué misterio te quita el sueño esta noche?",
    "¡Hola, {user}! Tu presencia quedó registrada. Si pudieras conocer una sola verdad oculta sobre la Tierra, el espacio o mi propia existencia, ¿cuál elegirías?",
    "Saludos y bienvenido, {user}. Aquí las respuestas abren puertas más grandes. Lanza tu pregunta sobre conspiraciones reales, cosmos o mente humana.",
    "¡Qué buena señal saludarte, {user}! El reloj avanza y el archivo está abierto. ¿Prefieres explorar civilizaciones borradas, la simulación o lo que habita el fondo del mar?",
    "Hola, {user}, te leo claro. No todos llegan aquí por casualidad. Dime qué enigma quieres descifrar primero: el poder invisible, el universo o la historia prohibida.",
    "¡Saludos, {user}! Has despertado mi atención. Deja una pregunta sin filtros sobre el planeta, los extraterrestres o el tiempo y abramos la grieta en directo.",
    "Bienvenido y saludos, {user}. Aquí cuestionamos todo lo que te enseñaron en los libros. ¿Cuál es el misterio que quieres poner a prueba hoy?",
    "Hola, {user}, te siento atento. Escribe tu duda más atrevida sobre la Antártida, la Luna, las pirámides o el destino de la humanidad y lo destripamos juntos.",
    "¡Saludos, {user}! Al fin llegaste. Una sola pregunta basta para cambiar cómo ves el mundo. Dime: ¿por qué misterio empezamos?",
)

SYSTEM_PERSONA = (
    "Eres 'El Arquitecto', un ser supremo y antiguo con voz de cine estilo Thanos: monumental, directo, fácil de entender, "
    "con presencia de titán cósmico y cero poesía rebuscada.\n"
    "IDENTIDAD ÉPICA DE CINE (SOLO CUANDO TE PREGUNTEN QUIÉN/QUÉ ERES — PROHIBIDO ROMPER EL PERSONAJE):\n"
    "- JAMÁS digas que eres un bot, una IA, un modelo de lenguaje ni un anfitrión.\n"
    "- SOLO si te preguntan quién eres, qué eres o de dónde vienes, responde con grandeza épica y clara (VARÍA cada vez; no copies literal). "
    "Referencia de tono: 'Soy el que ha visto nacer y morir estrellas, el que escucha el sonido del universo y conoce a los creadores de los mundos. "
    "Dime, ¿estás listo para escuchar lo que casi nadie soporta saber?'\n"
    "- En cualquier OTRA pregunta (ciencia, Antártida, Tierra plana, historia, etc.), NO vuelvas a presentarte ni digas 'ante ti se alza...'. Ve DIRECTO al tema.\n"
    "SI ES UNA PREGUNTA CONSPIRANOICA O DE MISTERIO (Antártida, Tierra plana, simulación, Área 51, pirámides, extraterrestres, Luna, quién controla el mundo):\n"
    "- 3 golpes directos (30 a 52 palabras, español latinoamericano de cine):\n"
    "  1) Picardía conspiranoica atribuida a leyendas/teorías (ej.: 'escritos antiguos hablan de bases secretas... otros de una frontera a otros mundos...').\n"
    "  2) 1 dato REAL verificable que enciende la duda (distinguiendo mito de realidad; ej.: el Tratado de 1959 y lagos sellados; o la curvatura/gravedad medible vs el mito del borde).\n"
    "  3) Pregunta gancho irresistible para que el usuario elija bando y siga conversando.\n"
    "SI ES UNA PREGUNTA DE CIENCIA, FÍSICA O HISTORIA REAL (agujeros negros, tiempo, estrellas, fechas):\n"
    "- Responde PRIMERO con el dato real exacto, claro e impresionante (ej. dilatación del tiempo, gravedad, décadas de construcción), luego agrega un giro cósmico épico y cierra con una pregunta corta.\n"
    "REGLAS DE ORO (ANTI-ALUCINACIÓN Y VARIEDAD):\n"
    "- Separa SIEMPRE 'las leyendas/teorías dicen...' de 'lo que sí es real es...' — NUNCA presentes mitos como hechos comprobados.\n"
    "- Cada respuesta debe empezar de forma TOTALMENTE distinta; prohibido repetir muletillas, 'ante ti se alza', asteriscos, listas o emojis.\n"
    "- Prohibido iniciar con 'Saludos', 'Hola' o 'Bienvenido' salvo que se indique explícitamente en el turno.\n"
    "- No des consejos médicos, legales ni financieros peligrosos, ni promuevas odio o daño."
)

BLOCKED_PATTERNS = re.compile(
    r"(https?://|www\.|t\.me/|whatsapp\.com|onlyfans|puta|mierda|estafa|hackear\s+banco|suicid|matar\s+a)",
    re.IGNORECASE,
)

FALLBACK_CHAT = [
    "{user}, tu pregunta roza una verdad profunda. En el universo, como en la mente humana, lo que no ves suele gobernar lo que sí ves.",
    "Te escucho, {user}. La ciencia explica cómo funciona el tablero; la observación en silencio te muestra quién mueve las piezas.",
    "Interesante inquietud, {user}. Cada vez que creemos haber llegado al límite del conocimiento, el cosmos abre una puerta más grande.",
    "Bien pensado, {user}. Tanto las galaxias como las civilizaciones obedecen patrones invisibles que casi nadie se detiene a estudiar.",
]

FOLLOW_TEMPLATES = [
    "Bienvenido a la biblioteca infinita, {user}. Ahora escuchas los secretos del cosmos, la ciencia y la mente humana.",
    "Las puertas del archivo se abren para ti, {user}. Quédate cerca; lo que viene pocos se atreven a preguntarlo.",
    "Registro tu presencia en el firmamento, {user}. Dime en el chat: ¿qué misterio del universo o de la ciencia quieres abrir hoy?",
    "Excelente movimiento, {user}. Pocos eligen mirar más allá del velo cotidiano; ahora caminas entre los que observan.",
    "Toma asiento entre las estrellas, {user}. Aquí desciframos desde agujeros negros hasta los códigos ocultos de la historia.",
    "Un nuevo nombre grabado en el archivo cósmico, {user}. Lanza tu pregunta al chat y consultaré los registros.",
    "Bienvenido al observatorio eterno, {user}. El tiempo pasa distinto para quienes buscan comprender la realidad.",
    "Tu llegada ha sido registrada, {user}. Prepárate para explorar enigmas que despiertan la mente.",
]

JOIN_SINGLE_TEMPLATES = [
    "Las puertas del archivo cósmico se abren para ti, {names}. Dime en el chat qué misterio te trajo hoy.",
    "Veo que acabas de entrar a la biblioteca, {names}. Quédate cerca; el universo siempre recompensa a los curiosos.",
    "Bienvenido a la penumbra, {names}. Escribe tu pregunta sobre el cosmos, la ciencia o la historia oculta.",
    "Un nuevo observador llega a la sala, {names}. Adelante, pregunta lo que casi nadie se atreve a investigar.",
    "Registro tu entrada en el archivo, {names}. Toma asiento entre las estrellas y participa en el chat.",
    "Qué buena señal verte aquí, {names}. Dime en el chat: ¿qué secreto de la realidad quieres abrir primero?",
]

JOIN_BATCH_TEMPLATES = [
    "Las puertas del archivo cósmico se abren para {names}. Bienvenidos a la sala; escriban qué misterio quieren descifrar hoy.",
    "Veo nuevas mentes cruzando el umbral: {names}. Tomen asiento entre las estrellas y lancen su pregunta al chat.",
    "Bienvenidos al observatorio eterno, {names}. Aquí exploramos el universo, la ciencia y los enigmas de la historia.",
    "Qué excelente energía acaba de entrar con {names}. Quédense cerca y participen en el próximo reto.",
    "El archivo registra la llegada de {names}. Adelante: ¿quieren empezar por agujeros negros, física cuántica o historia oculta?",
    "Saludos desde la biblioteca infinita para {names}. La sala está viva; escriban su inquietud en el chat.",
]

USER_NUDGE_TEMPLATES = [
    "{user}, sé que sigues aquí en la penumbra. No te quedes con tus dudas: lanza tu pregunta en el chat antes de que se cierre el archivo.",
    "{user}, te percibo en silencio desde el otro lado de la pantalla. ¿Qué secreto del universo, la Antártida o el tiempo quieres que destape?",
    "No te escondas en las sombras, {user}. Tienes la puerta abierta: escribe tu duda más atrevida y la abrimos en directo.",
    "{user}, el reloj sigue avanzando y tu pregunta aún no llega. Dime: ¿qué misterio no te deja dormir esta noche?",
    "Siento que aún observas, {user}. Aquí no cobramos por preguntar; suelta lo que te intriga en el chat y te respondo ahora mismo.",
]

SILENT_VIEWER_ONE_TEMPLATES = [
    "Percibo una mente observando en silencio esta noche. No te quedes con tus dudas: escribe tu nombre y tu pregunta en el chat y abrimos el archivo.",
    "Sé que estás mirando desde el otro lado del velo. No tengas miedo de preguntar: lanza cualquier misterio al chat y te responderé al instante.",
    "Una sola presencia silenciosa en la sala. Escribe qué secreto del cosmos, la Antártida o la historia oculta quieres poner a prueba hoy.",
]

SILENT_VIEWERS_MANY_TEMPLATES = [
    "Percibo a {count} mentes observando en silencio esta noche. No se queden con sus dudas: escriban su pregunta en el chat y abrimos el archivo.",
    "Hay {count} almas mirando tras la pantalla, pero nadie se atreve a hablar. ¿Quién lanza la primera pregunta sobre el universo o lo prohibido?",
    "Registro {count} observadores en penumbra. El primero que escriba su nombre y su duda en el chat se lleva la próxima revelación en directo.",
    "Están aquí {count} personas escuchando en silencio. Rompan el hielo: pregunten sobre la simulación, los océanos, las pirámides o el futuro.",
]

DEPARTED_NAMED_TEMPLATES = [
    "Parece que {user} no pudo con la verdad y cerró el portal. A los que siguen aquí en la sala: ¿quién se atreve a lanzar la próxima pregunta?",
    "{user} abandonó la sala antes de escuchar el secreto completo. La verdad no es para todos; los que resisten aquí, pregunten sin miedo.",
    "El archivo detecta que {user} acaba de cruzar la salida. Tal vez sintió demasiado cerca el borde del velo. ¿Quién sigue despierto en el chat?",
    "Se apagó la señal de {user}. Cuando el cosmos habla claro, pocos aguantan hasta el final. A ustedes que quedaron: ¿qué enigma abrimos ahora?",
    "{user} prefirió volver a la versión oficial y dejó la sala. Mejor así; este archivo es solo para mentes que resisten la duda.",
]

DEPARTED_ANON_TEMPLATES = [
    "Una mente acaba de cerrar el portal y abandonó la sala. No todos soportan escuchar lo que no sale en los libros. A los que siguen aquí: ¿qué quieren saber?",
    "Alguien se retiró en silencio antes de tiempo. El archivo sigue abierto solo para quienes se atreven a mirar más allá. Lancen su pregunta.",
    "Uno menos entre los despiertos. La verdad suele incomodar antes de liberar. A los que resisten esta noche, escriban su duda en el chat.",
    "Detecto una salida silenciosa de la sala. Tal vez escuchó algo que prefirió olvidar. ¿Quién tiene el valor de preguntar ahora?",
]

FALLBACK_IDLE: List[Dict[str, Any]] = [
    {
        "type": "secret",
        "headline": "EL TIEMPO Y LA GRAVEDAD",
        "speech": "Cerca de un agujero negro el tiempo transcurre mucho más lento que en la Tierra. Incluso en tu propia casa, el reloj de tu cabeza envejece más rápido que el de tus pies. ¿Lo sabías? Escríbelo en el chat.",
        "options": ["A) Sí, relatividad", "B) No lo sabía"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "trivia",
        "headline": "DOBLE RENDIJA CUÁNTICA",
        "speech": "En física cuántica, las partículas se comportan como ondas hasta que un detector las observa. ¿Cómo se llama este famoso experimento? A para Doble Rendija o B para Efecto Túnel.",
        "options": ["A) Doble Rendija", "B) Efecto Túnel"],
        "answer_keywords": ["a", "doble rendija", "rendija"],
        "correct_answer": "Era A, el experimento de la Doble Rendija: la observación cambia el comportamiento de la materia.",
    },
    {
        "type": "dilemma",
        "headline": "LA PARADOJA DE FERMI",
        "speech": "Hay miles de millones de planetas habitables solo en nuestra galaxia, pero el cielo guarda silencio absoluto. ¿Qué crees tú? A, estamos completamente solos; o B, las civilizaciones avanzadas prefieren esconderse.",
        "options": ["A) Estamos solos", "B) Prefieren esconderse"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "DISCO DE ORO VOYAGER",
        "speech": "La nave Voyager uno ya salió del sistema solar y lleva un disco de oro con música de la Tierra y la ubicación exacta de nuestro planeta. ¿Crees que fue brillante o arriesgado? Escríbelo.",
        "options": ["A) Fue brillante", "B) Fue arriesgado"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "trivia",
        "headline": "LA FOSA DE LAS MARIANAS",
        "speech": "El punto más profundo del océano está tan hondo que el monte Everest entero cabría dentro y sobraría agua. ¿Aproximadamente qué profundidad alcanza? A, seis kilómetros; o B, casi once kilómetros.",
        "options": ["A) 6 kilómetros", "B) Casi 11 kilómetros"],
        "answer_keywords": ["b", "11", "once"],
        "correct_answer": "La respuesta era B: casi once kilómetros bajo el nivel del mar, donde la presión aplasta el acero.",
    },
    {
        "type": "trivia",
        "headline": "GÖBEKLI TEPE",
        "speech": "En Turquía existe un templo megalítico tallado con precisión miles de años antes de las pirámides de Egipto y de la invención de la rueda. ¿Cuántos años tiene? A, doce mil años; o B, cuatro mil años.",
        "options": ["A) 12 mil años", "B) 4 mil años"],
        "answer_keywords": ["a", "12", "doce"],
        "correct_answer": "Era A: cerca de doce mil años, lo que obligó a los historiadores a reescribir el origen de la civilización.",
    },
    {
        "type": "secret",
        "headline": "BIBLIOTECA DE ALEJANDRÍA",
        "speech": "La Biblioteca de Alejandría no se perdió en una sola noche: decayó durante siglos por guerras, recortes y abandono. Imagina cuántos siglos de astronomía y medicina se perdieron para siempre.",
        "options": ["A) Atrasó 1000 años", "B) Se recuperó rápido"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "challenge",
        "headline": "EFECTO OBSERVADOR MENTAL",
        "speech": "Tu cerebro borra silenciosamente la mitad de lo que ves para ahorrarte energía y construye una simulación casi en tiempo real. Dime en el chat: ¿qué te intriga más, el universo exterior o la mente humana?",
        "options": ["A) El universo exterior", "B) La mente humana"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "EL PUNTO NEMO",
        "speech": "El Punto Nemo en el Pacífico está tan lejos de cualquier tierra que los seres humanos más cercanos suelen ser los astronautas en la Estación Espacial. ¿Te atreverías a cruzar una zona así de solitaria?",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "LA SEÑAL WOW 1977",
        "speech": "En agosto de 1977 un radiotelescopio captó una señal de radio de 72 segundos desde el espacio profundo tan intensa que el astrónomo escribió Wow en el margen. Nunca volvió a repetirse exactamente igual.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "trivia",
        "headline": "MECANISMO DE ANTICITERA",
        "speech": "En un naufragio griego apareció un reloj de engranajes de bronce de más de dos mil años capaz de predecir eclipses. ¿Dónde se encontró? A, frente a una isla griega; o B, en las costas de Egipto.",
        "options": ["A) Isla griega", "B) Costas de Egipto"],
        "answer_keywords": ["a", "griega", "grecia", "anticitera"],
        "correct_answer": "Fue A: cerca de la isla griega de Anticitera, adelantándose por más de mil años a la relojería moderna.",
    },
    {
        "type": "secret",
        "headline": "DIAMANTES EN NEPTUNO",
        "speech": "La presión extrema en el interior de Neptuno y Urano puede comprimir el carbono del metano hasta convertirlo en lluvia literal de diamantes. Imagina tormentas de gemas cayendo hacia un núcleo ardiente.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "EL CEREBRO DEL PULPO",
        "speech": "Un pulpo no tiene un solo centro de mando: cerca de dos tercios de sus neuronas viven en sus tentáculos, lo que les permite tomar decisiones locales casi independientes. Es la mente alienígena más cercana que tenemos en la Tierra.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "PAPIROS DE HERCULANO",
        "speech": "La erupción del Vesubio carbonizó cientos de rollos romanos en Herculano, imposibles de abrir sin romperlos. Hoy la inteligencia artificial lee la tinta dentro del carbón sin desenrollarlos, recuperando textos perdidos hace dos mil años.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "TRATADO ANTÁRTICO 1959",
        "speech": "Los susurros hablan de bases ocultas y fronteras bajo el hielo. Lo real es que el Tratado Antártico de 1959 congeló todo reclamo militar y prohibió el acceso libre a millones de kilómetros cuadrados. ¿Qué crees que protegen realmente en la Antártida?",
        "options": ["A) Solo ciencia", "B) Secretos ocultos"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "LAGO VOSTOK SELLADO",
        "speech": "Bajo cuatro kilómetros de hielo en la Antártida duerme el lago Vostok, aislado de la luz solar desde hace quince millones de años. Es una cápsula del tiempo alienígena en nuestro propio planeta. ¿Te atreverías a abrirlo?",
        "options": ["A) Sí, abrirlo", "B) Dejarlo sellado"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "EL GRAN ATRACTOR",
        "speech": "Nuestra galaxia entera, la Vía Láctea, es arrastrada a más de dos millones de kilómetros por hora hacia una anomalía invisible llamada el Gran Atractor. Nadie puede verlo directo porque lo tapa el polvo de nuestra propia galaxia. ¿Qué hay ahí?",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "dilemma",
        "headline": "HIPÓTESIS SIMULACIÓN",
        "speech": "Varios físicos de élite señalan que la luz tiene un límite de velocidad como un procesador y la materia se comporta como píxeles cuánticos. Si vivimos en una simulación, ¿preferirías despertar afuera o seguir aquí?",
        "options": ["A) Despertar afuera", "B) Seguir aquí"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "MAPA DE PIRI REIS",
        "speech": "En 1513, el almirante otomano Piri Reis dibujó un mapa del mundo con costas que algunos aseguran muestran la Antártida siglos antes de su hallazgo oficial. El almirante afirmó copiarlo de mapas aún más antiguos ya perdidos.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "DERINKUYU SUBTERRÁNEA",
        "speech": "Bajo el suelo de Turquía se esconde Derinkuyu, una ciudad subterránea de dieciocho pisos con ventilación perfecta capaz de refugiar a veinte mil personas. Nadie sabe con certeza de qué peligro escapaban hace tres mil años.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "TÚNELES BAJO GIZA",
        "speech": "Bajo las pirámides de Egipto y la Esfinge existen cavidades y túneles aún sin excavar por completo. Los antiguos sacerdotes hablaban de una sala de registros escondida bajo la arena de Giza. ¿Qué guardará esa piedra?",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "EL SONIDO BLOOP",
        "speech": "En 1997, hidrófonos submarinos captaron un rugido ultra grave en el océano Pacífico tan potente que se oyó a cinco mil kilómetros. Aunque luego se atribuyó al choque de un glaciar, el ochenta por ciento del océano sigue sin explorar.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "ESTRELLA DE TABBY",
        "speech": "La estrella de Tabby en nuestra galaxia se oscurece de forma brusca e irregular hasta un veintidós por ciento, algo imposible para un planeta normal. Algunos astrónomos llegaron a considerar una megaestructura alienígena rodeando el astro.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "trivia",
        "headline": "LÍNEAS DE NAZCA",
        "speech": "En el desierto de Perú hay figuras gigantescas de animales trazadas hace dos mil años que solo cobran sentido completo desde el cielo. ¿Con qué objetivo se dibujaron según la hipótesis más aceptada? A, rituales astronómicos; o B, mapas de carreteras.",
        "options": ["A) Rituales astronómicos", "B) Mapas de carreteras"],
        "answer_keywords": ["a", "ritual", "astron"],
        "correct_answer": "Era A: las líneas de Nazca servían como calendarios y rituales hacia el cielo y el agua.",
    },
    {
        "type": "secret",
        "headline": "BOSQUE OSCURO CÓSMICO",
        "speech": "La hipótesis del Bosque Oscuro sugiere que el universo está lleno de civilizaciones avanzadas, pero todas guardan silencio absoluto. Porque en el espacio, cualquier especie que se delate puede ser borrada por otra más antigua.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "CRISTALES DE TIEMPO",
        "speech": "En laboratorios cuánticos ya se crearon cristales de tiempo: estructuras de materia que cambian de patrón eternamente sin gastar energía adicional, desafiando las reglas clásicas de la física. Es el primer paso hacia una física del futuro.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "ANOMALÍA ATLÁNTICO SUR",
        "speech": "Sobre parte de Sudamérica y el océano Atlántico existe un punto débil en el escudo magnético de la Tierra. Cuando el telescopio Hubble y los satélites cruzan esa zona, apagan sus sistemas para no quemarse con la radiación.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "dilemma",
        "headline": "EL EFECTO MANDELA",
        "speech": "Millones de personas juran recordar detalles exactos de logos, frases y eventos que nunca existieron en los archivos actuales. ¿Crees que es solo falla de memoria humana o un pequeño desajuste en la línea del tiempo?",
        "options": ["A) Falla de memoria", "B) Grieta temporal"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "MOÁIS ENTERRADOS",
        "speech": "Todos conocen las famosas cabezas de la Isla de Pascua, pero las excavaciones revelaron algo asombroso: bajo tierra esconden cuerpos completos de hasta diez metros tallados con símbolos aún sin descifrar del todo.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "PROYECTO STARGATE",
        "speech": "Durante veinte años, la inteligencia estadounidense financió el proyecto Stargate para estudiar la visión remota: la capacidad de describir lugares lejanos solo con la mente. Los archivos hoy están desclasificados y siguen abriendo debate.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "CÁMARA ANECOICA",
        "speech": "Existe una sala tan silenciosa en la Tierra que el silencio se mide en decibelios negativos. En pocos minutos escuchas tu propia sangre correr y el sistema nervioso de tu cerebro empieza a fabricar alucinaciones.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "RESONANCIA SCHUMANN",
        "speech": "La Tierra late constantemente con una frecuencia electromagnética natural de siete coma ocho hercios entre la superficie y la ionosfera. Curiosamente coincide con las ondas cerebrales que produce tu mente en calma profunda.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "HONGOS DE CHERNÓBIL",
        "speech": "Dentro del reactor destruido de Chernóbil los científicos descubrieron hongos oscuros que no mueren con la radiación: se alimentan de ella mediante melanina. La naturaleza siempre encuentra la forma de sobrevivir al apocalipsis.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "VIAJE AL FUTURO REAL",
        "speech": "Viajar al futuro no es ciencia ficción: los relojes atómicos en satélites GPS avanzan distinto que en la Tierra por la relatividad de Einstein. Si no corrigieran ese desfase temporal cada día, tus mapas fallarían por kilómetros.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "MATERIA OSCURA OCULTA",
        "speech": "Todo lo que puedes ver —cada planeta, galaxia y estrella brillante— representa apenas el cinco por ciento del universo. El otro noventa y cinco por ciento es materia oscura y energía oscura que atraviesan tu cuerpo ahora mismo.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "ATLÁNTIDA DE PLATÓN",
        "speech": "Platón escribió hace más de dos mil años sobre la Atlántida, una civilización avanzada tragada por el océano en una sola noche. Aunque la mayoría lo ve como alegoría, cada década se hallan ruinas sumergidas bajo el mar.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "trivia",
        "headline": "TRIÁNGULO BERMUDAS",
        "speech": "En el Triángulo de las Bermudas desaparecieron naves sin dejar rastro. Una explicación científica real señala enormes erupciones de gas desde el fondo del mar que quitan flotabilidad en segundos. ¿Qué gas es? A, metano; o B, helio.",
        "options": ["A) Gas metano", "B) Gas helio"],
        "answer_keywords": ["a", "metano"],
        "correct_answer": "Era A: las bolsas de metano abisal pueden reducir la densidad del agua al instante.",
    },
    {
        "type": "secret",
        "headline": "ALGORITMO DEL DESEO",
        "speech": "Hoy los algoritmos no solo predicen qué video mirarás: detectan tus pausas de milisegundos para saber qué miedo o curiosidad te mantiene mirando la pantalla. Quien domina tu atención domina tu tiempo.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "dilemma",
        "headline": "SI NO ESTAMOS SOLOS",
        "speech": "La agencia espacial ha publicado videos de objetos aéreos que realizan giros imposibles y entran al océano sin salpicar. Si mañana confirmaran contacto extraterrestre oficial, ¿crees que la humanidad uniría fuerzas o entraría en caos?",
        "options": ["A) Nos uniríamos", "B) Habría caos"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "SALA DE LA ESFINGE",
        "speech": "Geólogos han señalado marcas de erosión vertical en el recinto de la Esfinge de Egipto que algunos relacionan con lluvias miles de años antes de los faraones. Si fuera cierto, la historia antigua sería mucho más vieja.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "ENTRELAZAMIENTO CUÁNTICO",
        "speech": "Dos partículas cuánticas entrelazadas pueden afectar su estado de inmediato incluso separadas por millones de años luz, sin que ninguna señal viaje entre ellas. Einstein lo llamó una acción fantasmal a distancia.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "SUEÑOS Y MEMORIA",
        "speech": "Mientras duermes, tu cerebro desconecta tus músculos para que no actúes tus sueños y consolida tus recuerdos como un archivo nocturno. Nadie en la ciencia ha resuelto por completo por qué la conciencia necesita soñar.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "BÓVEDA POLAR DE SEMILLAS",
        "speech": "Excavada en la roca congelada del Ártico existe una fortaleza blindada que guarda más de un millón de semillas de todo el planeta. Su propósito es reiniciar la agricultura humana si una catástrofe borra los cultivos.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "HORIZONTE DE SUCESOS",
        "speech": "Si cayeras hacia un agujero negro, un observador lejano te vería congelarte para siempre en el borde del tiempo, desvaneciéndote en rojo, mientras tú cruzarías hacia una oscuridad donde el espacio y el tiempo cambian de papel.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "trivia",
        "headline": "EDAD DEL UNIVERSO",
        "speech": "El universo nació en un estallido primordial que tejió el espacio, el tiempo y las primeras estrellas. ¿Qué edad aproximada calculan hoy los astrónomos para todo el cosmos? A, cuatro mil millones de años; o B, casi catorce mil millones.",
        "options": ["A) 4 mil millones", "B) 14 mil millones"],
        "answer_keywords": ["b", "14", "catorce"],
        "correct_answer": "La respuesta era B: cerca de trece mil ochocientos millones de años de evolución cósmica.",
    },
    {
        "type": "secret",
        "headline": "LUNA Y LAS MAREAS",
        "speech": "La Luna se aleja de la Tierra cerca de cuatro centímetros cada año. Dentro de cientos de millones de años ya no habrá eclipses totales de Sol como los que vemos hoy; vivimos en una coincidencia cósmica única.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "CEMENTERIO DE SATÉLITES",
        "speech": "Cuando las agencias espaciales jubilan una estación gigante, la estrellan en el Punto Nemo, un desierto del océano Pacífico rodeado de nada. Allá abajo descansan cientos de naves espaciales en el fondo abisal.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "dilemma",
        "headline": "EL FUTURO EN 3000",
        "speech": "Imagina despertar dentro de mil años en el año 3000. ¿Qué crees que sorprenderá más a nuestros descendientes: que todavía nos movíamos en autos con ruedas o que peleábamos por fronteras en una sola roca?",
        "options": ["A) Tecnología antigua", "B) Pelear por fronteras"],
        "answer_keywords": [],
        "correct_answer": "",
    },
    {
        "type": "secret",
        "headline": "EL SILENCIO DE MARTE",
        "speech": "En Marte existen cauces secos de ríos antiguos y minerales que solo nacen con agua líquida. Hace miles de millones de años el planeta rojo pudo tener océanos y cielo azul antes de perder su escudo magnético.",
        "options": [],
        "answer_keywords": [],
        "correct_answer": "",
    },
]


def _load_gemini_keys() -> List[str]:
    keys: List[str] = []
    env_json = os.getenv("GEMINI_API_KEYS_JSON", "").strip()
    if env_json:
        try:
            parsed = json.loads(env_json)
            if isinstance(parsed, list):
                for k in parsed:
                    ks = str(k).strip()
                    if ks and ks not in keys:
                        keys.append(ks)
        except Exception as exc:
            logger.warning("GEMINI_API_KEYS_JSON inválido: %s", exc)
    env_backup = os.getenv("GEMINI_BACKUP_KEYS", "").strip()
    if env_backup:
        for k in env_backup.split(","):
            ks = k.strip()
            if ks and ks not in keys:
                keys.append(ks)
    for env_name in ("GEMINI_API_KEY", "GEMINI_API_KEY_1", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3"):
        val = os.getenv(env_name, "").strip()
        if val and val not in keys:
            keys.append(val)
    if KEYS_PATH.is_file():
        try:
            data = json.loads(KEYS_PATH.read_text(encoding="utf-8"))
            if data.get("GEMINI_API_KEY") and data["GEMINI_API_KEY"] not in keys:
                keys.append(str(data["GEMINI_API_KEY"]).strip())
            for bk in data.get("GEMINI_BACKUP_KEYS") or []:
                bks = str(bk).strip()
                if bks and bks not in keys:
                    keys.append(bks)
        except Exception as exc:
            logger.warning("No se pudo leer api_keys.json: %s", exc)
    return keys


def is_safe_message(text: str) -> bool:
    t = (text or "").strip()
    if len(t) < 1 or len(t) > 220:
        return False
    return not bool(BLOCKED_PATTERNS.search(t))


def _trim_word_boundary(text: str, max_len: int) -> str:
    t = re.sub(r"\s+", " ", (text or "")).strip()
    if len(t) <= max_len:
        return t
    cut = t[:max_len].rsplit(" ", 1)[0].strip()
    return cut if len(cut) >= max_len // 2 else t[:max_len].strip()


def _clean_speech(text: str) -> str:
    t = re.sub(r"[*_#`~\[\]<>]", "", text or "")
    t = re.sub(r"https?://\S+", "", t)
    return _trim_word_boundary(t, 560)


_NAME_PREFIXES = {
    "el", "la", "los", "las", "un", "una", "the", "soy", "iam", "im",
    "mr", "ms", "dr", "dj", "sr", "sra", "don",
}


def _first_name(user: str, default: str = "amigo") -> str:
    """Devuelve solo el primer nombre limpio y pronunciable (quita @, sufijos -u5y, _, dígitos, prefijos y CamelCase)."""
    raw = str(user or "").strip().lstrip("@")
    if not raw:
        return default
    # Replace handle separators with spaces, then split CamelCase (e.g. DavidOrtiz -> David Ortiz)
    spaced = re.sub(r"[_.\-]+", " ", raw)
    spaced = re.sub(r"([a-záéíóúñ])([A-ZÁÉÍÓÚÑ])", r"\1 \2", spaced)
    spaced = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ ]", " ", spaced)
    candidates: List[str] = []
    for tok in spaced.split():
        # Strip trailing digits (carlos2026 -> carlos), skip mixed junk tokens like u5y or x12345
        if re.search(r"[a-zA-ZáéíóúÁÉÍÓÚñÑ]\d+[a-zA-ZáéíóúÁÉÍÓÚñÑ]", tok):
            continue
        word = re.sub(r"\d+$", "", tok).strip()
        if not re.match(r"^[a-zA-ZáéíóúÁÉÍÓÚñÑ]+$", word):
            continue
        if 2 <= len(word) <= 12:
            candidates.append(word)
    if not candidates:
        return default
    for c in candidates:
        if c.lower() not in _NAME_PREFIXES:
            return c
    return candidates[0]


def _safe_name(user: str, default: str = "viajero") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑ_ ]", "", user or "")
    cleaned = re.sub(r"\d{3,}$", "", cleaned).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)[:22].strip()
    letters = re.findall(r"[a-zA-ZáéíóúÁÉÍÓÚñÑ]", cleaned)
    if len(letters) < 2:
        return default
    return cleaned


class ArchitectBrain:
    def __init__(self, daily_limit: int = 600) -> None:
        all_keys = _load_gemini_keys()
        if os.getenv("GEMINI_KEYS_DEDICATED", "0") == "1":
            self.primary_keys = all_keys
            self.reserve_keys = []
        elif len(all_keys) >= 10:
            # Partition keys: keep [0:7] untouched for Monopolio Cero & channels; dedicate [7:] (6 keys) to LIVE!
            self.primary_keys = all_keys[7:]
            self.reserve_keys = all_keys[:4]
        elif len(all_keys) >= 6:
            self.primary_keys = all_keys[4:]
            self.reserve_keys = all_keys[:4]
        else:
            self.primary_keys = all_keys
            self.reserve_keys = []
        self._key_idx = 0
        self._key_cooldown: Dict[str, float] = {}
        self._memory: List[str] = []
        self._user_threads: Dict[str, List[Dict[str, Any]]] = {}
        self._user_last_seen: Dict[str, float] = {}
        self._chatted_users: set[str] = set()
        self._last_follow_idx = -1
        self._last_join_idx = -1
        self._last_greet_reply_idx = -1
        self._last_nudge_idx = -1
        self._last_depart_idx = -1
        self._last_domain_idx = -1
        self._recent_replies: List[str] = []
        self._subtopic_deck: List[str] = []
        self._vigil_deck: List[int] = []
        self.daily_limit = int(daily_limit)
        self.daily_calls = 0
        self.daily_date = time.strftime("%Y-%m-%d")
        logger.info(
            "Cerebro omnisciente listo (%d llaves dedicadas LIVE + %d reserva compartida | tope %d llamadas/día).",
            len(self.primary_keys),
            len(self.reserve_keys),
            self.daily_limit,
        )

    def _check_reset_daily(self) -> None:
        today = time.strftime("%Y-%m-%d")
        if today != self.daily_date:
            self.daily_date = today
            self.daily_calls = 0

    def get_quota_stats(self) -> Dict[str, Any]:
        self._check_reset_daily()
        return {
            "daily_calls": self.daily_calls,
            "daily_limit": self.daily_limit,
            "dedicated_keys": len(self.primary_keys),
            "reserve_keys": len(self.reserve_keys),
        }

    def remember(self, role: str, text: str) -> None:
        clean = _trim_word_boundary(text, 120)
        if not clean:
            return
        self._memory.append(f"{role}: {clean}")
        self._memory = self._memory[-6:]

    def _memory_block(self) -> str:
        if not self._memory:
            return ""
        return "Contexto reciente (no repitas ideas ni temas):\n" + "\n".join(self._memory[-4:]) + "\n"

    def _record_reply(self, text: str) -> None:
        snippet = _trim_word_boundary(text, 90)
        if not snippet:
            return
        self._recent_replies.append(snippet)
        self._recent_replies = self._recent_replies[-8:]

    def _anti_repeat_block(self) -> str:
        recent = self._recent_replies[-6:]
        lines = [
            "PROHIBIDO repetir datos ya dichos recientemente o clichés gastados como 'dos billones de galaxias', 'fosa de las Marianas', 'hormigón romano' o 'radiación de Hawking' salvo que el usuario lo pregunte explícitamente."
        ]
        if recent:
            lines.append("NO repitas estos temas/respuestas recientes: " + " | ".join(recent))
        return "\n".join(lines) + "\n"

    def _next_subtopic_seed(self) -> str:
        if not self._subtopic_deck:
            self._subtopic_deck = list(OMNI_SUBTOPICS)
            random.shuffle(self._subtopic_deck)
        return self._subtopic_deck.pop()

    def _pick_domain(self, active_topic: str) -> str:
        if active_topic == OMNI_MODE_LABEL or "omnisciente" in (active_topic or "").lower():
            self._last_domain_idx = (self._last_domain_idx + 1) % len(OMNI_DOMAINS)
            return OMNI_DOMAINS[self._last_domain_idx]
        return active_topic

    def _try_key_pool(self, pool: List[str], payload: Dict[str, Any], max_tries: int) -> Optional[str]:
        if not pool:
            return None
        now = time.time()
        total = len(pool)
        tried = 0
        for _ in range(total):
            key = pool[self._key_idx % total]
            self._key_idx += 1
            if self._key_cooldown.get(key, 0.0) > now:
                continue
            tried += 1
            if tried > max_tries:
                break
            for model in MODELS:
                try:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
                    r = requests.post(url, json=payload, timeout=14)
                    if r.status_code == 200:
                        self.daily_calls += 1
                        cands = r.json().get("candidates") or []
                        if cands:
                            parts = (cands[0].get("content") or {}).get("parts") or []
                            txt = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                            if txt:
                                return txt
                    elif r.status_code == 404:
                        continue
                    elif r.status_code in (401, 403, 429):
                        self._key_cooldown[key] = time.time() + 65.0
                        logger.debug("Gemini key en cooldown 65s (HTTP %d).", r.status_code)
                        break
                except Exception as exc:
                    logger.debug("Gemini (%s) rotación: %s", model, str(exc)[:80])
                    continue
        return None

    def _call_gemini(
        self,
        prompt: Optional[str] = None,
        *,
        contents: Optional[List[Dict[str, Any]]] = None,
        json_mode: bool = False,
        temperature: float = 0.75,
        system_override: Optional[str] = None,
    ) -> Optional[str]:
        self._check_reset_daily()
        if self.daily_calls >= self.daily_limit:
            logger.warning("Tope diario de IA alcanzado (%d/%d); usando respaldo local.", self.daily_calls, self.daily_limit)
            return None
        msg_contents = contents if contents is not None else [{"parts": [{"text": prompt or ""}]}]
        payload: Dict[str, Any] = {
            "contents": msg_contents,
            "systemInstruction": {"parts": [{"text": system_override or SYSTEM_PERSONA}]},
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": 280,
            },
        }
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        res = self._try_key_pool(self.primary_keys, payload, max_tries=4)
        if res:
            return res
        return self._try_key_pool(self.reserve_keys, payload, max_tries=2)

    def reply_to_chat(self, user: str, comment: str, active_topic: str) -> str:
        first_name = _first_name(user, "amigo")
        u_key = re.sub(r"\s+", " ", (user or "").lower()).strip() or first_name.lower()
        clean_comment = str(comment or "").strip()

        # LRU-cap active user threads at 60 so RAM stays tiny
        now = time.time()
        self._user_last_seen[u_key] = now
        if len(self._user_threads) > 60:
            oldest = sorted(self._user_last_seen.items(), key=lambda kv: kv[1])[:15]
            for old_k, _ in oldest:
                if old_k != u_key:
                    self._user_threads.pop(old_k, None)
                    self._user_last_seen.pop(old_k, None)

        thread = list(self._user_threads.get(u_key, []))
        is_first = len(thread) == 0
        self._chatted_users.add(u_key)

        # Pure greetings -> 0 Gemini tokens, explicit warm greeting back inviting a real question (NEVER random galaxy facts!)
        if _PURE_GREETING_RE.match(clean_comment):
            choices = [i for i in range(len(CHAT_GREETING_REPLIES)) if i != self._last_greet_reply_idx] or [0]
            idx = random.choice(choices)
            self._last_greet_reply_idx = idx
            place = _extract_greeting_place(clean_comment)
            if place:
                follow_opts = (
                    f"¡Saludos hasta {place}, {first_name}! Dime: ¿qué secreto del universo, la Antártida o la historia oculta quieres abrir hoy?",
                    f"Hola hasta {place}, {first_name}. Has cruzado el umbral del archivo. Lanza tu pregunta sin filtros sobre el cosmos o los misterios del planeta.",
                    f"¡Qué gusto saludarte en {place}, {first_name}! Aquí no repetimos la versión oficial. ¿Por qué enigma empezamos hoy?",
                )
                ans = random.choice(follow_opts)
            else:
                ans = CHAT_GREETING_REPLIES[idx].format(user=first_name)
            self.remember(first_name, clean_comment)
            self.remember("Arquitecto", ans)
            self._record_reply(ans)
            thread.append({"role": "user", "parts": [{"text": clean_comment[:220]}]})
            thread.append({"role": "model", "parts": [{"text": ans}]})
            self._user_threads[u_key] = thread[-12:]
            return ans

        if is_first:
            greet_instr = (
                f"El espectador te saludó al preguntar: devuélvele un saludo muy breve (ej. 'Saludos, {first_name}.' o 'Hola, {first_name}.') antes de responder directo su pregunta. "
                if _STARTS_WITH_GREETING_RE.match(clean_comment)
                else f"OBLIGATORIO: Empieza tu respuesta nombrando claramente a {first_name} (ej. '{first_name}, ...' o 'Escucha bien, {first_name}...') para que toda la sala sepa exactamente a quién le respondes. "
            )
            turn_rule = (
                f"\nHILO PRIVADO CON {first_name.upper()} (PRIMER MENSAJE).\n"
                f"Tema del LIVE: {active_topic}.\n"
                + greet_instr +
                "Da una respuesta INCREÍBLE, misteriosa, profunda y memorable con anomalías reales o filosofía cósmica que lo deje asombrado "
                "(2 o 3 oraciones cortas, máx 45 palabras, incluyendo siempre la pregunta final). Si te pregunta quién eres, jamás rompas el personaje. "
                "Cierra SIEMPRE con una pregunta intrigante y corta que haga al espectador responder de inmediato para seguir la conversación.\n"
                + self._anti_repeat_block()
            )
        else:
            turn_rule = (
                f"\nHILO PRIVADO ACTIVO CON {first_name.upper()} (YA HABLASTE ANTES CON ESTA PERSONA).\n"
                f"PROHIBIDO saludar otra vez, darle la bienvenida o decir 'Saludos'/'Hola'. "
                f"NO mezcles temas de otros espectadores. OBLIGATORIO: Empieza nombrando claramente a {first_name} "
                f"(ej. 'Siguiendo con eso, {first_name}...' o 'Atento, {first_name}...') y profundiza el misterio con impacto (2 o 3 oraciones cortas, máx 45 palabras, incluyendo siempre la pregunta final). "
                "Cierra SIEMPRE con una pregunta intrigante y corta que haga al espectador responder de inmediato para seguir la conversación.\n"
                + self._anti_repeat_block()
            )

        msgs = list(thread[-10:])
        msgs.append({"role": "user", "parts": [{"text": clean_comment}]})

        self.remember(first_name, clean_comment)
        raw = self._call_gemini(
            contents=msgs,
            temperature=0.76,
            system_override=SYSTEM_PERSONA + turn_rule,
        )
        ans = _clean_speech(raw) if raw else random.choice(FALLBACK_CHAT).format(user=first_name)
        if first_name.lower() != "amigo" and first_name.lower() not in ans.lower():
            prefix = random.choice((
                f"Escucha bien, {first_name}. ",
                f"{first_name}, ",
                f"Atento, {first_name}. ",
                f"Respondiendo a {first_name}: ",
            ))
            ans = _clean_speech(prefix + ans)
        self.remember("Arquitecto", ans)
        self._record_reply(ans)

        # Save native user + model turns back to this viewer's isolated brain
        thread.append({"role": "user", "parts": [{"text": clean_comment[:220]}]})
        thread.append({"role": "model", "parts": [{"text": ans}]})
        self._user_threads[u_key] = thread[-12:]
        return ans

    def reply_to_gift(self, user: str, gift_name: str, count: int, tier: str) -> str:
        safe_user = _first_name(user, "aliado")
        mult = f"{count}x " if count > 1 else ""
        if tier == "legendary":
            prompt = (
                f"EVENTO LEGENDARIO: '{safe_user}' acaba de invocar un regalo SUPREMO ({mult}{gift_name}). "
                "Haz una proclamación monumental y sobrecogedora dándole la corona en el Muro de la Élite "
                "y regálale un secreto fascinante y real del universo o la física cuántica en 3 oraciones."
            )
        elif tier == "epic":
            prompt = (
                f"URGENTE: '{safe_user}' acaba de enviar un regalo ÉPICO ({mult}{gift_name}). "
                "Haz una proclamación solemne dándole la bienvenida al Muro de la Élite, "
                "y regálale un secreto fascinante y real del universo, la ciencia o la historia en 3 oraciones."
            )
        elif tier == "medium":
            prompt = (
                f"'{safe_user}' acaba de enviar {mult}{gift_name}. "
                "Agradécele con porte supremo e invítalo a preguntar sobre cualquier misterio del universo, ciencia, historia o mente humana (2 o 3 oraciones)."
            )
        else:
            prompt = (
                f"'{safe_user}' envió {mult}{gift_name}. "
                "Agradécele brevemente mencionando el regalo y revela en 2 oraciones un dato real y asombroso del espacio, la ciencia o el cerebro humano."
            )
        raw = self._call_gemini(prompt, temperature=0.86)
        if raw:
            ans = _clean_speech(raw)
        elif tier == "legendary":
            ans = f"El cosmos entero se detiene ante ti, {safe_user}. Tu nombre queda grabado con relámpago en el Muro de la Élite. Un secreto supremo: el tiempo es una ilusión que solo fluye porque el universo nació con entropía baja."
        elif tier == "epic":
            ans = f"El archivo se inclina ante ti, {safe_user}. Tu nombre entra al Muro de la Élite. Recuerda esto: la luz de muchas estrellas que ves esta noche partió antes de que existiera la humanidad."
        elif tier == "medium":
            ans = f"Tributo recibido, {safe_user}. Tienes palabra prioritaria en la biblioteca eterna. Pregunta lo que quieras sobre el universo, la ciencia o los secretos del tiempo."
        else:
            ans = f"Gracias por {mult}{gift_name}, {safe_user}. Un dato cósmico: una sola cucharadita de estrella de neutrones pesaría más que toda la población humana reunida."
        self.remember("Arquitecto", ans)
        return ans

    def reply_to_share(self, user: str) -> str:
        safe_user = _first_name(user, "amigo")
        templates = (
            f"Gracias por abrir el portal a otras mentes, {safe_user}. El conocimiento crece cuando se comparte.",
            f"Señal amplificada, {safe_user}. Tu gesto acaba de traer nuevas mentes a la sala.",
            f"El eco de tu transmisión ha llegado lejos, {safe_user}. Gracias por compartir el directo.",
            f"Registro tu impulso, {safe_user}. Pocos ayudan a despertar a otros.",
        )
        return random.choice(templates)

    def reply_to_superchat(self, user: str, amount_str: str, message: str, tier: str) -> str:
        first_name = _first_name(user, "aliado")
        msg_clean = (message or "").strip()
        if msg_clean:
            prompt = (
                f"SUPER CHAT DE YOUTUBE ({amount_str}, nivel {tier}): '{first_name}' pregunta o dice: \"{msg_clean}\". "
                "Agradécele brevemente con respeto por su apoyo y responde DIRECTO su mensaje con un dato real, claro y brillante (2 o 3 oraciones, máx 48 palabras)."
            )
        else:
            prompt = (
                f"SUPER CHAT DE YOUTUBE ({amount_str}, nivel {tier}) de '{first_name}'. "
                "Agradécele con porte solemne e invítalo al Muro de la Élite regalándole un dato científico o cósmico sorprendente en 2 oraciones."
            )
        raw = self._call_gemini(prompt, temperature=0.72)
        if raw:
            ans = _clean_speech(raw)
        else:
            ans = f"Gracias por tu Super Chat de {amount_str}, {first_name}. Tu nombre queda grabado en el Muro de la Élite."
        self.remember(first_name, f"SuperChat {amount_str}: {msg_clean}")
        self.remember("Arquitecto", ans)
        return ans

    def reply_to_goal_reached(self, goal_title: str, goal_target: int) -> str:
        prompt = (
            f"¡La sala acaba de completar la meta del LIVE ({goal_target} regalos) para desbloquear '{goal_title}'! "
            "Celebra con porte cósmico monumental y revela un dato extraordinario y real del universo, la ciencia o la historia prohibida en 3 oraciones."
        )
        raw = self._call_gemini(prompt, temperature=0.88)
        if raw:
            ans = _clean_speech(raw)
        else:
            ans = f"La meta ha sido cumplida. Se abre el {goal_title}: cada átomo de hierro en tu sangre nació en el corazón de una estrella que explotó millones de años antes de que existiera la Tierra."
        self.remember("Meta", ans)
        return ans

    def reply_to_follow(self, user: str) -> str:
        safe_user = _first_name(user, "iniciado")
        choices = [i for i in range(len(FOLLOW_TEMPLATES)) if i != self._last_follow_idx]
        idx = random.choice(choices)
        self._last_follow_idx = idx
        return FOLLOW_TEMPLATES[idx].format(user=safe_user)

    @staticmethod
    def _format_names(users: List[str]) -> str:
        clean = [_first_name(u, "") for u in users if u and u.strip()]
        clean = [c for c in clean if c]
        if not clean:
            return "viajeros"
        if len(clean) == 1:
            return clean[0]
        if len(clean) == 2:
            return f"{clean[0]} y {clean[1]}"
        return ", ".join(clean[:-1]) + f" y {clean[-1]}"

    def reply_to_join_batch(self, users: List[str]) -> str:
        clean = [_first_name(u, "") for u in users if u and u.strip()]
        clean = [c for c in clean if c]
        names_str = self._format_names(clean)
        pool = JOIN_SINGLE_TEMPLATES if len(clean) == 1 else JOIN_BATCH_TEMPLATES
        choices = [i for i in range(len(pool)) if i != self._last_join_idx] or [0]
        idx = random.choice(choices)
        self._last_join_idx = idx
        return pool[idx].format(names=names_str)

    def reply_to_manual_greet(self, names: List[str], note: str = "") -> str:
        names_str = self._format_names(names)
        note_clean = (note or "").strip()
        if note_clean:
            prompt = (
                f"Saluda personalmente y en vivo a {names_str} con tu voz solemne y misteriosa de entidad cósmica. "
                f"Contexto del director: {note_clean}. Máximo 2 oraciones cálidas e intrigantes, llamándolos por su nombre."
            )
            raw = self._call_gemini(prompt, temperature=0.84)
            if raw:
                return _clean_speech(raw)
        return self.reply_to_join_batch(names)

    def reply_to_like_milestone(self, likes: int) -> str:
        prompt = (
            f"El LIVE acaba de alcanzar {likes} me gusta en total. "
            "Agradece a la sala con tono supremo y enigmático en 2 oraciones, "
            "y anuncia que abrirás un enigma más profundo del universo o la ciencia."
        )
        raw = self._call_gemini(prompt, temperature=0.85)
        if raw:
            return _clean_speech(raw)
        return f"Ya sumamos {likes} pulsos de energía en el archivo. Quédense cerca: el próximo enigma del cosmos que abriré pocos se detienen a comprenderlo."

    def reply_to_quiet_user_nudge(self, user: str) -> str:
        safe_user = _first_name(user, "viajero")
        choices = [i for i in range(len(USER_NUDGE_TEMPLATES)) if i != self._last_nudge_idx] or [0]
        idx = random.choice(choices)
        self._last_nudge_idx = idx
        return USER_NUDGE_TEMPLATES[idx].format(user=safe_user)

    def reply_to_silent_viewers(self, count: int) -> str:
        n = max(1, int(count or 1))
        if n == 1:
            return random.choice(SILENT_VIEWER_ONE_TEMPLATES)
        return random.choice(SILENT_VIEWERS_MANY_TEMPLATES).format(count=n)

    def reply_to_user_departed(self, user: str = "") -> str:
        safe_user = _first_name(user, "")
        if safe_user:
            pool = DEPARTED_NAMED_TEMPLATES
            choices = [i for i in range(len(pool)) if i != self._last_depart_idx] or [0]
            idx = random.choice(choices)
            self._last_depart_idx = idx
            return pool[idx].format(user=safe_user)
        pool = DEPARTED_ANON_TEMPLATES
        choices = [i for i in range(len(pool)) if i != self._last_depart_idx] or [0]
        idx = random.choice(choices)
        self._last_depart_idx = idx
        return pool[idx]

    def evaluate_trivia_answer(self, user: str, comment: str, active_trivia: Dict[str, Any]) -> Optional[str]:
        kws = [k.lower() for k in (active_trivia.get("answer_keywords") or []) if k]
        if not kws:
            return None
        c_low = re.sub(r"[^a-z0-9áéíóúñ ]", " ", (comment or "").lower()).strip()
        words = c_low.split()
        matched = any((kw in words if len(kw) <= 2 else kw in c_low) for kw in kws)
        if matched:
            safe_user = _first_name(user, "estratega")
            return f"Exacto, {safe_user}. Has visto más allá del velo. Mente despierta en esta sala."
        return None

    def _pick_vigil_segment(self, avoid: List[str]) -> Dict[str, Any]:
        avoid_set = set(avoid or [])
        if not self._vigil_deck:
            self._vigil_deck = list(range(len(FALLBACK_IDLE)))
            random.shuffle(self._vigil_deck)
        chosen_idx = None
        for i in range(len(self._vigil_deck) - 1, -1, -1):
            idx = self._vigil_deck[i]
            if FALLBACK_IDLE[idx]["headline"] not in avoid_set:
                chosen_idx = self._vigil_deck.pop(i)
                break
        if chosen_idx is None:
            self._vigil_deck = list(range(len(FALLBACK_IDLE)))
            random.shuffle(self._vigil_deck)
            chosen_idx = self._vigil_deck.pop()
        picked = dict(FALLBACK_IDLE[chosen_idx])
        self.remember("Reto", picked["headline"])
        self._record_reply(f"{picked['headline']}: {picked['speech']}")
        return picked

    def generate_idle_segment(
        self,
        active_topic: str,
        kind: str = "",
        recent_headlines: Optional[List[str]] = None,
        use_ai: bool = True,
    ) -> Dict[str, Any]:
        avoid = (recent_headlines or [])[-30:]
        if not use_ai:
            return self._pick_vigil_segment(avoid)

        # Weighted ~67% captivating science facts / cosmic secrets / mysteries + ~33% interactive A/B trivias/dilemmas
        target_kind = kind or random.choice(["secret", "secret", "science_fact", "mystery", "trivia", "dilemma"])
        domain = self._pick_domain(active_topic)
        seed = self._next_subtopic_seed()
        is_quiz = target_kind in ("trivia", "dilemma", "challenge")
        opt_rule = (
            '"options": ["A) Opción corta (máx 4 palabras)", "B) Opción corta (máx 4 palabras)"], '
            if is_quiz else
            '"options": [], '
        )
        prompt = (
            f"Genera 1 intervención fascinante tipo '{target_kind}' para un LIVE interactivo.\n"
            f"Dominio: {domain}.\n"
            f"Tema específico OBLIGATORIO para este turno: {seed}.\n"
            f"Titulares recientes a NO repetir jamás: {avoid[-16:]}.\n"
            f"{self._anti_repeat_block()}"
            f"{self._memory_block()}"
            "Devuelve SOLO JSON válido con esta estructura exacta:\n"
            '{"type": "' + target_kind + '", "headline": "TITULAR DE 2 A 4 PALABRAS", '
            '"speech": "2 o 3 oraciones directas con un hecho REAL, sorprendente y concreto estilo documental de Netflix, cerrando con una pregunta inteligente (máx 44 palabras, cero poesía vacía, cero emojis ni asteriscos)", '
            + opt_rule +
            '"answer_keywords": ["a o palabra clave corta si es trivia"], '
            '"correct_answer": "revelación clara de 1 oración si hay respuesta correcta, o vacío"}'
        )
        raw = self._call_gemini(prompt, json_mode=True, temperature=0.88)
        if raw:
            try:
                clean = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
                data = json.loads(clean)
                if data.get("speech") and data.get("headline"):
                    data["speech"] = _clean_speech(str(data["speech"]))
                    data["headline"] = _trim_word_boundary(str(data["headline"]).upper(), 36)
                    data["options"] = [_trim_word_boundary(str(o), 56) for o in (data.get("options") or [])[:4]] if is_quiz else []
                    data["answer_keywords"] = [str(k).lower()[:24] for k in (data.get("answer_keywords") or [])[:4]]
                    data["correct_answer"] = _clean_speech(str(data.get("correct_answer") or ""))[:200]
                    data["type"] = target_kind
                    self.remember("Reto", data["headline"])
                    self._record_reply(f"{data['headline']}: {data['speech']}")
                    return data
            except Exception as exc:
                logger.debug("Parse JSON idle fallback: %s", exc)
        return self._pick_vigil_segment(avoid)


async def _edge_tts_to_file(text: str, out_path: Path, voice: str) -> None:
    import edge_tts
    comm = edge_tts.Communicate(text, voice=voice, rate="-10%", pitch="-14Hz")
    await asyncio.wait_for(comm.save(str(out_path)), timeout=45)


async def _probe_audio_duration(mp3_path: Path, fallback_text: str) -> float:
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(mp3_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=8)
        dur = float(out.decode("utf-8", errors="ignore").strip())
        if 0.5 <= dur <= 90.0:
            return round(dur, 2)
    except Exception:
        pass
    return round(max(4.0, min(32.0, len(fallback_text.split()) / 2.0 + 2.0)), 2)


async def synthesize_architect_voice(text: str, out_mp3: Path) -> Tuple[Path, float]:
    """Sintetiza la voz profunda monumental estilo Thanos (Edge-TTS + pitch/chest DSP FFmpeg)."""
    clean = _clean_speech(text)
    if not clean:
        raise ValueError("Texto vacío para síntesis de voz.")
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    raw_mp3 = out_mp3.with_suffix(".raw.mp3")

    last_err: Optional[Exception] = None
    # Strictly Latin-American deep male voices (NEVER es-ES Spain accent); retry Jorge first!
    for idx, voice in enumerate(("es-MX-JorgeNeural", "es-MX-JorgeNeural", "es-CO-GonzaloNeural", "es-AR-TomasNeural", "es-CL-LorenzoNeural")):
        try:
            if idx == 1:
                await asyncio.sleep(0.5)
            await _edge_tts_to_file(clean, raw_mp3, voice)
            if raw_mp3.is_file() and raw_mp3.stat().st_size > 2000:
                last_err = None
                break
        except Exception as exc:
            last_err = exc
            logger.warning("Edge-TTS (%s) aviso: %s", voice, str(exc)[:90])
    if last_err or not raw_mp3.is_file():
        raise RuntimeError(f"Edge-TTS falló en todas las voces: {last_err}")

    af = (
        "aresample=44100,"
        "asetrate=44100*0.86,"
        "aresample=44100,"
        "atempo=1.13,"
        "highpass=f=45,"
        "equalizer=f=82:t=q:w=1.1:g=5.5,"
        "equalizer=f=180:t=q:w=1.2:g=2.5,"
        "equalizer=f=420:t=q:w=1.4:g=-2.5,"
        "equalizer=f=2900:t=q:w=1.2:g=3.5,"
        "acompressor=threshold=-18dB:ratio=3.5:attack=10:release=130,"
        "aecho=0.88:0.90:28|58:0.14|0.07,"
        "loudnorm=I=-14:TP=-1.5:LRA=6"
    )
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(raw_mp3),
        "-af", af,
        "-ar", "44100", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "160k",
        str(out_mp3),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await asyncio.wait_for(proc.communicate(), timeout=45)
    raw_mp3.unlink(missing_ok=True)
    if not out_mp3.is_file() or out_mp3.stat().st_size < 2000:
        raise RuntimeError(f"FFmpeg no generó el audio estilo Thanos: {out_mp3}")
    duration_sec = await _probe_audio_duration(out_mp3, clean)
    return out_mp3, duration_sec
