# Tarea: agregar WaveSpeed AI como proveedor de video de OpenMontage (Seedance ahora, extensible a Kling, Wan y otros)

## Contexto

- **Repo:** `D:\bitbucket_humming\OpenMontage`, fork `ciberick/OpenMontage`.
- **Rama:** `feat/wavespeed-silent-ugc`. No trabajes en `main`.
- **Remotos:** `origin` = fork, `upstream` = calesthio/OpenMontage.
- **Entorno:** Python 3.12 en `.venv`, Windows + Git Bash (`git config core.longpaths true`). Licencia AGPL-3.0.
- **Plan general:** `docs/humming/PLAN.md`. Léelo primero.

OpenMontage es un sistema de producción de video "agent-first". Cada capacidad es una clase `BaseTool` que `tools/tool_registry.py` descubre automáticamente, y los selectores (`video_selector`) enrutan entre los proveedores disponibles.

**Objetivo:** WaveSpeed AI (https://wavespeed.ai, REST v3) como gateway de video.
- **Ahora:** Seedance 2.5 y Seedance 1.5 Pro.
- **Después:** Kling, Wan, Hailuo y otros. Agregar un modelo nuevo debe ser **una entrada en un catálogo**, no código nuevo.

### Plantilla obligatoria: el gateway Atlas Cloud

Lee completos estos archivos e imita su arquitectura:
- `tools/atlas_client.py`: HTTP (subida, envío, consulta).
- `tools/atlas_models.py`: catálogo con familia, operación, variante, $/s, duraciones, resoluciones, `ratio_key`, relaciones de aspecto, `media_style`, `optional_fields` y `media_limits`.
- `tools/video/atlas_video.py`: BaseTool con `_resolve_model`, `_build_payload`, `_resolve_media`, `estimate_cost` y `execute`.
- `tests/tools/test_atlas_video.py`.

Lee también `AGENT_GUIDE.md`, `PROJECT_CONTEXT.md`, `tools/base_tool.py`, `tools/video/seedance_video.py` y `tools/video/video_selector.py`.

### Código WaveSpeed probado para portar

Viene de otro proyecto, con interfaz async distinta. Toma la lógica, no la interfaz:
- `D:\bitbucket_humming\custom-skills\vimax-orchestrator\scripts\vimax\tools\video_generator_seedance_wavespeed_api.py`
- `...\video_generator_wan_wavespeed_api.py`

Lo que ese código confirma de la API:
- **Base:** `https://api.wavespeed.ai/api/v3`, header `Authorization: Bearer <WAVESPEED_API_KEY>`.
- **Subida:** `POST /media/upload/binary`, multipart, campo `file`. Verificar `code == 200` y leer `data.download_url`.
- **Envío:** `POST /{model_path}` con JSON → `data.id`.
- **Resultado:** `GET /predictions/{id}/result`. Consultar hasta `completed`/`failed`; la URL viene en `outputs`.
- **Modelo probado:** `bytedance/seedance-v1.5-pro/image-to-video`.

### Seedance 2.5 en WaveSpeed

**Verifica cada endpoint, campo y precio en la doc oficial antes de codificar:** https://wavespeed.ai/collections/seedance-2.5 y las páginas `docs-api/bytedance/...`.

- **Endpoints:**
  - `bytedance/seedance-2.5/text-to-video`, `/text-to-video-turbo`, `/image-to-video`, `/image-to-video-turbo`, `/video-edit`, `/video-extend`;
  - el endpoint de **referencia→video** (imágenes y videos de referencia). **Confirma su nombre exacto y sus campos:** es crítico para la transferencia de movimiento del pipeline silent-ugc.
- **image-to-video:**
  - `prompt`, `image` (URL), `last_image` (opcional);
  - `resolution` 480p/720p/1080p/4k (default 720p);
  - `duration` 4–30 s (default 5);
  - `generate_audio` (default true).
- **Precios publicados (oct-2026):**
  - i2v: 480p $0.18/s, 720p $0.36/s, 1080p $0.90/s, 4k $1.80/s;
  - con video de referencia: ≈ $0.11/s a 480p, y se cobra **la duración de entrada más la de salida**;
  - Seedance 1.5 Pro: ~$0.12 / $0.26 / $0.52 por clip de 5 s (480p / 720p / 1080p).

## Qué construir

1. **`tools/wavespeed_client.py`**
   - Subida (re-subir por llamada; no reutilices URLs).
   - Envío y consulta con backoff 3→10 s y timeout configurable (default 10 min).
   - Descarga del resultado.
   - Errores tipados: auth (401), saldo (402), cuota (429, con reintento limitado), validación (4xx) y timeout. Nunca bucles infinitos.
2. **`tools/wavespeed_models.py`**
   - Catálogo `VIDEO_MODELS` al estilo de `atlas_models.py`, con fecha y URL de la fuente de cada precio.
   - Entradas iniciales: Seedance 2.5 (t2v, t2v-turbo, i2v, i2v-turbo, reference-to-video) y Seedance 1.5 Pro (i2v con primer y último frame).
   - Diseña el esquema para que una entrada de Kling o Wan quepa sin cambiar el tool. Documenta en el docstring cómo agregar una familia.
3. **`tools/video/wavespeed_video.py`**: clase `WavespeedVideo(BaseTool)`.
   - Atributos: `name="wavespeed_video"`, `capability="video_generation"`, `provider="wavespeed"`, `runtime=API`, `dependencies=["env:WAVESPEED_API_KEY"]`, `agent_skills=["seedance-2-5","seedance-2-0","ai-video-gen"]`, `supports`, `best_for`, `fallback_tools`, `input_schema`, `retry_policy`, `idempotency_key_fields`, `side_effects` y `user_visible_verification`.
   - Operaciones: `text_to_video`, `image_to_video` (`first_frame_path/url`, `last_frame_path/url`), `reference_to_video` (`reference_image_paths/urls`, `reference_video_paths/urls`).
   - **Usa los mismos nombres de campos que `seedance_video.py` / `atlas_video.py`**, para que `video_selector` funcione sin adaptadores especiales.
   - `model` / `model_variant` resueltos contra el catálogo, validando duración, resolución y relación de aspecto.
   - `estimate_cost`: lee el catálogo y suma la duración de los videos de referencia cuando aplique.
   - `get_status`: AVAILABLE solo si existe `WAVESPEED_API_KEY`.
   - Devuelve `provider`, `gateway="wavespeed"`, `model`, `prompt`, `output`, `duration_seconds`, `cost_usd` y `task_id`.
4. **Integración**
   - `.env.example`: `WAVESPEED_API_KEY=` con un comentario.
   - `docs/PROVIDERS.md`: sección WaveSpeed.
   - Ajuste mínimo en `video_selector` o en su test de ruteo si el nuevo provider lo requiere.
   - Si `.agents/skills/seedance-2-5/SKILL.md` asume fal/Ark/Atlas, añade una línea mencionando WaveSpeed.
5. **Tests sin red** (`tests/tools/test_wavespeed_video.py`, más un contrato si el repo lo exige para tools nuevos)
   - Cubrir: payload por operación y modelo, subida, consulta (éxito, fallo, timeout), mapeo de errores, `estimate_cost`, `get_status` con y sin la env var, y descubrimiento en el registro.
   - Además, un test que agregue una **entrada ficticia de otra familia** (por ejemplo, "kling-test") al catálogo y verifique que el tool la sirve sin cambios de código.
   - Corre `pytest tests/tools tests/contracts -q` y confirma que no rompes nada.

## Validación real (≤ USD 3, todo a 480p)

`WAVESPEED_API_KEY` va solo en `.env`. Nunca la pongas en código, tests ni commits.

1. Seedance 1.5 Pro i2v, 5 s.
2. Seedance 2.5 i2v, 4–5 s, con primer frame.
3. Seedance 2.5 reference-to-video, con un video de referencia de 3–4 s y una imagen de referencia de una cara (para silent-ugc).

Verifica con `ffprobe` (duración, resolución, audio) y que `registry.provider_menu_summary()` muestre wavespeed configurado.

## Reglas

- Archivos nuevos siempre que se pueda. Cambios mínimos en archivos de upstream, para facilitar el merge semanal.
- No refactorices otros proveedores.
- Commits pequeños y descriptivos en `feat/wavespeed-silent-ugc`. **No hagas push ni PR** sin que el responsable lo pida.

## Entregable

1. Archivos creados/modificados y commits.
2. Salida de pytest.
3. Tabla de validación: operación, modelo, resolución, duración, costo estimado vs real, tiempo, OK/fallo.
4. Diferencias entre la doc de WaveSpeed y lo descrito aquí, sobre todo el endpoint de referencia→video.
5. Guía corta (en el docstring del catálogo) para agregar Kling: qué campos verificar y qué test agregar.
