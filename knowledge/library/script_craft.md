# Oficio de guion: cómo se escribe un guion de Cubeville (para el agente guionista)

Bernat, 15-dic-2026: "las ideas me molan, pero la ejecución del guion es pobre. Aprende de guionistas que sepan enganchar. Es la prioridad."
Los guiones buenos los escribe una sesión de Claude A MANO y se guardan en `state/scripts/<slug>.json`; el modelo automático (Gemini) queda de reserva.
Ejemplo de referencia completo: `state/scripts/tower_rope.json` (léelo entero antes de escribir).

## Reglas de oro (no negociables)
1. **61-85 segundos.** La narración va a ~0,31 s por palabra: **215-265 palabras**, 26-32 frases. Menos de 61 s o más de 85 s NO se publica.
2. **Coherencia visual**: cada persona, objeto, número y estado que diga una frase se VE en su plano (reparto `cast`, `with`, `prop` + `prop_count`, `state`, `level`, `climb`). Si el motor no puede enseñarlo, cambia la frase o apunta en `quality_backlog.md` lo que falta.
3. Personajes y mundo propios; nada de marcas, famosos ni copiar historias ajenas: se copia la ESTRUCTURA, nunca la idea.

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
- Comprobar: `python - <<'PY'` → `story.sanitize(json.load(...))` sin errores, contar palabras (215-265), y previsualizar TODOS los planos: `python /…/mkplan` no existe en el repo; usa `pipeline/plan.py plan_shots` con una línea de tiempo falsa (0,3 s/palabra) y `engine/director.py plano.json out --still --preview --audit` → 0 intersecciones y mirar una hoja de contactos con Read: ¿se entiende la historia SIN sonido?
- Encolar: añadir al principio de `state/requests.json` → `{"theme": "...", "structure": "...", "script": "<slug>.json", "source": "guionista", "added": "<fecha>"}`.
