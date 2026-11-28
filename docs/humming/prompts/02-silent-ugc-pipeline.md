# Tarea: portar "silent-ugc" como pipeline nativo de OpenMontage

## Prerrequisito

Esta tarea va **después** de `docs/humming/prompts/01-wavespeed-provider.md` (Fase 1 del plan `docs/humming/PLAN.md`; léelo primero). Necesitas:
- **Edición de imagen con imágenes de referencia:** `google_imagen` ya la soporta con `image_paths` y modelos nativos de Gemini (Nano Banana). Como alternativa, `grok_image`, `kling_official_image` o `atlas_image`.
- **Video con video de referencia, para la transferencia de movimiento:** `wavespeed_video` con `operation: reference_to_video` (Seedance 2.5). Como alternativa, `atlas_video`, `seedance_video` (fal) o `seedance_ark`.

Diseña el pipeline contra los **selectores** (`image_selector`, `video_selector`), con WaveSpeed como proveedor preferido para video y las demás como `fallback_tools`. Nunca ates el pipeline a un proveedor concreto.

**Nota:** Veo vía la API de Gemini fue retirado (upstream, 23-oct-2026); no lo uses.

## Contexto

- Repo: `D:\bitbucket_humming\OpenMontage`, fork `ciberick/OpenMontage`, **rama `feat/silent-ugc-pipeline`** (sale de `feat/wavespeed-silent-ugc`, que es la rama de integración: no trabajes ni hagas merge en ella; el revisor integra). Python 3.12 en `.venv`, Windows + Git Bash (usa `git config core.longpaths true`).
- Fuente a portar: https://github.com/jasonlee-breadcrumb/silent-ugc (MIT). Es un solo `skills/silent-ugc/SKILL.md` más el `README.md`; léelos completos. Hoy depende 100 % de **Arcads MCP**. El port debe reemplazar cada llamada de Arcads por herramientas del registro de OpenMontage:

| Arcads | OpenMontage |
|---|---|
| `arcads_generate_image_nano_banana` (recrear frame / actor en escena) | `image_selector` → `google_imagen` (Nano Banana, con `image_paths` para referencias) |
| `arcads_generate_image_gpt` (face swap en el still) | `image_selector` → edit con 2 imágenes [frame limpio, actor] |
| `arcads_generate_video_seedance_25` (`referenceImages` + `referenceVideos`) | `video_selector` → `reference_to_video` |
| `arcads_add_text_overlay` | `video_compose` (overlays) o `ffmpeg drawtext` |
| `arcads_stitch_videos` | `video_stitch` / `video_compose` |
| `yt-dlp` + `ffmpeg` scene split | `video_downloader` (hoy UNAVAILABLE: instala `yt-dlp` en el venv y verifícalo), `scene_detect`, `video_trimmer`, `frame_sampler` |

**El formato que se produce:** gancho de 2–4 s, selfie vertical 9:16 con una persona reaccionando a algo fuera de cámara, sin voz, con texto en pantalla; luego corte seco a una grabación de pantalla real de la app.

**Modos:**
- **clone:** 1 video.
- **account:** 10–20 videos con la misma cara en distintos cuartos, ropa y luz, rotando textos.

## Conocimiento a preservar del SKILL original

Esto es el valor del port; va en los *director skills*, no en código:
- **La identidad se resuelve en la imagen fija, no en el video:** actor en escena o face swap sobre el frame limpio, y luego se anima.
- **Performance Profile:** se deriva del gancho fuente, cuadro por cuadro, antes de generar:
  - posición inicial de la mano;
  - si el gesto se sostiene o transiciona;
  - intensidad pico (1–10);
  - coreografía de la mirada;
  - amplitud de cabeza;
  - lo que el creador nunca hace.
  Hallazgo clave: un gesto congelado más micro-actuación de ojos al ~30 % rinde más que un arco emocional.
- **Prompts exactos:** de recrear frame sin texto, de face swap y de transferencia de movimiento (cópialos y adáptalos).
- **Bibliotecas:** 7 ángulos de texto del gancho; gestos; escenas y luz; vestuario.
- **Estilo:** selfie amateur, ruido de sensor, sin beautify ni grade; texto blanco con borde negro, en minúsculas, 2–3 líneas, centrado.
- **Costo:** re-textear un clip ya generado es gratis. Es la forma barata de escalar.

**Contradicción a resolver.** El README dice que condicionar con video de referencia clona la cara del creador original, y recomienda animar el still **sin** video de referencia (~1/4 del costo). El SKILL dice que el método "definitivo" es **con** video de referencia. Implementa ambos como `motion_mode: reference_video | image_only` y deja `reference_video` por defecto. En la validación real, prueba los dos y documenta cuál conserva mejor la identidad y a qué costo.

## Qué construir

### 1. `pipeline_defs/silent-ugc.yaml`
- Debe validar contra `schemas/pipelines/pipeline_manifest.schema.json`.
- Usa como modelo `pipeline_defs/clip-factory.yaml` (N entregables desde una fuente) y `cinematic.yaml`.
- `stability: beta`, `category: custom`, orquestación `executive-producer`, `budget_default_usd` bajo, `reference_input.supported: true`.
- Etapas y gates sugeridos:

