# render_techniques

Técnicas de Blender/Cycles, animación, cámara, iluminación y montaje que usa el motor, con su coste medido.
Formato de ficha: **fecha · fuente · qué dice · cómo lo aplicamos · coste**.

Cómo se mide el coste: `python engine/director.py plano.json out --frames 10-13` frente a `--frames 10-10` → segundos por
fotograma sin el arranque. En esta máquina de pruebas (2 núcleos) los tiempos salen casi iguales a los del runner de GitHub
(4 vCPU): motor v1 ≈ 5,5 s/fotograma a 540×960 (40 min por trozo en CI).

## Render

### Fast GI "REPLACE" (oclusión ambiental en vez de rebotes) — 2026-12-13
- Fuente: manual de Cycles (Render ▸ Light Paths ▸ Fast GI Approximation) + mediciones propias.
- Qué dice: tras el primer rebote, Cycles sustituye la iluminación global por AO contra el color del mundo.
- Aplicación: `render_settings()` → `use_fast_gi`, `fast_gi_method='REPLACE'`, `ao_bounces_render=1`, distancia AO 8.
  En interiores el mundo es un color cálido plano (`kit.indoor_light`) porque solo alimenta ese término ambiental.
- Coste: aula 8,2 → 4,0 s/fotograma (−51 %). Es lo que paga el salto a 720p y a 30 fps. Aspecto: sombras de contacto limpias, look de juguete.

### 720×1280 a 30 fps en vez de 540×960 a 24 fps — 2026-12-13
- Aplicación: resolución por defecto en `render_settings()`; `fps` en `config.json` (lo leen `plan.py`, el director y el montaje);
  el montaje escala a 1080×1920 (lanczos + unsharp 0,45). 30 fps encaja en pantallas de 60 Hz (cada fotograma 2 refrescos); 24 fps da tirones.
- Coste medido en CI (run 49160020655, historia de 76 s, 1.834 fotogramas a 24 fps, 4 trozos): 30,5 · 30,6 · 44,7 min por trozo
  → 4,0–6,0 s/fotograma según el runner que toque (v1: 40 min, ≈ 5,1 s/fotograma a 540p). A 30 fps hay un 25 % más de fotogramas:
  medido en el run final 49166304130 (2.294 fotogramas): 38 · 51 · 59 · 55 min por trozo, sin errores; muy lejos del límite de 180 min.
- Probado y descartado: 864×1536 (×1,44 píxeles → sumado a los 30 fps se iría a ≈ 55–80 min por trozo, casi el doble que v1).
- El arranque de cada plano baja de 8–26 s a 5–9 s. Variables para experimentar: `CV_RES`, `CV_SAMPLES`, `CV_FASTGI=0`, `CV_BOUNCES`.

### Emisivos sin muestreo de luz — 2026-12-13
- Qué dice: cada material emisivo entra en el árbol de luces; con 6 muestras eso es ruido y tiempo.
- Aplicación: `build.mat(emit=…)` pone `emission_sampling='NONE'`: bombillas, pantallas y ventanas se ven brillar, pero
  iluminan las luces reales (área/sol/foco) colocadas al lado. Coste: −7 % en interiores, menos parpadeo tras el denoise.

### Geometría estática por lotes — 2026-12-13
- Aplicación: `build.Batch` acumula miles de cajas/cilindros/esferas en 3–5 mallas (una por tamaño de bisel) con un único
  modificador Bevel por malla. Los personajes comparten datos de malla y solo cambian materiales por objeto.
- Coste: construir un set pasa de 2–15 s a 0,1–0,2 s y la sincronización por fotograma apenas crece aunque el set tenga 10× más piezas.

### Motion blur — 2026-12-13
- Medido: no cuesta nada apreciable (8,55 vs 8,69 s). Shutter 0,32 (antes 0,35).

## Materiales

### Texturas procedurales de dos tonos — 2026-12-13
- Aplicación: `build.tex_mat(kind, c1, c2)` con nodos Noise/Brick/Checker en coordenadas de objeto: césped con manchas,
  tablones, baldosas, ladrillo, arena, agua. Sin imágenes ni rayos extra → coste ≈ 0. Rompe los planos lisos grandes.
- Metal/espejo: `mat(metal=1, rough=0.04)` (espejo del gimnasio, trofeo) funciona con 1 rebote glossy.

## Iluminación

