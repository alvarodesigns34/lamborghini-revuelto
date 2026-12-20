# AGENTS.md — Lamborghini Revuelto SV (2026) Procedural 3D Pipeline

Este archivo persiste las reglas técnicas, restricciones y criterios de verificación del proyecto `lamborghini-revuelto` entre sesiones.

## 1. Objetivo y configuración del vehículo
- Réplica 3D fiel del **Lamborghini Revuelto SV (Super Veloce, 2026)**, edición limitada a 1.963 unidades.
- Acabado: **Negro Obsidiana metalizado** + **fibra de carbono 2×2** + **filetes Rosso SV** siguiendo el trazado REAL del SV (gran "V" desde el borde del capó hasta las esquinas del splitter, faldón lateral ascendente, contornos reales de faros/pilotos/difusor). Prohibido inventar líneas o pegatinas que no existen en el SV real.
- Motor y plataforma: **Blender 5.2 LTS** (`bpy`/`bmesh`/`numpy`), visor web **Three.js 0.170** (`index.html`, `viewer.js`, `styles.css`), despliegue en GitHub Pages vía `.github/workflows/deploy-pages.yml`.

## 2. Sistema de coordenadas y convenciones
- **Blender:** `1 BU = 1 m`; `+Y = morro`, `-Y = zaga`, `+X = derecha (copiloto)`, `-X = izquierda (piloto LHD)`, `Z = 0` suelo, `Y = 0` a mitad de batalla.
- **glTF / Three.js:** Y-up (`+X` derecha, `+Y` arriba, `-Z` morro, `+Z` zaga).
- **Jerarquía web obligatoria:** conservar exactamente los nombres `Pivot_ScissorDoor_L` y `Pivot_ScissorDoor_R` (con rotación inicial `(0, 0, 0)` al exportar) y los nombres/prefijos de materiales esperados por `viewer.js` (`Glass_*`, `Paint_Obsidian_Black`, `Carbon_Fiber_*`, etc.).

## 3. Reglas obligatorias de modelado y pipeline
1. **100 % procedural por scripts:** prohibido editar a mano `blender/Lamborghini_Revuelto_SV_Black_Red.blend` sin que `blender/scripts/build_all.py` lo regenere íntegramente.
2. **Piel continua Clase-A:** no parchear la carrocería pieza a pieza. Construirla como **una piel continua** (malla de control quad espejada en `X = 0` con clipping, loops de soporte / creases para los pliegues afilados) y recortar de ella los paneles reales (capó, puertas, tapa motor) con holguras físicas de `3–5 mm` y retorno de chapa hacia dentro (*hem flanges*).
3. **Cero huecos pasantes:** toda abertura real (tomas frontales, laterales, superiores, zaga, vano motor) debe tener fondo cerrado, conducto o rejilla.
4. **Calidad homogénea en subsistemas:**
   - **Ruedas:** llanta forjada como una sola malla continua manifold (radios dobles finos unidos de buje a aro, sin segmentos flotando ni intersecciones) + monotuerca con anillo rojo; neumático con bombeo de flanco y **1 sola malla/decal por rueda** para el rotulado (0 objetos `FONT` en neumáticos); texto `"Lamborghini"` en las 4 pinzas **nunca espejado**.
   - **Ópticas:** carcasa interior + proyectores + DRL en "Y" dentro de la óptica + lente transparente a ras.
   - **Alerón SV:** perfil limpio de alta resolución sin abolladuras sobre soportes **cuello de cisne** (*swan-neck*).
   - **Interior:** baquets con carcasa de carbono y volumen real, salpicadero 3D con visera de 12,3", pantalla central vertical 8,4", pantalla copiloto 9,1", difusores en "Y", volante con diales y paneles de puerta con volumen.
5. **Cotas verificadas:** nunca inventar datos. Contrastar con fuentes oficiales (`lamborghini.com` / `media.lamborghini.com`); si una cota no está publicada, medirla sobre las fotos de referencia escalando por la batalla (`2.779 mm`) y anotar su origen exacto en `blender/scripts/car_specs.py`.
6. **Reproducibilidad y limpieza del repo:**
   - Prohibido usar rutas absolutas específicas de una máquina (nada de `C:\Users\...` ni `C:\Windows\Fonts`).
   - Las fotografías de prensa se guardan únicamente en `blender/refs_local/` (ignorada por git) y **nunca** se suben al repositorio ni se empaquetan dentro del `.blend`.
   - Salidas oficiales: `.blend` en `blender/Lamborghini_Revuelto_SV_Black_Red.blend`, GLB en `assets/model/Lamborghini_Revuelto_SV_Black_Red.glb`, renders 4K en `assets/renders/*.png` y miniaturas en `assets/renders/thumbs/*.jpg`.

## 4. Decisiones técnicas aprobadas (plan)
- **Compresión web GLB (`<= 25 MB`):** `EXT_meshopt_compression` + texturas **WebP** con `MeshoptDecoder` en `viewer.js`.
- **Normal maps glTF:** exclusivamente mapas de normales **RGB tangent-space** (OpenGL +Y, `Non-Color`, media cercana a `(128, 128, 255)`) conectados mediante `ShaderNodeNormalMap`. Prohibido conectar mapas de altura en escala de grises o texturas negras en `normalTexture`.
- **Pintura Negro Obsidiana:** base dieléctrica oscura / flake sutil + `KHR_materials_clearcoat` (no metallic `0.52`).
- **Presupuesto geométrico:** prioridad exterior Clase-A + interior completo de nivel medio-alto (~250k–400k triángulos totales).
- **Renders 4K en entorno CPU:** 12 renders `3840×2160` en Cycles CPU con Adaptive Sampling (`0.015`), `64–96 spp` + OIDN (`RGB_ALBEDO_NORMAL`), manteniendo `--samples 256` configurable para GPU.

## 5. Verificación obligatoria en cada fase
No se puede cerrar ninguna fase ni pasar a la siguiente sin ejecutar y aprobar las comprobaciones aplicables:
1. `blender/scripts/audit_clay.py` — renders Workbench clay (4 ortográficas + 6 perspectivas) en `blender/audit_out/<tag>/`.
2. `blender/scripts/compare_refs.py` — láminas lado a lado (foto real vs. clay) + overlay ortográfico de perfil escalado por batalla (`2.779 mm`).
3. `blender/scripts/mesh_qa.py` — no-manifold, caras degeneradas, normales invertidas, escalas negativas, objetos `FONT`, bbox real y raycast anti-huecos pasantes (`exit code == 0`).
4. `node scripts/validate_glb.mjs` — `npx gltf-validator` (0 errores), peso `<= 25 MB` y validación RGB tangent-space de todas las `normalTexture`.
5. `node scripts/smoke_viewer.mjs` — servidor local + Playwright sobre `index.html`, 10 cámaras + puertas abiertas, 0 errores de consola o red.

## 6. Política de Git y documentación
- **Nunca** hacer push a `main` ni force-push. Trabajar siempre en rama dedicada con commits pequeños por fase y mensajes claros.
- `README.md`, `index.html` y comentarios del código solo pueden contener cifras reales verificables medidas por script.
