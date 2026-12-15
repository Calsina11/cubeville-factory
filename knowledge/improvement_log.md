# Registro de mejoras

## 2026-12-13
- Versión 1 de la fábrica: motor 3D (8 escenarios, 23 animaciones, 9 caras, 12 props), Gemini, Kokoro, montaje, Telegram, Upload-Post.
- Primer vídeo aprobado: "In this town, everybody sprints while eating 🍔", programado en YouTube para 2026-12-13 14:30 NY.

## 2026-12-13 (tarde)
- Planos más abiertos (closeup/medium/full más lejos), personajes del público colocados sin atravesar objetos (detección de obstáculos), rutas de caminar/correr libres, motion blur, pupitre del protagonista solo cuando se sienta.
- Primer plano siempre cercano (gancho), franjas de publicación nuevas, temas de misterio.

## 2026-12-13 (noche)
- Gancho visual: titular fijo arriba durante todo el vídeo (Gemini genera "headline" de 2–6 palabras; 2ª línea en amarillo, entra con pop), como los vídeos de referencia.
- Etalonaje: +saturación, +contraste ligero y viñeta suave en el montaje → aspecto más profesional.
- Viralidad: hashtags en título y descripción, hashtags específicos por historia, primer comentario automático.
- Instagram Reels conectado (YouTube + Instagram en cada ✅); repost.py para publicar en Instagram vídeos ya aprobados.
- 10 vídeos/día en 2 tandas (06:17 y 14:17 Madrid). Upload-Post Basic contratado por Bernat.

## 2026-12-13 · Voz
- Producción pasa de Kokoro a Gemini TTS (voz Fenrir, elegida por Bernat), 1 llamada por historia, velocidad 1.10, acotaciones por frase en notas de dirección separadas. Subtítulos alineados con faster-whisper (difflib). Si Gemini falla → Kokoro automáticamente.

## 2026-12-13 (sesión intensiva: motor 3D v2)
Reescritura del motor (`engine/`) para que los vídeos se vean más profesionales y fluidos. Todo probado con renders locales, con la auditoría de colisiones y con un vídeo completo en `ci-test` antes de pasar a `main`.

**Animación**
- Sistema nuevo: cada acción es una función de pose y `actions.animate()` la hornea en cada fotograma añadiendo respiración, balanceo, arrastre de cabeza/brazos, squash & stretch y mirada que sigue a la cámara (héroe) o al héroe (público) con retardo.
- Easing con anticipación y rebote en gestos y sustos; caminar con peso (zancada ajustada a la velocidad, pies planos gracias a un tobillo, cadera que baja en el apoyo); saltos con agachada y aterrizaje; al agacharse las piernas se abren en vez de hundirse en el suelo.
- Parpadeos y boca: caras `_blink` y `_talk` que se intercambian; la boca del narrador se mueve con los tiempos reales de las palabras (`speech` desde `plan.py`) y la cabeza asiente levemente en cada palabra.
- Público vivo: variantes por acción (animar = saltar / aplaudir / puño arriba…), velocidad, amplitud, fase y retardo de reacción distintos, espejo, miradas de reojo a cámara, alturas distintas, gafas, bufandas y mochilas.
- 12 acciones nuevas (nod, no, think, cry, scared, bow, eat, drink, stomp, pushup, sneak, swim), `action2` para cambiar de acción a mitad de plano, 4 expresiones nuevas (smug, cry, scared, wink), 10 props nuevos, 6 efectos nuevos (rain, exclaim, question, sparkles, music, anger). El "!" aparece solo cuando el héroe se asusta.

**Escenarios**
- Los 8 sets rehechos con mucho más detalle y 7 sets nuevos: kitchen, supermarket, beach, snow (pueblo navideño), bus, pool, office. Todos con variantes día / atardecer / noche, y colores que cambian con `set_seed`.
- Cielos con degradado, nubes, sol, luna y estrellas; colinas y montañas; hojas, luciérnagas, pájaros, nieve; coches que cruzan la calle al fondo.
- Aula, autobús y oficina miran a cámara: se ven las caras del público sentado.

**Iluminación y look**
- Luz clave + relleno + contraluz en cada set, luces de ventana, materiales procedurales (tablones, baldosas, ladrillo, césped, arena, agua), metal real para trofeos y espejo.
- Render a 720×1280 y 30 fps (antes 540×960 a 24 fps) y bloom + etalonaje en el montaje.

**Cámara**
- Solver que prueba varios ángulos y elige uno con línea de visión limpia, dentro de la sala y lejos de cualquier objeto o personaje. Encuadre pensado para el titular (arriba) y los subtítulos (66–73 %).
- Travelling que sigue al personaje, grúa en los generales, plano de reacción del público, over-the-shoulder real, y gancho en el primer plano (punch-in rápido + rebote del personaje + whoosh).

**Cero intersecciones**
- Huellas reales medidas por acción (`footprints.json`), público con brazos que suben por delante, zonas de público que se rellenan solas, rutas de caminar/correr comprobadas en todo su barrido.
- `engine/stress_test.py`: auditoría geométrica (cajas orientadas 3D de cada pieza) sobre planos aleatorios. Últimas pasadas: 0 intersecciones.

**Coste de render**
- Local (2 núcleos, s/fotograma, mismo plano): classroom 6,6 → 7,2 · stage 5,0 → 6,8 · street 5,1 → 5,7 · bedroom noche 6,3 → 6,5 · gym 6,9 → 7,5 · park wide 3,0 → 4,6 (v1 540p → v2 720p).
- CI (runners de GitHub): historia de 76 s a 720p/24 fps = 30,5 · 30,6 · 44,7 min por trozo (v1: 40 min). Con 30 fps (run final 49166304130, 2.294 fotogramas): 38 · 51 · 59 · 55 min por trozo, sin errores (el reparto de runners rápidos/lentos de GitHub pesa más que el motor).
- Run de verificación de lo que quedó en `main` (49173941942, 2.298 fotogramas a 30 fps): 55 · 78 · 60 · 55 min por trozo, 0 errores. El de 78 min tocó un runner lento (8 s/fotograma). Si se quiere recortar un 20 %: `"fps": 24` en `config.json`, sin tocar nada más.
- La clave es Fast GI (ver `library/render_techniques.md`): paga el 78 % más de píxeles y los 30 fps. El arranque de cada plano baja de 8–26 s a 5–9 s.
- Render a 720×1280 y **30 fps** (`config.json` → `fps`): cadencia limpia en pantallas de 60 Hz.

