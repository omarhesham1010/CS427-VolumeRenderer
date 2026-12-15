#version 430 core
// Bumped from 420 -> 430 (the course's project hardware/context already
// requests GL 4.3, see glutInitContextVersion(4,3) in Main.cpp): the `buffer`
// storage qualifier used by the SSBO below is GLSL 4.30+ only.
// Ray-marched Direct Volume Rendering (DVR), front-to-back alpha compositing.
//
// Pipeline (see the presentation's "Architecture" slide for the full picture):
//   1. The C++ host uploads one GL_R8 3D texture (the "volume") once at startup.
//   2. We draw a single unit cube [-1,1]^3 as proxy geometry.
//   3. Each fragment is a point on that cube's surface -> that IS the ray's
//      entry point into the volume. We walk forward along (entry - camera)
//      in fixed steps, sampling density and compositing color+opacity, until
//      we leave the box or alpha saturates (early ray termination).
//
// This is the course's Week 5-9 camera/projection work (uCameraPos, the
// view/projection matrices in the vertex shader) feeding directly into the
// ray-marching math below.

in vec3 vObjectPos;
out vec4 fragColor;

uniform sampler3D uVolume;
uniform vec3 uCameraPos;   // camera position in the SAME object space as the cube ([-1,1]^3)
uniform int uSteps;        // ray-march sample count (the FPS-vs-quality experiment knob)
uniform float uTFShift;    // live transfer-function control (keys [ and ]): shifts every
                           // density breakpoint left/right, e.g. to reveal denser/sparser
                           // structure without recompiling anything -- the course's own
                           // "no GUI toolkit" TF-editor MVP.

// Phase 2 (Weeks 8-9) addition: render mode toggle (key 'M'). 0 = the
// composited DVR above, 1 = iso-surface mode -- march until density first
// crosses uIsoValue, shade just that one point as an opaque surface, and
// stop (no further compositing past the hit).
uniform int uRenderMode;
uniform float uIsoValue;

// Phase 2 (Weeks 8-9) addition: one arbitrary clipping plane (key 'C' to
// toggle, '<'/'>' to slide it). Any sample with dot(objectPos, uClipNormal)
// > uClipOffset is cut away from the march entirely, in BOTH modes -- this
// is what lets a demo "cut into" the phantom and show the ray-marcher is
// really sampling 3D structure, not a flat billboard.
uniform int uClipEnabled;
uniform vec3 uClipNormal;
uniform float uClipOffset;

// Phase 3 acceleration-structure comparison (key 'K'): which empty-space-skip
// technique is active. 0 = none, 1 = the analytic-sphere bound further down
// (dataset-specific), 2 = the min-max brick grid below (dataset-agnostic:
// built on the GPU by a compute shader, minmax.comp, from whatever volume
// buffer is actually loaded, so it keeps working once a real scanned dataset
// replaces the synthetic phantom -- see buildMinMaxGridGPU() in Main.cpp).
uniform int uSkipMode;
uniform int uSkipGridN;       // conservative single brick count (max over axes), for the
                               // brick-jump step size in the DVR loop below
uniform ivec3 uSkipGridDims;  // actual per-axis brick counts, for indexing uSkipGrid

// Same buffer minmax.comp (a compute shader) writes and brickvshader.glsl
// also reads for the instanced debug overlay (key 'B') -- one packed uint
// per brick: low byte = min density, next byte = max density, both 0..255.
// A flat SSBO has no sampler-style normalized-coordinate/filtering support,
// unlike the GL_RG8 3D texture this replaced, so brickEmpty() below indexes
// it manually instead of calling texture().
layout(std430, binding = 0) readonly buffer SkipGridBuffer {
    uint uSkipGrid[];
};

