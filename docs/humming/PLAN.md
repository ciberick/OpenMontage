# Plan Humming: WaveSpeed como proveedor + videos Silent UGC

- **Fork:** https://github.com/ciberick/OpenMontage
- **Rama de despliegue:** `deploy`. Cada feature va en su propia rama y termina en `deploy` (ver "Fork Branch Workflow" en `AGENT_GUIDE.md`).
- **Remotos:** `origin` = fork, `upstream` = calesthio/OpenMontage
- **Fecha del plan:** 2026-11-28

## Objetivos

1. **WaveSpeed como proveedor de OpenMontage.** Arranca con Seedance y queda diseñado para sumar Kling, Wan, Hailuo, etc. agregando entradas a un catálogo, sin código nuevo por modelo.
2. **Producir videos "silent UGC"** (anuncios de TikTok para apps: gancho de 2–4 s con un actor de IA, luego la demo de la app) con un pipeline nativo de OpenMontage.

## Hechos de partida (verificados en el código de `upstream/main` a 2026-11-28)

- **Atlas Cloud es la plantilla.** OpenMontage ya integra Atlas Cloud como gateway multi-modelo con la estructura:
  - `tools/atlas_client.py` (HTTP: subir, enviar, consultar);
  - `tools/atlas_models.py` (catálogo: familia, operación, $/s, duraciones, resoluciones, relaciones de aspecto, límites de media);
  - `tools/video/atlas_video.py` y `tools/graphics/atlas_image.py` (BaseTool).
  WaveSpeed debe **copiar ese patrón**.
- **Atlas ya ofrece Seedance 2.5 a ~$0.134/s.** WaveSpeed cobra $0.18/s a 480p en i2v. Se elige WaveSpeed por decisión de negocio (cuenta, catálogo, Kling), pero conviene saber que la ruta más barata ya existe.
- **`google_imagen` acepta imágenes de referencia** (`image_paths`) con los modelos nativos de Gemini (Nano Banana). Esto cubre la edición y el face swap sobre fotos fijas que necesita silent-ugc sin depender de WaveSpeed.
- **Veo vía la API de Gemini fue retirado** (upstream, 23-oct): `veo_video` solo funciona con Vertex o fal. No forma parte de este plan.
- **`video_downloader` está UNAVAILABLE:** falta `yt-dlp` en el venv.
- **Código WaveSpeed existente para portar** (otra interfaz, async):
  - `D:\bitbucket_humming\custom-skills\vimax-orchestrator\scripts\vimax\tools\*wavespeed*.py`
  - API: `https://api.wavespeed.ai/api/v3`, `Authorization: Bearer`.
  - Subida: `POST /media/upload/binary` → `data.download_url`.
  - Envío: `POST /{model_path}` → `data.id`.
  - Resultado: `GET /predictions/{id}/result`.

## Fase 0: Repo (hecho)

- [x] Fork en `ciberick/OpenMontage`, remotos `origin`/`upstream`, rama `feat/wavespeed-silent-ugc`.
- [x] Flujo de ramas (actualizado 2026-11-28): `deploy` es la rama que se despliega. Cada feature se desarrolla en su propia rama, creada desde `deploy` (p. ej. `feat/wavespeed-silent-ugc`, `feat/silent-ugc-pipeline`). El revisor la integra en `deploy` con `merge --no-ff` y hace push.
- [x] Fase 1 revisada y aprobada (2026-11-28).
- [x] Fase 2 revisada, validada con ITTSA e integrada (2026-11-28). Informe: `docs/humming/SILENT_UGC_VALIDATION.md`.
- [x] `deploy` publicada en `origin` (2026-11-28).
- [ ] Sincronizar con upstream: **diferido**. Cuando se actualice `main` desde upstream, el responsable decide cómo unir o mezclar las ramas. Mientras tanto, mantener los cambios en archivos **nuevos** para minimizar conflictos.
- [ ] Clave `WAVESPEED_API_KEY` solo en `.env`, que está gitignored.
- [ ] Nada de secretos en commits.

## Fase 1: Proveedor WaveSpeed (Seedance), ~1,5–2 días

Prompt para el devAI: `docs/humming/prompts/01-wavespeed-provider.md`

| Archivo | Rol |
|---|---|
| `tools/wavespeed_client.py` | HTTP: subida, envío, consulta con backoff y timeout, mapeo de errores (401, 402, 429, validación) |
| `tools/wavespeed_models.py` | Catálogo de modelos. Hoy: Seedance 2.5 (t2v, i2v, i2v-turbo, reference-to-video) y 1.5 Pro. Después: Kling, Wan, etc. **como entradas nuevas, no como código nuevo** |
| `tools/video/wavespeed_video.py` | BaseTool `wavespeed_video` (`capability=video_generation`, `provider=wavespeed`), con nombres de campos compatibles con `video_selector` |
| `tests/tools/test_wavespeed_video.py` y `tests/contracts/...` | Sin red, con HTTP mockeado |
| `.env.example`, `docs/PROVIDERS.md` | Documentación |

**Criterios de aceptación:**
- pytest en verde.
- `provider_menu_summary()` muestra wavespeed como configurado.
- Validación real ≤ $3:
  - 1 clip 1.5 Pro i2v 480p;
  - 1 clip Seedance 2.5 i2v 480p;
  - 1 clip reference-to-video 480p con un video de referencia de 3–4 s.
