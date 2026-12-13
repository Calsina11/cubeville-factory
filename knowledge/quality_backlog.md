# Backlog de calidad (prioridad de arriba abajo)

Feedback de Bernat (2026-12-13, primer vídeo): "buen comienzo"; mejorar fluidez, entorno, planos más abiertos que muestren más cosas, personajes que atraviesan objetos.

1. [ ] Colisiones: personajes/props atravesando muebles, paredes, otros personajes (colocar con separación mínima, comprobar cajas antes de situar al público, rutas de walk/run libres).
2. [ ] Planos más abiertos y con más contexto (más "medium/full/wide", menos closeup seguidos; encuadre con escenario visible).
3. [ ] Fluidez: interpolación más suave, keyframes cada frame en acciones rápidas, transiciones de plano con ritmo, motion blur ligero.
4. [ ] Entorno más rico: más objetos por escenario, variedad, nuevos escenarios (cocina, playa, nieve, hospital-no, supermercado, autobús, piscina...).
5. [ ] Animaciones nuevas y mejores (caminar con peso, reacciones, gestos con props).
6. [ ] Guiones: más gracia, giros mejores; estudiar los vídeos virales del formato.
7. [ ] Voz: probar otras voces Kokoro/ajuste de velocidad.
8. [ ] Animación secundaria (respiración, parpadeo de ojos con cambios de cara, rebote al aterrizar) para que se vea más vivo.
9. [ ] Gancho sonoro en el segundo 0 (golpe/whoosh) y "punch-in" de cámara en el primer plano.
10. [ ] Probar 30 fps si el tiempo de render lo permite.

## Nota hemeroteca 2026-12-13 21:00 (ejecución en modo solo-hemeroteca)
- [ ] CRON approve.yml (*/10) y produce.yml: status-now 19:37 UTC → 0 ejecuciones event "schedule" en la lista (todas push). Causas documentadas (https://github.com/orgs/community/discussions/185355, ene-sep 2026; https://devopsjournal.io/blog/2022/08/12/workflows-not-starting): schedule solo desde rama por defecto y a veces no se registra hasta un commit humano/PAT en main (los commits con GITHUB_TOKEN no disparan nada); los cron de alta frecuencia (*/5, */10) se retrasan o se descartan sin dejar rastro (un usuario vio 5 de ~76 huecos de 10 min); evitar minuto :00. Propuesta (para la sesión de código): pasar approve.yml a "7,37 * * * *" (cada 30 min, fuera de :00), añadir workflow_dispatch, y que produce.yml/await-approval siga cubriendo la escucha en tiempo real. Comprobar en la próxima tanda (14:17 o 06:17) si produce.yml aparece como "schedule". | 2026-12-13 21:45 UTC (ejecución hemeroteca): la API REST de runs SÍ responde en lectura (`gh api repos/Calsina11/cubeville-factory/actions/runs?event=schedule` → total_count 0 de 33 runs; workflows en estado active). Contexto clave: el repo se creó hoy a las 13:17 UTC y approve.yml a las 16:10 UTC, así que produce.yml aún no ha tenido ningún hueco de cron (próximo 05:17 UTC) y approve lleva ~33 huecos de 10 min sin disparar. Comprobar en la siguiente ejecución con esa misma llamada si aparece produce a las 05:17 UTC; si tampoco, la causa es el registro del schedule (hacer un commit en main desde la cuenta de Bernat o PAT, no GITHUB_TOKEN) y no la frecuencia.
- [ ] RIESGO MONETIZACIÓN YouTube (política "inauthentic content", aclarada 16-jul-2026: \"templated storylines\" no monetizan): medir y forzar variedad entre vídeos seguidos (escenario, estructura, tipo de giro, música). Ver platform_rules.md.
- [ ] Render: verificar en director.py denoise OIDN con pases Albedo+Normal, prefilter ACCURATE y seed animada (anti-flicker). Ver render_techniques.md.
- [ ] (hemeroteca 13-dic) Guion: 3 ejemplos con el 3º absurdo + número concreto en el clímax + última frase que retome la primera (bucle); filtro de premisa <10 palabras. Fuentes en script_patterns.md.
- [ ] (hemeroteca 13-dic) Montaje: sin último fotograma estático; último plano con encuadre del primero; música se corta 0,5-1 s antes del remate; SFX al final de la palabra. Fuentes en script_patterns.md / hooks.md.
- [ ] (hemeroteca 13-dic) Cámara: sacudida con dos senos + rampa 8-12 fotogramas, en posición o empty padre si hay restricción de seguimiento (render_techniques.md).
- [ ] (hemeroteca 13-dic) Probar duración ~60 s: 13 de 14 virales del formato duran 62-92 s (viral_examples.md); vigilar tiempo de render.
