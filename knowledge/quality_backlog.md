# Backlog de calidad (prioridad de arriba abajo)

**Criterio de Bernat (2026-12-14, tras ver el motor v2 y el formato de niveles): "me encantan, seguir así".** Dirección para TODA mejora futura (guiones, marketing, montaje):
- Guiones con mucho enganche; números exagerados y escalada (formato `levels`); historias tan absurdas que por absurdas son buenas (formato `absurd`). OJO (Bernat, 14-dic): absurdo sí, pero no exagerado sin sentido: una regla simple y consecuencias con lógica; no amontonar millones fuera de `levels`.
- Nada aburrido: cada frase debe dar una pequeña recompensa (número, reacción, chiste, sitio nuevo, sonido). Si una mejora no añade "dopamina", no es prioritaria.
- Mantener siempre la base "In this town…". Seguir mejorando también marketing (títulos, descripciones, hashtags, primer comentario).

Feedback de Bernat (2026-12-13, primer vídeo): "buen comienzo"; mejorar fluidez, entorno, planos más abiertos que muestren más cosas, personajes que atraviesan objetos.

## Hecho en la sesión intensiva del motor v2 (2026-12-13)
- [x] Colisiones: huellas medidas por acción (`engine/footprints.json`), colocación con SAT, rutas de caminar/correr libres, cámara fuera de muebles y paredes. Auditoría geométrica `engine/stress_test.py`: 0 intersecciones en 400+ planos aleatorios.
- [x] Planos con más contexto y cámara con solver (línea de visión limpia, dentro de la sala), travelling de seguimiento, grúa, plano de reacción del público, over-the-shoulder real.
- [x] Fluidez: animación por poses muestreada en cada fotograma, easing con anticipación y rebote, squash & stretch, transiciones entre acciones (`action2`), continuidad de fase entre cortes.
- [x] Entorno: los 8 sets rehechos con mucho más detalle + 7 sets nuevos (kitchen, supermarket, beach, snow, bus, pool, office); día/atardecer/noche en todos; nubes, estrellas, luna, colinas, hojas, luciérnagas, pájaros, nieve.
- [x] Animaciones nuevas (nod, no, think, cry, scared, bow, eat, drink, stomp, pushup, sneak, swim) y las 23 anteriores rehechas (caminar con peso y pies planos, saltos con agachada, reacciones con variantes).
- [x] Animación secundaria: respiración, balanceo, parpadeo, boca que se mueve con las palabras del narrador, cabeza que sigue a la cámara o al héroe, público desfasado y variado.
- [x] Gancho visual en el segundo 0: punch-in de cámara + personaje que entra con rebote (`hook` en el primer plano).
- [x] Iluminación clave + relleno + contraluz por plano, materiales procedurales, bloom en el montaje, render a 720p y 30 fps.
- [x] Whoosh en el segundo 0 bajo el punch-in; coches cruzando la calle al fondo (carril reservado en colisiones).

