# Lamborghini Revuelto SV V12 — Black & Red (3D Web Viewer & 4K Showcase)

Proyecto 3D fotorrealista del **Lamborghini Revuelto SV V12** en configuración **Negro Obsidiana Metálico, fibra de carbono 2×2 y acentos Rosso SV**, modelado íntegramente desde cero en **Blender 5.2.2 LTS** mediante Python modular (`bpy`, `bmesh`, `numpy`) y publicado con **visor 3D interactivo en tiempo real** y **galería de 12 renders Cycles en 4K UHD**.

🌐 **Visor 3D en vivo (GitHub Pages):** https://alvarodesigns34.github.io/lamborghini-revuelto/

---

## Características del Visor Web 3D (sin pérdida de calidad)

- **Geometría íntegra (sin simplificación destructiva):** 747.648 triángulos y 607 piezas organizadas en formato estándar `glTF 2.0` (`Lamborghini_Revuelto_SV_Black_Red.glb`, 18,3 MB).
- **Materiales PBR glTF 2.0 convertidos específicamente para WebGL:**
  - Pintura **Negro Obsidiana Metálico** con mapa de normales de micro-flakes metálicos reales + `KHR_materials_clearcoat`.
  - **Fibra de carbono tejida 2×2** (Glossy, Satin e Interior) con `KHR_texture_transform` y filtrado anisotrópico máximo.
  - **Cristales templados translúcidos** (`alphaMode = BLEND` + clearcoat) que permiten ver el interior y la óptica Matrix sin perder transparencia.
  - **Discos carbocerámicos CCM-R Plus** (420×40 / 410×32 mm) con textura SiC y anillos concéntricos, llantas forjadas **Monolocker 20×9,5J / 21×12J** y neumáticos **Bridgestone Potenza Race R** con lettering 3D.
  - **Asientos con acolchado hexagonal Q-Citura**, cuero negro con grano, Alcantara, 3 pantallas digitales y **motor V12 6.5L** con escudos térmicos dorados.
- **Interactividad en tiempo real:**
  - Apertura y cierre animados de **ambas puertas de tijera Lamborghini** (`Pivot_ScissorDoor_L` / `Pivot_ScissorDoor_R`).
  - **10 cámaras cinematográficas** (Hero 3/4, Perfil, Trasera, Frontal Y-LED, Rueda/CCM-R, Motor V12, Escapes/Difusor, Interior Cockpit, Puertas Abiertas, Cenital).
  - Iluminación de estudio HDR procedural (**Estudio Oscuro** / **Showroom**), control de exposición, **Bloom óptico HDR**, firma LED encendible, giro 360°, modo Wireframe y Modo Cine (`H`).
- **Galería 4K UHD integrada:** los 12 renders finales de Cycles OPTIX (`3840 × 2160`, 256 spp + OIDN), incluida la **superposición ortográfica 1:1** sobre la fotografía lateral oficial de `lamborghini.com`.

---

## Estructura del repositorio

```text
lamborghini-revuelto/
├── index.html                           # Visor 3D interactivo + Galería 4K + Ficha técnica
├── styles.css                           # Interfaz oscura automotriz responsive
├── viewer.js                            # Motor Three.js + estudio PMREM + Bloom + cinemática puertas
├── .github/workflows/deploy-pages.yml   # Despliegue automático a GitHub Pages vía Actions
├── assets/
│   ├── model/
│   │   └── Lamborghini_Revuelto_SV_Black_Red.glb   (18,3 MB — 747.648 tris, 43 PBR, 18 texturas)
│   └── renders/                                     (12 renders Cycles 4K UHD + Ortho Overlay 1:1)
└── blender/
    ├── Lamborghini_Revuelto_SV_Black_Red.blend      (3,0 MB — proyecto editable Blender 5.2 LTS)
    └── scripts/                                     (13 scripts Python reproducibles)
```

## Despliegue en GitHub Pages

1. En el repositorio de GitHub, ir a **Settings → Pages**.
2. En **Build and deployment → Source**, seleccionar **GitHub Actions**.
3. Cada `push` a `main` ejecuta `.github/workflows/deploy-pages.yml` y publica el visor automáticamente en `https://alvarodesigns34.github.io/lamborghini-revuelto/`.
