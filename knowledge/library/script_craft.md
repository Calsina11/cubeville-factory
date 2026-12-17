# Oficio de guion: cómo se escribe un guion de Cubeville (para el agente guionista)

Bernat, 15-dic-2026: "las ideas me molan, pero la ejecución del guion es pobre. Aprende de guionistas que sepan enganchar. Es la prioridad."
Los guiones buenos los escribe una sesión de Claude A MANO y se guardan en `state/scripts/<slug>.json`; el modelo automático (Gemini) queda de reserva.
Ejemplo de referencia completo: `state/scripts/tower_rope.json` (léelo entero antes de escribir).

## Reglas de oro (no negociables)
1. **61-85 segundos.** Desde el 15-dic la voz va SIN aire muerto (~4,1 palabras/s de media, como los hits; Bernat: "esa rapidez, dopamina"): **285-335 palabras**, 34-40 frases (estimación: 0,2 s por palabra + 0,26 s por frase; nunca menos de 270 ni más de 345). Menos de 61 s o más de 85 s NO se publica.
2. **Coherencia visual**: cada persona, objeto, número y estado que diga una frase se VE en su plano (reparto `cast`, `with`, `prop` + `prop_count`, `state`, `level`, `climb`). Si el motor no puede enseñarlo, cambia la frase o apunta en `quality_backlog.md` lo que falta.
3. Personajes y mundo propios; nada de marcas, famosos ni copiar historias ajenas: se copia la ESTRUCTURA, nunca la idea.

## BASE DE TRABAJO desde el 15-dic-2026: las dos skills que pasó Bernat
Bernat: "estas sí que funcionan; mejóralas, adáptalas y empecemos con esta base". Están en `knowledge/library/skills/`:
- `guiones-adictivos.SKILL.md` (Argo YTA; 750 Shorts de 22 canales sin cara): la diferencia entre 50.000 y 1,2 M de visitas en el mismo canal está en **cuándo se da la respuesta**.
- `roblox-in-this-town/` (laSenu, MIT; hits de 0,2-5,6 M de likes contra vídeos flojos del mismo nicho): `story.md`, `viral_patterns.md`, `directing.md`. Su parte de Roblox Studio NO se usa (nuestro motor es Blender y los personajes son propios); se usa historia, patrones medidos y puesta en escena.

### Método (orden obligatorio al escribir)
1. **Escribe al revés.** Primero la ÚLTIMA frase (la que deja con la boca abierta), luego la PRIMERA, luego el medio.
2. **Primera frase = regla imposible dicha como normal, que abre una pregunta.** Nunca un dato que se entiende y se olvida. Prueba: si suena a Wikipedia, se reescribe. En 1,5 s hay un personaje grande y legible con la regla visible encima (sin sonido se tiene que entender).
3. **Apunta 3-4 giros antes de escribir.** Si no salen, la historia no da para un minuto: otra idea. **Algo nuevo cada 10-15 s** (sube lo que está en juego, algo empeora, algo cambia de golpe) y, cuando parece que ya está, una última puerta.
4. **Prueba del cronómetro**: apunta en qué segundo se responde la pregunta del principio (0,3 s por palabra). Tiene que ser en el último tramo (>75 % del vídeo); si se responde antes, ya tiene que haber otra pregunta más gorda abierta. Se anota en el commit: "pregunta: … / se cierra en el s NN de MM".
5. **Estructura del género** (laSenu): regla → cómo funciona con UN ejemplo con número → caso pequeño y caso enorme → vida del pueblo → "and me / except me" → **una persona con nombre que vuelve** (con un objeto o manía) → problema → **intentos que fallan (tres)** → última oportunidad → gran momento → giro que da la vuelta al principio o revela qué significaban los detalles plantados.
6. **Planta 2-3 detalles al principio que vuelven al final** (un nombre, un objeto, una manía). Diálogo entre comillas hace escena. Nombres y números exactos, no palabras vagas.
7. **Pocos lugares, revisitados**: en los hits el 49-83 % de los cortes se queda en el mismo lugar (en los flojos, 18-33 %). Máximo 3-4 `set` por historia; se vuelve a ellos con lo que ha cambiado. Cada lugar con SU gente haciendo lo propio del lugar (no extras bailando a cámara).
8. **Héroe + 1-2 compañeros en pantalla casi siempre**; dos o más personas en el 25-60 % de los planos (`with`). No 15 caras nuevas.
9. **Caras**: expresión grande solo en los puntos de giro; si más de un tercio de los planos lleva `shock`/`scared`, se baja.
10. **Puesta en escena de cada frase** (`directing.md`): primero se ve exactamente lo que dice, luego se exagera eso mismo (más grande, más cantidad, reacción más rara); una idea fuerte por momento. Nunca añadir historia que el guion no tiene.
11. **Final que pide comentario**: pregunta que encaja con la regla, o "Part 2?" cuando el bucle lo permite (`first_comment`).
12. **Relectura como espectador** (checklist de 14 puntos, sección 7 de `guiones-adictivos`): pulgar encima, 12 años, sin sonido. Cada "no" se arregla antes de encolar.