### Tres luces por plano — 2026-12-13
- Exterior (`kit.outdoor_light`): sol principal desde detrás de la cámara, **contraluz** (sol en dirección contraria, 40 % de
  energía) que recorta a los personajes, y relleno suave casi sin sombra. Atardecer = sol bajo naranja por detrás + relleno frío.
- Interior (`kit.indoor_light`): área en el techo (clave), área frontal fría (relleno), área detrás-arriba del héroe (contraluz),
  más una luz de ventana por set. Energías proporcionales al área de la sala. Noche = mismas luces más bajas y tintadas.
- Cielo: degradado de 4 paradas + nubes de esferas (emisión 0,25 para que no se ensucien), estrellas y luna de noche, disco solar al atardecer, colinas.

## Animación

### Poses como funciones + capas — 2026-12-13
- Aplicación: cada acción es `f(c, t) -> pose` (`engine/actions.py`); `animate()` la muestrea en **cada fotograma** y añade
  respiración, arrastre de cabeza y brazos con la velocidad vertical, seguimiento de mirada con retardo (22 %/fotograma),
  squash & stretch (escala de la raíz) y variación por personaje (velocidad, amplitud, fase, retardo de reacción 0–0,4 s, espejo, variante).
- Easing: `gesture()` = anticipación (−12 %) + `back()` con sobrepaso; `spring()` para sustos; nunca movimientos lineales.
- Caminar sin patinar: zancada = velocidad / cadencia, la cadera baja `ANK·(1−cos a)` y el zapato gira en el tobillo para quedar plano.
- Agacharse sin rodillas: si la cadera baja, las piernas se abren lo justo para que los zapatos sigan en el suelo (antes se hundían).
- Parpadeo y habla: se intercambia el plano de la cara (`face_track`): `_blink` 3 fotogramas cada 1,3–3,2 s; `_talk` sobre los
  tiempos reales de las palabras que da `plan.py` en `speech`.
- Continuidad: `start` (tiempo del guion) mantiene la fase de los ciclos entre cortes; `act_t` evita repetir un gesto al cambiar de ángulo;
  `part` reparte un mismo paseo entre varios planos.

## Cámara

### Solver con candidatos — 2026-12-13
- Aplicación: `camera.plan` prueba cada tipo de plano en varios acimuts/alturas/distancias y se queda con el primero que
  (a) cabe en la sala, (b) no está dentro ni pegado a nada, (c) ve la cara del sujeto sin obstáculos. Si un travelling lateral
  rozaría una estantería se cambia por un push.
- Encuadre vertical: titular ocupa el 21 % superior y los subtítulos el 66–73 %, así que la cara va al 40–46 % de la altura.
- Movimientos: todos con ease in/out; travelling que sigue al personaje al andar/correr; grúa en los planos generales;
  plano de reacción del público desde el lado del héroe; **gancho** del primer plano = punch-in de 0,42 s con sobrepaso + personaje que "salta" a cuadro.

## Colisiones

### Huellas medidas + auditoría — 2026-12-13
- `engine/measure_footprints.py` hornea cada acción (8 variantes, espejo, sentado) y guarda en `footprints.json` el rectángulo
  real que ocupa (ancho, alcance delante, alcance detrás). El director coloca a todo el mundo con esas huellas (SAT 2D).
- El público usa brazos "tight" (suben por delante en vez de por los lados): la mitad de espacio por persona.
- `engine/stress_test.py N` construye N planos aleatorios (15 sets × 35 acciones × 8 cámaras) y compara las cajas orientadas 3D de
  cada pieza de cada personaje contra el decorado y contra los demás. Resultado actual: 0 intersecciones en 400+ planos.
  **Ejecutarlo después de tocar sets, acciones o cámara** (tarda ~3 min con 100 planos, no renderiza).

## Montaje

### Bloom barato en ffmpeg — 2026-12-13
- Aplicación: `assemble.py` separa una copia a 1/4, se queda con las luces altas (`curves`), la desenfoca (`gblur`) y la
  mezcla en modo screen al 35 % **en RGB** (`format=gbrp`; en YUV tiñe de morado). Coste despreciable frente al compositor de Blender.

## Fichas de hemeroteca (pendientes de aplicar)

