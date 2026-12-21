# Lamborghini Revuelto SV (2026) — Procedural Class-A 3D Model, Web Viewer & 4K Showcase

Réplica 3D procedural del **Lamborghini Revuelto SV (Super Veloce, 2026 — edición limitada a 1.963 unidades)** en acabado **Negro Obsidiana metalizado + fibra de carbono 2×2 + filetes Rosso SV**, generada íntegramente por código Python (`bpy`, `bmesh`, `numpy`, `Pillow`) en **Blender 5.2.6 LTS** y publicada con **visor web interactivo Three.js 0.170** y **galería de 12 renders Cycles en 4K UHD (`3840 × 2160`)**.

🌐 **Visor 3D en vivo (GitHub Pages):** https://alvarodesigns34.github.io/lamborghini-revuelto/

---

## Métricas reales verificadas por script

Todas las cifras de esta tabla están medidas automáticamente mediante [`blender/scripts/mesh_qa.py`](./blender/scripts/mesh_qa.py), [`scripts/validate_glb.mjs`](./scripts/validate_glb.mjs) y [`scripts/smoke_viewer.mjs`](./scripts/smoke_viewer.mjs):

| Métrica | Valor verificado | Referencia / Criterio |
| :--- | :--- | :--- |
| **Geometría evaluada** | **222.740 triángulos** (`328` mallas + `2` pivotes de puerta) | Presupuesto web Clase-A (`250k–400k` máx.) |
| **Topología (`mesh_qa.py`)** | `0` aristas no-manifold · `0` caras degeneradas · `0` normales invertidas · `0` escalas negativas · `0` objetos `FONT` | `exit code == 0` |
| **Estanqueidad (raycast)** | **`0 / 553` huecos pasantes** (puertas, umbrales, tomas laterales, morro, capó, zaga) | Cero huecos pasantes |
| **Dimensiones BBox reales** | **4,937 m (L) × 2,266 m (A c/ espejos) × 1,157 m (H)** · suelo `Z = 0,000 m` | Oficial SV: `4,944 × 2,266 × 1,162 m` · Batalla `2,779 m` |
| **Peso y compresión GLB** | **4,71 MB** (`4.938.724 bytes`) · `EXT_meshopt_compression` + `EXT_texture_webp` | Límite web `<= 25 MB` |
| **Validación glTF 2.0** | **`0` errores** en Khronos `gltf-validator` · **40 materiales PBR** · **22 texturas WebP** | `validate_glb.mjs` PASS |
| **Normal maps glTF** | **12 / 12 `normalTexture` RGB tangent-space OpenGL `+Y`** (media `(127.5–128, 127.5–128, 242–255)`) | Cero heightmaps / mapas negros |
| **Smoke test visor web** | **10 cámaras + puertas abiertas + galería 4K (12/12 miniaturas)**: `0` errores consola/red/404 | `smoke_viewer.mjs` PASS |
| **Renders finales 4K** | **12 PNG nativos `3840 × 2160`** + **12 miniaturas `640 × 360` JPG** | Cycles Adaptive Sampling + OIDN |
| **Proyecto editable `.blend`** | **4,11 MB** (`4.314.746 bytes`) · `22` texturas procedurales empaquetadas (`0` fotos de prensa) | 100 % regenerable por script |

---

## Arquitectura técnica del modelo y visor