**Pipeline**
- `story.py`: vocabulario nuevo (15 sets, 35 acciones, `action2`, `expr2`, fx y props nuevos), horas del día libres en interiores.
- `plan.py`: `start` (continuidad), `hook`, `speech`, `act_t`, `part`, ángulos extra más variados (plano de reacción del público).
- `director.py`: si un plano falla por una combinación imprevista se rueda una versión sencilla en vez de perderlo.

## 2026-12-14 (madrugada, ejecución programada)
- Música: antes TODOS los vídeos llevaban exactamente la misma pista (assemble usaba seed=0 y el mismo groove a 104 bpm) → riesgo de "contenido repetitivo/plantilla" en YouTube. Ahora 5 estilos (`upbeat`, `silly`, `tense`, `epic`, `chill`) con bpm, escala, batería, bajo (oom-pah en silly), timbre del lead (pluck, marimba, pizzicato, square, keys), pad y swing propios; progresión y motivo melódico repetido elegidos por semilla de la historia. Gemini elige `mood` por historia (story.py).
- Gancho sonoro: golpe grave + clic (`sfx_punch`) a 0,36 s, cuando aterriza el punch-in del primer plano (además del whoosh).
- Remate: la música se corta ~0,5 s antes de la última frase y vuelve después (silencio cómico), si esa línea no es ya un silencio.
- approve.yml: cron `7,27,47 * * * *` (cada 20 min, fuera de :00/:10) en vez de `*/10`, que no se ha disparado nunca (0 ejecuciones "schedule" a 13-dic 23:38 UTC).
- Prueba: ci-test 49180401804 OK (historia de 79 s, mood "epic", render 39-80 min por trozo por runners lentos; no afecta al cambio, que es solo de audio).


## 2026-12-14 (03:15 UTC, ejecución programada)
- **Transiciones whip-pan**: `plan.py` elige 1-3 cambios de frase por vídeo (nunca el gancho, silencios ni el remate); `camera.py` barre solo el punto de mira en ~4 fotogramas a cada lado del corte, mismo sentido → un único "swish"; `assemble.py` añade smear horizontal (hasta 9 % del ancho) y whoosh sincronizado. Coste de render 0, colisiones intactas (la cámara no se mueve). Prueba: ci-test 49193520802 OK (77 s), fotogramas revisados (piscina → parque con barrido limpio).
- **Guiones con 4 estructuras rotativas** (`story.py`: underdog 4, loop 3, misterio 2, tierna 1): evita "templated storylines" (política YouTube jul-2026), 'huss' deja de ser obligatorio (trend en fase Fading según Virlo), y la estructura "loop" cierra repitiendo la primera frase al revés. Se guarda `structure` en la historia. Prueba: ci-test 49193830278, paso write OK con Gemini (estructura loop, "nobody is allowed to care" → final "Now in this town, everybody is completely chalant.").
- Hemeroteca: 7 fichas; cola: "Copy the Monkey" y "Christmas came in November".
- Aprobaciones: 3 vídeos programados en la cola, 0 descartados. Cron: aún 0 ejecuciones "schedule".