### Lo que estas skills contradicen de lo que hacíamos (decidir con datos, no a ciegas)
- **Ritmo de voz** (HECHO 15-dic): los hits van a 3,5-4,7 palabras/s; íbamos a 3,3 porque un tercio de la narración era silencio entre frases. `audio.py` recorta cada frase al sonido (`CUBE_TIGHT`) y deja 0,14 s entre frases; los silencios dramáticos (`silence: true`) se mantienen.
- **Duración**: la mediana de los hits es ~100 s (56-180). La regla de Bernat es 61-85 s y manda; si los datos propios lo piden, proponérselo.
- **Mundo "de bloques pastel hecho a mano = se lee como juguete"** según sus mediciones; los hits parecen juegos reales de Roblox. Nuestra regla es diseño propio: compensar con lugares con vida, luz con ambiente (interiores cálidos, noche), texto en el mundo (carteles, relojes, pantallas) y saturación 0,45-0,75.
- **Héroe recurrente con un look de firma** igual en todos los vídeos (los hits lo tienen): el narrador debe ser SIEMPRE el mismo.
- El formato está inundado de vídeos de un clic desde nov-2026: gana la historia entera con final, no la lista de rarezas.

## La forma que funciona (medida en Shorts del género con 0,2-17 M de vistas; ver `reference_world_story.md`)
1. **Gancho = la regla en la primera frase**, con una imagen dentro. Sin saludo ni contexto.
2. **Cómo funciona**: "You see," + 3-6 ejemplos rapidísimos y concretos, en frases paralelas, cada uno más raro (aquí van los gags visuales).
3. **El narrador es la excepción / tiene la peor versión**: tres detalles pequeños, uno de ellos es la herramienta del final.
4. **Una pregunta abierta antes del segundo 25** (el "lore"): algo que no cuadra y nadie explica ("There are no stairs. There never were." / "every night, something taps on my wall"). El espectador tiene que preguntarse "¿qué va a hacer ahora?".
5. **El giro**: una decisión física del narrador en una frase corta ("So I climbed."). A partir de aquí, pasado.
6. **Escalada en 3 pasos** con obstáculo real (falla o casi) y planos distintos en cada paso.
7. **Recompensa**: lo que quería, enseñado con un número o un objeto (sushi con oro, 2.000 la hora).
8. **Segundo giro / reencuadre** en los últimos 10 s: lo que parecía la solución explica el misterio del punto 4 de una forma nueva, sin magia añadida.
9. **Última frase**: imagen o número de 4-10 palabras que devuelve al principio (callback) o cierra en bucle (la primera inquietud vuelve, ahora para él). Nunca moraleja.

## Frase a frase
- Mitad de las frases de 5-7 palabras; una cuarta parte de ≤4; como mucho una larga. Fragmentos permitidos ("One bonk.").
- Presente para el mundo, pasado desde el giro. Palabras que entiende un niño de 7 años. Números redondos y grandes, repetidos.
- Un silencio (`"silence": true`) justo antes o después de la frase más importante. `emph` = 1-2 palabras por frase.
- `delivery` distinto en casi cada frase (deadpan, whispering a secret, amused, flat and cold…): la voz actúa.
- `badge` solo cuando hay un número que se dice en voz alta, y el número del badge = el número dicho.
- Tono: deadpan con un punto de misterio o ternura. Los de más vistas mezclan humor y un escalofrío suave; al final nadie sale herido de verdad (golpes de dibujos: "bonk").

## Formato y comprobación (obligatorio antes de encolar)
- JSON con las mismas claves que `tower_rope.json` (`exact: true`, `cast` con `floor`/`state` si aplica, `lines[].shots[]`). Vocabulario válido: listas `SETS, ACTIONS, EXPRS, CAMS, MOVES, PROPS, FX` de `pipeline/story.py`.
- Variedad de planos: no tres cámaras iguales seguidas; alterna closeup/medium/low/wide/profile/high/dutch y moves.
- Comprobar: `python - <<'PY'` → `story.sanitize(json.load(...))` sin errores, contar palabras (285-335), y previsualizar TODOS los planos: `python /…/mkplan` no existe en el repo; usa `pipeline/plan.py plan_shots` con una línea de tiempo falsa (0,3 s/palabra) y `engine/director.py plano.json out --still --preview --audit` → 0 intersecciones y mirar una hoja de contactos con Read: ¿se entiende la historia SIN sonido?
- **Narrador igual en todos los planos** (16-dic): pon en el guion `"narrator_look": {skin, shirt, pants, hat, hat_style, hair, pattern: null, logo: false}` y copia shirt/pants/hat/hat_style/hair en `cast.narrator.look`; con `look: {}` sale liso como héroe y estampado como acompañante. Look de firma actual: `#FF8C3A` / `#3A3A48` / gorro `beanie` `#3A6FE8` / pelo `#2B1B12` / piel `#C98B5A`.
- **Trampas vistas al previsualizar** (16-dic): `sign` solo se lee con `talk`/`cheer`; `crown` no se ve con chistera; no hay puertas, escaleras, fuego ni calcetines: no bases un motivo en ellos; "bandages/soaked/muddy…" + primera persona cambia el aspecto del narrador; `with` se pierde si el héroe hace `walk/run/sneak/sleep/fall`; `sanitize` añade `give/highfive/sidehug` según el texto ("gave", "best friend"): comprueba quién lleva el objeto. Dependencias del previo: `pip install bpy==5.3.1 cairocffi`.
- **Personajes anónimos** (17-dic): `hero.who: null` NO es "un vecino cualquiera": el motor pone al narrador. Si la frase habla de "one of us" o "somebody", crea un reparto propio (`towny`, `bare`…) con su look. Y `sanitize` solo deja 2 planos por frase.
- **Prueba del cronómetro con la medida real**: 0,243 s por palabra (además de la de 0,3 s del encargo); el % es el mismo.
- Encolar: añadir al principio de `state/requests.json` → `{"theme": "...", "structure": "...", "script": "<slug>.json", "source": "guionista", "added": "<fecha>"}`.