- **Carrocería Clase-A de piel continua (`body_exterior.py` + `doors_and_glass.py`):** generada desde una única malla maestra de control quad espejada en `X = 0` (`Subsurf 2`), con recortes reales de capó, puertas de tijera y cubierta trasera con holguras físicas de `4 mm`, retorno de chapa hacia dentro (*hem flanges*), techo estrecho doble burbuja (`1,09 m` entre rieles), toma lateral inclinada a `45°` y monocasco interior estanco.
- **Aerodinámica SV, ópticas y V12 (`aero_sv.py` + `engine_v12.py`):** splitter frontal de carbono 2×2, cavidades de faro profundas con proyectores LED Matrix + DRL en "Y" + lente transparente a ras, alerón fijo SV sobre soportes **cuello de cisne** (*swan-neck*) por debajo de la línea de techo, escapes hexagonales dobles de titanio en marco M de carbono, difusor Venturi con 6 aletas con punta Rosso SV, tapa motor con malla hexagonal + 4 branquias por contrafuerte y motor **V12 6.5 L** (`825 CV` + 3 motores eléctricos = `1.065 CV` combinados en el coche real) con plenums nervados, 12 bobinas y escudos térmicos dorados.
- **Ruedas, neumáticos y frenos (`wheels_brakes.py`):** llantas forjadas **3D-Superlight Dromos** (`20×9,5J` delante / `21×12J` detrás) como una sola malla manifold continua de buje a aro + monotuerca con anillo rojo y escudo, neumáticos **Bridgestone Potenza Race R** (`265/35 ZR20` / `345/30 ZR21`) con flanco abombado y una sola malla UV decal por rueda (`0` objetos `FONT`), discos perforados **CCM-R Plus** (`420×40` / `410×32 mm`) y pinzas rojas con rotulado `"Lamborghini"` verificado sin espejar en las 4 ruedas.
- **Interior completo (`interior_cockpit.py`):** baquets con carcasa de fibra de carbono y acolchado hexagonal Q-Citura, salpicadero 3D con visera de `12,3"`, pantalla central vertical de `8,4"`, pantalla copiloto de `9,1"`, difusores en "Y", consola central con tapa roja de arranque, volante GT3 con diales rotativos y paneles de puerta con volumen.
- **Visor Web Three.js 0.170 (`index.html`, `viewer.js`, `styles.css`):** decodificación `MeshoptDecoder` + texturas WebP, cinemática real sobre `Pivot_ScissorDoor_L` / `Pivot_ScissorDoor_R`, 10 cámaras predefinidas, entorno HDR procedural (*Estudio Oscuro* / *Showroom*), Bloom óptico HDR, soporte `prefers-reduced-motion`, modo Wireframe, Modo Cine (`H`) y galería 4K integrada con Lightbox.

---

## Reproducibilidad y verificación local

> Requisitos: **Blender 5.2 LTS** (con `Pillow` disponible en su Python embebido si se regeneran texturas/miniaturas), **Node.js 22+**, `@gltf-transform/cli`, `gltf-validator` y `playwright`.

```bash
# 1. Regenerar proyecto .blend desde cero (100 % procedural)
blender -b --python blender/scripts/build_all.py -- --mode build_only

# 2. Auditoría de malla + detección de huecos pasantes por raycast
blender -b blender/Lamborghini_Revuelto_SV_Black_Red.blend \
  --python blender/scripts/mesh_qa.py -- --json blender/audit_out/mesh_qa.json

# 3. Exportar GLB web comprimido (EXT_meshopt_compression + WebP) y validarlo
blender -b blender/Lamborghini_Revuelto_SV_Black_Red.blend \
  --python blender/scripts/export_web_glb.py
node scripts/validate_glb.mjs

# 4. Smoke test automatizado del visor web (10 cámaras + puertas abiertas + galería)
node scripts/smoke_viewer.mjs --out blender/audit_out/viewer_smoke

# 5. Renderizado completo 4K UHD + miniaturas + .blend + .glb (GPU: --samples 256; CPU: --samples 22..64)
blender -b --python blender/scripts/build_all.py -- --mode final --samples 256
```

> Las fotografías de referencia usadas para auditoría (`audit_clay.py` / `compare_refs.py` / `Render_Ortho_Side_Overlay.png`) se mantienen únicamente en `blender/refs_local/` (ignorada por Git y nunca empaquetada en el `.blend`).

---

## Estructura del repositorio

```text
lamborghini-revuelto/
├── AGENTS.md                            # Reglas técnicas y criterios de verificación del proyecto
├── index.html                           # Visor 3D interactivo + Galería 4K + Ficha técnica verificada
├── styles.css                           # Interfaz oscura automotriz responsive
├── viewer.js                            # Motor Three.js 0.170 + MeshoptDecoder + PMREM + Bloom + puertas
├── .github/workflows/deploy-pages.yml   # Despliegue automático a GitHub Pages vía Actions
├── scripts/
│   ├── validate_glb.mjs                 # Validador glTF 2.0 + auditoría RGB tangent-space de normalTexture
│   └── smoke_viewer.mjs                 # Smoke test Playwright (10 cámaras + puertas + galería 4K)
├── assets/
│   ├── model/
│   │   └── Lamborghini_Revuelto_SV_Black_Red.glb   (4,71 MB — 222.740 tris, Meshopt + WebP)
│   └── renders/                                     (12 renders 3840×2160 PNG + thumbs/*.jpg)
└── blender/
    ├── Lamborghini_Revuelto_SV_Black_Red.blend      (4,11 MB — proyecto editable Blender 5.2.6 LTS)
    └── scripts/                                     (16 scripts Python modulares y de QA)
```

---

## Despliegue en GitHub Pages

1. En el repositorio de GitHub, ir a **Settings → Pages**.
2. En **Build and deployment → Source**, seleccionar **GitHub Actions**.
3. Al fusionar en `main`, `.github/workflows/deploy-pages.yml` publica automáticamente el visor y la galería 4K en `https://alvarodesigns34.github.io/lamborghini-revuelto/`.