- Costo estimado vs real documentado.

**Fuera de alcance:** herramienta de imagen de WaveSpeed. `google_imagen` ya cubre la edición con referencias; se suma después si hace falta.

## Fase 2: Pipeline `silent-ugc`, ~2–3 días

Prompt para el devAI: `docs/humming/prompts/02-silent-ugc-pipeline.md`

- `pipeline_defs/silent-ugc.yaml` más 8 *director skills* en `skills/pipelines/silent-ugc/`.
- Toma como fuente https://github.com/jasonlee-breadcrumb/silent-ugc (MIT) y reemplaza Arcads por herramientas del registro:

| Paso | Herramienta |
|---|---|
| Descargar y cortar el gancho | `video_downloader` (instalar `yt-dlp`), `scene_detect`, `video_trimmer` |
| Perfil de actuación cuadro por cuadro | `frame_sampler` + lectura de fotogramas por el agente |
| Frame limpio, actor en escena, face swap en la foto fija | `google_imagen` con `image_paths` (Nano Banana) |
| Transferencia de movimiento | `wavespeed_video` → Seedance 2.5 `reference_to_video` (480p, sin audio) |
| Texto del gancho y unión con la demo | `video_compose` (overlays), `video_stitch` |

- Modos: **clone** (1 video) y **account** (N variantes con la misma cara; rotar textos no regenera video).
- `motion_mode: reference_video | image_only`: el README y el SKILL originales se contradicen, así que se miden los dos.
- Gates humanos: proposal, scene_plan, assets (muestra antes del lote), publish.
- **Cumplimiento integrado:**
  - actor generado o licenciado, nunca la cara del creador fuente;
  - revisión de afirmaciones del texto del gancho (testimonios ficticios, FTC);
  - etiqueta de IA de TikTok.
- Validación real ≤ $4.

## Fase 3: Producción inicial, ~1–2 días más la primera tanda

**Kit de insumos.** Necesita decisiones tuyas:
1. **App o producto a promocionar primero:** store link o landing, objetivo (installs, trials o awareness), audiencia.
2. **Actor:** cara **generada** (con `google_imagen`), frontal, ≥700 px. Guardar en `assets/humming/actors/<nombre>/` con su ficha de derechos.
3. **Demo de la app:** grabación de pantalla vertical de 5–8 s, sin audio. Una por producto.
4. **Biblioteca de ganchos fuente:** 5–10 TikToks de ese formato con buen rendimiento en la categoría. Registrar URL, vistas y gesto.
5. **Cuentas de TikTok** y política de divulgación de IA.

**Primera tanda:** 1 gancho fuente × 5 escenas × 3 textos = **15 videos**.
- Seedance 2.5 reference-to-video a 480p cuesta ~$0.11/s y cobra la entrada más la salida: unos $0.8–0.9 por escena.
- **Costo:** ~$4–5 de video + ~$0.5 de imágenes. Los textos extra son gratis.

**Integración con agent-factory:**
- Un agente con heartbeat produce las tandas y deja cada gate en `awaiting_human`.
- Tú apruebas por el canal habitual; la respuesta escribe `write_checkpoint(..., human_approved=True)` o pide revisión.
- Backlot (`python -m backlot open <proyecto>`) queda como tablero de solo lectura.

**Ciclo de métricas:** registrar por video el gancho, la escena, el texto y el rendimiento en TikTok, y rotar hacia lo que funcione.

## Fase 4: Más modelos en WaveSpeed (después)

Kling, Wan, Hailuo, etc.:
- Entradas nuevas en `tools/wavespeed_models.py`, con endpoint, campos, límites y precio verificados en la documentación.
- Un test de payload por familia.
- Una validación real de ≤ $1 por modelo.
- Sin cambios en `wavespeed_video.py`, salvo que una familia traiga un tipo de input nuevo.

## Riesgos

| Riesgo | Mitigación |
|---|---|
| AGPL-3.0 | Para uso interno no hay problema. Si se ofrece como servicio a terceros, hay que publicar las modificaciones. El fork ya es público |
| Testimonios ficticios / FTC, etiqueta de IA en TikTok | Gates de cumplimiento en proposal y publish |
| Derechos del video fuente | Solo se toma el formato y el movimiento; nunca la cara ni la demo del original |
| Endpoints de WaveSpeed no verificados (nombre de reference-to-video) | El devAI los confirma en la documentación antes de codificar |
| Divergencia con upstream | Archivos nuevos, merge semanal y cambios mínimos en archivos existentes |
| Cuotas y saldo (experiencia de la prueba con Google) | `estimate_cost` + presupuesto por proyecto (`budget_default_usd`) + validar con 1 muestra antes del lote |

## Orden de ejecución

1. Fase 1 (devAI con el prompt 01). Tú revisas el PR interno a la rama.
2. Fase 2 (devAI con el prompt 02). Depende de la Fase 1 para la transferencia de movimiento.
3. Fase 3: tú defines app, actor y demo; luego se produce la primera tanda de 15 videos.
4. Fase 4 cuando se necesite otro modelo.