## Pendiente (prioridad de arriba abajo)
- [x] (17-dic 02h, rama `titleloop`) Bucle: el prompt de `loop` exige que el eco sea el ÚLTIMO elemento de `lines` y `story.loop_echo` (< 40 % de palabras comunes) pide 1 borrador más con "LOOP CHECK" y se queda con el mejor. ci-test 49953402151: eco en la última frase al primer intento.
- [x] (17-dic 02h) A/B de título `title_style`: Gemini escribe también `never_title` ("Never…", 2ª persona); 1 de cada 2 historias (paridad distinta de `tease`) sale con él en YouTube/Instagram; `title_style` en cola, métricas y `ab_72h`. SIGUIENTE: con ≥ 8 vídeos por brazo a 72 h, comparar medianas; si "never" gana, dejarlo en todos (GalloBloX 217k vs 21-34k).
- [x] (17-dic 02h, rama `strolls`) Paseantes de fondo también en `snow` (a los lados del árbol y frente a las casas) y `pool` (cubierta del fondo). Supermercado probado y descartado: el pasillo de las neveras (2 m) no cabe un paseante con margen. SIGUIENTE: cafe/hospital/clock; barca en la playa.
- [~] Smear horizontal: DESCARTADO por ahora (17-dic): las acciones de desplazamiento van a velocidad constante (`_path` lineal) y las demás apenas mueven `fwd`/`side` (≤ 1,6 m/s): no hay ráfagas que estirar (hemeroteca: el smear va solo en el fotograma más rápido, nunca en velocidad constante).
- [x] (17-dic 01h) Final en bucle (`outro` rise/back) cuando la última frase repite la primera; ci-test 49934805514. SIGUIENTE: (a) que el prompt de `loop` pida el eco en la ÚLTIMA frase (hoy Gemini lo puso en la penúltima y remató con otra cosa); (b) con `tease` el bucle cae en 0,42 s y no en 0 → medir `loop` como brazo en `ab_72h` y quitar `tease` donde haya `outro` si gana.
- [ ] (hemeroteca 17-dic, NROnimation) "Behind The Scenes" de 20-30 s de un vídeo que pase de ~1.000 vistas (set vacío `far`, preview sin texturas → render final): vídeo nuevo y barato.
- [ ] (hemeroteca 17-dic, Fanpage Karma) Caption/first_comment que empuje a ENVIAR ("send this to…"); y preguntar a Bernat si activa la traducción con IA de Meta al español en los Reels.
- [ ] (hemeroteca 16-dic 22h, Toptal/vidIQ) A/B de duración: 1 de cada 5 historias con guion corto (~130 palabras, ~35 s) frente a ~70 s; juzgar con `ab_72h` (añadir `duration` como brazo por tramos). Ahorra render.
- [ ] (hemeroteca 16-dic 22h, vidIQ) Hashtags: las descripciones llevan 10-13; probar 3 en YouTube. Y no estrenar los mejores el 24-25 ni el 31-dic/1-ene (festivos EE. UU.).
- [ ] CRON 16-dic 22h: el último approve por "schedule" fue a las 18:12 UTC (nada en 3,5 h; status-now 49911974171). Sigue de respaldo esta tarea + await-approval.
- [x] (16-dic 02:00) ci-test 49688301126 de `ci-hosp` OK (hospital, cruz, camas, cunas, bebé con ???, números en todos) → rama `hospital` mergeada a main.
- [x] (16-dic 03:20) ci-test 49697632042 de `toylook` OK (85,5 s, torre de facciones, trozos de 27-42 min) → mergeado a main. Tilt-shift visible y limpio en los wide de interior. Esa historia no llevaba números: la fuente nueva y la etiqueta baja en primeros planos solo están comprobadas en local (stills) → revisarlas en la primera tanda con `tag`.
- [x] `twins_worth.json`: alargado a 293 palabras / 40 frases (~71 s; la prueba de 242 palabras salió en 60,3 s), final nuevo (el número era NEGATIVO) y encolado (guionista, 16-dic 04 h).
- [x] Tags (16-dic, rama `toylook`): fuente Lilita One (el 1 ya no parece una I) y placa medida con los glifos; floaters (corazones, !, zzz…) a |x| ≥ 1,75 si el personaje lleva número; en closeup/low la placa es 0,72x y más baja (antes chocaba con el titular en 4 planos de la prueba del hospital) y con sombrero alto flota delante de la copa.
- [x] (16-dic 05h, rama `jobs`) Tags: `director.declutter_tags` descarta las placas de figurantes que en pantalla tocan otra más importante (héroe/acompañantes primero, luego de cerca a lejos; fotogramas 1/medio/último) o se salen del encuadre. Still parque wide: 8 placas amontonadas → 4 limpias. Falta verlo en una tanda real con `crowd_tags` (el ci-test salió con flash-lite y no usó números flotantes). Mejora posible: subir en Y en vez de descartar; placa de grupo "everyone else".
- [x] (16-dic 07h) Gancho flash-forward (0,42 s del clímax + rebobinado) en 1 de cada 2 vídeos, campo `tease` en métricas. SIGUIENTE: cuando haya ≥8 vídeos con y sin `tease`, comparar `reels_skip_rate` por franja horaria (la franja pesa ~10 puntos, our_results 16-dic); si gana, ponerlo en todos y probar 0,6 s.
- [x] (16-dic 10h, rama `spin`) Montaña: los ~170 rodillos giran de verdad (`fx.spinners`: una malla por color compartida, raíz con la orientación de la ladera + eje que gira en Z local, 2 keyframes por rodillo, ángulo por tiempo de historia → giro continuo entre cortes; filas alternas en sentido contrario como engranajes). Colisión intacta (`B.block` tag "peg"). SIGUIENTE: caída del héroe por la ladera con trayectoria plinko determinista y rodillo que reacciona al contacto (escala 1,25/0,85 + ELASTIC 12 fot., +90° BACK, puff de cubos; ver render_techniques.md 16-dic) — ojo: runner.py fuerza LINEAR en todas las curvas.
- [ ] (hemeroteca 16-dic) Gancho "grabación recuperada" (meme 2011 Jupiter Incident, vivo en dic): 1,5-2 s de pantalla negra + forma de onda + subtítulo de transcripción antes del primer plano, para mundos-estructura. A/B frente al flash-forward.
- [ ] (hemeroteca 16-dic) A/B de `youtube_title` con prohibición en 2ª persona ("Never land in bin 7") frente a "In this town…" (GalloBloX: 217k vs 21-34k en el mismo canal).
- [x] (16-dic 22:10) pinlead revisado (ci-test 49898138859, 77,6 s): placa "$3" desplazada con línea guía al gorro sin cruzar la cara; flash-forward abre con la cara del héroe. Mergeado (solo los 2 commits buenos).
- [ ] (16-dic 20:40) `asmr-render` llena las 20 plazas de trabajos de la cuenta → approve/ci esperan 40 min. Poner `max-parallel: 14` en su matriz (hablarlo con la sesión que lo lleva).
- [x] (16-dic 22h: `metrics.py` guarda `at72h` por vídeo y `ab_72h` con medianas por brazo tease/layout/structure) Leer resultados de cada vídeo a las 72 h en `our_results.md` (70 % de las vistas ya llegaron) en vez de a horas variables.
- [x] (16-dic 20:30) badgefix mergeado (ci-test 49882412889). Antes: **Revisar el ci-test de la rama `badgefix` lanzado a las 19:17 UTC** (sun_hand; badge "COINS A DAY" debe salir a la izquierda del arco JULY y el de FEBRUARY apartarse). Si sale bien, merge a main. Ojo: no empujar otro ci-test antes de ~20:15 UTC o se mezclan resultados.
- [x] (16-dic 19h) Placas 3D vs carteles (`cv_sign`, `declutter_tags`) y smear vertical en saltos: mergeados (ci-test 49865587774).
- [x] (16-dic 17h) Revisión a 1/4 de tamaño hecha con el ci-test sun_hand: texto legible; héroe fundido con el fondo de noche → luz de contorno del reparto (`char_rim`, light linking) mergeada. Queda: placas de número que tapan carteles del set (JULY detrás de 'COINS A DAY') y cartel del set detrás del titular (FEBRUARY).
- [x] (16-dic 18h, rama `tagsign`) Placas 3D de número vs carteles con letras: `sets._sign_text` marca `cv_sign`; `director.declutter_tags` proyecta los carteles y descarta placas de figurantes encima y desplaza las del héroe/acompañantes a un lado o arriba (`info.tags_shifted`). PENDIENTE: el caso visto ('COINS A DAY') era el BADGE 2D de `captions.badge_events` (centro, BADGE_Y=505), no una placa 3D: pasar los rectángulos de carteles por plano (director → runner → assemble) y mover el badge a la mitad libre. Y la placa desplazada se aleja de la cabeza: inclinar el pin hacia el dueño.
- [x] (hecho 16-dic 19h, vertical) Smear barato en `actions.py`: estirar la raíz ×1,25 en la dirección del movimiento en los 1-2 fotogramas más rápidos de saltos, caídas, `spin` y entradas con rebote (render_techniques.md, Sprite Fright/SMEAR). Coste 0.
- [ ] (hemeroteca 16-dic 16h) Rúbrica del guionista: '¿el giro final sale de la regla de la frase 1?' (victoria al nivel de la regla, script_patterns.md). Y último plano con cámara/set del primero para el bucle (CapCut; no forzar si el remate pide otro plano).
- [ ] Tilt-shift: si gusta, probarlo también en `crowd` y en la entrada aérea de la torre; variante más marcada para el primer plano del vídeo (gancho "maqueta").
0. [~] PANTALLA PARTIDA (Bernat, 15-dic): hecho encuadre 9:8 (SPLIT_ZOOM) y marcador de monedas. Pendiente: comparar tasa de salto split vs línea base (our_results.md, 25-42 %); más escenarios del juego (playa, nieve, noche) y obstáculos/power-ups variados; que el gancho del segundo 0 use también la mitad de abajo (p. ej. el corredor salta en el primer corte); revisar que el titular (78 px) no tape sombreros altos en planos `full`.
1. [ ] Guiones (14-dic: 4 estructuras rotativas underdog/loop/misterio/tierna, 'huss' opcional; vigilar en Telegram cuáles aprueba Bernat): más gracia, giros mejores; estudiar los vídeos virales del formato. Usar más los sets, acciones y fx nuevos (el prompt ya los ofrece).
2. [x] Gancho sonoro: golpe grave al aterrizar el punch-in (0,36 s) — 14-dic. Pendiente: variar el whoosh/golpe por mood.
3. [ ] Figurantes paseando al fondo y vehículos en más sets (bus que pasa, barca en la playa). El tráfico de la calle ya reserva su carril (`traffic` en `sets.py`, `fx.traffic`).
4. [~] (15-dic: hechos `interact: highfive | shake | give | sidehug`; give con poses distintas dador/receptor y prop que pasa de mano a mano; desfase 0,11 s en highfive/shake; sidehug = brazo por los hombros tipo foto) Interacción entre personajes. Pendiente: abrazo de frente de verdad (los brazos-caja no rodean un torso: haría falta brazo en 2 segmentos o torso estrecho temporal), que la mano del sidehug se vea sobre el hombro (hoy queda tapada por el compañero en planos frontales), sentarse/levantarse; plano del clímax con órbita lenta tipo trend "Avril slow motion" (héroe quieto, público en caos).
5. [x] Transiciones whip-pan en 1-3 cambios de frase por vídeo (14-dic). Pendiente: variante vertical (tilt) y whip sincronizado con un golpe de la música.
6. [~] (15-dic: hecho el espejo izquierda↔derecha en 12 sets según `set_seed`, `sets.mirror_set`; 15-dic: set nuevo `cafe`) Siguiente: distribuciones alternativas de muebles por `set_seed` (no solo espejo y colores) y más sets: cine, parque de atracciones, granja, espacio.
7. [ ] Voz: seguir afinando la interpretación (campo `delivery`).
8. [ ] Subir a 864×1536 o 1080p nativo si GitHub da runners más rápidos (hoy sería ≈ +44 % / +125 % de coste).
9. [x] Mirada: vistazos de lado lookl/lookr (14-dic). Pendiente: que el vistazo apunte de verdad al personaje vecino (lado según la cámara) y parpadeo al iniciar un giro de cabeza.
10. [ ] Ropa: capuchas, faldas, uniformes por set (profesor, socorrista, cocinero).

## Reglas para quien toque el motor
- Después de cambiar poses → `python engine/measure_footprints.py` (regenera `footprints.json`).
- Después de cambiar sets, acciones, cámara o colisiones → `python engine/stress_test.py 120` debe terminar con 0 intersecciones.
- Medir el coste antes de subir calidad: `--frames 10-13` vs `--frames 10-10` (ver `library/render_techniques.md`). Presupuesto: no pasar de ~7 s/fotograma de media.

