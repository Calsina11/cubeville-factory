# Cubeville Factory 🏭

Fábrica automática de Shorts **"In this town…"** con personajes de bloques propios.
Todo corre gratis en GitHub Actions (repositorio público). Tú solo apruebas en Telegram.

## Cómo funciona (cada día, solo)

| Hora (España) | Qué pasa |
|---|---|
| ~06:20 | `produce` escribe **5 historias** nuevas con Gemini (sin repetir reglas) |
| ~06:25 | Voz (Kokoro), plan de planos, subtítulos palabra a palabra |
| ~06:30–07:15 | Render 3D en paralelo (20 máquinas) con Blender |
| ~07:15 | Montaje final 1080×1920 + música propia + efectos → **te llega cada vídeo a Telegram** |
| cuando pulses ✅ | `approve` (cada 10 min) lo **programa en YouTube Shorts** en la siguiente franja libre |

Franjas de publicación (hora de Nueva York, público en inglés): 08:30, 11:30, 14:30, 17:30, 20:30.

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
- `engine/` motor 3D: personajes, caras, ropa, escenarios, animaciones, cámaras (Blender/Cycles).
- `pipeline/` guiones (Gemini), voz, plan de planos, subtítulos, montaje, Telegram, Upload-Post.
- `state/` memoria: reglas ya usadas, cola de vídeos, chat de Telegram.
