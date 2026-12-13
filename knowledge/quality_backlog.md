# Backlog de calidad (prioridad de arriba abajo)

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
1. [ ] Guiones: más gracia, giros mejores; estudiar los vídeos virales del formato. Usar más los sets, acciones y fx nuevos (el prompt ya los ofrece).
2. [ ] Gancho sonoro más trabajado (golpe grave al aterrizar el punch-in, a 0,4 s).
3. [ ] Figurantes paseando al fondo y vehículos en más sets (bus que pasa, barca en la playa). El tráfico de la calle ya reserva su carril (`traffic` en `sets.py`, `fx.traffic`).
4. [ ] Interacción entre personajes: chocar la mano, entregar un objeto, sentarse/levantarse (hoy cada personaje actúa en su sitio).
5. [ ] Transiciones de plano con movimiento (barrido rápido de cámara en los 3 últimos fotogramas) en momentos clave.
6. [ ] Más variantes por set (distribuciones alternativas de muebles por `set_seed`, no solo colores) y más sets: cafetería, hospital-no, cine, parque de atracciones, granja, espacio.
7. [ ] Voz: seguir afinando la interpretación (campo `delivery`).
8. [ ] Subir a 864×1536 o 1080p nativo si GitHub da runners más rápidos (hoy sería ≈ +44 % / +125 % de coste).
9. [ ] Mirada: pupilas que se mueven (hoy solo gira la cabeza) con más variantes de cara.
10. [ ] Ropa: capuchas, faldas, uniformes por set (profesor, socorrista, cocinero).

## Reglas para quien toque el motor
- Después de cambiar poses → `python engine/measure_footprints.py` (regenera `footprints.json`).
- Después de cambiar sets, acciones, cámara o colisiones → `python engine/stress_test.py 120` debe terminar con 0 intersecciones.
- Medir el coste antes de subir calidad: `--frames 10-13` vs `--frames 10-10` (ver `library/render_techniques.md`). Presupuesto: no pasar de ~7 s/fotograma de media.
