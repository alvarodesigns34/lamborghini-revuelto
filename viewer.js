import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

// ============================================================================
// CONFIGURACIÓN DE CÁMARAS CINEMATOGRÁFICAS (glTF Y-up: +X der, +Y arriba, -Z frente)
// ============================================================================
const CAMERA_PRESETS = {
  hero:     { pos: [-4.65, 1.28, -4.85], target: [0.00, 0.50, -0.04], fov: 38 },
  side:     { pos: [-7.65, 0.72,  0.00], target: [0.00, 0.52,  0.00], fov: 34 },
  rear:     { pos: [ 4.45, 1.44,  4.95], target: [0.00, 0.56,  0.14], fov: 38 },
  front:    { pos: [-1.90, 0.84, -4.05], target: [-0.15, 0.42, -2.02], fov: 36 },
  wheel:    { pos: [-2.18, 0.46, -1.86], target: [-0.86, 0.35, -1.39], fov: 32 },
  engine:   { pos: [ 0.92, 2.02,  2.52], target: [0.00, 0.78,  1.32], fov: 36 },
  exhaust:  { pos: [ 0.72, 0.78,  4.22], target: [0.00, 0.56,  2.26], fov: 34 },
  interior: { pos: [-1.35, 1.00,  0.22], target: [0.08, 0.58, -0.32], fov: 48, autoOpenLeft: true },
  doors:    { pos: [-3.95, 1.80,  2.42], target: [-0.06, 0.80, -0.05], fov: 44, autoOpenBoth: true },
  top:      { pos: [-0.05, 5.85,  0.25], target: [0.00, 0.52,  0.00], fov: 38 },
};

const GALLERY_ITEMS = [
  { file: 'Render_A_Hero_Front_3Q.png', title: 'Render A — Hero 3/4 Delantera' },
  { file: 'Render_B_Side_Profile.png', title: 'Render B — Perfil Lateral' },
  { file: 'Render_C_Rear_3Q.png', title: 'Render C — 3/4 Trasera' },
  { file: 'Render_D_Front_Detail.png', title: 'Render D — Detalle Frontal, Capó & Splitter Carbono' },
  { file: 'Render_E_Interior_Engine_DoorOpen.png', title: 'Render E — Puerta de Tijera Abierta, Cabina & V12' },
  { file: 'Render_F_Engine_RearAero_Detail.png', title: 'Render F — Alerón Cuello de Cisne, Branquias & Motor V12' },
  { file: 'Render_G_Wheel_Brake_Detail.png', title: 'Render G — Llanta 3D-Superlight Dromos, Potenza Race R & CCM-R Plus' },
  { file: 'Render_H_Headlight_Detail.png', title: 'Render H — Faro Y-DRL & Ópticas LED Matrix' },
  { file: 'Render_I_Interior_Cockpit_Detail.png', title: 'Render I — Interior Cockpit, Volante GT3 & Q-Citura' },
  { file: 'Render_J_Exhaust_Diffuser_Detail.png', title: 'Render J — Escapes Hexagonales Dobles, Difusor & Placa' },
  { file: 'Render_K_Engine_V12_Detail.png', title: 'Render K — Motor V12 6.5L Expuesto' },
  { file: 'Render_Ortho_Side_Overlay.png', title: 'Verificación Ortográfica 1:1 sobre Referencia Oficial' },
];

// ============================================================================
// ESTADO GLOBAL DEL VISOR
// ============================================================================
const container = document.getElementById('canvas-wrap');
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x090b10);
scene.fog = new THREE.FogExp2(0x090b10, 0.046);

const camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.05, 120);
camera.position.set(...CAMERA_PRESETS.hero.pos);

const renderer = new THREE.WebGLRenderer({
  antialias: true,
  powerPreference: 'high-performance',
});
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.25;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false;
renderer.shadowMap.needsUpdate = true;
container.appendChild(renderer.domElement);