- 2026-12-13 · https://irendering.net/blender-cycles-denoising-animation-oidn-optix/ (16-nov-2026, act. 2-dic) + https://studio.blender.org/blog/denoising-sprite-fright · Parpadeo (flicker) del denoiser en animación = pocas muestras: el denoiser "adivina" distinto cada fotograma. Recomendado: OIDN con pases Albedo+Normal, Prefilter Accurate; "Use Animated Seed" activado; Noise Threshold típico 0,1-0,001; "fix the noise first, then denoise". Blender Studio: con cámara en movimiento el patrón de ruido se desliza; triplicar muestras apenas ayudó; doblar resolución y bajar muestras mejoró el detalle pequeño; OIDN no hace denoise temporal. · APLICAR en director.py: comprobar que usamos denoising_input_passes='RGB_ALBEDO_NORMAL', prefilter ACCURATE y seed animada; si hay flicker en paredes lisas, bajar adaptive_threshold antes que subir samples. Coste: casi nulo (los pases auxiliares son baratos).
- 2026-12-13 · https://www.strayspark.studio/blog/blender-camera-shake-guide-2026 (6-jun-2026) · Cámara en mano sutil: modificador Noise de F-curve en los canales de rotación con Phase distinta por canal y Strength pequeña, o un driver por fotograma (radianes): 0.004*sin(#frame*0.20) + 0.0015*sin(#frame*1.30+2.0), con término noise() para que no sea periódico; entrada suave de 8-12 fotogramas. OJO: una restricción Track To sobrescribe la rotación cada fotograma (la sacudida de rotación no se ve; la de posición sí). · APLICAR en director.py (hoy amp 0,05 "shake" / 0,012 resto en la línea ~155): si la cámara usa restricción de seguimiento, aplicar el ruido a la posición o a un empty padre; dos senos de frecuencias no múltiplos + rampa de entrada en vez de ruido uniforme, para que el movimiento se sienta de operador y no tembloroso.

Nota de la sesión del motor v2 (2026-12-13): ya usamos OIDN con Albedo+Normal; siguen pendientes prefilter ACCURATE (medir coste) y `use_animated_seed`. La sacudida de cámara ya es suma de senos de frecuencias no múltiplos aplicada a la posición (`camera.py`), con decaimiento en los planos `shake`.

## Whip pan (barrido) entre planos — 2026-12-14
- Fuentes: https://www.capcut.com/features/how-to-make-a-whip-pan-transition-capcut-workflow (19-oct-2026): "a quick rightward exit followed by a similarly directed entrance can feel more coherent than opposing movements"; no usarlo en todos los cambios de escena; acortarlo si el desenfoque tapa la acción. https://www.premiumbeat.com/blog/create-seamless-transitons-whip-pan/ (5-abr-2018): barrido de salida de un plano + barrido de entrada del siguiente → un único "woosh"; desenfoque direccional horizontal sobre el movimiento.
- APLICADO (rama whip-pans, 14-dic): `plan.py` marca 1-3 cambios de frase por vídeo (nunca el gancho, ni silencios, ni el remate); `camera.py` gira solo el punto de mira (~4 fotogramas a 30 fps, aceleración cuadrática, mismo sentido a ambos lados) → la posición de cámara no cambia, así que no hay colisiones nuevas; `assemble.py` añade un smear horizontal (caja de hasta el 9 % del ancho) en esos fotogramas y un whoosh justo antes del corte. Coste de render: 0.

## Figurantes de fondo — 2026-12-14
- https://digitalproduction.com/2024/09/23/lightweight-crowds-people-going-places (23-sep-2024) · Add-on 'People Going Places': agentes movidos por partículas, avisa que no sirve para primeros planos. · https://history.siggraph.org/wp-content/uploads/2022/09/2017-Talks-Mourino_Populating-the-Crowds-in-Ferdinand.pdf (Blue Sky, SIGGRAPH 2017) · Quitan los agentes fuera del encuadre ampliado antes del render y los separan por distancia a cámara. · https://www.cgchannel.com/2024/11/check-out-blender-crowd-animation-add-on-population-2 (21-nov-2024) · Population 2: caminos dibujados recorridos en ambos sentidos y espaciado irregular. · APLICADO (rama walkers, 14-dic): 0-2 paseantes por plano en playa y parque, ruta recta reservada en el mundo de colisiones ANTES del público, sentido y velocidad (2,1-2,9 m/s) aleatorios, zancada ajustada a la velocidad (a_walk ya evita patinar), 35 % miran a cámara al pasar. Pendiente: calle (las farolas y árboles de la acera del fondo dejan <4 m libres; el personaje mide 3,8 m de ancho con brazos) y culling de los que quedan fuera de plano.


