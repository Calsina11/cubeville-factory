# Cubeville Factory 🏭

Fábrica automática de Shorts **"In this town…"** con personajes de bloques propios.
Todo corre gratis en GitHub Actions (repositorio público). Tú solo apruebas en Telegram.

## Cómo funciona (cada día, solo)

| Hora (España) | Qué pasa |
|---|---|
| ~06:20 y ~14:20 | `produce` escribe **5 historias** nuevas en cada tanda (10 al día) con Gemini (sin repetir reglas) |
| ~06:25 | Voz (Kokoro), plan de planos, subtítulos palabra a palabra |
| ~06:30–07:15 | Render 3D en paralelo (20 máquinas) con Blender |
| ~07:15 | Montaje final 1080×1920 + música propia + efectos → **te llega cada vídeo a Telegram** |
| cuando pulses ✅ | `approve` (cada 10 min) lo **programa en YouTube Shorts** en la siguiente franja libre |

Franjas de publicación (hora de Nueva York, público en inglés): 10 al día, de 09:00 a 22:30 cada hora y media.

## En Telegram
- **✅ Publicar** → se programa en YouTube (te contesta con día y hora).
- **❌ Descartar** → no se publica nada.
- Escribe **/estado** al bot para ver pendientes y programados.

## Ajustes (`config.json`)
- `stories_per_day`: historias al día (el cron usa 5).
- `post_slots` / `post_timezone`: horas de publicación.
- `upload_post_profile`: `auto` = el perfil de Upload-Post que tenga YouTube conectado.

## Secretos (Settings → Secrets → Actions)
`GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `UPLOAD_POST_API_KEY`.

## Generar ahora mismo
Pestaña **Actions → produce → Run workflow** (puedes elegir cuántas historias).

## Estructura
- `engine/` motor 3D (Blender 5.3 + Cycles en CPU, 720×1280):
  - `director.py` plano JSON → fotogramas (coloca héroe y público, resuelve cámara, anima, efectos, render).
  - `build.py` materiales, geometría por lotes (`Batch`), personajes y props · `textures.py` caras y estampados (cairo).
  - `kit.py` luces, cielos y piezas de decorado · `sets.py` 15 escenarios (street, bleachers, classroom, bedroom, park, gym, stage, shop, kitchen, supermarket, beach, snow, bus, pool, office).
  - `actions.py` 35 acciones como funciones de pose + animación secundaria · `camera.py` solver de cámara · `collide.py` colisiones · `fx.py` partículas.
  - Herramientas: `python engine/director.py plano.json out --still --preview [--audit] [--strip 8]`,
    `python engine/stress_test.py 120` (auditoría de intersecciones, debe dar 0), `python engine/measure_footprints.py` (tras cambiar poses).
- `pipeline/` guiones (Gemini), voz, plan de planos, subtítulos, montaje, Telegram, Upload-Post.
- `state/` memoria: reglas ya usadas, cola de vídeos, chat de Telegram.