// --- simple 5-stop transfer function: density in [0,1] -> (rgb, alpha) ---
// Loosely modeled after a CT windowing ramp: near-empty air, faint soft
// tissue, a brighter "skin" band, and a dense "bone-like" core.
vec4 transferFunction(float d)
{
    float d0 = clamp(0.00 + uTFShift, 0.0, 1.0);
    float d1 = clamp(0.16 + uTFShift, 0.0, 1.0);
    float d2 = clamp(0.34 + uTFShift, 0.0, 1.0);
    float d3 = clamp(0.58 + uTFShift, 0.0, 1.0);
    float d4 = 1.00;
    vec4 c0 = vec4(0.00, 0.00, 0.00, 0.00);
    vec4 c1 = vec4(0.55, 0.30, 0.25, 0.10);
    vec4 c2 = vec4(0.85, 0.65, 0.55, 0.32);
    vec4 c3 = vec4(0.92, 0.90, 0.85, 0.55);
    vec4 c4 = vec4(1.00, 1.00, 0.98, 0.90);

    if (d < d1) return mix(c0, c1, smoothstep(d0, d1, d));
    if (d < d2) return mix(c1, c2, smoothstep(d1, d2, d));
    if (d < d3) return mix(c2, c3, smoothstep(d2, d3, d));
    return mix(c3, c4, smoothstep(d3, d4, d));
}

// Central-difference gradient of the density field, in the SAME [-1,1]^3
// object space the ray marches in. One voxel step = 2.0/uVolN per axis
// (the texture covers [0,1]^3 over the full N^3 grid). The gradient of a
// density field points toward INCREASING density, i.e. into the material,
// so the outward-facing surface normal is the NEGATED, normalized gradient.
// Per-axis texture-space offset = 2.0 / that axis's voxel count, set once
// from C++ (display()). Was a single scalar when the volume was always a
// cube (64^3); now a vec3 since a real dataset's axes can differ
// (256x256x109) and each needs its own correctly-sized offset.
uniform vec3 uVoxelStep;
vec3 densityGradient(vec3 texCoord)
{
    float dx = texture(uVolume, texCoord + vec3(uVoxelStep.x,0,0)).r - texture(uVolume, texCoord - vec3(uVoxelStep.x,0,0)).r;
    float dy = texture(uVolume, texCoord + vec3(0,uVoxelStep.y,0)).r - texture(uVolume, texCoord - vec3(0,uVoxelStep.y,0)).r;
    float dz = texture(uVolume, texCoord + vec3(0,0,uVoxelStep.z)).r - texture(uVolume, texCoord - vec3(0,0,uVoxelStep.z)).r;
    return vec3(dx, dy, dz);
}

// Blinn-Phong shading (ambient + diffuse + specular) for one volume sample,
// using the density gradient as the surface normal. A single fixed light
// roughly over the camera's shoulder -- plenty for a static demo render.
vec3 shadeSample(vec3 baseColor, vec3 texCoord, vec3 viewDir)
{
    vec3 grad = densityGradient(texCoord);
    float gradLen = length(grad);
    if (gradLen < 1e-5) return baseColor; // flat region (e.g. empty space): no lighting info, skip shading
    vec3 normal = -grad / gradLen; // outward-facing: density increases inward

    vec3 lightDir = normalize(uCameraPos + vec3(0.6, 0.8, 0.3));
    vec3 halfVec = normalize(lightDir - viewDir);

    float ambient = 0.35;
    float diffuse = 0.55 * max(dot(normal, lightDir), 0.0);
    float specular = 0.30 * pow(max(dot(normal, halfVec), 0.0), 24.0);

    return baseColor * (ambient + diffuse) + vec3(1.0) * specular;
}

// Slab-method ray/box intersection against [-1,1]^3. Returns (tNear, tFar)
// along the ray from `origin`. IMPORTANT: the C++ side culls FRONT faces and
// draws only the cube's BACK faces (see Main.cpp init()), so the proxy
// geometry keeps rendering even when the camera is INSIDE the volume (the
// front faces would vanish in that case, but the back faces never do). That
// means vObjectPos below is the ray's EXIT point, not its entry point -- so
// we re-derive the true entry point analytically from the camera position
// instead of assuming the rasterized fragment position is where the ray
// starts. tNear is clamped to 0 so an in-box camera starts marching from
// its own position rather than from a negative (behind-camera) intersection.
vec2 rayBoxIntersect(vec3 origin, vec3 invDir)
{
    vec3 t0 = (vec3(-1.0) - origin) * invDir;
    vec3 t1 = (vec3(1.0) - origin) * invDir;
    vec3 tMin = min(t0, t1);
    vec3 tMax = max(t0, t1);
    float tNear = max(max(tMin.x, tMin.y), tMin.z);
    float tFar = min(min(tMax.x, tMax.y), tMax.z);
    return vec2(tNear, tFar);
}