// Post-procesado con Bloom óptico calibrado SOLO para LEDs Y y pantallas (threshold alto = cero halos en carrocería!)
let composer = null;
let bloomPass = null;
let useBloom = true;
try {
  composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  bloomPass = new UnrealBloomPass(
    new THREE.Vector2(window.innerWidth, window.innerHeight),
    0.20,  // strength elegante y contenido
    0.32,  // radius limpio
    2.45   // threshold alto: solo brillan los LEDs emisivos, JAMÁS el clearcoat del techo!
  );
  composer.addPass(bloomPass);
  composer.addPass(new OutputPass());
} catch (err) {
  console.warn('EffectComposer desactivado, usando render directo:', err);
  composer = null;
}

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.055;
controls.minDistance = 1.05;
controls.maxDistance = 13.5;
controls.maxPolarAngle = Math.PI * 0.492;
controls.target.set(...CAMERA_PRESETS.hero.target);
controls.update();

// ============================================================================
// ENTORNO HDR DE ESTUDIO AUTOMOTRIZ PROCEDURAL (PMREM)
// ============================================================================
const pmremGenerator = new THREE.PMREMGenerator(renderer);
pmremGenerator.compileEquirectangularShader();

function createFeatheredSoftboxTexture(colorHex, intensity) {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#000';
  ctx.fillRect(0, 0, 256, 256);
  const grad = ctx.createRadialGradient(128, 128, 18, 128, 128, 126);
  const col = new THREE.Color(colorHex);
  const r = Math.min(255, Math.round(col.r * 255));
  const g = Math.min(255, Math.round(col.g * 255));
  const b = Math.min(255, Math.round(col.b * 255));
  grad.addColorStop(0.0, `rgba(${r},${g},${b},1.0)`);
  grad.addColorStop(0.55, `rgba(${r},${g},${b},0.65)`);
  grad.addColorStop(1.0, `rgba(${r},${g},${b},0.0)`);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 256);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return new THREE.MeshBasicMaterial({
    map: tex,
    color: new THREE.Color(0xffffff).multiplyScalar(intensity),
    side: THREE.DoubleSide,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
}

function createStudioEnvironment(mode = 'dark') {
  const envScene = new THREE.Scene();
  const isShowroom = mode === 'showroom';
  envScene.background = new THREE.Color(isShowroom ? 0x1a1e26 : 0x090b10);

  const addSoftbox = (w, h, pos, lookAt, colorHex, intensity) => {
    const geo = new THREE.PlaneGeometry(w, h);
    const mat = createFeatheredSoftboxTexture(colorHex, intensity);
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(...pos);
    mesh.lookAt(...lookAt);
    envScene.add(mesh);
  };

  // Tira cenital automotriz degradada (desplazada para evitar reflejo puntual en parabrisas!)
  addSoftbox(2.8, 11.0, [0.85, 7.2, 0.35], [0, 0.5, 0], 0xf6f9ff, isShowroom ? 2.40 : 1.75);
  // Tiras laterales largas suaves (definen la escultura de puertas, aletas 20"/21" y fibra de carbono)
  addSoftbox(12.0, 2.20, [-7.2, 2.25, 0.0], [0, 0.55, 0], 0xeef5ff, isShowroom ? 2.45 : 1.95);
  addSoftbox(12.0, 2.20, [ 7.2, 2.25, 0.0], [0, 0.55, 0], 0xeef5ff, isShowroom ? 2.40 : 1.90);
  // Relleno frontal suave (splitter carbono, matrícula REVUELTO SV, llantas Dromos y pinzas rojas)
  addSoftbox(7.8, 2.4, [-2.4, 2.1, -7.6], [0, 0.5, -1.0], 0xfff8f2, isShowroom ? 2.25 : 1.85);
  addSoftbox(6.8, 2.0, [ 2.2, 1.6, -7.4], [0, 0.4, -1.0], 0xeaf2ff, isShowroom ? 1.65 : 1.30);
  // Luz trasera alta (alerón cuello de cisne, escapes hexagonales, difusor y V12)
  addSoftbox(7.8, 2.4, [ 2.4, 3.1,  7.4], [0, 0.7,  1.2], 0xf5f8ff, isShowroom ? 2.30 : 1.90);
  addSoftbox(5.6, 1.8, [-2.6, 2.3,  6.8], [0, 0.6,  1.0], 0xe8f0ff, isShowroom ? 1.75 : 1.35);
  // Sutilísimo matiz cálido-rojo lejano (jamás tiñe la carrocería negra!)
  addSoftbox(3.0, 4.0, [-6.5, 3.0,  7.5], [0, 0.8,  0.0], 0xdd2020, isShowroom ? 0.16 : 0.22);

  if (isShowroom) {
    addSoftbox(14.0, 14.0, [0, 8.8, 0], [0, 0, 0], 0xdce4f0, 0.78);
  }

  const rt = pmremGenerator.fromScene(envScene, 0.04);
  return rt.texture;
}

const envDark = createStudioEnvironment('dark');
const envShowroom = createStudioEnvironment('showroom');
scene.environment = envDark;

// Luces directas sutiles para sombras suaves y lectura de cabina/motor V12
const keyLight = new THREE.DirectionalLight(0xfffaf2, 1.20);
keyLight.position.set(-4.5, 6.8, -5.2);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048);
keyLight.shadow.camera.near = 1;
keyLight.shadow.camera.far = 20;
keyLight.shadow.camera.left = -4;
keyLight.shadow.camera.right = 4;
keyLight.shadow.camera.top = 4;
keyLight.shadow.camera.bottom = -4;
keyLight.shadow.bias = -0.0005;
scene.add(keyLight);

