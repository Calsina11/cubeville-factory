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