// Cheap per-pixel hash (no texture lookup needed) used only to jitter each
// ray's starting offset by a fraction of one step. Fixed sample counts with
// an un-jittered start produce visible "onion ring" banding where neighboring
// pixels' sample planes line up into coherent stripes; offsetting each ray by
// a different sub-step amount turns that coherent banding into incoherent,
// much-less-visible dithering noise instead -- a standard ray marching fix.
float screenHash(vec2 co)
{
    return fract(sin(dot(co, vec2(12.9898, 78.233))) * 43758.5453);
}

// Empty-space skipping: the synthetic phantom is analytically zero for
// ||p|| > 1 (see buildSyntheticVolume() in Main.cpp -- density is clamped to
// 0 outside the unit sphere even though the texture itself fills the whole
// [-1,1]^3 cube). So instead of marching from the CUBE's entry point
// (wasting steps on the empty corners every cube has outside its inscribed
// sphere), analytically intersect the ray with that unit sphere too and
// start/stop marching at the sphere bounds instead -- a real, if
// dataset-specific, empty-space-skip, not just the early-exit-on-opacity
// already in the loop below.
vec2 raySphereIntersect(vec3 origin, vec3 dir)
{
    float b = dot(origin, dir);
    float c = dot(origin, origin) - 1.0;
    float disc = b * b - c;
    if (disc < 0.0) return vec2(1.0, -1.0); // miss: near > far signals "no hit"
    float s = sqrt(disc);
    return vec2(-b - s, -b + s);
}

// Intersects the ray with the half-space dot(p, uClipNormal) <= uClipOffset,
// returning the [tNear, tFar] span (in ray-parameter t) that stays on the
// KEPT side. A plane through the origin splits every ray's [tBox] interval
// into at most one kept sub-interval, since the half-space is convex.
vec2 clipPlaneIntersect(vec3 origin, vec3 dir)
{
    float denom = dot(dir, uClipNormal);
    float d0 = dot(origin, uClipNormal) - uClipOffset; // signed distance at t=0
    if (abs(denom) < 1e-6) {
        // ray parallel to the plane: either entirely kept or entirely cut
        return d0 <= 0.0 ? vec2(-1e9, 1e9) : vec2(1.0, -1.0);
    }
    float tHit = -d0 / denom;
    // Moving along dir, the signed distance changes at rate `denom`.
    // If denom < 0 we are moving INTO the kept (<=0) side as t increases
    // past tHit, so tHit is where the kept span STARTS; otherwise it's
    // where the kept span ENDS.
    return denom < 0.0 ? vec2(tHit, 1e9) : vec2(-1e9, tHit);
}

// Min-max brick grid lookup (uSkipMode == 2): true when the WHOLE brick
// containing `pos` cannot contribute anything visible, i.e. even the
// brick's maximum density maps to a negligible transfer-function alpha.
//
// Deliberately a MUCH stricter threshold (1e-4) than the DVR loop's own
// per-sample visibility cutoff (0.01) below: using the same 0.01 cutoff here
// caused a real, visually confirmed banding/terracing artifact on the real
// head dataset (see README.md "Real dataset swap-in" -- neighboring bricks
// whose max density straddled 0.01 skipped inconsistently, leaving visible
// brick-grid-aligned contour seams through the faint skin shell). The real
// fix is to only ever skip bricks that are essentially TRUE EMPTY SPACE
// (background air, alpha ~0), and always fine-march any brick that has ANY
// genuinely visible density in it -- trading a smaller skip (so a bit less
// speedup) for a correct, artifact-free image.
bool brickEmpty(vec3 pos)
{
    vec3 uvw = pos * 0.5 + 0.5; // [-1,1]^3 -> [0,1]^3, same mapping as uVolume
    ivec3 b = clamp(ivec3(uvw * vec3(uSkipGridDims)), ivec3(0), uSkipGridDims - ivec3(1));
    int idx = (b.z * uSkipGridDims.y + b.y) * uSkipGridDims.x + b.x;
    uint cell = uSkipGrid[idx];
    float maxDensity = float((cell >> 8) & 0xFFu) / 255.0;
    return transferFunction(maxDensity).a <= 1e-4;
}