const rimLight = new THREE.DirectionalLight(0xdce8ff, 0.85);
rimLight.position.set(4.8, 4.2, 5.5);
scene.add(rimLight);

// Luz hemisférica difusa suave (revela cabina Q-Citura y V12 sin generar puntos especulares sobre el clearcoat!)
const hemiLight = new THREE.HemisphereLight(0xeef4ff, 0x1a1e28, 0.72);
scene.add(hemiLight);

const engineFill = new THREE.DirectionalLight(0xfff4e6, 0.55);
engineFill.position.set(1.5, 5.5, 3.8);
scene.add(engineFill);

// ============================================================================
// SUELO ARQUITECTÓNICO DE HORMIGÓN OSCURO + SOMBRA DE CONTACTO
// ============================================================================
function createFloorTexture() {
  const c = document.createElement('canvas');
  c.width = 1024;
  c.height = 1024;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#0c0d10';
  ctx.fillRect(0, 0, 1024, 1024);

  // Grano sutil de hormigón carbón arquitectónico
  for (let i = 0; i < 16000; i++) {
    const x = Math.random() * 1024;
    const y = Math.random() * 1024;
    const v = 10 + Math.floor(Math.random() * 14);
    ctx.fillStyle = `rgba(${v},${v + 1},${v + 2},0.38)`;
    ctx.fillRect(x, y, 2, 2);
  }
  // Juntas de losas de hormigón
  ctx.strokeStyle = 'rgba(0,0,0,0.68)';
  ctx.lineWidth = 3;
  for (let k = 0; k <= 1024; k += 256) {
    ctx.beginPath(); ctx.moveTo(k, 0); ctx.lineTo(k, 1024); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, k); ctx.lineTo(1024, k); ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(10, 10);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  return tex;
}

const floorMat = new THREE.MeshStandardMaterial({
  map: createFloorTexture(),
  roughness: 0.56,
  metalness: 0.10,
  envMapIntensity: 0.28,
});
const floorMesh = new THREE.Mesh(new THREE.CircleGeometry(32, 72), floorMat);
floorMesh.rotation.x = -Math.PI / 2;
floorMesh.position.y = 0.0;
floorMesh.receiveShadow = true;
scene.add(floorMesh);

// Sombra de contacto realista bajo los neumáticos y el fondo plano
function createContactShadow() {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 1024;
  const ctx = c.getContext('2d');
  const grad = ctx.createRadialGradient(256, 512, 40, 256, 512, 240);
  grad.addColorStop(0.0, 'rgba(0,0,0,0.88)');
  grad.addColorStop(0.55, 'rgba(0,0,0,0.62)');
  grad.addColorStop(1.0, 'rgba(0,0,0,0.0)');
  ctx.fillStyle = grad;
  ctx.scale(1, 2);
  ctx.fillRect(0, 0, 512, 512);
  const tex = new THREE.CanvasTexture(c);
  const mesh = new THREE.Mesh(
    new THREE.PlaneGeometry(2.65, 5.45),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0.92 })
  );
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.set(0, 0.002, -0.05);
  return mesh;
}
scene.add(createContactShadow());