| Etapa | Qué hace | Aprobación humana |
|---|---|---|
| research | App (store link → categoría, features, audiencia) + análisis del TikTok fuente | No |
| proposal | Modo, N videos, matriz escena×gesto×texto, actor, costo por ítem | **Sí** (obligatoria, como en el SKILL) |
| scene_plan | Performance Profile + especificación por escena | **Sí** |
| assets | Frame limpio, still del actor por escena, clip de movimiento por escena; **muestra primero 1 escena antes del lote** | **Sí** |
| edit | Recorte a la duración del gancho + textos + rotaciones | No |
| compose | Stitch gancho+demo, 9:16, export por variante | No |
| publish | Paquete de entrega + checklist de cumplimiento | **Sí** |

- `review_focus` y `success_criteria` por etapa, incluyendo:
  - "la cara final es el actor, no el creador fuente";
  - "el gancho dura 2–4 s";
  - "sin texto residual del original".

### 2. `skills/pipelines/silent-ugc/*.md`
`executive-producer`, `research-director`, `proposal-director`, `scene-director`, `asset-director`, `edit-director`, `compose-director`, `publish-director`.

- Sigue la estructura de los directores existentes (When to Use, Prerequisites, Process, Quality Gate, Common Pitfalls, Gate Reminder).
- El conocimiento del SKILL original se reparte aquí.
- Guarda el Performance Profile en `scene_plan.metadata.performance_profile` y la matriz de variantes en `proposal_packet` (metadata).
- Usa los artefactos canónicos que ya existen. No crees schemas nuevos salvo que sea imprescindible; si lo es, justifícalo.

### 3. Modo account
Representa las N variantes como escenas de un mismo `scene_plan`, cada una con su `scene_id`. `assets` y `compose` iteran por escena, con `metadata.partial_progress` para reanudar a mitad. La rotación de textos sobre un clip existente no debe regenerar video.

### 4. Cumplimiento (obligatorio en proposal y publish)
- El actor debe ser generado o licenciado; prohibido usar la cara de una persona real sin derechos. Si la cara final se parece al creador fuente, se detiene y pregunta (como el original).
- El pipeline toma del video fuente solo el formato y el movimiento; no publica su cara ni su demo.
- Revisión de afirmaciones del texto del gancho. Las afirmaciones en primera persona de un actor ficticio (precio, resultados, "llevo 2 años…") se marcan para revisión: guías de la FTC sobre testimonios falsos.
- Etiqueta de contenido generado con IA según la política de TikTok, más un recordatorio en el paquete de entrega.
- Registra todo esto en `decision_log`.

### 5. Integración
- Agrega el pipeline a la tabla "Available Pipelines" de `AGENT_GUIDE.md` (una fila) y al ruteo de `skills/meta/video-reference-analyst.md`: "make me a TikTok ad like this" + app → silent-ugc.
- Cambios mínimos fuera de los archivos nuevos.

### 6. Tests
- Test que valide el manifiesto contra el schema y que todos los `required_skills` existan.
- Si agregas helpers Python (por ejemplo, para rotar texto con drawtext), tests unitarios sin red.
- Corre `pytest tests -q -k "pipeline or manifest or contract"` y confirma que no rompes nada.

### 7. Validación real (presupuesto máximo USD 4, todo a 480p)
- **Insumos:**
  - un TikTok público de ese formato (o un mp4 local equivalente);
  - una cara de actor **generada** (no una foto real);
  - una demo de app de 5–8 s (puedes generarla con `TerminalScene`/Remotion o usar cualquier grabación de pantalla propia).
- **Corridas:**
  - modo clone con `motion_mode: reference_video`;
  - la misma escena con `motion_mode: image_only`;
  - 3 textos rotados sobre el clip ganador, sin regenerar video.
- Verifica 9:16, duración del gancho, corte limpio a la demo y legibilidad del texto. Revisa con `frame_sampler` que la cara sea el actor.

## Reglas
- Lee primero `AGENT_GUIDE.md`, `PROJECT_CONTEXT.md`, `skills/meta/checkpoint-protocol.md`, `skills/meta/reviewer.md` y el pipeline `clip-factory` completo.
- Claves solo en `.env` (gitignored).
- Commits pequeños en `feat/silent-ugc-pipeline`. **Sin push, PR ni merge**: el revisor hace el merge a `feat/wavespeed-silent-ugc`.
- Archivos nuevos siempre que se pueda; cambios mínimos en archivos de upstream (se hace merge semanal de `upstream/main`).

## Entregable
1. Archivos creados/modificados.
2. Salida de pytest.
3. Tabla de la validación: modo, motion_mode, costo, tiempo, ¿identidad del actor preservada? (sí/no + fotograma), observaciones.
4. Recomendación fundamentada sobre `reference_video` vs `image_only`.
5. Huecos encontrados en OpenMontage (herramientas faltantes o bugs) con propuesta de solución.