## Denoise en animación (OIDN) — 2026-12-14
- 2026-12-14 · https://irendering.net/blender-cycles-denoising-animation-oidn-optix/ (16-nov, act. 2-dic-2026; comprobado contra el manual de Blender el 25-nov) · OIDN con pases Albedo+Normal; para fotogramas finales recomienda Prefilter **Accurate** y Quality High (Prefilter Fast pierde detalle); contra el parpadeo: bajar Noise Threshold o subir muestras, "Use Animated Seed" (Sampling > Advanced), Scrambling Distance en automático/apagado, revisar 3-4 fotogramas seguidos. Guardar el pase Denoising Data en EXR multicapa permite re-denoisear en el compositor (Noisy Image + Denoising Normal/Albedo). · APLICAR (pendiente, turno de código): nuestro `render_settings` usa 6 muestras, adaptive_threshold 0,05 y `denoising_prefilter = 'FAST'`, sin semilla animada. Probar `denoising_prefilter='ACCURATE'` (coste: solo CPU del denoise por fotograma, medir) en un plano de interior con caras (donde más se nota el 'plástico'); NO activar semilla animada sin prueba: a 6 muestras con semilla fija el residuo es estático (no parpadea) y con semilla animada podría hervir. Comparar 4 fotogramas seguidos con ffmpeg.

## Anticipación, squash & stretch y acción superpuesta — 2026-12-14
- 2026-12-14 · https://www.gamedeveloper.com/production/the-12-principles-of-animation-in-video-games (13-may-2019, referencia clásica) · Anticipación: agacharse antes de saltar, brazo atrás antes de golpear; poca = sin peso, demasiada = lento; acciones grandes, anticipación más larga. Squash & stretch: estirar en vertical en la fase rápida del salto, aplastar en el aterrizaje, conservando volumen (si estira en Y, encoge en X); en rigs sin deformación se puede escalar la pieza entera en despegue y aterrizaje. Acción superpuesta: cabeza y torso lideran, el brazo va detrás; error típico = que todas las partes empiecen y lleguen a la vez. Follow-through: mantener la pose fuerte tras la acción. · APLICAR (actions.py, coste de render 0): (1) 3-4 fotogramas de agacharse (torso −8 % Z, +4 % X) antes de saltos/correr/celebrar; (2) escala del cuerpo-bloque 1,08/0,96 en despegue y 0,9/1,05 al aterrizar con vuelta en ~4 fotogramas; (3) desfasar 2-3 fotogramas brazos y cabeza respecto al torso en gestos (saludar, señalar), en vez de claves simultáneas. Encaja con 'Poses como funciones + capas' (desfase = retrasar el parámetro t por capa).

### Blender 5.3 (10-nov-2026): nada nuevo que acelere nuestro Cycles CPU — 2026-12-14
- Fuentes: https://phoronix.com/news/Blender-5.3-Released (10-nov-2026), https://www.cgchannel.com/?p=180007 (11-nov-2026), https://digitalproduction.com/2026/11/11/blender-5-3-splat-happens-and-everything-else-gets-better/, https://irendering.net/blender-5-3-cycles-gpu-rendering/ (11-dic-2026).
- Qué dice: novedades de Cycles = dispersión y anisotropía en transmisión (Principled/Glass) y splats gaussianos; el denoiser DLSS 4.5 Ray Reconstruction es SOLO para el viewport y solo NVIDIA RTX ("works in the viewport only"); ningún cambio de OIDN, muestreo ni motion blur en esas notas. Vulkan por defecto afecta a la interfaz/EEVEE.
- Aplicación: no hay mejora de velocidad gratis por subir de versión; seguimos con bpy 5.3.1 + OIDN y el presupuesto actual. No perder tiempo probando DLSS en los runners (sin GPU). Coste: 0.

- 2026-12-14 · https://www.animationapprentice.org/blog/how-to-animate-eye-darts.html (5-oct-2025) + https://www.animationmentor.com/blog/tutorial-animate-blinks-eye-movement/ (22-sep-2025) · Los ojos CG "look dead if they go still": se mantienen vivos con *eye darts* "super quick – ideally with no in-betweens at all", saltando a la nueva pose con un fotograma de amortiguación; si se mueven demasiado "look soft and floaty". Parpadeo: 3-5 fotogramas cerrando, breve pausa, 2-4 abriendo; más lento si cansado/triste, rápido si nervioso; "blinks frequently coincide with head turns and shifts in focus"; mirada fija con pocos parpadeos = miedo. · Aplicado 14-dic (rama `eyes`): miradas de lado `lookl/lookr` como cambio de textura instantáneo (sin intermedios, como pide la fuente), 0,35-0,9 s, en el héroe (más probable con smug/neutral/angry/shock/scared) y en el público que no está ya mirando a cámara. Pendiente: parpadeo al empezar un giro de cabeza y menos parpadeos en caras `scared`.