// ============================================================================
// CARGA DEL MODELO GLB (222.740 TRIÁNGULOS · EXT_meshopt_compression + WebP)
// ============================================================================
let carRoot = null;
let pivotDoorL = null;
let pivotDoorR = null;
const emissiveMats = [];
const allVehicleMats = new Set();

const doorAnim = {
  targetL: 0,
  targetR: 0,
  currentL: 0,
  currentR: 0,
};

const OPEN_ROT_L = {
  x: THREE.MathUtils.degToRad(-53.0),
  y: THREE.MathUtils.degToRad(-13.0),
  z: THREE.MathUtils.degToRad(-6.0),
};
const OPEN_ROT_R = {
  x: THREE.MathUtils.degToRad(-53.0),
  y: THREE.MathUtils.degToRad(+13.0),
  z: THREE.MathUtils.degToRad(+6.0),
};

const progressBar = document.getElementById('progress-bar');
const progressPct = document.getElementById('progress-pct');
const progressLabel = document.getElementById('progress-label');
const loaderOverlay = document.getElementById('loader-overlay');

const maxAniso = renderer.capabilities.getMaxAnisotropy();
const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);

loader.load(
  './assets/model/Lamborghini_Revuelto_SV_Black_Red.glb',
  (gltf) => {
    carRoot = gltf.scene;
    let triCount = 0;
    let meshCount = 0;

    carRoot.traverse((obj) => {
      if (obj.name === 'Pivot_ScissorDoor_L') pivotDoorL = obj;
      if (obj.name === 'Pivot_ScissorDoor_R') pivotDoorR = obj;

      if (obj.isMesh) {
        meshCount++;
        const geom = obj.geometry;
        if (geom.index) triCount += geom.index.count / 3;
        else if (geom.attributes.position) triCount += geom.attributes.position.count / 3;

        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        mats.forEach((m) => {
          if (!m) return;
          allVehicleMats.add(m);

          // Máxima nitidez anisotrópica en fibra de carbono, Q-Citura, frenos y matrículas
          ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap'].forEach((slot) => {
            if (m[slot]) m[slot].anisotropy = maxAniso;
          });

          const n = m.name || '';
          if (n.startsWith('Glass_') && n !== 'Glass_Projector_Optic') {
            m.transparent = true;
            m.depthWrite = false;
            m.envMapIntensity = 1.90;
            obj.castShadow = false;
          } else {
            obj.castShadow = true;
            obj.receiveShadow = true;
          }

          if (n === 'Paint_Obsidian_Black') {
            m.envMapIntensity = 1.95;
            if (m.normalScale) m.normalScale.set(0.18, 0.18);
          } else if (n.startsWith('Carbon_Fiber_')) {
            m.envMapIntensity = 1.55;
          } else if (n.startsWith('Paint_') || n === 'Caliper_Rosso_Red') {
            m.envMapIntensity = 1.45;
          } else if (n.startsWith('Metal_') || n === 'Brake_Disc_Ceramic' || n.startsWith('Wheel_')) {
            m.envMapIntensity = 1.40;
          } else {
            m.envMapIntensity = 1.20;
          }

          if (n === 'LED_Taillight_Red') {
            m.color.setRGB(0.42, 0.0, 0.0);
            m.emissive.setRGB(0.95, 0.0, 0.0);
            m.emissiveIntensity = 1.65;
            m.roughness = 0.35;
          }

          if (m.emissive && (m.emissive.r > 0.01 || m.emissive.g > 0.01 || m.emissive.b > 0.01 || m.emissiveMap)) {
            if (!emissiveMats.some((item) => item.mat === m)) {
              emissiveMats.push({ mat: m, baseIntensity: m.emissiveIntensity || 1.0 });
            }
          }
        });
      }
    });

    scene.add(carRoot);
    renderer.shadowMap.needsUpdate = true;

    const statsEl = document.getElementById('mesh-stats');
    if (statsEl) {
      statsEl.textContent = `${Math.round(triCount).toLocaleString('es-ES')} tris · ${meshCount} piezas · ${allVehicleMats.size} PBR`;
    }

    progressBar.style.width = '100%';
    progressPct.textContent = '100%';
    progressLabel.textContent = 'Escena 3D lista';
    setTimeout(() => loaderOverlay.classList.add('done'), 260);
  },
  (xhr) => {
    if (xhr.lengthComputable && xhr.total > 0) {
      const pct = Math.min(99, Math.round((xhr.loaded / xhr.total) * 100));
      const mbLoaded = (xhr.loaded / 1048576).toFixed(1);
      const mbTotal = (xhr.total / 1048576).toFixed(1);
      progressBar.style.width = `${pct}%`;
      progressPct.textContent = `${pct}%`;
      progressLabel.textContent = `Descargando geometría GLB (${mbLoaded} / ${mbTotal} MB)`;
    } else {
      progressLabel.textContent = 'Cargando geometría de alta precisión...';
    }
  },
  (err) => {
    console.error('Error cargando GLB:', err);
    progressLabel.textContent = 'Error cargando el modelo 3D. Revisa la consola.';
  }
);