## 2026-12-14 (03:40 UTC, ejecución programada)
- **Golpe de impacto en la palabra clave** (`assemble.py`: `impact_times`, `_impact_at`, `_impact`): en la primera palabra amarilla (emph) de cada frase, zoom rápido de 7,5 % en 2 fotogramas que decae en ~0,3 s + sacudida de 7 px (dos senos no múltiplos) + thump suave. Nunca en los primeros 0,8 s (ya está el punch-in del gancho), ni en silencios, ni encima de un whip-pan, y como mínimo 1,4 s entre golpes. Se hace en el montaje: coste de render 0. Fuentes: makeviral (hooks.md) + consenso de guías del formato (script_patterns.md, 14-dic).
- **Instagram**: caption propio con máx. 5 hashtags específicos (límite de Instagram desde 19-dic-2025; mandábamos hasta 14) + línea "send this to a friend…" (`share_line`, la escribe Gemini por historia; los envíos pesan más que los likes en Reels). YouTube no cambia.
- **Cron**: investigación (community #25067 + docs): el actor de un schedule es quien hizo el último push que tocó el cron o quien re-activó el workflow. Hecho: disable + enable de approve.yml y produce.yml vía API REST (03:41 UTC) para forzar el re-registro del schedule.
- Hemeroteca: 9 fichas; cola: "shadow does your chores", "town shrinks 1 cm every day".

## 2026-12-14 (05:40 UTC, ejecución programada)
- **Figurantes paseando al fondo** (rama `walkers`, commit 5e6e231): sets con `strolls` (playa: arena mojada y=18,9; parque: detrás de la fuente y=23/25,5) → `director.py` coloca 0-2 paseantes por plano (o `"walkers": N` en el plano), ruta recta reservada con `W.add_path` ANTES de colocar al público, velocidad 2,1-2,9 m/s y sentido aleatorios, 35 % miran a cámara al pasar; entran en la auditoría como un personaje más. Local: auditoría 0 intersecciones en playa y parque; `stress_test.py 60 7` → 0 intersecciones, 0 cámaras comprometidas, 0 fallos (playa 1 paseante en 2 de 4 planos, parque 1-2 en 4 de 4). Coste: un personaje más en 2 sets.
- **Guiones**: última frase = imagen física o número, nunca moraleja (rama `walkers`, f2a086c; solo texto del prompt).
- Prueba CI: ci-test 49221891073 (tema forzado playa/parque, solo en la rama ci-test) quedó EN COLA: la tanda produce 49219335094 ocupa los 20 trabajos simultáneos del plan gratuito (1 write + 20 render). No mergeado aún.
- Hemeroteca: 7 fichas; cola: "brr baskets". Aprobaciones: approve-now OK, nada nuevo (3 programados). Cron: sigue 0 ejecuciones "schedule"; la tanda de la mañana corre por workflow_dispatch.

## 2026-12-14 (07:37 UTC, ejecución programada — turno ocupado por la sesión "historias de niveles")
- Sin cambios de código (lock activo desde 07:15). Aprobaciones: approve-now y status-now lanzados (07:38). Tanda de la mañana 49219335094 OK (dispatch manual). Cron: `actions/runs?event=schedule` = 0; nueva pista: el último cambio de cron de produce.yml está atribuido a la cuenta ajena "bot" (email de commits automáticos) y el de approve.yml a "claude".
- Hemeroteca: 9 fichas (trends Virlo 13-dic, fase del formato, trends/sonidos de diciembre, YPP 10M/90 d para seguir cobrando, cron/actor, horas de publicación con 3 estudios, denoise OIDN, anticipación/squash, sketch + callback). Cola: "second job", "exit song 2026", "baby faces".

## 2026-12-14 · Autoaprobación permanente
- Bernat (chat 14/12 08:51): prioridad volumen, aceptar TODOS los vídeos hasta que diga lo contrario. state/autoapprove.json until 2099. Telegram sigue recibiendo cada vídeo (marcado "Autoaprobado"). Para desactivar: borrar ese archivo.


## 2026-12-14 (sesión: historias de niveles, petición de Bernat)
- Nuevo esqueleto de guion **"levels"** (power scaling) en la rotación de `story.py`, peso 5 de 15 (≈ 1 de cada 3 vídeos): "In this town, everybody has a <X> level", ranking de vecinos con números cada vez más exagerados (200X → 15.000 → 10 millones → el escáner explota), el narrador con nivel ridículo, subida, escaneo final y giro. 30 temas en `LEVEL_TOPICS` (espada, aura, rizz, guapura/looksmaxxing, mogging, XP, nonchalant, drip, suerte…).
- Campo nuevo por frase `badge` {label, value}: insignia de videojuego en pantalla (etiqueta morada + número dorado gigante) que **cuenta hacia arriba** en 0,55 s, aterriza con rebote y suena un **ding**. Se dibuja en los subtítulos (`captions.badge_events`), coste de render 0. Sirve en cualquier formato cuando se dice un número sobre alguien.
- Prompt: reglas "NEVER BORING" (cada frase añade algo nuevo, escalada, nunca dos frases tranquilas seguidas) y el número de la insignia debe ser el mismo que se dice.
- Peticiones de `state/requests.json` pueden fijar `"structure"`. Para pruebas: `STORY_STRUCTURE=levels` y `STORY_SKIP_REQUESTS=1`.
- Verificado: borrador local + ci-test 49235307411 (guion real de Gemini "kindness level", 63 s, 33–48 min por trozo, 0 errores).

## 2026-12-14 (sesión: formato absurdo, petición de Bernat)
- Esqueleto de guion **"absurd"** en la rotación (peso 5 de 19, igual que "levels"): regla ridícula contada con total seriedad, vecinos cada vez más desquiciados, caos en escalada, resolución tonta y una regla nueva aún más absurda como última frase. Usa insignias para los números exagerados.
- Criterio de Bernat apuntado al principio de `quality_backlog.md` (enganche, números exagerados, absurdo, nada aburrido).
- Verificado solo hasta guion + narración en ci-test 49254390057 (Gemini: "eye contact costs a holiday gift", 24 frases, 73,5 s); el render de ese run seguía en curso al cerrar.
- 2026-12-14 11:20 · Bernat: el primer guion "absurd" (regalos por mirar) era demasiado exagerado. Ajuste: una sola regla simple, chistes que se deducen de ella, frases de máx. 10 palabras, como mucho UN número enorme por historia; peso 5 → 3. Los números exagerados en cadena quedan solo para "levels", donde son el formato.
- 2026-12-14 11:25 · Bernat pide temas de dinero: 6 temas "money: …" añadidos a THEMES; la petición "cada vez que dicen tu nombre ganas 1 dólar" pasa a ser la primera de la cola con sus detalles (alcalde rico llamado "Okay", narrador con nombre raro, lo pone de moda al final).

## 2026-12-14 (09:40-11:00 UTC, ejecución programada)
- **Rama `walkers` mergeada** (paseantes en playa/parque + última frase física): revisado el vídeo del ci-test 49221891073 (83 s), sin atravesar nada.
- **Paseantes en la calle**, el set más usado (`sets.py`): farolas y semáforo al bordillo (y=13,75), árboles de la acera del fondo fuera de |x|<10, `strolls` y=16,2 delante de las tiendas. `director.py`: la velocidad del paseante se limita a lo que cabe en el tramo (y se descarta si saldría < 1,3 m/s). `stress_test.py` acepta `CV_STRESS_SETS=street` y cuenta paseantes. Auditoría: calle 24 planos → 0 intersecciones, 22 paseantes en 19 planos; 120 planos de todos los sets → 0 intersecciones, 0 cámaras comprometidas.
- **Golpe final del remate** (`assemble.py` `final_hit_time`): en la palabra clave de la última frase, zoom 13 % + sacudida 13 px que se apaga en 0,55 s, con boom y thump dentro del hueco de la música. Coste de render 0.
- Prueba: ci-test 49257534397 (tema forzado en la calle, "pet rock", estructura underdog, 71,5 s), trozos de 32-48 min, montaje OK; fotogramas revisados. Mergeado a main.
- Hemeroteca: 6 fichas (originalidad Shorts 1-oct-2026, "flattening" a 30 días, recopilaciones largas, aura battles, Blender 5.3 sin mejoras para CPU, variante terror). Cola: "aura battles" (levels).
- Aprobaciones: autoaprobación activa; 8 vídeos programados. Cron: 0 ejecuciones "schedule".

## 2026-12-14 (11:39-13:50 UTC, ejecución programada)
- **Miradas de lado (side-eye)**: texturas de cara nuevas `<expr>_lookl/_lookr` (combinables con `_talk`): los ojos de punto se desplazan y se estrechan un poco; en los ojos redondos (shock/scared) el blanco se queda y la pupila se va al borde. `actions.face_track(glance=p)` mete 1-2 vistazos de 0,35-0,9 s por plano, sin fotogramas intermedios (como recomiendan las guías de eye darts). Héroe: 0,45 con smug/neutral/angry/shock/scared, 0,2 con el resto, 0 si duerme o llora; público: 0,5 si no está ya girando la cabeza a cámara. Coste de render ≈ 0 (cambio de textura).
- Caras de miedo/susto: mirada fija, parpadeo cada 3-5 s.
- `first_comment`: pregunta "Which/What" con 2-3 opciones sacadas de la historia (nunca sí/no ni "comment below").
- **CI/producción**: el runner (Ubuntu 26.04) devolvió 403 en packages.microsoft.com y `apt-get update` salía con 100 → el trozo 3 del ci-test murió en 6 s. Arreglado en `.github/actions/setup/action.yml` (quita la lista de Microsoft, reintenta y no muere por un espejo roto). Cherry-pick directo a main porque también mataba trozos de las tandas.
- Commits automáticos con `github-actions[bot]` (antes "bot@users.noreply.github.com", que es una cuenta real ajena).
- Cron: sigue 0 ejecuciones "schedule".
- Cola: "letters to Santa are read out loud" (absurd). Hemeroteca: 5 fichas.
- Prueba: ci-test 49281761188 OK (tema "1 euro por cada vez que dicen tu nombre", underdog, 76,7 s; trozos 60-80 min por runners lentos; first_comment nuevo: "Who has the luckiest name in town: Bro, Like, or Mayor Okay? 👇"). Fotogramas revisados, caras sin errores. Mergeado a main. Tanda de la tarde lanzada por workflow_dispatch (49295638207) a las 13:19 UTC porque el cron sigue sin dispararse.

## 2026-12-14 (13:41-15:40 UTC, ejecución programada)
- **Props de historia** (`build.py` `prop`): 9 nuevos — rock (piedra-mascota con ojos saltones), cat, dog, cake (con vela encendida), letter (sobre con sello, cartas a Santa), box, candycane, basket, fish; piedra y mascotas a escala 1,25 para que se lean en el móvil; `PROP_PAD` para cesta/caja/mascotas. `story.py`: los ofrece y exige que el héroe SOSTENGA el objeto de la historia en cada plano donde se nombra, y prohíbe historias sobre objetos que el motor no tiene (en el ci-test de las 09:45 no aparecía ninguna piedra). Auditoría: 60 planos aleatorios con los props nuevos → 0 intersecciones. Coste de render ≈ 0.
- **Métricas reales por vídeo** (`pipeline/metrics.py`, paso nuevo en approve.yml, `continue-on-error`): Upload-Post `post-analytics/{request_id}` cada ≤3 h por vídeo durante 35 días → `knowledge/metrics.json` (vistas/likes/comentarios/alcance por plataforma + histórico). Primera lectura: YouTube 3-7 vistas por vídeo, Instagram 393-609 (ver our_results.md).
- `save_state.sh` ahora añade también las rutas que se le pasan (antes solo `state`).
- **CI**: el montaje del ci-test se colgó >20 min en `apt-get` (espejo sin responder). `setup/action.yml`: `timeout 240/600` + `Acquire::Retries=3`, timeouts http de 25 s. Run cancelado con force-cancel y relanzado solo el montaje (rerun-failed-jobs) → OK.
- Prueba: ci-test 49300478320 (tema forzado "pet rock", underdog, 26 frases, 71,1 s): la piedra se ve en casi todos los planos, cesta, pez, perro y gato en los ejemplos; fotogramas revisados, sin atravesar nada. Mergeado a main.
- Hemeroteca: 7 fichas. Cola: "lista de Navidad de cosas que ya tienes" (absurd). Cron: sigue 0 ejecuciones "schedule"; la tanda de la tarde (49295638207, dispatch) terminó renders y montajes a las ~15:30 UTC.

## 2026-12-14 (15:40-17:00 UTC, ejecución programada; desde 16:13 el lock es de la sesión "Fable", no lo he tocado)
- **Transición zoom-through** (`plan.py` zoom_out/zoom_in, `assemble.py` `_zoomblur`/`zoom_at`): en 1-2 cambios de frase por vídeo, punch-in 1→1,45 con desenfoque radial (8 muestras) en los últimos ~5 fotogramas del plano y aterrizaje suave en los ~7 primeros del siguiente, whoosh + golpe. Nunca junto a whip-pan (≥3 planos), gancho, silencio ni remate. Subtítulos nítidos (van encima). Coste de render 0. Verificado en ci-test 49325978445 (fotogramas 28,9-29,4 s: escenario de premios).
- **Variedad entre vídeos** (`story.py`): estructura planificada por tanda (`plan_structures`): sin repetir la del vídeo anterior ni consecutivas; levels/absurd hasta 2 por tanda, el resto 1 (reparto ≈ levels 26 %, absurd 23 %, loop/underdog 16 %, mystery 13 %, heartfelt 8 %). Tema de nivel sin repetir en 12 vídeos; el prompt prohíbe abrir en el set de los 3 últimos vídeos. `history.json` guarda structures/level_topics/openers. Motivo: desmonetización de canales de animación por "patrones de fábrica" (platform_rules.md).
- **Callback obligatorio** en el prompt (algo concreto en frases 2-5 que vuelve al final).
- **Gemini caído para guiones (16:00 UTC)**: el ci-test 49325978445 y el de la sesión Fable (49334716393) no generaron guion (todos los modelos fallaron; el último, gemini-2.5-flash, está retirado: 404) y usaron el ejemplo del trofeo. `story.py`: si fallan los flash, prueba los `flash-lite` disponibles (cuota propia), quita 2.5-flash, 429 pasa al siguiente modelo, y el log imprime el error de CADA modelo. Riesgo: si es cuota diaria, la tanda de las 05:17 UTC (21:17 hora del Pacífico) caería en el mismo día de cuota → por eso el respaldo lite.
- Producción: assemble (1) de la tanda de la tarde colgado 20 min en setup (commit viejo sin timeouts de apt) → force-cancel + rerun-failed-jobs → OK.
- NOTA para la sesión Fable: a las 16:48 UTC empujé main a ci-test (para comprobar Gemini); tu run 49334716393 sigue intacto.
- Hemeroteca: 6 fichas (desmonetización de canales de animación, YPP 2027 detalles, etiqueta IA de YouTube, Shorts con 0 vistas, transiciones saturadas, trends archivados + canales clon "In this town"). Cola: "bajitos trabajan para Santa" (absurd). Cron: sigue 0 ejecuciones "schedule".
- 16:55 UTC: ci-test 49339463176 (main con todo lo de hoy): Gemini vuelve a funcionar (gemini-3.6-flash, estructura "loop", "your shadow does your chores"); la lista de modelos ya incluye flash-lite. El 1er intento falló porque el modelo devolvió el JSON dentro de una lista → `story.py` ahora lo desenvuelve. Render de ese run en curso al cerrar: revisar el vídeo en la próxima ejecución.
## 2026-12-14 (15:55-18:30 UTC, sesión con Bernat: "que el plano enseñe lo que dice la frase")
Crítica de Bernat a los vídeos publicados: todos empiezan igual y en el mismo sitio; faltan personajes (ejemplo: "even the mayor sends his clanker to marry his wife" enseñaba solo al alcalde en un escenario sin sentido, sin mujer ni robot); "los mismos 4 encuadres con otros colores". La calidad de imagen NO hay que subirla; cortes/dopamina/movimiento gustan.
- **Reparto** (`story.py` `cast` + `hero.who` + `with`; `director.py` acompañantes): cada historia declara sus personajes recurrentes (id → tipo y aspecto fijo) y cada plano dice quién lo protagoniza y hasta 2 acompañantes. Tipos: person, kid (0,66), elder (0,93, gafas, pelo gris), **robot** (metal, cara-pantalla cian, antena, panel de LEDs: diseño propio). Sombreros nuevos: tophat, veil, chef. Los acompañantes entran con un "pop" escalonado (`actions.animate(appear=)`), miran a cámara o al héroe, y el narrador puede ser acompañante (`narrator: true`).
- **Planos de grupo** (`camera.plan(group=)`): encuadre calculado para que quepan todos (closeup→medium, frontal, sin travelling lateral); el público que queda entre la lente y el grupo se oculta (`hidden`).
- **Ciudad** (`sets.set_city`): plaza con fuente, ayuntamiento con reloj, avenida, río con puente, manzanas de casas a escala y torres. **Entrada aérea** (`move: "dive"`): la cámara arranca a ~84 m y 52 m de altura viendo toda la ciudad y aterriza en el héroe en ≤1,35 s. `plan.py` sortea la apertura: dive (50 %), punch-in clásico (33 %), héroe andando (17 %).
- **Casas a tamaño real**: las de calle, nieve y fondo pasan a escala 2,0-2,1 (antes el héroe era casi tan alto como la puerta... y el tejado) + torres detrás.
- **Cámaras nuevas**: profile (lateral), high (picado), dutch (inclinado); `plan.py` las mete en los ángulos extra y rompe 3 encuadres iguales seguidos. `high` bajo techo → full.
- Auditoría: 96 + 64 planos aleatorios con reparto, ciudad y cámaras nuevas → 0 intersecciones, 0 fallos (5-7 cámaras "comprometidas", todas grupos en interiores estrechos, revisadas: aceptables).
- Pruebas en GitHub: ci-test 49334716393 (entrada aérea a la ciudad, 37,5 s, trozos de 20-29 min) y 49339846075 (historia real de Gemini "dance level" con reparto: primo niño, agente, chef, alcalde con chistera, abuela; 57,3 s, trozos de 33-48 min, 0 errores). Coste de render dentro de lo habitual. Fotogramas revisados. Mergeado a main.
- **Ideas de Bernat en cola** (primeras): "la ciudad tiembla cada día a la misma hora → vive en un terrario con un gigante fuera" y "para ganarte el título hay que pescar un pez de 20 kilos". Soporte en el motor: fx `giant` (gigante de 22× mirando tras una pared de cristal; solo exteriores, fuerza cámara wide/low/full) y props `sardine`, `bigfish`, `shark` (se llevan sobre la cabeza, usar con cheer) y `rod`. Auditoría 96 planos → 0 intersecciones. Sin probar aún en un vídeo completo.
- Foto de perfil nueva del canal (render 1440 px del héroe saludando en la plaza, recorte 1080×1080) enviada a Bernat.

## 2026-12-14 (17:37-18:10 UTC, ejecución programada; lock de la sesión "Fable" activo desde 16:13 → solo hemeroteca + aprobaciones, sin tocar código ni CI)
- Aprobaciones: approve-now (49350471933) y status-now (49350479510) lanzados; approve escribió métricas (commit 8ed9008). Cola: 12 vídeos programados, autoaprobación activa.
- Cron: SIGUE 0 ejecuciones "schedule" (API: total_count 0; los 6 workflows en estado "active"). Caso idéntico en community #202602 (jul-2026) sin respuesta de GitHub: el único camino que queda es un ticket a GitHub Support desde la cuenta de Bernat. La tanda de las 05:17 UTC de mañana habrá que lanzarla por workflow_dispatch (ejecución de las 05:37 UTC).
- Métricas: YouTube 16 vistas en total, Instagram 1.957 (ver our_results.md).
- Hemeroteca: 8 fichas (duración óptima según OpusClip vs nuestro formato, plantilla "rasgo opuesto salva el día", guía townrule 13-dic, jerga glitch-walking/cortisol, datos de fiestas TikTok, reused content + voz IA, Shorts Series y miniaturas, cron sin disparar = ticket a Support) + 1 de resultados. Cola: "everybody glitch-walks", "matching pajamas".

## 2026-12-14 (19:37-21:50 UTC, ejecución programada)
- **Música "tin-tin-tin" (mood `whimsy`, petición de Bernat)**: `audio._music_whimsy` compone desde cero un tema de carrusel (sin copiar ninguna pista, royalty-free): glockenspiel con parciales inarmónicos (1; 2,76; 5,40; 8,93), bajo pizzicato oom-pah (tónica en 1, quinta en 3, acorde ligero en 2 y 4), woodblock, shaker, flauta que responde en los huecos, frases A A' B A transportadas por la progresión, capa nueva cada 4 compases, "tin" de anacrusa al cambiar de frase; 96-112 BPM, tonalidad y motivo distintos por semilla. Gemini puede elegirlo (prompt: "signature tune, funny/cozy/absurd") y, si no hay mood, sale en 2 de cada 7. Silencios y corte antes del remate funcionan igual. Fuentes: render_techniques.md (NPR, Splice). Coste de render 0.
- **Métricas de retención** (`metrics.py`): guarda `average_view_percentage`/`average_view_duration_seconds` de YouTube (variante `/cached` de Upload-Post) y `reels_skip_rate` de Instagram; `notify.py` guarda `structure` y `mood` en cada item de la cola para comparar vistas por estructura y música. Probado con respuestas simuladas.
- Prueba: ci-test 49376219087 (mood forzado `whimsy`; historia de Gemini = idea de Bernat del terrario: "the ground shakes every day", mystery, 47,4 s; el gigante se ve tras el ayuntamiento). Trozos 26-43 min. Espectrograma: campanas audibles bajo la voz y silencios donde tocan. Mergeado a main.
- OJO Gemini: el guion lo hizo `gemini-flash-lite-latest` (los flash fallaron antes): el respaldo lite salva la tanda, pero revisar calidad de guiones de la tanda de las 05:17.
- Métricas 19:40 UTC: los 4 vídeos de hoy tienen 0-3 vistas en YouTube y 84-148 en Instagram (our_results.md).
- Hemeroteca: 10 fichas (música tin-tin: NPR/MacLeod, licencia incompetech, receta dramedy de Splice; composición 9:16 en profundidad; blocking vertical; Kokoro Apache-2.0; Upload-Post miniatura/portada y analíticas de retención; datos de fiestas TikTok) + 1 de resultados. Cola: "pink Christmas" (absurd).
- Aprobaciones: approve-now 49375335960 y status-now 49375343202 OK; 12 vídeos programados. Cron: SIGUE 0 ejecuciones "schedule".

## 2026-12-14 (20:55-22:30 UTC, sesión con Bernat: aprender de dos tutoriales y su skill)
- Vistos por el navegador del ordenador de Bernat (transcripción por subtítulos + fotogramas): xYR6AItHfFI y OtbLL6OBNE4; leído entero el zip `blocky-3d-story-video`. Resumen y decisiones en `knowledge/library/reference_world_story.md`.
- `story.py`: estructura nueva **world** (12 partes, peso 4) y bloque RHYTHM en el prompt (longitud de frases, paralelismos, plantar y recoger).
- `assemble.py`: `world_sounds()` con 10 sonidos CC0 reales en `assets/sfx/` (lluvia, multitud, pop, splash, trueno). No se puede oír la mezcla desde la sesión: pedir a Bernat que escuche.
- Prueba ci-test 49391594084 (estructura world, historia "Do Not Untie It", 71,4 s, 45 planos): guion sigue las 12 partes; reparto y props visibles. **Coste: trozos de 34, 54, 70 y 72 min** (21 planos en `bedroom` de noche a ~7,8 s/fotograma). Por eso `world` entra con peso 2. PENDIENTE (backlog): abaratar bedroom de noche.
- `longform/`: vídeo horizontal "How to Make Viral 3D Roblox-Style Shorts Using Claude" (guion `ep01.json`, motor de diapositivas `make.py`, workflow `longform.yml` → push a `long-test`). Borrador de 5:18 con voz Kokoro. **La voz Gemini TTS dio 429 de forma continua (cuota)**: no lanzar más pruebas de voz hasta que se recupere; el vídeo final se regenera con la voz buena. No publicado: falta el repo de la guía (lo crea Bernat) y su visto bueno al audio.
## 2026-12-14 (21:37-22:45 UTC, ejecución programada; lock de la sesión "Fable" activo desde 21:00 → solo hemeroteca + aprobaciones, sin tocar código ni CI)
- **CRON: ¡primera ejecución "schedule"!** approve.yml corrió por cron a las 20:04:44 UTC del 14-dic (success, rama main), la primera de la historia del repo (runs.json de status-now 49399534280: 1 de 40). Vigilar que siga (debería aparecer cada hora/franja programada); si vuelve a desaparecer, el ticket a Support sigue siendo la vía.
- Aprobaciones: approve-now y status-now lanzados a las 21:39 UTC; approve escribió métricas (commit 0169009).
- Métricas: primeras tasas de salto de Reels: 29,8-31,8 % en 3 vídeos y 40,8 % en "nobody ever reacts to anything" (ver our_results.md).
- Hemeroteca: 7 fichas (voz ≤0,5 s y subtítulo desde el fotograma 0; gancho en 2-2,5 s + micro-avance + "visual reveal"; 7 tiempos de Fableclip con "Plan one/two"; virales GTA 6 13,9M y "everything almost happens" 8,0M; TikTok y etiquetas IA/spam; cámara en mano con Noise; tasas de salto propias). Cola: "everything almost happens" (absurd).

## 2026-12-15 (23:39-01:05 UTC, ejecución programada)
- **Escenarios en espejo** (`sets.mirror_set`, `wants_mirror`): en 12 sets (interiores menos bus, calle, parque, playa, nieve, piscina) la mitad de las semillas construye el set reflejado izquierda↔derecha: geometría reflejada (caras invertidas para mantener normales), luces y objetos sueltos por S·M·S, y todas las anclas (héroe, zonas, carriles, paseos, asientos y su orientación, cama con giro de cabeza, límites de cámara). La cámara del que duerme se coloca del lado correcto. Objetivo: que el mismo set no parezca el mismo sitio en todas las historias (crítica de Bernat del 14-dic). Coste de render 0. Auditoría: 96 planos en esos 12 sets → 0 intersecciones, 2 cámaras comprometidas (habituales). Fotogramas comparados normal/espejo en dormitorio (dormir, estudiar), cocina y calle.
- **Puerta de cron** en produce.yml (job `gate` + `.github/scripts/cron_gate.py`): salta crons >3 h tarde o duplicados de una tanda ya lanzada. Motivo: el cron de las 13:17 UTC se disparó a las 22:47 UTC (run 49412457714) y produjo 5 vídeos duplicados de noche ocupando los 20 runners. Probado con los runs reales (casos 22:47 → SKIP; dispatch 05:37 + cron después → SKIP; 05:40 sin tanda → GO) y actionlint.
- **Logs de render** con CPU del runner y s/fotograma por trozo. Diagnóstico: el "dormitorio de noche caro" era la máquina (3,7 vs 7,5 s/f con los mismos sets en el ci-test 49391594084).
- Prueba: ci-test 49423531663 (levels "my drip level is broken", 35,8 s, guion de gemini-flash-lite): trozos de 24-26 min, fotogramas revisados (ciudad, calle, tienda, gimnasio, bus), sin errores. Mergeado a main.
- Cron: approve corrió por "schedule" 1 vez (20:04 UTC) y produce 1 vez (22:47, 9,5 h tarde). El cron funciona pero con retrasos enormes: mantener el respaldo de esta tarea (approve-now cada 2 h, dispatch de produce si falta la tanda).
- Aprobaciones: approve-now 49421593559 y status-now 49421593441 OK.
- Hemeroteca: 8 fichas (coste por runner vs set; light tree y emisivos; cronología YouTube oct-dic 2026; Instagram Features 90 min + 8 Reels enlazados; enlaces en Reels con Edits; frescura de 30 días en Shorts; top 50 semanal: 43/50 de Shorts; trends de diciembre de mean.ceo). Cola: "the zombie outbreak is on a schedule".

## 2026-12-15 (01:38-02:45 UTC, ejecución programada)
- **Cuadro negro en la entrada aérea** (`sets.set_city`): en el fotograma 0 de la "dive" (ci-test 49423531663) el cruce de la avenida con la calle y=-52 salía NEGRO. Causa: dos cajas de carretera con la cara superior a la misma altura (Cycles ≥3.1 pinta negro lo coplanar solapado, "trade-off documentado", render_techniques.md). Arreglo: las calles que se cruzan van 3 y 6 mm más altas. Reproducido y verificado en local (director --still) y en el vídeo del ci-test.
- **Subtítulo desde el fotograma 0** (`captions.py`): la primera palabra salía a 0,19 s (silencio inicial de Kokoro); ahora se ve desde 0,0 s (gancho legible en mudo).
- **Regla visible en el plano 1** (prompt de `story.py`): la regla tiene que verse en el set/acción/props del primer plano; preferir reglas de algo que la gente HACE o TIENE frente a ausencias. Motivo: tasas de salto de Reels del 14-dic (19-25 % en reglas visibles, 36-41 % en "nadie reacciona"/"Navidad en noviembre").
- **Secuelas "Part N"** (`story.py` `find_episode`/`sequel_brief`, `notify.py`, `plan.py`): una petición en `state/requests.json` con `"sequel_of": "<story_id | run_id-idx | trozo del título>"` genera la continuación con la misma regla, los mismos ids de reparto con su aspecto fijo, la misma ropa del narrador y "(Part 2)" en el título. La cola guarda ahora `rule`, `cast`, `narrator_look` y `part` de cada vídeo. Probado en local con un generador simulado (no gasta Gemini); los vídeos anteriores no tienen `cast` guardado (sí regla por el título): secuela posible solo de los nuevos a partir de hoy.
- Prueba: ci-test 49440524294 (underdog "everybody has two jobs", 29,6 s, guion de gemini-flash-lite-latest): trozos de 17-31 min; fotogramas revisados (ciudad sin cuadro negro, "IN" en el fotograma 0, cocina, escenario, dormitorio, oficina). Mergeado a main.
- OJO: flash-lite escribió solo 12 frases/76 palabras (30 s) aunque el prompt pide 24-30: los flash siguen fallando de madrugada (cuota).
- Hemeroteca: 7 fichas (negro coplanar en Cycles, originalidad Shorts de Mark Studios, trends trendhaus de diciembre, recopilaciones previas al boom, canal competidor "What If" con elección en comentarios, series con mismo reparto de oVideo, tendencias Shorts mean.ceo/Anijam) + 1 de resultados (tasas de salto). Cola: "every pet ignores its owner".
- Aprobaciones: approve-now 49440035406 y status-now 49440041213 OK. Cron: sigue habiendo solo 2 ejecuciones "schedule" en total (approve 20:04 y produce 22:47 del 14-dic); ninguna nueva desde entonces. Respaldo: esta tarea.

## 2026-12-15 (03:39-05:30 UTC, ejecución programada)
- **Guion demasiado corto → 2º intento** (`story.py`, `MIN_LINES = 18`): si el modelo escribe menos de 18 frases, se pide otro borrador con una orden de longitud explícita ("a previous draft had only N lines… write 24-30") y se queda el más largo; si el 2º intento falla, se usa el corto (la tanda nunca se pierde). Probado en real: en el ci-test 49457045712 `gemini-flash-lite-latest` escribió 13 frases → el reintento salió de `gemini-3.5-flash` con 27 frases (81 s).
- **Entrada aérea que no tapa la regla** (`plan.py`, `DIVE_SETS`): si la frase 1 pasa en un set que no es ciudad/calle/parque (oficina, cocina…), la "dive" ya no convierte toda la frase 1 a la plaza: o la dive ocupa solo el primer plano y el resto de la frase vuelve a su set, o (frase de un solo plano ≥2 s) se parte en dive de ≤1,6 s + corte al set de la regla; si no cabe, apertura punch. Probado con planes simulados (4 casos: frames y boca cuadran). En el ci-test real la frase 1 tenía acompañante (robot-nevera) → apertura punch en la cocina, regla visible en el plano 1 (fotogramas revisados: cocina, nevera-robot, badge, subtítulo desde 0).
- Render del ci-test: 81 s de vídeo, trozos de 36-73 min (3,3-6,0 s/fotograma según runner). Mergeado a main.
- Hemeroteca: 6 fichas (cuota Gemini por proyecto con reinicio a las 08:00 UTC → explica los fallos de flash en la tanda de las 05:17; etiqueta IA de Instagram 2-dic y content protection; trend del jersey "in this town… except me" archivado; trends de Shorts de diciembre "pay full price"; top trends 2026 de BuzzFeed para el vídeo de fin de año; checklist de ciclo de andar). Cola: "nobody ever pays full price".
- Cron: sigue habiendo solo 2 ejecuciones "schedule" en total; produce de las 05:17 no se disparó → lanzado por workflow_dispatch a las 05:20 UTC (run 49470195295).

## 2026-12-15 (05:39-07:05 UTC, ejecución programada)
- **Interacción entre personajes** (backlog nº 4): campo de plano `interact: "highfive" | "shake"` con el primer personaje de `with`. `director.py` gira a la pareja 3/4 hacia cámara (±(π/2−0,5) rad, manos "upstage"), calcula la mano activa a alcance máximo por cinemática directa (`actions.hand_local`/`contact_hand`, mismo rig que `animate`) y coloca al compañero para que las manos coincidan (choque palma con palma a 0,76 m entre centros; apretón lado a lado 0,3/0,8 m); si no cabe, prueba 7 desplazamientos de la pareja y si no, plano normal (nota "no room"). Poses nuevas `a_highfive` (anticipación, alcance sin rebote, ambos se inclinan y SOSTIENEN el contacto ~5 fotogramas, bajada rápida y bote de alegría) y `a_shake` (3 sacudidas sincronizadas). Miran a medio camino compañero↔cámara y a cámara tras el contacto; sin pop-in del compañero; cámaras perfil/dutch/closeup → full/medium. `story.py`: prompt con `interact` (1-3 por historia) + alias (high-five, handshake) + choque automático en la mitad de las frases de celebración a dos. `footprints.json` con las dos poses. Coste de render 0.
- Auditoría: 3 stress-test con interacciones forzadas (96+64+48 planos): las 8 colisiones del apretón (mano del compañero contra el antebrazo del héroe) corregidas desplazando 0,3 m; después 0 intersecciones en las parejas. Quedan 2 preexistentes (street+fall+tráfico, cámara wide de ciudad en una farola) anotadas en el backlog.
- Prueba: ci-test 49475186064 (tema de prueba "every deal must be sealed with a handshake", 47,4 s, 6 planos con apretón en tienda, calle y ciudad): trozos de 21-39 min (3,5 s/f), 0 errores; fotogramas revisados: manos unidas, caras visibles. Mergeado a main (rama `interact`; el tema de prueba NO va a main).
- Hemeroteca: 10 fichas (contacto/hold/twinning en animación de dos personajes; miniaturas dinámicas de YouTube 10-dic; Instagram etiquetas IA y "Captured by Camera"; música IA en YouTube; picos de Navidad 27-28 y 31-dic; Navidad empieza en el móvil a las 7-9 h; engagement y duración por red; Wrapped "Audio Twin"; "Year in Search" n.º 1 de virlo; caída de HUSS HERO). Cola: "music twin" y "top search of the year".
- Aprobaciones: approve-now 49472771396 y status-now 49472775120 OK; 17 vídeos programados. Cron: siguen 2 ejecuciones "schedule" en total; la tanda de las 05:17 UTC se lanzó por dispatch (49470195295, en curso a las 07:00).

## 2026-12-15 (07:39-09:00 UTC, ejecución programada)
- **Entregar un objeto** (backlog nº 4, `interact: "give"`): el héroe pasa su prop (pizza, regalo, dinero, carta, tarta… o "gift" si lleva un prop de cabeza/grande) al primer personaje de `with`. Poses NUEVAS y distintas (rompe el espejo/twinning): `a_give` ofrece con el objeto sobre la palma, suelta en cuanto hay contacto y enseña las palmas; `a_take` alarga la mano un poco más tarde, agarra, se lo lleva al pecho con los dos brazos y bota de alegría. `director.hand_over`: dos copias del prop (mano activa de cada uno, respetando el espejo), visibilidad con clave en CONTACT_T+0,06 s y la copia del receptor arranca en la matriz mundial exacta de la del dador y se desliza a su mano en 4 fotogramas (sin saltos). Si el plano empieza después de la entrega (otro ángulo) ya la tiene el receptor. `build.prop(..., side)` acepta mano izquierda. `story.py`: prompt con "give" + alias (hand over, gift, pass) + `give` automático si la frase dice que algo cambia de manos (gives/hands over/paid/delivers…, sin negaciones) y el héroe lleva un prop de mano. Huellas give/take medidas en `footprints.json`. Coste de render 0.
- Auditoría: 3 planos sueltos (calle/regalo, cocina/pizza, plaza/tarta) 0 intersecciones; stress-test 48 planos con 90 % interacciones: la entrega de un balón grande atravesaba el brazo del dador → suelta antes y deslizamiento de 4 fotogramas → 0 intersecciones en las entregas (queda 1 preexistente ajena: jump con café).
- Prueba: ci-test 49490716288 (tema de prueba "every morning you must give a gift…", 52,8 s, guion de gemini-flash-lite con reintento por corto): trozos de 26-51 min (4,0-7,5 s/f según CPU), 0 errores; fotogramas de la entrega en el escenario revisados (la pizza pasa del narrador a Bob y Bob la sostiene en el contraplano). Mergeado a main (rama `give`; el tema de prueba NO va a main).
- Hemeroteca: 5 fichas (palabra del año de Merriam-Webster "doomscrolling"; trends de virlo del 15-dic: Elf on the Shelf, órbita a cámara lenta tipo Avril, "Panem forever"; sonidos y hashtags de la semana; Instagram nov-dic: aviso de IA antes de publicar, protección de Reels robados; técnica de entrega de objetos) + 1 de resultados (tasas de salto 07:40, YouTube a 0 en los vídeos del 14-dic). Cola: "every Elf on the Shelf really moves… except mine".
- Aprobaciones: approve-now 49489972251 y status-now 49489975978 OK (commit de métricas 3bf5196). Cron: siguen 2 ejecuciones "schedule" en total; respaldo = esta tarea.