## Nota hemeroteca 2026-12-13 21:00 (ejecución en modo solo-hemeroteca)
- [ ] CRON approve.yml (*/10) y produce.yml: status-now 19:37 UTC → 0 ejecuciones event "schedule" en la lista (todas push). Causas documentadas (https://github.com/orgs/community/discussions/185355, ene-sep 2026; https://devopsjournal.io/blog/2022/08/12/workflows-not-starting): schedule solo desde rama por defecto y a veces no se registra hasta un commit humano/PAT en main (los commits con GITHUB_TOKEN no disparan nada); los cron de alta frecuencia (*/5, */10) se retrasan o se descartan sin dejar rastro (un usuario vio 5 de ~76 huecos de 10 min); evitar minuto :00. Propuesta (para la sesión de código): pasar approve.yml a "7,37 * * * *" (cada 30 min, fuera de :00), añadir workflow_dispatch, y que produce.yml/await-approval siga cubriendo la escucha en tiempo real. Comprobar en la próxima tanda (14:17 o 06:17) si produce.yml aparece como "schedule". | 2026-12-13 21:45 UTC (ejecución hemeroteca): la API REST de runs SÍ responde en lectura (`gh api repos/Calsina11/cubeville-factory/actions/runs?event=schedule` → total_count 0 de 33 runs; workflows en estado active). Contexto clave: el repo se creó hoy a las 13:17 UTC y approve.yml a las 16:10 UTC, así que produce.yml aún no ha tenido ningún hueco de cron (próximo 05:17 UTC) y approve lleva ~33 huecos de 10 min sin disparar. Comprobar en la siguiente ejecución con esa misma llamada si aparece produce a las 05:17 UTC; si tampoco, la causa es el registro del schedule (hacer un commit en main desde la cuenta de Bernat o PAT, no GITHUB_TOKEN) y no la frecuencia.
- [ ] RIESGO MONETIZACIÓN YouTube (política "inauthentic content", aclarada 16-jul-2026: \"templated storylines\" no monetizan): medir y forzar variedad entre vídeos seguidos (escenario, estructura, tipo de giro, música). Ver platform_rules.md.
- [ ] Render: verificar en director.py denoise OIDN con pases Albedo+Normal, prefilter ACCURATE y seed animada (anti-flicker). Ver render_techniques.md.
- [ ] (hemeroteca 13-dic) Guion: 3 ejemplos con el 3º absurdo + número concreto en el clímax + última frase que retome la primera (bucle); filtro de premisa <10 palabras. Fuentes en script_patterns.md.
- [ ] (hemeroteca 13-dic) Montaje: sin último fotograma estático; último plano con encuadre del primero; música se corta 0,5-1 s antes del remate; SFX al final de la palabra. Fuentes en script_patterns.md / hooks.md.
- [ ] (hemeroteca 13-dic) Cámara: sacudida con dos senos + rampa 8-12 fotogramas, en posición o empty padre si hay restricción de seguimiento (render_techniques.md).
- [ ] (hemeroteca 13-dic) Probar duración ~60 s: 13 de 14 virales del formato duran 62-92 s (viral_examples.md); vigilar tiempo de render.

## Nota 2026-12-14 (ejecución programada)
- [x] Música distinta por vídeo (5 moods + semilla por historia) y corte de música antes del remate.
- [ ] CRON: approve.yml pasado a "7,27,47 * * * *". Próxima ejecución: comprobar `gh api repos/Calsina11/cubeville-factory/actions/runs?event=schedule` → si aparece approve (cada 20 min) o produce (05:17 UTC), resuelto. Si a las 06:00 UTC sigue en 0, la causa es el registro del schedule: pedir a Bernat un commit cualquiera en main desde la web de GitHub (su usuario).
- [ ] (hemeroteca 14-dic) El boom "huss" cayó un 98 % (204M → 2-5M reproducciones/semana): no basar más guiones en huss; mantener solo la frase "Huss. Huss. Huss." como guiño. Cuando salga un tema nuevo, sacar varias historias en 2-3 días (la copia ganó publicando 20 vídeos/semana).
- [ ] (hemeroteca 14-dic) first_comment con catchphrase reutilizable del vídeo; variar la apertura a veces ("In this world…/In this city…").
- [ ] (hemeroteca 14-dic) Preparar 2-3 cortes alternativos del mismo Short (otro primer plano/titular) para el A/B de YouTube en 2027.

## Nota 2026-12-14 03:40 (ejecución programada)
- [ ] CRON: sigue 0 ejecuciones "schedule" (14-dic 01:40 UTC), ni siquiera approve tras el cambio a 7,27,47. Hipótesis documentada: repos/cuentas nuevos con cron muy retrasado o descartado (community #201738, sin confirmación de GitHub). Respaldo activo: esta tarea empuja approve-now cada 2 h + await-approval de produce. Comprobar a las 05:17 y 13:17 UTC si produce aparece como "schedule"; si no, pedir a Bernat un commit desde la web (su usuario) y, como plan B, que la tarea programada empuje también a una rama `produce-now` (habría que crearla en produce.yml) a las horas de tanda.
- [ ] Description builder: añadir 2-3 palabras de tema en texto plano (Instagram "Your Algorithm" por temas). Ver posting_and_growth.md.
- [ ] Serie "Part 2" del mismo pueblo cuando un vídeo funcione (pico histórico del nicho: "Sad Story Part 3", 45M).
- [ ] Vídeo de fin de año "A Random Day In…": 12 reglas del pueblo, una por mes (diciembre).

## Nota 2026-12-14 05:10 (ejecución programada)
- [x] Golpe (zoom+sacudida+thump) en la palabra clave de cada frase (assemble.py). Pendiente: variante más fuerte para el remate final y para "silence".
- [x] Instagram: ≤5 hashtags + share_line. Pendiente: comprobar en Upload-Post que el primer Reel con caption nuevo publica bien.
- [ ] CRON: disable+enable de approve/produce vía API a las 03:41 UTC → aun así 0 ejecuciones "schedule" en los huecos 03:47, 04:07, 04:27, 04:47 y 05:07. Siguiente comprobación: produce 05:17 UTC. Si sigue en 0, lo único que queda sin probar es que Bernat edite la línea cron desde la web de GitHub con su usuario (los commits de las tareas salen con autor "claude", otra cuenta de GitHub) — se le ha pedido.
- [ ] (hemeroteca 14-dic) Solicitar YPP antes del 1-feb-2027 (después el umbral de Shorts sube a 20M vistas/90 días).
- [ ] (hemeroteca 14-dic) Medir cortes/s y pausas entre frases frente al consenso (corte cada 1-2 s, pausas < 0,08 s, ~3,5 palabras/s).
- [ ] CRON 05:25 UTC: produce de las 05:17 tampoco se disparó. SOLUCIÓN PROVISIONAL QUE FUNCIONA: la API REST sí permite `workflow_dispatch` → `gh api -X POST repos/Calsina11/cubeville-factory/actions/workflows/produce.yml/dispatches -f ref=main -f 'inputs[count]=5'` (run 49219335094, tanda de la mañana lanzada a mano). Las próximas ejecuciones de esta tarea: si son >= 05:17 o >= 13:17 UTC y no hay run de produce de ese día/tanda, lanzarlo así; y lanzar approve.yml igual (`.../approve.yml/dispatches -f ref=main`) en vez de approve-now.

## Nota 2026-12-14 07:20 (ejecución programada)
- [ ] **SIGUIENTE EJECUCIÓN, LO PRIMERO**: revisar ci-test 49221891073 (rama ci-test = `walkers` + tema de prueba playa/parque). Si OK y los fotogramas de playa/parque muestran paseantes sin atravesar nada → merge de la rama `walkers` (NO de ci-test, que lleva un tema de prueba en requests.json) a main. Si sigue en cola o falló por runners, relanzar `git push -f origin walkers:ci-test` cuando no haya tanda en marcha.
- [ ] CI vs tandas: el plan gratuito da 20 trabajos simultáneos y una tanda usa 21 (write + 5×4 render) → un ci-test lanzado durante una tanda espera ~1 h. Lanzar ci-test fuera de 05:17-07:30 y 13:17-15:30 UTC, o bajar la tanda a 4 trozos por historia cuando haya ci-test.
- [x] (14-dic 11:00, hecho: farolas y semáforo al bordillo y=13,75, árboles fuera de |x|<10, `strolls` y=16,2 con |x|<7,5; pendiente piscina y supermercado) Paseantes en la calle (el set más usado): la acera del fondo no deja 4,1 m libres (farolas y=14,2, árboles y=16,4, toldos de tienda a 2,75 m en y=17,55; el personaje mide 3,8 m con brazos). Opción: rehacer esa acera (farolas al bordillo y=13,2, árboles entre casas) y abrir `strolls` y=15,5 con |x|<7. También piscina y supermercado (pasillo del fondo).
- [ ] (hemeroteca 14-dic) Vídeo de fin de año "every month has a rule" ANTES del 20-dic (trend "A random day in…", ventana navideña 1-20 dic).
- [ ] (hemeroteca 14-dic) Transición "wait, let me wipe the lens" (mano/paño tapa la cámara = corte), trend de diciembre (que.es).
- [ ] (hemeroteca 14-dic) Reels decide en ~1,4 s y >50 % sin sonido: comprobar que el gancho se entiende en mudo (subtítulo desde 0,0 s).

## Nota 2026-12-14 07:50 (ejecución programada, turno ocupado → solo hemeroteca)
- [ ] (hemeroteca) `render_settings`: probar `denoising_prefilter='ACCURATE'` en interior con caras y medir coste; no activar semilla animada sin comparar 4 fotogramas (render_techniques.md, "Denoise en animación").
- [ ] (hemeroteca) actions.py: anticipación (agacharse 3-4 fot.), squash & stretch del bloque en despegue/aterrizaje y desfase de 2-3 fot. brazos/cabeza (render_techniques.md).
- [ ] (hemeroteca) story.py: callback obligatorio (objeto concreto en la frase 2 que vuelve en la última) — script_patterns.md.
- [ ] (hemeroteca) produce.yml: `git config user.email` → `41898282+github-actions[bot]@users.noreply.github.com` (bot@users.noreply.github.com es una cuenta real ajena, "bot"; posible causa del cron muerto junto con "claude").
- [ ] (hemeroteca) Programación de subidas: 17-20 h Madrid, preferencia jue-sáb; reservar los mejores para 19-20 y 26-27 dic (posting_and_growth.md).

## Nota 2026-12-14 11:00 (ejecución programada)
- [x] Golpe final del remate (zoom 13 %, sacudida 13 px, 0,55 s, boom + thump en el hueco de la música). Pendiente: variante para "silence".
- [ ] PROPS DE HISTORIA: en el ci-test 49257534397 (mascotas-piedra) no aparece ninguna piedra: el guion pide objetos que el motor no tiene. Añadir props genéricos frecuentes (piedra con correa, mascota, caja, cartel con número) y que story.py solo ofrezca/elija props existentes en las frases clave.
- [ ] (hemeroteca 14-dic) Recopilación larga semanal "Cubeville Stories Compilation #N" concatenando Shorts ya hechos (coste de render 0) cuando haya 30-40 publicados (canal TeamDeam: 281K vistas en 18 días con una de 22 min).
- [ ] (hemeroteca 14-dic) repost.py: re-montar con cambios reales (otro titular/primer plano/música), nunca re-subir el mismo archivo (originalidad Shorts 1-oct-2026).
- [ ] CRON: sigue 0 ejecuciones "schedule" a las 09:40 UTC. La tanda de las 13:17 UTC hay que lanzarla por workflow_dispatch (la ejecución de las 13:37 UTC de esta tarea).

## Nota 2026-12-14 13:00 (ejecución programada)
- [ ] (hemeroteca) Temas con fecha: "regalos disfrazados" (21-24 dic) y "what I got for Christmas" (26-28 dic) — newengen. Resumen del año mes a mes ("I feel like I haven't done much this year") antes del 20-dic.
- [ ] (hemeroteca) our_results: medir comentarios por 1.000 vistas (mediana Shorts 0,52; ≥1,4 = cuartil alto, OverseerOS nov-2026) para juzgar el nuevo first_comment.
- [ ] Vigilar el 403 de packages.microsoft.com en los runners: si vuelve a romper algo, quitar también otras listas de terceros.

## Nota 2026-12-14 15:40 (ejecución programada)
- [x] PROPS DE HISTORIA (rock, cat, dog, cake, letter, box, candycane, basket, fish + regla del prompt). Pendiente: props de ESCENA grandes (árbol de Navidad dentro de casa, montón de regalos, pancarta con número) y que un personaje deje el objeto en el suelo.
- [ ] **YouTube casi no distribuye** (3-7 vistas por vídeo a las ~20 h; Instagram 393-609). Revisar en 72 h con metrics.json. Decisión para Bernat: `containsSyntheticMedia=true` en approve.py (YouTube solo exige la etiqueta para IA realista; nuestra animación de bloques no la necesita) — ¿quitarla?
- [ ] (hemeroteca 14-dic) Carrusel de fotos: exportar 5 fotogramas clave + titular como post de fotos (Instagram/TikTok); en el trend "GTA 6 except me" los 2 posts top eran carruseles (3,2M y 926K).
- [ ] (hemeroteca 14-dic) "Part 2" en Instagram: ya no se pueden enlazar Reels (28-oct-2026) → caption "Part 2 is on my profile".
- [ ] metrics.py: cuando haya 15-20 vídeos, comparar vistas por `structure` (guardar la estructura en el item de la cola: hoy llega `null`).

## Nota 2026-12-14 17:00 (ejecución programada)
- [x] Zoom-through (1-2 por vídeo) y variedad de estructura/apertura/tema de nivel entre vídeos.
- [ ] Gemini: comprobar en el log de la próxima tanda qué error dio cada modelo ("every model failed") y si flash-lite salvó el guion. Si es cuota, repartir: guiones de la tanda de mañana generados con lite o espaciar llamadas.
- [ ] YouTube 3-7 vistas vs Instagram 400-600: pedir a Bernat "Shown in feed" y "viewed vs swiped away" en Studio (posting_and_growth.md). No borrar ni resubir.
- [ ] Prueba de proceso para apelaciones: guardar guion + plan de cada vídeo publicado (state/ o release) por si YouTube marca "inauthentic".
- [ ] Descartado: transición "wipe the lens"/mano que tapa la cámara (hand-cover ya saturado, render_techniques.md).
## Nota 2026-12-14 18:30 — EJEMPLO DE REFERENCIA de Bernat (qué NO hacer / qué SÍ)
- **NO**: frase "even the mayor sends his clanker to marry his wife" → plano del alcalde solo, en un set sin relación, sin la mujer y sin el robot. La frase nombra a tres personajes y un lugar; el plano no enseñaba ninguno. Tampoco: mismo set y misma entrada en todos los vídeos; mismo encuadre (medio frontal) plano tras plano.
- **SÍ**: ese plano = set `stage` (boda), alcalde con chistera (`hero.who: mayor`), `with: [robot con flor, mujer con velo]`. Regla general: **cada sustantivo de persona/objeto que diga la frase tiene que verse en el plano** (reparto `cast` + `with`, props de historia) y el set tiene que ser donde ocurre lo que se cuenta. Si el motor no puede enseñarlo, se reescribe la frase.
- Criterio de Bernat: la calidad de imagen ya está bien (no subir resolución/muestras); lo que hay que subir es la variedad y el sentido de los planos. Los vídeos ya en cola no se rehacen; si alguna vez se rehace uno, se borra el anterior y se sube el nuevo completo.
- Pendiente: música. Bernat quiere "la música tin-tin-tin" de los vídeos del estilo; no se ha podido identificar una pista única (falta que mande enlace). No incrustar música con copyright: o pista libre o melodía original parecida.
- Pendiente: más sets propios de historia (iglesia/boda, oficina del alcalde, restaurante); grupos en interiores estrechos (bus, oficina) quedan justos de encuadre.

- [ ] (17:40 UTC 14-dic, hemeroteca) Riesgo "prompt-to-upload" (vidIQ dic-2026: Shorts con misma estructura, estilo de voz y b-roll no monetizan): variar voz Kokoro (2-3 voces/velocidades) y paleta/música según estructura; comprobar licencia comercial de Kokoro con fuente.
- [ ] Shorts Series (nov-2026): agrupar los vídeos en una serie "Cubeville" y fijar miniatura con el fotograma del gancho (mirar si Upload-Post permite thumbnail en Shorts).
- [ ] Corte corto 30-40 s del mismo guion (OpusClip: 15-45 s retienen mejor; fuente débil) para comparar con métricas propias cuando haya "% medio visto".
- [ ] Variante de guion "rasgo opuesto salva el día" (note.com 15-nov): la excepción del héroe es la solución en el clímax.
- [ ] CRON: pedir a Bernat ticket a GitHub Support (community #202602, mismo síntoma, sin respuesta de staff).

## Nota 2026-12-14 21:50 (ejecución programada)
- [x] Música "tin-tin-tin" de Bernat: mood `whimsy` (carrusel propio). Pendiente: preguntarle si le gusta (muestra en la sesión) y, si sí, subir su peso; acorde final sostenido tras el remate.
- [ ] Portada de Reels con `thumb_offset` (ms) = fotograma del gancho con titular (Upload-Post lo acepta; sin probar). Miniatura de YouTube con el endpoint aparte, solo tras verificar el canal por teléfono (403 si no).
- [ ] Planos de grupo escalonados en profundidad (héroe delante-abajo, acompañantes detrás-arriba) en vez de en fila (render_techniques.md, 14-dic).
- [ ] Insignias de número: en el ci-test 49376219087 la frase "three pots" mostró la insignia "1" y no se ven los hamsters: revisar cómo `story.py`/`captions.py` eligen el número y que el prop nombrado exista.
- [ ] Cuando metrics.json tenga `reels_skip_rate`: objetivo < 30 % (fastlane, hooks.md); comparar por mood/estructura.

## Nota 2026-12-14 23:30 — pendientes tras la sesión de tutoriales
- [x] ~~`bedroom` de noche caro~~ (15-dic: FALSO. Logs por plano: los mismos sets a 3,7 s/f en un runner y 7,5 en otro; en local dormitorio noche = día = calle. Es la máquina de GitHub, no el set. Ver render_techniques.md.)
- Vídeo largo (`longform/`): regenerar con voz Gemini cuando haya cuota (una llamada por escena, espaciadas), publicar solo con el enlace real de la guía en la descripción.
- Decidir con Bernat: Shorts de ~2 min (formato de los canales grandes) y emoji al final del título.
## Nota 2026-12-14 22:40 (ejecución programada; lock de la sesión Fable activo → solo hemeroteca)
- [ ] Voz y subtítulo en ≤0,5 s: medir el silencio inicial del audio final y que la 1ª palabra salga en el fotograma 0 (hooks.md, Virvid).
- [ ] Apertura "micro-avance": 0,3-0,5 s del plano más loco del final antes del plano de la regla (sin desvelar el remate); titular gancho ≥2 s. A/B mirando reels_skip_rate (hooks.md, Opus/Bytecap).
- [ ] Premisa VISIBLE en el plano 1: "nobody ever reacts" (premisa de ausencia) tuvo 40,8 % de salto frente a ~30 % del resto → regla en el prompt de story.py.
- [ ] Estructura sorteable "plans" (Plan one/two/three con escalada + plano de grupo "todo el pueblo mira") (script_patterns.md, Fableclip).
- [ ] Cámara en mano muy leve (Noise en un Empty padre) en close-ups/reacciones + golpe corto en sustos; coste de render 0 (render_techniques.md).

## Nota 2026-12-15 00:40 (ejecución programada)
- [x] **Puerta de cron en produce.yml** (`.github/scripts/cron_gate.py`, job `gate`): el cron de las 13:17 UTC del 14-dic se disparó a las 22:47 UTC (9,5 h tarde) y sacó una tanda duplicada de 5 vídeos de noche. Ahora una ejecución "schedule" se salta si llega >3 h tarde o si ya hay otra tanda (dispatch o schedule) desde 90 min antes de su hora. Por eso la tarea programada puede seguir lanzando produce por workflow_dispatch a las 05:37/13:37 UTC si no hay tanda: el cron tardío ya no duplica.
- [ ] Tiempo de trozo: en el ci-test 49423531663 los 4 trozos renderizaron en 24-26 min (misma CPU AMD EPYC 9V74 x4, 5,3-5,8 s/f) pero dos jobs acabaron 12-16 min más tarde: mirar el setup (descarga de Blender/caché) de los runners lentos. Los logs ya imprimen CPU y s/fotograma por trozo.
- [ ] Gemini: en el ci-test de las 23:51 UTC volvió a escribir el guion `gemini-flash-lite-latest` (los flash fallaron). Mirar story.log de la tanda de las 05:17: si los flash fallan siempre de noche, es cuota diaria.
- [ ] (hemeroteca 15-dic) Vídeo largo: si la cuenta de Instagram tiene "Features" (horizontal hasta 90 min), publicar ep01 ahí con 3-8 Reels enlazados.
- [ ] (hemeroteca 15-dic) Shorts Series ya es global (19-nov): agrupar "Part 2" del mismo pueblo en una serie.

## Nota 2026-12-15 02:45 (ejecución programada)
- [x] Cruces negros en la ciudad, subtítulo en el fotograma 0, regla visible en el plano 1, secuelas `sequel_of`.
- [ ] Guion corto con flash-lite (12 frases, 30 s en el ci-test 49440524294): si el modelo es lite y salen <18 frases, reintentar con "too short, write 24-30 lines" o pedir la ampliación en una 2ª llamada.
- [ ] Apertura "dive" a la ciudad aunque la frase 1 pase en otro set (ci-test 49440524294: regla de oficina, entrada aérea a la plaza): la dive debería aterrizar en un plano que ENSEÑE la regla (o usarse solo si el set de la frase 1 es exterior).
- [ ] Secuela: cuando un vídeo pase de ~1.000 vistas o <25 % de salto, añadir `{"theme": "...", "sequel_of": "<story_id>"}` a requests.json (y "Part 2 is on my profile" en Instagram).
- [ ] (hemeroteca 15-dic) Probar first_comment como elección binaria fuerte "Would you take the deal? YES or NO" en 1 de cada 3 vídeos y comparar comentarios/1.000 vistas.

## Nota 2026-12-15 05:30 (ejecución programada)
- [x] Guion corto → reintento con orden de longitud (`MIN_LINES`); dive que no sustituye el set de la regla.
- [ ] Cuota Gemini (platform_rules 15-dic): RPD por proyecto, reinicio 08:00 UTC; la tanda de las 05:17 UTC es la que más sufre. Los ci-test nocturnos que no prueban el guion deberían usar `STORY_MODELS=lite` o un sample (añadir variable en ci.yml) para no gastar los ~20 RPD de flash.
- [ ] La dive partida (ciudad → set de la frase 1) aún no se ha visto en un render real (el ci-test cayó en punch por acompañante): revisar fotogramas 0-2 s del primer vídeo de la tanda que salga con opening "dive" y frase 1 interior.
- [ ] Instagram: etiqueta IA para la voz sintética si Upload-Post la expone; pedir a Bernat que active "content protection" (contra canales clon).

## Nota 2026-12-15 07:00 (ejecución programada)
- [x] Interacciones highfive/shake (director + actions + story.py). Probado en local (auditoría 0 intersecciones en las parejas; contacto mano-mano medido por fotograma).
- [ ] Twinning: la pareja hace exactamente la misma pose en espejo; dar al compañero otra inclinación de cabeza/mano libre y 2 fotogramas de retraso en la anticipación (sin mover el contacto) — render_techniques 15-dic.
- [ ] Stress-test: `street` + `fall` + tráfico → 'n.001' toca 'traffic' (0,4) en t032 (semilla 21); y cámara 'wide' de ciudad dentro de 'lamp' en t047 (semilla 33). Preexistentes, no de las interacciones: revisar.
- [ ] Semana de Navidad (posting_and_growth 15-dic): reservar los mejores vídeos para 27, 28 y 31-dic; el 25 publicar temprano (7-9 h UK); 26-27 (finde) Reels 18-21 h; historias de 30-45 s esa semana.

## Nota 2026-12-15 09:00 (ejecución programada)
- [ ] YouTube: los 4 vídeos del 14-dic tarde siguen en 0 vistas a 9-15 h (Instagram 121-348). Si los de hoy también quedan en 0 a las 24 h, pedir a Bernat que revise en YouTube Studio visibilidad (público/Short) y avisos del canal.
- [ ] Guiones: el ci-test de hoy (flash-lite) metió "Huss. Huss. Huss." y frases de relleno sin imagen ("It is the annual Morning Gift Festival"); revisar calidad cuando vuelvan los modelos flash.

## Nota 2026-12-15 11:15 (ejecución programada)
- [x] Set `cafe` y corte 2 fotogramas antes de la palabra (improvement_log).
- [ ] Oficina: plano con `hero_sits` donde la cámara low/ots enseña la mesa y el portátil sin el héroe (ci-test 49511268147, ~49 s, palabra "BOSS").
- [ ] (hemeroteca 15-dic, atlabs) Medir golpes de sonido por segundo en nuestros vídeos (referencia ~1,3/s) y consecuencias físicas graduadas de la regla (pequeña → enorme) en el prompt.
- [ ] YouTube a 0 vistas en todos los vídeos del 14-dic (Instagram 108-474): sigue pendiente que Bernat mire YouTube Studio y decida sobre `containsSyntheticMedia=true`.

## Nota 2026-12-15 13:00 (ejecución programada)
- [x] Héroe sentado: `low` → `dutch` (el portátil tapaba la cara). [x] Desfase 0,11 s del compañero en highfive/shake.
- [ ] (hemeroteca 15-dic) story.py: estructura nueva por escalada temporal "Day 1 / Day 7 / Day 30" (variante de `levels`, canal Helix²) y estructuras "duel" (rival fijo, usa `interact`) y "saturday morning" (un objetivo imposible, cada frase un intento).
- [ ] (hemeroteca 15-dic) story.py: abrir UNA pregunta concreta entre la frase 3 y la mitad que solo se cierre en el remate (bucle abierto, script_patterns.md).
- [ ] (hemeroteca 15-dic) La historia tiene que entenderse a 2x y en mudo (Shorts 2x, Clear Screen): props y acciones que cuenten el chiste.
- [ ] Choque preexistente: zapato del héroe con el escenario en `sneak` al fotograma 1 (stress-test 15-dic).

## Nota 2026-12-15 13:40 (ejecución programada)
- [ ] (hemeroteca 15-dic) Titular corto de concepto (2-3 palabras, estilo "Love Chains" de Gneef, 10,8M) en 1 de cada 5 vídeos, manteniendo "In this town…" en la voz; comparar tasa de salto de Instagram.
- [ ] (hemeroteca 15-dic) Descripción: añadir "roblox story" y "everyone except me" a las palabras clave (canal competidor @inthistown-rbversion-d7h las usa).
- [ ] YouTube sigue en 0-14 vistas: comprobar si nuestros vídeos abren en el reproductor de Shorts (youtube.com/shorts/<id>); si no, la clasificación por API falló (platform_rules.md, ficha 15-dic). Necesita a Bernat desde el móvil.
- [ ] Recopilatorio semanal de 5-6 historias (Blocky Twist / VoidCast) si cabe en ≤3 min o como vídeo largo.

## Nota 2026-12-15 18:55 — CRITERIO Nº 1 de Bernat: COHERENCIA VISUAL ("extrapolado a todo")
Dentro de lo absurdo, **la imagen tiene que decir lo mismo que la frase**: si dice "tres galletas", se ven tres (no una); si dice que lleva días sin comer, se le ve flaco, pálido y con los pómulos marcados; si es rico, se le ve rico; cada piso, su vecino distinto y con la pinta de su piso. Bernat vio la prueba de vecinos ricos/pobres y dijo "me encanta, a esto me refiero".
- Hecho (15-dic): `hero.state` thin/poor/rich/fancy y `floor` por personaje del reparto → `director.wealth_look` (chistera, traje, cadena de oro, corbata ↔ ropa apagada, parches, cuerpo estrecho, cara pálida con ojeras y pómulos); `prop_count` 2-6 → `build.prop_n` (N copias contables en la mano); vecino propio por planta (`hero.resident`); regla VISUAL TRUTH en el prompt.
- **Cada mejora futura se mide contra esto**: antes de dar por bueno un vídeo de prueba, leer cada frase y comprobar en el fotograma que se ve lo que nombra (personas, número de cosas, estado, lugar). Lo que el motor no pueda enseñar se añade al motor (más estados: mojado, sucio, herido con tirita, con frío, dormido de pie; más cantidades: montones, filas) o se cambia la frase.
- Hecho (15-dic 21 h, rutina): estados `wet` (ropa oscura y brillante, gotas), `dirty` (barro en cara, camisa y bajos), `cold` (gorro, bufanda, nieve en hombros, mejillas azuladas, carámbano), `hurt` (venda en la cabeza, tirita en cruz, brazo vendado), `sleepy` (pijama de rayas, gorro de dormir, ojeras) y oficios `chef`, `doctor`, `police`, `firefighter` (`director.cond_look`, `build.character`); `story.py`: "state" del héroe/with/cast, palabras del texto (soaked, muddy, freezing, bandaged, pyjamas) y "Nia the chef" → oficio en todos sus planos.
- [x] (16-dic) Oficios `teacher` (rebeca, gafas, acreditación, tiza), `lifeguard` (rojo con cruz blanca, silbato, crema en la nariz, gorra amarilla) y `astronaut` (traje blanco, casco abierto con visera dorada subida y luces, panel de pecho, mochila) — ci-test 49712752035.
- [ ] Siguiente en esta línea: vaho al hablar con `cold` (fx), tiritar solo en planos quietos, charco bajo `wet` en planos quietos, más oficios (granjero, científico, cartero), edades visibles (abuelos con bastón), objetos gigantes/diminutos.
- [ ] Títulos: probar "In This Town <regla en 3-5 palabras>" sin adornos en 1 de cada 3 vídeos (KELNI 240K vistas y ~7× likes/vista frente a una compilación, viral_examples 16-dic).
- Ideas siguientes en esta línea: cantidades en el escenario (N sillas, N trofeos en una estantería), edades visibles, ropa de oficio (chef, médico, policía) por palabra del guion, comida que se acaba, objetos gigantes/diminutos cuando la frase lo diga.

## Nota 2026-12-15 20:40 — órdenes de Bernat de esta tarde (REGLAS DE ORO)
- **Duración 61-85 s en TODOS los vídeos.** Menos de 61 s no se publica (se alarga el guion y se regenera). `story.py` exige 205-275 palabras y `notify.py` bloquea lo que quede fuera.
- **Guiones = prioridad nº 1.** "Idea buena, guion pobre". Guiones escritos a mano por Claude en `state/scripts/` (tarea programada "Cubeville · guionista", 03:43 y 11:43 Madrid); manual en `library/script_craft.md`. Quiere lore, misterio y "¿qué va a hacer ahora?".
- **1 de cada 2 vídeos con el juego abajo** (`config.layout_mix: alternate`), cada vídeo con UN estilo de partida (perfect / crash / police / nocoins / caught, clips `runner_s1xxx…4xxx`) y ropa distinta; `layout` y `runner_style` van a métricas para comparar.
- **YouTube**: el canal chocó con el tope diario de subidas (error de Upload-Post "reached the number of videos it may upload today"). El vídeo largo tiene prioridad en cuanto se libere. Decidir cadencia de YouTube (¿3-5 Shorts/día?) y que Bernat verifique el canal con teléfono.
- **#roblox** a secas en título y etiquetas (decisión de Bernat).
- **Petición al motor (para el guion de los gemelos con precio sobre la cabeza)**: etiqueta flotante con un número sobre la cabeza de cada personaje (`hero.tag`: "500,000", "???"), bebés en cuna y set de hospital. Sin eso ese guion no cumple la coherencia visual.
- Meta de Bernat: mejora notable y 100-500 suscriptores en YouTube antes del 30-dic-2026.
- **Guion listo en espera: `state/scripts/twins_worth.json`** (gemelos con precio sobre la cabeza, 33 frases, 242 palabras, 54 planos con 0 intersecciones). NO está en la cola a propósito: hoy el hospital sería el dormitorio y los bebés serían niños, y eso rompe la coherencia visual. Para encolarlo (`{"theme": "...", "structure": "mystery", "script": "twins_worth.json", "source": "Bernat"}`) falta en el motor: (1) set `hospital` (cama blanca, cuna, cruz, monitor), (2) `kind: "baby"` (cuerpo mitad de un niño, pañal, en cuna) y (3) número flotante persistente sobre la cabeza de TODOS los personajes del plano (`tag` por personaje y `crowd.tags`), además del badge. Los previos mostraron también que el narrador sale con gorro en unos planos y sin él en otros: revisar.
- **RITMO DE VOZ CAMBIADO (15-dic, 22:40)**: la narración va sin aire muerto (~4,1 palabras/s). **Margen nuevo de los guiones: 285-335 palabras, 34-40 frases** (nunca <270 ni >345) para los mismos 61-85 s. Vale para el guionista y para Gemini. `tower_rope.json` ya está en 304 palabras; `twins_worth.json` (242) hay que alargarlo antes de encolarlo.
- **Render en 6 trozos** (`render_shards: 6`): los vídeos a pantalla completa (1 de cada 2) son 720x1280 y tardaban ~60-75 min por trozo con 4.

## Nota 2026-12-16 04:30 — guionista (pasada 03:43): 3 guiones encolados y peticiones al motor
- Encolados al frente de `state/requests.json` (los tres: `sanitize` OK, todos los planos renderizados en preview con `--audit` = 0 intersecciones, hoja de contactos revisada): `one_gift.json` (Navidad, 306 palabras, **publicar antes del 25-dic**), `twins_worth.json` (293) y `blank_test.json` (329; es la idea de Bernat del edificio por plantas con un oficio cada una, sustituye su entrada sin guion).
- **Margen de palabras**: el encargo de la tarea programada aún dice 215-265; se ha usado 285-335 (nota del 15-dic 22:40 y `MIN_WORDS/MAX_WORDS` de `story.py`). Bernat: actualizar el texto de la tarea "guionista" para que no se contradigan.
- **Narrador distinto según el plano (causa encontrada)**: con `cast.narrator.look = {}` el narrador como héroe pierde el estampado y el gorro (`sanitize` le pone `pattern: None`, `hat_style: hair`) pero como acompañante (`with`) usa el `hero_look` entero → camiseta lisa en unos planos y de cuadros en otros (pasaba también en `tower_rope`). Solución usada en los guiones de hoy, sin tocar el motor: clave `narrator_look` en el guion + el mismo look en `cast.narrator.look`. **Petición**: que `sanitize` no pise el look del narrador cuando `look` viene vacío, y decidir un **look de firma fijo para el canal** (hoy: sudadera naranja `#FF8C3A`, pantalón gris, gorro azul `#3A6FE8`; los hits tienen héroe recurrente).
- **Peticiones al motor para enseñar lo que los guiones querían decir** (hoy se cambió la frase en vez de encolar algo incoherente):
  - puerta/escalera entre plantas visible en los sets de interior (el motivo "staring at the door" tuvo que pasar a "staring out the window"; "the open door" se quitó);
  - prop `socks` (el regalo eran 11 pares de calcetines → se cambió a una patata) y `prop_count` > 6 o "montón" (40 galletas se ven 6 + badge);
  - fx de fuego/humo (la planta de bomberos solo se puede enseñar con uniforme y una tarta);
  - prop `crown` sobre `tophat` no se ve (queda dentro del sombrero): o sustituye al sombrero o va en la mano;
  - `sign` solo se lee con `action: talk/cheer` (con `idle` queda de canto);
  - `COND_WORDS`: "I carry … bandages" vendaba al narrador (la palabra "bandages" + primera persona); debería exigir "my arm/head…" o `state` explícito;
  - `interact: give` con `gift` entre alcalde (elder, chistera) y narrador en `snow` de noche dio 1 intersección (`hero_armL`–`box.001`, 0,23) en el segundo ángulo; se sustituyó por "ya lo tiene en la mano".
- Comprobación local: hace falta `pip install bpy==5.3.1 cairocffi` (cairocffi no estaba en el encargo; sin él `engine/textures.py` falla).
- Estudio de virales: YouTube no se pudo leer en esta pasada (sin navegador de Bernat; feeds y embeds bloqueados por permiso). Las fichas de hoy no llevan vistas por vídeo. Si Bernat deja el navegador abierto en la próxima pasada (11:43), se sacan fichas con vistas y transcripción reales.

## ÓRDENES DE BERNAT 16-dic 08:20 (mandan sobre todo lo anterior)
1. **Nada se publica sin que él lo vea**: se ha borrado `state/autoapprove.json`. Cada vídeo va a Telegram y solo se programa con su ✅. NADIE vuelve a crear ese archivo ni publica por otra vía sin que él lo pida.
2. **Menos vídeos y más trabajados**: 2 por tanda (antes 5). Prefiere 1 muy bueno a 5 básicos.
3. **Qué tipo de vídeo**: el de la torre de 8 plantas es el que más visitas ha hecho "con diferencia"; los de después (regla suelta + lista de gags) le parecen flojos. Quiere **mundos con una ESTRUCTURA FÍSICA nueva y única** (un edificio, una montaña, una máquina que ordena la vida del pueblo) y **lore concreto**: reglas con porcentajes, qué gana y qué pierde cada uno, un secreto del sistema, dos personajes con nombre, un plan, una traición o verdad que se descubre y un final ganado. Cada historia = su propio set construido a propósito, no los decorados genéricos.
4. Primer encargo: la **montaña plinko** (ver `state/requests.json`): a los 18 te tiras colina abajo; pajar 15 % = ciudadano, sillón rojo 5 % = nobleza, todo lo demás rocas = pasas a ser uno de los postes de la ladera; los postes solo se liberan si cae en las rocas un familiar, así que empujan a sus propios hijos, que creen que les ayudan; dos amigos: ella no tiene familia y entrena en una pared de madera con palos; él confía en su familia hasta que ve la verdad, se agarra y cae en el buen sitio. Necesita set `hill` (ladera con postes-persona, pajar, sillón, rocas, plataforma de salida, pared de entrenamiento).
5. **VESTUARIO / GALERÍA DE PERSONAJES (encargo de Bernat 16-dic 08:38, prioridad alta del motor)**. Quiere una colección bien hecha y catalogada para no improvisar en cada historia: "todos los aspectos: pobre, rico, viejo, niño, niña, gordo, flaco, fuerte, normal, con toda una colección de ropa de todos los tipos… que sepas qué características necesita cada personaje: no es lo mismo un campesino que un campesino pobre; si ha habido una pelea, que salga con moratones en la cara, cortes, la ropa magullada". Lo que YA hay (foto: `knowledge/gallery/personajes_2026-12-16.jpg`): normal, niño, bebé, anciano, pelo largo/moño, riqueza 1-8, mojado, sucio, frío, herido (venda), pijama, cocinero, médico, policía, bombero, profesor, astronauta. **FALTA**: (a) cuerpos `fat` y `strong` (y que `thin` no dependa de ser pobre); (b) niña y mujer que se lean como tales de frente (pelo, falda/vestido, pestañas); (c) oficios y clases de mundo: campesino, campesino pobre, noble, rey/reina, guardia, mercader, minero, pescador, monje, sirviente, preso; (d) estados de daño por niveles: `bruised` (moratón en ojo y mejilla), `beaten` (moratones + cortes + labio partido + ropa rota y manga arrancada), `scratched`, `burnt` (hollín), `bandaged`; (e) el "sucio/pobre" actual le parece mal hecho: rehacer parches y manchas (cosidos visibles, rotos con piel debajo, barro en bajos, pelo despeinado) sin que la cara quede gris; (f) más prendas: chaqueta, chaleco, peto, delantal, capa, bufanda, botas, sandalias, gorros. Entregable: `engine/wardrobe.py` con un catálogo `ARCHETYPES = {nombre: look + extras + cuerpo}` combinable (`"peasant" + "poor" + "beaten"`), usable desde el guion (`cast.x.archetype`, `state`), una hoja-galería renderizada y guardada en `knowledge/gallery/` y enviada a Bernat para que elija, y la lista en `library/script_craft.md`. Regla: cada historia viste a su narrador distinto; nunca reutilizar el personaje de otro vídeo (se quejó de ver al pobre de la torre en la montaña).
6. **Montaña plinko**: los rodillos de piedra tienen que GIRAR sobre su eje y empujar (hoy son estáticos); añadir el plano del héroe rebotando de rodillo en rodillo.

## Nota 2026-12-16 13:00 — guionista (pasada 11:44): PETICIÓN DE SET `bridge` para `state/scripts/fog_bridge.json`
- **Guion listo y NO encolado** (falta el decorado): `state/scripts/fog_bridge.json`, "el puente de los 100 tablones" (39 frases, 328 palabras ≈ 76-80 s, `force_layout: full`, `needs_set: "bridge"`). `story.sanitize` pasa (probado sustituyendo el set por `hill` porque `bridge` aún no está en `SETS`). **No se han podido renderizar los planos ni mirar la hoja de contactos: eso queda pendiente para cuando exista el set**; entonces se encola con `{"theme": "a 100-plank bridge nobody has ever crossed twice", "structure": "mystery", "script": "fog_bridge.json", "source": "guionista"}`. Resumen de la historia e ideas 2 y 3 en `library/ideas.md`.
- **Set `bridge`** (mismo sistema que `set_hill`: `opts['spot']` por plano; añadir `"bridge"` a `SETS` y dejar pasar las claves `spot` y `fog`):
  - **Piezas**: cañón de roca (dos paredes, fondo oscuro a ~40 m); puente recto de **100 tablones** (cada uno ~1,2 m de largo × 6 m de ancho → ~120 m), barandilla de cuerda con postes cada 5 tablones y el **número pintado en el tablón cada 10** (10, 20… 100; el 50, 51 y 52 también, se dicen en voz alta); en cada extremo, un **arco-puerta de piedra** con cartel grande **"1 PLANK = 1 COIN"** y, detrás, 6-8 casas de piedra con **tejados grises** y un **montón de piedras** (cantera) a un lado. El pueblo B es el **espejo exacto** del A (la gracia es que no se distingan); se puede construir uno y reflejarlo.
  - **Caseta del guardián en el tablón 50**: ~4 × 4 × 5 m, a horcajadas sobre el puente, con **dos ventanillas** (una mira al pueblo A y otra al B, las dos con mostrador y una hucha), una **chimenea** en el tejado de la que sale la niebla, y dentro, a la vista por las ventanillas, **estantes llenos de saquitos de monedas** (los que nunca entregó).
  - **Niebla**: banco blanco que tapa el puente del tablón ~30 al ~70 y sube hasta por encima de la caseta (volumen barato o 5-6 planos con transparencia y ruido; nada de volumétrico caro). Clave por plano **`"fog": true|false`** (por defecto true): con `false` no hay niebla y desde `far` se ven **los dos pueblos idénticos** a la vez. Con niebla, un hilo de humo blanco sale de la chimenea; sin niebla, la chimenea lleva **una piedra encima**.
  - **`spot`** (dónde va el héroe y qué se ve):
    - `far`: todo el cañón de lado, puente entero, niebla en el centro, NADIE en pantalla (`hide_hero`, como en `hill`). Con `fog:false`: los dos pueblos y la caseta en medio.
    - `gate`: plaza delante del arco del pueblo A; arco y cartel detrás del héroe, el puente perdiéndose en la niebla; cantera a la izquierda; sitio para 10 figurantes. De noche: ventanas encendidas y la linterna de Tam alumbra hacia la niebla.
    - `plank`: sobre el puente, tablones 45-55 con sus números legibles, barandillas, niebla alrededor (visibilidad ~6 m).
    - `booth`: delante de la ventanilla A de la caseta; el guardián detrás del mostrador (medio cuerpo) y el cliente fuera; se ven la segunda ventanilla al fondo a través de la caseta y los estantes de saquitos.
    - `roof`: encima de la caseta, junto a la chimenea; el guardián abajo, pequeño.
    - `other`: igual que `gate` pero en el pueblo B (mismo arco, mismo cartel, misma cantera en espejo); la cámara mira hacia el pueblo, no hacia el puente.
  - **Capacidades que ayudarían** (hoy el guion lo resuelve con lo que hay): acción `carry` (piedra grande a dos manos a la altura del pecho; ahora `lift` se convierte en `cheer` y la piedra va sobre la cabeza); prop `coin_bag` con nombre escrito; que `sit` funcione en el suelo en exteriores (hoy `sanitize` lo cambia a `talk`).
- Aviso de `sanitize`: añade `interact: highfive` cuando el narrador acompaña a alguien con `laugh` aunque la frase no lo diga (pasó con el guardián en "He carries stones now"); se quitó al narrador de ese plano.
- Caza de outliers: método y límites en `library/outliers.md` (YouTube no se lee desde la nube; vidIQ/socialcounts/nexlev sí). **Sin navegador de Bernat las fichas solo llevan cifras, no contenido.**

## Nota 2026-12-16 14:20 — guionista (pasada de la tarde): PETICIÓN DE SET `clock` para `state/scripts/sun_hand.json`
- **Guion listo y NO encolado** (falta el decorado): `state/scripts/sun_hand.json`, "la aguja del sol" (38 frases, 311 palabras ≈ 76-81 s con la medida real de 0,243 s/palabra; `force_layout: full`, `needs_set: "clock"`). Pregunta: "¿por qué febrero solo tiene 20 minutos de sol?"; se cierra en la palabra 255 de 311 (82 %). Resumen en `library/ideas.md` (idea 4); de dónde sale el patrón, en `library/outliers.md` (fichas 6-8).
- **Lo comprobado hoy**: `story.sanitize` pasa (38 frases, sin texto cambiado, sin `interact` añadido) y los **58 planos** de `plan.plan_shots` se han renderizado con `director.py --still --preview --audit` (`CV_LAYOUT=full`) **con decorados de sustitución** (`hill` para las vistas lejanas, el tejado y la aguja; `street`/`park`/`city` para las calles; `office` para los engranajes): **0 intersecciones en los 58** y hoja de contactos mirada: reparto, pan, monedas, flor y parejas se leen. **Lo que NO está comprobado**: nada del set `clock` (no existe), ni la lectura sin sonido de la regla, que depende de ver la lámpara y la cuña de luz. Cuando exista el set: repetir la previa completa y entonces encolar con `{"theme": "the sun is a lamp on a giant clock hand; your birth month is your street; February gets 20 minutes", "structure": "mystery", "script": "sun_hand.json", "source": "guionista"}`.
- **Set `clock`** (mismo sistema que `set_hill`: `opts['spot']`; añadir `"clock"` a `SETS` y dejar pasar las claves `spot`, `lit`, `sun` y `wheat`):
  - **Planta**: disco de ~120 m de diámetro. En el centro, **torre** cilíndrica o cuadrada de ~10 m de lado y ~22 m de alto, de piedra, con la inscripción grande **"SHORT MONTH, SHORT SUN"** y, debajo, un anillo con las 12 abreviaturas (JAN … DEC). Alrededor, **12 calles en cuña** (30° cada una), separadas por un murete bajo; cada cuña: 4-5 casas a cada lado mirando a la calle, un **cartel de arco con el mes** en la entrada (FEBRUARY, JULY, DECEMBER legibles: se dicen en voz alta) y su cultivo. Basta modelar UNA cuña y repetirla 12 veces cambiando cartel, color de tejado y cultivo.
  - **La aguja**: viga de ~55 m que sale de lo alto de la torre (a ~14 m del suelo, justo por encima de los tejados de ~10 m), de ~2 m de ancho, pisable, con barandilla baja; en la punta cuelga la **lámpara-sol** (esfera emisiva cálida de ~4 m con pantalla de latón). Clave **`sun`** = mes sobre el que está la aguja (`"jan"`…`"dec"`): gira la viga y coloca UN foco cálido que ilumina solo esa cuña. El resto del mundo, siempre de noche (cielo oscuro, ventanas apagadas, luz azul muy baja pero legible en móvil).
  - Clave **`lit`** (true/false): si el punto donde está el héroe está bajo la lámpara (luz de día cálida local, sombras duras) o a oscuras. Clave **`wheat`** (solo `feb`): trigo dorado alto en vez de setas y casas con las ventanas abiertas.
  - **Cultivos por calle** (la gracia es compararlos): `feb` bancales de **setas** pálidas, casas grises, figurantes pálidos; `jul` **girasoles de ~8 m**, más altos que las casas; `dec` trigo hasta los tejados, casas rojas y doradas, mesas con pan, figurantes gordos y ricos (`wealth` 1).
  - **`spot`** (dónde va el héroe y qué se ve):
    - `far`: el reloj entero desde arriba y en diagonal, la aguja y su cuña de luz, NADIE en pantalla (`hide_hero`, como en `hill`). Es el primer plano del vídeo: tiene que leerse "un pueblo a oscuras con un trozo de día".
    - `feb`, `jul`, `dec`: en mitad de esa calle, cartel del mes detrás del héroe, casas a los lados, cultivo visible; sitio para 8 figurantes. Con `lit:false` se ve al fondo la cuña iluminada de otra calle (la de `sun`).
    - `roof`: tejado plano de una casa de febrero, con la torre al fondo y la aguja acercándose o encima (según `sun`); caben héroe + 1.
    - `hand`: de pie SOBRE la viga, a media distancia entre la lámpara y la torre, las calles abajo (se tienen que contar varias cuñas con sus carteles); con `action: cheer` el héroe cuelga de la viga con las dos manos (como `climb` en `tower`).
    - `gears`: interior de la torre, de noche, un farol; pared con **12 engranajes** en fila, cada uno con la abreviatura de su mes: once de ~2 m y el de FEB de ~0,5 m, con limaduras brillantes en el suelo; un banco de trabajo. El héroe se coloca junto al engranaje pequeño. Con `fx: ["exclaim"]` + `action: stomp` (frase "I pushed it between the gears") hace falta ver una **barra de pan encajada** entre dos engranajes: clave `jam: true` o prop fijo en el set.
  - **Capacidades que hacen falta** (hoy el guion las pide y `sanitize` las descarta sin romper nada): prop **`file`** (lima: barra gris con mango de madera; el abuelo la lleva en dos planos); estado **`pale`** (piel muy clara, ojeras suaves, SIN parches ni ropa rota: febrero es pálido, no harapiento; hoy lo más parecido es `thin`, que cambia la ropa del narrador por harapos y le quita su look); prop `bread` con `prop_count` 6 ya funciona (se ven 6 panes + badge 40).
- **Aviso sobre `thin` y el narrador**: con `state: "thin"` en el héroe, el narrador pierde su ropa propia (sale gris con parches) y al quitar el estado vuelve a ser otro: en una misma historia parece un personaje distinto. Mientras no exista `pale`, el guion va sin estado y la palidez la da el color de piel del reparto.
- **Idea 5 de `ideas.md` (segunda parte de la torre)** no necesita nada del motor: solo el visto bueno de Bernat a repetir mundo.

## Nota 2026-12-16 13:50 (ejecución programada)
- [x] Set `bridge` hecho y probado (ci-test 49790391508); `fog_bridge.json` encolado. Pendiente: acción `carry` (piedra a dos manos), prop `coin_bag` con nombre, `sit` en el suelo en exteriores; el guardián DETRÁS del mostrador (hoy está delante de la ventanilla); niebla que derive despacio (W del ruido animado, coste 0).
- [ ] Revisar en Telegram el vídeo del puente: que el plano `far` (cañón con niebla) y la revelación sin niebla se entiendan sin sonido.
- [ ] Bug flujo ASMR: `git config user.name/email` se ejecuta antes de `git init` en `pack/` → "empty ident name" (log 10:56 UTC). Ponerlo después del `git init` o usar `git -c user.name=… -c user.email=… commit`.
- [ ] Set `clock` para `sun_hand.json` (petición del guionista 16-dic tarde) — siguiente set de mundo.

## Nota 2026-12-16 15:10 (ejecución programada)
- [x] Set `clock` hecho y probado (ci-test 49811682129, 73,3 s); `sun_hand.json` encolado el primero; estado `pale` y prop `file` hechos.
- [ ] Reloj: en los planos `far` la cuña iluminada se lee poco (la lámpara queda abajo a la derecha y el resto del reloj también se ve) → probar light linking (`receiver_collection` del foco = casas y cultivos de esa calle, ver render_techniques 16-dic) o bajar la luna en `far`; la aguja podría girar despacio durante el plano (ahora está quieta).
- [ ] Reloj: el primer fotograma del vídeo (entrada/tease de plan.py) salió en el set `city` genérico, no en el reloj → que la intro use el set del primer plano cuando el guion es a mano con `needs_set`.
- [ ] Coste: el trozo con los 5 `far` fue a 8,5 s/fotograma (resto 3,9-6,8). Si se repite, `far` con menos casas (las calles lejanas a 4 casas) o sin `K.mountains`.
- [ ] `produce.yml`: el `count` por defecto sigue en 5 aunque Bernat pidió 2 por tanda (16-dic 08:20); hoy se lanzó a mano con `count=2`. Cambiar el default a 2 cuando la sesión de Bernat lo confirme (no se ha tocado para no pisar a la sesión en vivo).
- [ ] CRON: la tanda de las 13:17 UTC tampoco se disparó (16-dic). Siguiente ejecución: si a las >= 05:17 o >= 13:17 UTC no hay produce de esa tanda, lanzar `workflow_dispatch` con `count=2`.