// ============================================================================
// TRANSICIÓN SUAVE DE CÁMARAS
// ============================================================================
const camTransition = {
  active: false,
  startPos: new THREE.Vector3(),
  endPos: new THREE.Vector3(),
  startTarget: new THREE.Vector3(),
  endTarget: new THREE.Vector3(),
  startFov: 38,
  endFov: 38,
  t: 0,
};

function goToCamera(key) {
  const preset = CAMERA_PRESETS[key];
  if (!preset) return;

  camTransition.active = true;
  camTransition.t = 0;
  camTransition.startPos.copy(camera.position);
  camTransition.endPos.set(...preset.pos);
  camTransition.startTarget.copy(controls.target);
  camTransition.endTarget.set(...preset.target);
  camTransition.startFov = camera.fov;
  camTransition.endFov = preset.fov;

  if (preset.autoOpenBoth) setDoorsState('both');
  else if (preset.autoOpenLeft) setDoorsState('left');

  document.querySelectorAll('.cam-btn').forEach((b) => {
    b.classList.toggle('active', b.dataset.cam === key);
  });
}

// Cancelar transición automática si el usuario toma el control manual
controls.addEventListener('start', () => {
  camTransition.active = false;
});

// ============================================================================
// CONTROLES DE UI (PUERTAS, ESTUDIO, LUCES, GALERÍA 4K)
// ============================================================================
function setDoorsState(mode) {
  if (mode === 'closed') {
    doorAnim.targetL = 0;
    doorAnim.targetR = 0;
  } else if (mode === 'left') {
    doorAnim.targetL = 1;
    doorAnim.targetR = 0;
  } else if (mode === 'both') {
    doorAnim.targetL = 1;
    doorAnim.targetR = 1;
  }
  document.getElementById('btn-door-closed').classList.toggle('active', mode === 'closed');
  document.getElementById('btn-door-left').classList.toggle('active', mode === 'left');
  document.getElementById('btn-door-both').classList.toggle('active', mode === 'both');
}

document.getElementById('btn-door-closed').addEventListener('click', () => setDoorsState('closed'));
document.getElementById('btn-door-left').addEventListener('click', () => setDoorsState('left'));
document.getElementById('btn-door-both').addEventListener('click', () => setDoorsState('both'));

// Entorno Oscuro vs Showroom
function setStudioMode(mode) {
  const isShowroom = mode === 'showroom';
  scene.environment = isShowroom ? envShowroom : envDark;
  const bgCol = isShowroom ? 0x12151b : 0x060709;
  scene.background.setHex(bgCol);
  scene.fog.color.setHex(bgCol);
  scene.fog.density = isShowroom ? 0.036 : 0.052;
  keyLight.intensity = isShowroom ? 1.65 : 1.05;
  rimLight.intensity = isShowroom ? 0.95 : 0.60;
  floorMat.envMapIntensity = isShowroom ? 0.46 : 0.28;

  document.getElementById('btn-env-dark').classList.toggle('active', !isShowroom);
  document.getElementById('btn-env-showroom').classList.toggle('active', isShowroom);
}

document.getElementById('btn-env-dark').addEventListener('click', () => setStudioMode('dark'));
document.getElementById('btn-env-showroom').addEventListener('click', () => setStudioMode('showroom'));

