#!/usr/bin/env node
/**
 * validate_glb.mjs — Validacion objetiva del GLB web:
 *   1. Ejecuta el validador oficial Khronos `gltf-validator` (exige 0 errores).
 *   2. Verifica tamano <= 25 MB.
 *   3. Extrae cada imagen referenciada como `normalTexture` en el GLB y comprueba
 *      que es RGB/RGBA tangent-space (NO escala de grises ni mapa negro) con media
 *      cercana a (128, 128, 255).
 *
 * Uso:
 *   node scripts/validate_glb.mjs [assets/model/Lamborghini_Revuelto_SV_Black_Red.glb] [--no-fail]
 */
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
// Resolve globally installed gltf-validator if not in local node_modules
let validator;
try {
  validator = require('gltf-validator');
} catch {
  const globalRoot = execFileSync('npm', ['root', '-g'], { encoding: 'utf8' }).trim();
  validator = require(path.join(globalRoot, 'gltf-validator'));
}

const args = process.argv.slice(2);
const noFail = args.includes('--no-fail');
const glbArg = args.find((a) => !a.startsWith('--')) || 'assets/model/Lamborghini_Revuelto_SV_Black_Red.glb';
const glbPath = path.resolve(glbArg);
const MAX_MB = 25.0;

if (!fs.existsSync(glbPath)) {
  console.error(`[validate_glb] File not found: ${glbPath}`);
  process.exit(1);
}

const buf = fs.readFileSync(glbPath);
const sizeMB = buf.length / (1024 * 1024);

console.log('='.repeat(72));
console.log(`GLB VALIDATION REPORT — ${path.basename(glbPath)} (${sizeMB.toFixed(2)} MB)`);
console.log('='.repeat(72));

// 1. Official Khronos gltf-validator
const report = await validator.validateBytes(new Uint8Array(buf), {
  maxIssues: 100,
});
const issues = report.issues || { numErrors: 0, numWarnings: 0, numInfos: 0, messages: [] };
console.log(
  `[gltf-validator] errors=${issues.numErrors}, warnings=${issues.numWarnings}, infos=${issues.numInfos}, hints=${issues.numHints || 0}`
);
for (const msg of (issues.messages || []).slice(0, 15)) {
  const sev = ['ERROR', 'WARN', 'INFO', 'HINT'][msg.severity] || msg.severity;
  console.log(`  [${sev}] ${msg.code} @ ${msg.pointer || '/'}: ${msg.message}`);
}

// 2. Parse GLB JSON + BIN chunk to audit every normalTexture image
function parseGlb(buffer) {
  const magic = buffer.readUInt32LE(0);
  if (magic !== 0x46546c67) throw new Error('Invalid GLB magic header');
  let offset = 12;
  let gltfJson = null;
  let binChunk = null;
  while (offset < buffer.length) {
    const chunkLen = buffer.readUInt32LE(offset);
    const chunkType = buffer.readUInt32LE(offset + 4);
    const chunkData = buffer.subarray(offset + 8, offset + 8 + chunkLen);
    if (chunkType === 0x4e4f534a) {
      gltfJson = JSON.parse(chunkData.toString('utf8'));
    } else if (chunkType === 0x004e4942) {
      binChunk = chunkData;
    }
    offset += 8 + chunkLen;
  }
  return { gltfJson, binChunk };
}

const { gltfJson, binChunk } = parseGlb(buf);
const materials = gltfJson.materials || [];
const textures = gltfJson.textures || [];
const images = gltfJson.images || [];
const bufferViews = gltfJson.bufferViews || [];

console.log(
  `[glTF stats] meshes=${(gltfJson.meshes || []).length}, nodes=${(gltfJson.nodes || []).length}, materials=${materials.length}, textures=${textures.length}, images=${images.length}`
);
console.log(`[glTF extensionsUsed] ${(gltfJson.extensionsUsed || []).join(', ') || '(none)'}`);

// Collect all normalTexture references (including KHR_materials_clearcoat.clearcoatNormalTexture)
const normalRefs = [];
materials.forEach((mat, mIdx) => {
  const checks = [
    ['normalTexture', mat.normalTexture],
    ['clearcoatNormalTexture', mat.extensions?.KHR_materials_clearcoat?.clearcoatNormalTexture],
  ];
  for (const [slot, texInfo] of checks) {
    if (!texInfo) continue;
    const tex = textures[texInfo.index];
    const imgIdx = tex?.extensions?.EXT_texture_webp?.source ?? tex?.extensions?.KHR_texture_basisu?.source ?? tex?.source;
    const img = images[imgIdx];
    normalRefs.push({
      material: mat.name || `mat_${mIdx}`,
      slot,
      imgIdx,
      imgName: img?.name || `image_${imgIdx}`,
      mimeType: img?.mimeType || 'unknown',
      bufferView: img?.bufferView,
    });
  }
});