## Transiciones: zoom-through y saturación — 2026-12-14
- 2026-12-14 · https://www.capcut.com/create/video-transition-trends-viral-short-form-edits (29-jun-2026, copia de 27-oct-2026) · Familias que "still work": match cuts / object wipes (si están mal alineados parecen baratos), cortes rítmicos tipo snap/flick/blink y "hand-cover reveal" (si aparece en varios nichos, ya está saturado), y micro-bucles + reacciones de 1 s ("rising"). Aviso: "Once viewers can predict the wipe, flick, or zoom…" deja de funcionar; lo que muere es la versión repetida. Sin cifras. · Aplicado: zoom-through (punch-in 1→1,45 con desenfoque radial de 8 muestras al salir y aterrizaje suave al entrar, whoosh + golpe) solo en 1-2 cambios de frase por vídeo, en posiciones aleatorias, nunca junto a un whip-pan, el gancho, un silencio o el remate (`plan.py` zoom_out/zoom_in, `assemble.py` `_zoomblur`). Coste de render 0 (montaje). Descartado el "wipe the lens"/mano que tapa la cámara (hand-cover = saturado).

## Entrada aérea a la ciudad, reparto y planos de grupo — 2026-12-14
- **Dive**: un solo plano, sin corte. Cámara desde (x*0,3±2, y−84, z+52) con ease cúbico hasta el encuadre normal en ≤1,35 s; el set `city` deja una avenida libre en −Y para que la trayectoria no atraviese nada. Motion blur de Cycles hace el resto. El coste lo marca la geometría del set (instancias de casas), no el movimiento.
- **Escala**: una casa creíble mide ≥2× el personaje hasta el alero; con 1× parece maqueta. Escalar las casas existentes (`house(s=2.0)`) y alejarlas da "ciudad" sin geometría nueva.
- **Acompañantes**: huecos a ±dx del héroe ordenados por |dy| pequeño (si no, el niño queda tapado); huella del héroe en modo estrecho salvo caídas/giros/baile; las líneas de visión ignoran a "with*".
- **Grupo**: distancia mínima = ancho·(16/9)·lente/36; cámara casi frontal (spread×0,3); nada de travelling lateral (saca a alguien de cuadro) → push.
- **Público delante**: en planos de grupo se ocultan los figurantes dentro de un cono lente→grupo (perp < 1,1 + 0,2·dist). Más barato y fiable que subir la cámara.
- 2026-12-14 · https://www.npr.org/2024/09/24/g-s1-23951/monkeys-spinning-youtube-tiktok-viral-social-media-music (24-sep-2024) · El "tin-tin" de los vídeos tontos es sobre todo "Monkeys Spinning Monkeys" (Kevin MacLeod): melodía ligera y tintineante de flautas sintetizadas sobre un bajo saltarín; la musicóloga Paula Harper lo liga a la música cómica del s. XVIII y al carrusel/circo; fácil de loopear; la mitad de todas las escuchas de MacLeod (~2.000 obras). · APLICADO 14-dic: mood `whimsy` en audio.py (carrusel propio, no una copia de la pista).
- 2026-12-14 · https://incompetech.com/music/royalty-free/faq.html (sin fecha, © 1997-2026) · Las pistas de MacLeod se pueden usar y monetizar en YouTube con licencia CC BY 4.0 si la descripción lleva "Title Kevin MacLeod (incompetech.com) / Licensed under Creative Commons: By Attribution 4.0 / https://creativecommons.org/licenses/by/4.0/"; sin atribución hay que comprar licencia. La FAQ no aclara Content ID. · Seguimos con música procedural propia (riesgo 0). Si algún día se usa una pista real de MacLeod, approve.py debe añadir el bloque de atribución.
- 2026-12-14 · https://splice.com/blog/?p=40993 (25-jun-2026, mod. 6-ago-2026; blog de vendedor de samples) · Música de "dramedy": el pizzicato es "the reigning champion"; mallets (marimba, vibráfono, glockenspiel, xilófono); "around 90 BPM" para empezar; mucho espacio entre notas, forma ABA, capa nueva cada 4 compases, final en tónica sostenida. · APLICADO 14-dic en `_music_whimsy`: 96-112 BPM, pizzicato oom-pah + glockenspiel, frases A A' B A, capa nueva cada 4 compases (shaker, flauta, brillo de octava). Pendiente: acorde final sostenido tras el remate.
- 2026-12-14 · https://dev.to/cartney/vertical-video-composition-for-drama-the-2026-guide-567l (~14-jun-2026; blog personal, fiabilidad media; el "+34 %" es un test interno sin método) · En 9:16 no centrar: tres bandas verticales (primer término 0-30 % de la altura, acción 40-70 %, fondo 80-100 %); en planos de dos, uno abajo-izquierda y otro más atrás arriba-derecha; empujes de cámara en Z mejor que travellings laterales. · Planos de grupo (`camera.plan(group=)`): escalonar en profundidad (héroe delante, acompañantes detrás) en vez de en fila; dolly-in en el clímax.
- 2026-12-14 · https://morphic.com/resources/how-to/microdrama-scene-blocking (sin fecha, © 2026; vendedor, poco contenido) · Diálogo vertical: two-shot "one near and one deeper in the room"; over-the-shoulder con una tira fina de hombro en el borde; respetar la línea de 180° y reutilizar las "formations" del reparto cuando la escena vuelve. · Guardar la formación del reparto por set y reutilizarla si la historia vuelve al mismo sitio (continuidad); comprobar que las cámaras de una escena no cruzan la línea de 180°.