// Exposición
const expSlider = document.getElementById('exposure-slider');
const expVal = document.getElementById('exposure-val');
expSlider.addEventListener('input', () => {
  const v = parseFloat(expSlider.value);
  renderer.toneMappingExposure = v;
  expVal.textContent = v.toFixed(2);
});

// Firma LED
let lightsOn = true;
document.getElementById('btn-lights').addEventListener('click', (e) => {
  lightsOn = !lightsOn;
  e.currentTarget.classList.toggle('active', lightsOn);
  emissiveMats.forEach(({ mat, baseIntensity }) => {
    mat.emissiveIntensity = lightsOn ? baseIntensity : 0.0;
  });
});

// Bloom
document.getElementById('btn-bloom').addEventListener('click', (e) => {
  useBloom = !useBloom;
  e.currentTarget.classList.toggle('active', useBloom);
});

// Auto-rotación
document.getElementById('btn-autorotate').addEventListener('click', (e) => {
  controls.autoRotate = !controls.autoRotate;
  controls.autoRotateSpeed = 0.85;
  e.currentTarget.classList.toggle('active', controls.autoRotate);
});

// Wireframe
let isWire = false;
document.getElementById('btn-wireframe').addEventListener('click', (e) => {
  isWire = !isWire;
  e.currentTarget.classList.toggle('active', isWire);
  allVehicleMats.forEach((m) => {
    m.wireframe = isWire;
  });
});

// Cámaras dock
document.querySelectorAll('.cam-btn').forEach((btn) => {
  btn.addEventListener('click', () => goToCamera(btn.dataset.cam));
});

// Modo Cine (ocultar HUD)
function toggleCinemaMode() {
  const on = document.body.classList.toggle('cinema-mode');
  document.getElementById('btn-restore-hud').classList.toggle('hidden', !on);
}
document.getElementById('btn-hud').addEventListener('click', toggleCinemaMode);
document.getElementById('btn-restore-hud').addEventListener('click', toggleCinemaMode);

// Pestañas: 3D / Galería 4K / Ficha
const galleryOverlay = document.getElementById('gallery-overlay');
const specsOverlay = document.getElementById('specs-overlay');
const tab3d = document.getElementById('tab-3d');
const tabGallery = document.getElementById('tab-gallery');
const tabSpecs = document.getElementById('tab-specs');

let activeTab = '3d';
function setActiveTab(tab) {
  activeTab = tab;
  galleryOverlay.classList.toggle('hidden', tab !== 'gallery');
  specsOverlay.classList.toggle('hidden', tab !== 'specs');
  tab3d.classList.toggle('active', tab === '3d');
  tabGallery.classList.toggle('active', tab === 'gallery');
  tabSpecs.classList.toggle('active', tab === 'specs');
}
tab3d.addEventListener('click', () => setActiveTab('3d'));
tabGallery.addEventListener('click', () => setActiveTab('gallery'));
tabSpecs.addEventListener('click', () => setActiveTab('specs'));
document.getElementById('close-gallery').addEventListener('click', () => setActiveTab('3d'));
document.getElementById('close-specs').addEventListener('click', () => setActiveTab('3d'));

// Poblar Galería 4K + Lightbox
const galleryGrid = document.getElementById('gallery-grid');
const lightbox = document.getElementById('lightbox');
const lbImg = document.getElementById('lb-img');
const lbTitle = document.getElementById('lb-title');
const lbOpenRaw = document.getElementById('lb-open-raw');
let lbIndex = 0;

function openLightbox(idx) {
  lbIndex = (idx + GALLERY_ITEMS.length) % GALLERY_ITEMS.length;
  const item = GALLERY_ITEMS[lbIndex];
  const src = `./assets/renders/${item.file}`;
  lbImg.src = src;
  lbImg.alt = item.title;
  lbTitle.textContent = item.title;
  lbOpenRaw.href = src;
  lightbox.classList.remove('hidden');
}

GALLERY_ITEMS.forEach((item, idx) => {
  const thumbFile = item.file.replace(/\.png$/i, '.jpg');
  const card = document.createElement('article');
  card.className = 'gallery-card';
  card.innerHTML = `
    <img src="./assets/renders/thumbs/${thumbFile}" alt="${item.title}" loading="eager" decoding="async" />
    <div class="gallery-card-meta">
      <span class="gallery-card-title">${item.title}</span>
      <span class="gallery-card-res">4K UHD</span>
    </div>
  `;
  card.addEventListener('click', () => openLightbox(idx));
  galleryGrid.appendChild(card);
});