// Inspect each unique normal image with Python Pillow for exact RGB mean & channel check
const tmpDir = '/tmp/glb_normal_audit';
fs.rmSync(tmpDir, { recursive: true, force: true });
fs.mkdirSync(tmpDir, { recursive: true });

const uniqueImgs = new Map();
for (const ref of normalRefs) {
  if (ref.bufferView == null || uniqueImgs.has(ref.imgIdx)) continue;
  const bv = bufferViews[ref.bufferView];
  const start = bv.byteOffset || 0;
  const imgBytes = binChunk.subarray(start, start + bv.byteLength);
  const ext = ref.mimeType.includes('webp') ? 'webp' : ref.mimeType.includes('jpeg') ? 'jpg' : 'png';
  const fpath = path.join(tmpDir, `img_${ref.imgIdx}.${ext}`);
  fs.writeFileSync(fpath, imgBytes);
  uniqueImgs.set(ref.imgIdx, { fpath, ref });
}

let normalStats = {};
if (uniqueImgs.size > 0) {
  const pyScript = `
import sys, json
from PIL import Image
import numpy as np

out = {}
for item in json.loads(sys.argv[1]):
    idx, fpath = item["idx"], item["fpath"]
    im = Image.open(fpath)
    mode = im.mode
    w, h = im.size
    rgb = np.array(im.convert("RGB"), dtype=np.float64)
    mean_r, mean_g, mean_b = rgb[:,:,0].mean(), rgb[:,:,1].mean(), rgb[:,:,2].mean()
    std_r, std_g, std_b = rgb[:,:,0].std(), rgb[:,:,1].std(), rgb[:,:,2].std()
    # Detect grayscale encoded into RGB (R==G==B everywhere)
    rg_diff = np.abs(rgb[:,:,0] - rgb[:,:,1]).max()
    rb_diff = np.abs(rgb[:,:,0] - rgb[:,:,2]).max()
    is_grayscale = (mode in ("L", "LA", "1", "I", "F")) or (rg_diff < 1.5 and rb_diff < 1.5)
    is_black = (mean_r < 2.0 and mean_g < 2.0 and mean_b < 2.0)
    # Valid tangent-space normal map: RGB (not grayscale), mean near (128, 128, 255)
    valid_ts = (
        not is_grayscale
        and not is_black
        and (108.0 <= mean_r <= 148.0)
        and (108.0 <= mean_g <= 148.0)
        and (210.0 <= mean_b <= 255.0)
    )
    out[str(idx)] = {
        "mode": mode, "size": [w, h],
        "mean": [round(mean_r, 1), round(mean_g, 1), round(mean_b, 1)],
        "std": [round(std_r, 1), round(std_g, 1), round(std_b, 1)],
        "is_grayscale": bool(is_grayscale),
        "is_black": bool(is_black),
        "valid_tangent_space": bool(valid_ts),
    }
print(json.dumps(out))
`;
  const payload = JSON.stringify([...uniqueImgs.entries()].map(([idx, v]) => ({ idx, fpath: v.fpath })));
  const raw = execFileSync('python3', ['-c', pyScript, payload], { encoding: 'utf8' });
  normalStats = JSON.parse(raw);
}
fs.rmSync(tmpDir, { recursive: true, force: true });

console.log(`[normalTexture audit] ${normalRefs.length} material normal bindings (${uniqueImgs.size} unique images):`);
const badNormals = [];
for (const ref of normalRefs) {
  const st = normalStats[String(ref.imgIdx)];
  if (!st) {
    badNormals.push(`${ref.material}.${ref.slot} (${ref.imgName}): unreadable/external`);
    continue;
  }
  const flag = st.valid_tangent_space ? 'OK  ' : 'FAIL';
  const reason = st.is_black
    ? 'ALL_BLACK'
    : st.is_grayscale
      ? 'GRAYSCALE_HEIGHT_IN_NORMAL_SLOT'
      : !st.valid_tangent_space
        ? 'MEAN_OUT_OF_TANGENT_SPACE_RANGE'
        : 'tangent-space RGB';
  console.log(
    `  [${flag}] ${ref.material}.${ref.slot} -> ${ref.imgName} (${st.mode} ${st.size[0]}x${st.size[1]}) meanRGB=(${st.mean.join(', ')}) [${reason}]`
  );
  if (!st.valid_tangent_space) {
    badNormals.push(`${ref.material}.${ref.slot} (${ref.imgName}): ${reason}, mean=(${st.mean.join(',')})`);
  }
}

const failures = [];
if (issues.numErrors > 0) failures.push(`gltf-validator reported ${issues.numErrors} errors`);
if (sizeMB > MAX_MB) failures.push(`GLB size ${sizeMB.toFixed(2)} MB > ${MAX_MB} MB limit`);
if (badNormals.length > 0) failures.push(`${badNormals.length} invalid normalTexture binding(s)`);

console.log('='.repeat(72));
if (failures.length > 0) {
  console.log('RESULT: FAIL -> ' + failures.join('; '));
  if (!noFail) process.exit(1);
} else {
  console.log('RESULT: PASS');
}