## Cámara en mano sutil (Noise sobre un Empty padre) — 2026-12-14
- 2026-12-14 · https://yelzkizi.org/how-do-i-create-a-handheld-camera-effect-in-blender/ (10-ene-2025, act. 27-ene-2025; FIABILIDAD BAJA, promocional y sin valores numéricos) + https://www.blendernation.com/2021/04/08/quick-tip-handheld-camera-shake-effect-with-f-curve-modifiers/ (8-abr-2021, solo vídeo) · Técnica: modificador F-Curve "Noise" en canales de location/rotation; para mantener el movimiento limpio, poner el temblor en un Empty padre de la cámara (el travelling va en la cámara, el temblor en el padre); bajar Strength si exagera, subir Scale si parece robótico; el motion blur lo suaviza. · Nuestro director.py no tiene ningún temblor (grep "shake/noise" = 0): las cámaras son perfectamente rígidas, lo que da un aire "de render". Propuesta de backlog: temblor de mano MUY leve (rotación ~0,2-0,4°, escala de ruido 30-60 fotogramas; valores propios a calibrar con --still) solo en planos de reacción/close-up, y un golpe corto (shake de 6-8 fotogramas) en los "huss"/sustos. Coste de render: cero (solo animación de cámara).

## Coste de render: lo que pesa es la máquina, no el set — 2026-12-15
- 2026-12-15 · medición propia: logs por plano del ci-test 49391594084 (rama ci-results, `2-render-*/render_*.log`) + banco local (`engine/director.py --frames 10-13`, 2 núcleos Xeon 2,1 GHz) · Mismo vídeo, trozos equilibrados por fotogramas (529-557 cada uno): el trozo 2 hizo TODOS sus planos (dormitorio, tienda, ciudad, calle) a ~3,7 s/fotograma y tardó 34 min; los trozos 0 y 3 hicieron los mismos tipos de plano a ~7,5 s/fotograma (70-72 min), también la calle y la ciudad. Los 4 usan 4 núcleos (user/real ≈ 3,9). En local, dormitorio de noche, dormitorio de día, cocina de noche y calle de día cuestan lo mismo (41,0 / 41,8 / 43,7 / 42,4 s por 4 fotogramas). · Lo que anotamos el 14-dic ("abaratar dormitorio de noche") era falso: la diferencia ×2 es del runner de GitHub (CPU distinta o vecinos ruidosos). Desde hoy `run_story.py` escribe el modelo de CPU y los s/fotograma de cada trozo en el log para confirmarlo. Implicación: el tiempo de una tanda lo marca el runner más lento; un vídeo de 71 s puede ir a 72 min por trozo sin que haya nada que optimizar en la escena (margen hasta el límite de 180 min: ×2,5).
- 2026-12-15 · https://projects.blender.org/blender/blender/issues/108558 (2-jun-2023) + https://projects.blender.org/blender/blender/issues/105550 (mar-2023) + https://developer.blender.org/docs/release_notes/3.5/cycles/ + https://devtalk.blender.org/t/gsoc-2022-many-lights-sampling-in-cycles-x-feedback-thread/24773?page=9 · Con el light tree (activo por defecto desde 3.5), cada triángulo emisivo es una luz más: "a cube with 12 triangles, is 12 lights in the light tree"; construir el árbol era monohilo y con muchos emisivos el preproceso se dispara (5 min 29 s frente a 2 s en una escena de prueba); la heurística activa el muestreo de emisión a partir de cierta intensidad; los desarrolladores recomiendan "Emission Sampling" = None para emisores decorativos. · Ya lo tenemos (`build.mat`: emission_sampling='NONE' para todo lo que brilla salvo con CV_EMIS); las guirnaldas de 18 esferas no cuestan nada extra. No tocar: no hay ganancia pendiente por ahí.