void main()
{
    vec3 rayDir = normalize(vObjectPos - uCameraPos);
    vec2 tBox = rayBoxIntersect(uCameraPos, 1.0 / rayDir);
    float tNear = max(tBox.x, 0.0);
    float tFar = tBox.y;

    // The analytic-sphere bound only narrows the march range correctly for a
    // volume that is radially zero outside r>1 (true of the synthetic
    // phantom, not guaranteed for a real dataset) -- so it only applies when
    // uSkipMode selects it explicitly, instead of always being baked in.
    if (uSkipMode == 1) {
        vec2 tSphere = raySphereIntersect(uCameraPos, rayDir);
        tNear = max(tNear, tSphere.x);
        tFar = min(tFar, tSphere.y);
    }

    if (uClipEnabled != 0) {
        vec2 tClip = clipPlaneIntersect(uCameraPos, rayDir);
        tNear = max(tNear, tClip.x);
        tFar = min(tFar, tClip.y);
    }
    if (tFar <= tNear) discard;

    float stepSize = (tFar - tNear) / float(uSteps);
    float jitter = screenHash(gl_FragCoord.xy) * stepSize;
    vec3 pos = uCameraPos + rayDir * (tNear + jitter);

    if (uRenderMode == 1) {
        // --- Iso-surface mode: march until density crosses uIsoValue from
        // below, then shade exactly that one point as an opaque surface and
        // stop -- distinct from the DVR composite below (no accumulation,
        // no transparency: either we hit the surface or the pixel is empty).
        float prevDensity = texture(uVolume, pos * 0.5 + 0.5).r;
        for (int i = 1; i < uSteps; ++i) {
            vec3 nextPos = pos + rayDir * stepSize;
            float density = texture(uVolume, nextPos * 0.5 + 0.5).r;
            if (prevDensity < uIsoValue && density >= uIsoValue) {
                // linearly refine the crossing point within this step for a
                // cleaner surface than snapping to the sample grid
                float t = (uIsoValue - prevDensity) / max(density - prevDensity, 1e-5);
                vec3 hitPos = mix(pos, nextPos, t);
                vec3 texCoord = hitPos * 0.5 + 0.5;
                vec3 baseColor = transferFunction(uIsoValue).rgb;
                fragColor = vec4(shadeSample(baseColor, texCoord, rayDir), 1.0);
                return;
            }
            pos = nextPos;
            prevDensity = density;
        }
        discard; // ray never reached the iso-value: nothing to draw here
    }

    // --- DVR mode (default): front-to-back alpha-composited ray march.
    vec3 accumColor = vec3(0.0);
    float accumAlpha = 0.0;
    // World-space size of one skip-grid brick (object space spans [-1,1],
    // i.e. a total width of 2.0, divided into uSkipGridN bricks per axis).
    // When the min-max grid says the current brick is empty, we advance the
    // ray by a whole brick instead of one fine ray-march step -- a real
    // block skip, not just the early-alpha-termination below. This can
    // occasionally overshoot a thin feature that starts exactly at a brick
    // boundary (a known, documented limitation of coarse block skipping;
    // an exact implementation would clip precisely to the brick's far face
    // instead of jumping a fixed distance).
    float brickWorldSize = 2.0 / float(uSkipGridN);

    for (int i = 0; i < uSteps; ++i) {
        if (uSkipMode == 2 && brickEmpty(pos)) {
            pos += rayDir * brickWorldSize;
            continue;
        }

        vec3 texCoord = pos * 0.5 + 0.5;  // [-1,1]^3 -> [0,1]^3
        float density = texture(uVolume, texCoord).r;
        vec4 sampleColor = transferFunction(density);
        if (sampleColor.a > 0.01) {
            sampleColor.rgb = shadeSample(sampleColor.rgb, texCoord, rayDir);
        }

        // front-to-back compositing
        accumColor += (1.0 - accumAlpha) * sampleColor.a * sampleColor.rgb;
        accumAlpha += (1.0 - accumAlpha) * sampleColor.a;

        if (accumAlpha >= 0.97) break;   // early ray termination
        pos += rayDir * stepSize;
    }

    fragColor = vec4(accumColor, accumAlpha);
}