document.getElementById('lb-close').addEventListener('click', () => lightbox.classList.add('hidden'));
document.getElementById('lb-prev').addEventListener('click', () => openLightbox(lbIndex - 1));
document.getElementById('lb-next').addEventListener('click', () => openLightbox(lbIndex + 1));
lightbox.addEventListener('click', (e) => {
  if (e.target === lightbox) lightbox.classList.add('hidden');
});

// Atajos de teclado
window.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    if (!lightbox.classList.contains('hidden')) lightbox.classList.add('hidden');
    else setActiveTab('3d');
    return;
  }
  if (!lightbox.classList.contains('hidden')) {
    if (e.key === 'ArrowLeft') openLightbox(lbIndex - 1);
    if (e.key === 'ArrowRight') openLightbox(lbIndex + 1);
    return;
  }
  const k = e.key.toLowerCase();
  if (k === 'h') toggleCinemaMode();
  if (k === 'd') setDoorsState(doorAnim.targetL > 0.5 ? 'closed' : 'left');
  if (k === 'l') document.getElementById('btn-lights').click();
  if (k === 'r') document.getElementById('btn-autorotate').click();
  const camMap = {
    '1': 'hero', '2': 'side', '3': 'rear', '4': 'front', '5': 'wheel',
    '6': 'engine', '7': 'exhaust', '8': 'interior', '9': 'doors', '0': 'top',
  };
  if (camMap[k]) goToCamera(camMap[k]);
});

// Resize
window.addEventListener('resize', () => {
  const w = window.innerWidth;
  const h = window.innerHeight;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h);
  if (composer) composer.setSize(w, h);
  if (bloomPass) bloomPass.resolution.set(w, h);
});

// ============================================================================
// BUCLE DE RENDERIZADO EN TIEMPO REAL
// ============================================================================
const clock = new THREE.Clock();

function easeInOutCubic(x) {
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
}

const prefersReducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.08);
  if (activeTab !== '3d') return;

  // Transición suave y ágil de cámara (inmediata si prefers-reduced-motion está activo)
  if (camTransition.active) {
    camTransition.t = prefersReducedMotion ? 1 : Math.min(1, camTransition.t + dt * 1.45);
    const e = easeInOutCubic(camTransition.t);
    camera.position.lerpVectors(camTransition.startPos, camTransition.endPos, e);
    controls.target.lerpVectors(camTransition.startTarget, camTransition.endTarget, e);
    camera.fov = THREE.MathUtils.lerp(camTransition.startFov, camTransition.endFov, e);
    camera.updateProjectionMatrix();
    if (camTransition.t >= 1) camTransition.active = false;
  }

  // Animación fluida de puertas de tijera Lamborghini
  const doorSpeed = prefersReducedMotion ? 1.0 : Math.min(1, dt * 3.2);
  const doorMoving =
    Math.abs(doorAnim.targetL - doorAnim.currentL) > 0.001 ||
    Math.abs(doorAnim.targetR - doorAnim.currentR) > 0.001;
  doorAnim.currentL += (doorAnim.targetL - doorAnim.currentL) * doorSpeed;
  doorAnim.currentR += (doorAnim.targetR - doorAnim.currentR) * doorSpeed;

  if (pivotDoorL) {
    const f = easeInOutCubic(Math.max(0, Math.min(1, doorAnim.currentL)));
    pivotDoorL.rotation.set(OPEN_ROT_L.x * f, OPEN_ROT_L.y * f, OPEN_ROT_L.z * f, 'XYZ');
  }
  if (pivotDoorR) {
    const f = easeInOutCubic(Math.max(0, Math.min(1, doorAnim.currentR)));
    pivotDoorR.rotation.set(OPEN_ROT_R.x * f, OPEN_ROT_R.y * f, OPEN_ROT_R.z * f, 'XYZ');
  }
  if (doorMoving) {
    renderer.shadowMap.needsUpdate = true;
  }

  controls.update();

  if (composer && useBloom) {
    composer.render();
  } else {
    renderer.render(scene, camera);
  }
}

animate();