- 2026-12-15 · https://developer.blender.org/T96475 (tarea #96475, archivada; Blender 3.1, 2022) + https://www.blendernation.com/2023/04/02/how-to-fix-black-overlapping-faces-in-blender-cycles/ (2-abr-2023, solo vídeo) · Desde la "Ray Tracing Precision" de Cycles 3.1, la geometría que se solapa en el mismo plano puede salir NEGRA en CPU/CUDA (OptiX no); los desarrolladores lo consideran "a documented trade-off of the new method", no un bug, y no hay interruptor. Soluciones de usuarios: separar un poco las superficies (desplazamiento/offset), fundir mallas solapadas, mover posiciones al azar. · NOS PASÓ: en la entrada aérea a la ciudad (ci-test 49423531663, fotograma 0) el cruce de la avenida con la calle y=-52 salía como un cuadro negro (dos cajas de carretera con la cara superior a la misma altura). Arreglado separando las calles que se cruzan 3-6 mm en altura (`sets.set_city`, 15-dic). REGLA para el motor: dos superficies que se solapan nunca a la misma altura; el que añada suelos/carreteras/alfombras que se crucen debe escalonarlos ≥3 mm.
- 2026-12-15 · https://www.blendernation.com/2026/05/28/how-to-fix-bad-walk-cycles/ (28-may-2026) · La nota solo enumera los fallos típicos de un ciclo de andar (rigidez, peso y equilibrio, timing/spacing, rotación opuesta de cadera y hombros, rodar del pie en el contacto); los valores concretos están en el vídeo embebido (no visto). · Checklist para `actions.py` walk: rotación de hombros opuesta a la cadera y bajada del cuerpo en el contacto; comprobar en un --still de 4 fotogramas antes de tocar nada (no hay cifras con fuente hoy).

