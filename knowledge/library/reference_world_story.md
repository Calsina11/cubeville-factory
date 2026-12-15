# Referencia: vídeos "How to make viral 3D Roblox Shorts using Claude" y su skill (14-dic-2026)

Fuentes que pasó Bernat: vídeo de Cash Kali (xYR6AItHfFI, 171 K visitas en 5 días) + su zip `blocky-3d-story-video`
(skill de Three.js/Remotion) y vídeo de Mr omi (OtbLL6OBNE4, 1,7 M visitas). Aquí solo lo que nos sirve; nada de su
código ni de sus historias se copia (su motor es otro y sus mundos/nombres están vetados abajo).

## Qué dicen que funciona (medido por ellos sobre 10 guiones de 3,5-26 M de visitas)
- **Formato ganador = "un mundo con una ley"**. Título = la ley dicha como hecho o como aviso, 3-6 palabras, Title Case,
  un emoji al final ("Don't Cross The Blue Line", "The Ocean Pulls Back"). Nunca menciona al narrador ni el giro.
- **12 partes** (ya en `story.py` → estructura `world`): premisa en una frase · "You see," + 2-3 ejemplos · la regla
  corta · el detalle raro · narrador con la PEOR versión (y ese defecto es la herramienta del final) · mote burlón +
  frase de un padre/abuelo · el giro ("Then came…", pasa a pasado) · los fuertes fallan uno a uno · **reencuadre**
  (lo que la ley significaba de verdad; no añade magia nueva) · el acto físico (primer intento falla) · nadie es
  castigado · coda en presente con chiste de callback.
- **Ritmo de frase**: mediana 5-7 palabras, ≥25 % de ≤4 palabras, solo 1-2 largas; ~188 palabras/min; pausas ~0,36 s.
  Otro canal del mismo estilo: casi 4 palabras/s "sin aire muerto"; 14 de 20 guiones pasan a la explicación con "You see".
- **Planos**: ~35 cortes/min (media 1,65 s), plano nuevo en casi cada frase; solo corte seco o barrido. Un vídeo de 2 min = 85-87 planos.
- **Caras vivas**: la boca sigue las palabras, parpadeo, la expresión cambia en la palabra que la motiva, los ojos miran cosas.
- **Movimiento real**: quien anda se desplaza y la cámara va con él; nada de mesa entre personajes y cámara de lado.
- **Texto**: una palabra a la vez, base del subtítulo al 71 % de la altura, caras en el 45 % superior (barbilla por encima del 62 %).
- **Sonido**: voz arriba, música sostenida sin batería ~7 dB por debajo; voz y música se cortan en seco en la última
  palabra y la imagen aguanta ~1 s en silencio. Pops en apariciones (variando), whoosh en barridos, riser antes de la
  revelación, sonidos del mundo (lluvia, fuego, multitud) por regla según lo que se ve.
- **Método**: "no le pidas una opinión, hazle medir" (hojas de contacto cada 2 s, cortes, brillo/contraste/saturación por plano)
  y revisar el storyboard antes de renderizar. Eso ya lo hacemos (auditoría + fotogramas).

## Qué hemos aplicado (14-dic)
- Estructura `world` (peso 4) + reglas de ritmo en el prompt general.
- `assets/sfx/`: 10 grabaciones CC0 del zip (créditos en `credits.json`) y `assemble.world_sounds()`: lluvia bajo fx rain,
  multitud bajo crowd que celebra o huye, pop cuando entra un acompañante, splash al nadar, trueno con el gigante.
- NO usamos los 18 sonidos "del autor" incluidos dentro del .skill: no traen licencia.

## Pendiente / a decidir con Bernat
- Duración: sus vídeos buenos duran ~2 min (370-435 palabras). Los nuestros 60-80 s. Probar 1 de cada tanda a ~2 min cuesta el doble de render.
- Título con un emoji al final (ahora no lo forzamos).
- Corte seco de música+voz en la última palabra con 1 s de imagen muda (ahora: bajón de música antes del remate + boom).

## Mundos, nombres y defectos ya usados por esos canales: NO repetir
Reinos de fuego y agua con volcán; mar que se retira cada siglo; reino submarino tras una línea; piedra que reparte poderes
animales; mascotas fantasma; zombis hacia una torre de radio; poderes según tu estrella; jinete sin cabeza; batalla romana;
Titanic; llaves que abren una puerta del pueblo. Nombres: Sens, Leo, Rex, Duke, Mia, Kai, Zara, Bubbles, Tank, Finch, Nell, Bram, Pip.

## Medición en YouTube, 15-dic-2026 (búsqueda "in this town roblox animation story", desde el navegador de Bernat)
| Vídeo | Canal | Vistas | Duración |
|---|---|---|---|
| In This Town Nobody Steps on the Ground… 😧 | Gelo Stories | 17,5 M | 118 s |
| In This Town Nobody Stands Still... 😧 | Cuby Bro | 2,27 M | 129 s |
| In This Town, You Forget Everything When You Turn 12 | In This Town | 974 K | 49 s |
| In This Town, Saying Your Name Makes You Dance 💃 | In This Town - Roblox animation | 353 K | 32 s |
| The Line \| In This Town | inmytown | 281 K | 112 s |
| In This Town... Roblox story | Mega 2 | 211 K | 84 s |
- **Canales diminutos que suben HOY sacan 350-1.200 vistas en horas** (Ashwick Hollow 647, CubzyPlays 949, TownKidKip 895, Nico's Town 726). Todos llevan "roblox" en título, descripción y tags. El único sin la palabra (título "In This Town" a secas) tenía 4 vistas. **Nuestro canal (cubeville-stories, 1 suscriptor, 16 Shorts) tiene 0-14 por vídeo y no dice "roblox" en ningún sitio**: YouTube no sabe a qué público enseñárnoslo. Aplicado: tags "roblox style animation", hashtag #robloxstyle (descriptivo, no afirmamos que sea Roblox). Decisión de Bernat pendiente: usar #roblox a secas como hacen todos.
- **Guion del de 17,5 M (resumen propio, no copiar)**: regla + 6 gags visuales encadenados en 18 s → leyenda con amenaza → el narrador es NUEVO y rompe la regla sin saberlo → el pueblo reacciona, mote → 3 señales inquietantes → un vecino cae y "se lo lleva" → el alcalde (con voz propia) lo condena → la revelación lo re-explica todo y es tierna, no cruel → el vecino estaba a salvo → coda que da la vuelta a los gags del principio + remate sobre el alcalde. ~330 palabras, 2 min, tono de misterio/miedo suave con final cálido; emoji 😧 y #sad en el título.
- Aplicado a `world`: 300-340 palabras (el split renderiza 2-3x más rápido), narrador recién llegado, hilo de inquietud, frases dichas por otros personajes; peso 5.