## Interacción entre dos personajes (choca esos cinco, apretón) — 2026-12-15
- 2026-12-15 · https://www.animationmentor.com/?p=91941 ("How to Animate Characters Hugging", 26-ene-2026, blog de escuela; autor de Outfit7) · El contacto se resuelve con un locator por punto de contacto (pecho, cada mano) y un constraint cuya influencia se anima 0 → 1 en el contacto → 0 al soltar; antes de soltar se iguala la pose libre para que no haya salto; revisar desde varias cámaras y añadir transferencia de peso y un pequeño rebote. Sin cifras de fotogramas. · Nosotros no usamos constraints: colocamos al compañero por cinemática directa de la mano (`actions.contact_hand`) para que las manos coincidan a alcance máximo, y la auditoría mide la penetración mano-mano. Si algún día hay agarres largos (abrazo, llevar algo entre dos), usar el empty de contacto con Child Of 0→1→0.
- 2026-12-15 · https://www.animatorisland.com/?p=2748 ("Studying the Masters: The Touch", 28-abr-2014, opinión) + https://animationmentor.com/?p=39163 (Shawn Kelly, "Contrast, Part 2: Timing", 7-nov-2018) · El contacto hay que sostenerlo para que se lea (un toque rápido no funciona igual); squash exagerado en el contacto y pequeño recoil al separarse venden el impacto; contraste de timing (pausa → golpe) y en escenas de dos, uno "gana" el momento. Sin cifras. · Aplicado hoy: el choque de manos dura ~6 fotogramas (antes ~3) con squash del cuerpo y bajada de cadera en el golpe; el brazo baja enseguida y entra el bote de alegría (recoil).
- 2026-12-15 · https://www.animatorisland.com/?p=2053 ("Twinning 102", 2013, act. 5-feb-2017) + https://escapestudios.ac.uk/news-and-blog/why-characters-shouldn-t-look-at-the-camera (11-mar-2025, Escape Studios) · Evitar el "twinning" (poses espejo exactas): 3/4, cabezas inclinadas distinto, un lado ligeramente retrasado. Los personajes deben mirarse entre sí; mirar a cámara rompe la cuarta pared y se usa "sparingly". · Nuestra pareja está en espejo exacto (misma función de pose): pendiente variar la mano libre/inclinación de cabeza del compañero. Mirada: hoy miran a medio camino entre el compañero y la cámara (35 %) para que no se pierdan las caras en perfil, y a cámara tras el choque; valorar que solo el narrador mire a cámara.
- 2026-12-15 · https://www.blendernation.com/2019/07/04/daily-blender-tip-306-characters-giving-objects-to-each-other/ (Jan van den Hemel, 4-jul-2019; vídeo https://youtu.be/zXnP5kwmGps) · La forma estándar en Blender de que un personaje entregue un objeto a otro: "Just use two constraints!" (un Child Of a cada mano y se anima la influencia: 1→0 en una mano y 0→1 en la otra en el mismo fotograma, con Set Inverse para que no salte). · Cómo lo aplicamos (15-dic, `interact: "give"`): en vez de constraints (nuestro bake fotograma a fotograma no los necesita) usamos dos copias del prop, una en cada mano activa, con visibilidad con clave en el fotograma de entrega (CONTACT_T+0,06 s) y la copia del receptor arrancando en la MISMA matriz mundial que la del dador y deslizándose a su mano en 4 fotogramas (equivale al Set Inverse + blend de influencia). Lección de la auditoría: con props grandes (balón r=0,45) el brazo del dador atravesaba el objeto en la transición → el dador suelta en cuanto hay contacto (retirada desde CONTACT_T+0,03 s) y deslizamiento corto (4 fot.).
- 2026-12-15 · https://digitalproduction.com/2026/11/11/blender-5-3-splat-happens-and-everything-else-gets-better/ (11-nov-2026, act. 11-dic) + https://phoronix.com/news/Blender-5.3-Released (10-nov-2026) · Ampliación de la ficha de 5.3: el compositor trae una pila de efectos (Bloom, Chromatic Aberration, Film Grain, Vignette); el denoiser nuevo DLSS 4.5 es solo GPU NVIDIA (driver ≥620); ningún cambio de OpenImageDenoise ni de rendimiento de Cycles en CPU (la única cifra CPU es Kuwahara +25-30 %); animación: copiar/pegar en espacio mundo. · Cómo lo aplicamos: nada que cambie en el render de los runners (CPU); el bloom/viñeta lo seguimos haciendo en ffmpeg (`assemble.py`), que es más barato que componer en Blender por trozo. No subir de versión por rendimiento.
## Abrazo de lado / brazo por los hombros (sidehug) — 2026-12-15
- 2026-12-15 · https://posemy.art/blog/how-to-draw-believable-hugging-poses/ (Pia Capuyan, act. 23-abr-2026) + https://www.animationmentor.com/blog/tutorial-animating-big-and-small-characters/ (28-jul-2026) · En un abrazo "a little overlap is acceptable" en cuerpos blandos, pero si pecho y pelvis se hunden hay que separar los modelos y reajustar brazos e inclinación de cabeza; la cabeza contra el hombro del otro, no dentro; dejar holgura para ropa y accesorios; comprobar manos desde detrás, arriba y abajo; pies en el suelo. Animation Mentor: no disparar las dos manos a la vez ("read as twins"), solapar cabeza → tronco → brazos y anclar la pose antes y después del gesto. · Cómo lo aplicamos (hecho hoy, `interact: "sidehug"`): nuestros brazos son cajas rígidas de 0,68 m y no pueden rodear un torso de 1,7 m, así que el abrazo es de lado tipo foto: el compañero 1,3 m por delante y 2,1 m al lado (2,45 m con chistera o velo, +0,3 m de fondo con velo) para que su cabeza al girarse y los sombreros no toquen el brazo; brazo del héroe horizontal hacia atrás por detrás de su nuca; el compañero se arrima un tiempo después (0,11 s), saluda con el brazo de fuera y ambos se balancean EN FASE (el compañero va reflejado → su balanceo lleva signo contrario). Los dos miran a cámara. Coste de render 0. Auditoría: 48 planos forzados (40 con abrazo colocado, 8 sin sitio → plano normal) → 0 intersecciones; stress general de 60 planos → 0.
