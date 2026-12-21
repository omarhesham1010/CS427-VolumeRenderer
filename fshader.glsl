#version 430 core
// Ray-marched DVR, front-to-back alpha compositing.

in vec3 vObjectPos;
out vec4 fragColor;

uniform sampler3D uVolume;
uniform vec3 uCameraPos;
uniform int uSteps;
uniform float uTFShift; // shifts the transfer function's breakpoints (keys [ ])

uniform int uRenderMode; // 0 = DVR composite, 1 = iso-surface
uniform float uIsoValue;

uniform int uClipEnabled;
uniform vec3 uClipNormal;
uniform float uClipOffset;

uniform int uSkipMode; // 0 = none, 1 = sphere bound, 2 = min-max grid
uniform int uSkipGridN;
uniform ivec3 uSkipGridDims;

// Filled by minmax.comp. Packed per brick: low byte min, next byte max.
layout(std430, binding = 0) readonly buffer SkipGridBuffer {
    uint uSkipGrid[];
};

// 5-stop transfer function: density in [0,1] -> (rgb, alpha).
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

// Central-difference gradient, used as the surface normal.
uniform vec3 uVoxelStep;
vec3 densityGradient(vec3 texCoord)
{
    float dx = texture(uVolume, texCoord + vec3(uVoxelStep.x,0,0)).r - texture(uVolume, texCoord - vec3(uVoxelStep.x,0,0)).r;
    float dy = texture(uVolume, texCoord + vec3(0,uVoxelStep.y,0)).r - texture(uVolume, texCoord - vec3(0,uVoxelStep.y,0)).r;
    float dz = texture(uVolume, texCoord + vec3(0,0,uVoxelStep.z)).r - texture(uVolume, texCoord - vec3(0,0,uVoxelStep.z)).r;
    return vec3(dx, dy, dz);
}

// Blinn-Phong shading for one sample, using the density gradient as normal.
vec3 shadeSample(vec3 baseColor, vec3 texCoord, vec3 viewDir)
{
    vec3 grad = densityGradient(texCoord);
    float gradLen = length(grad);
    if (gradLen < 1e-5) return baseColor;
    vec3 normal = -grad / gradLen;

    vec3 lightDir = normalize(uCameraPos + vec3(0.6, 0.8, 0.3));
    vec3 halfVec = normalize(lightDir - viewDir);

    float ambient = 0.35;
    float diffuse = 0.55 * max(dot(normal, lightDir), 0.0);
    float specular = 0.30 * pow(max(dot(normal, halfVec), 0.0), 24.0);

    return baseColor * (ambient + diffuse) + vec3(1.0) * specular;
}

// Slab-method ray/box intersection against [-1,1]^3.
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

// Per-pixel hash, jitters ray start to turn banding into noise.
float screenHash(vec2 co)
{
    return fract(sin(dot(co, vec2(12.9898, 78.233))) * 43758.5453);
}

// Synthetic phantom is zero outside the unit sphere.
vec2 raySphereIntersect(vec3 origin, vec3 dir)
{
    float b = dot(origin, dir);
    float c = dot(origin, origin) - 1.0;
    float disc = b * b - c;
    if (disc < 0.0) return vec2(1.0, -1.0); // miss
    float s = sqrt(disc);
    return vec2(-b - s, -b + s);
}

// Ray vs. clipping-plane half-space.
vec2 clipPlaneIntersect(vec3 origin, vec3 dir)
{
    float denom = dot(dir, uClipNormal);
    float d0 = dot(origin, uClipNormal) - uClipOffset;
    if (abs(denom) < 1e-6) {
        return d0 <= 0.0 ? vec2(-1e9, 1e9) : vec2(1.0, -1.0);
    }
    float tHit = -d0 / denom;
    return denom < 0.0 ? vec2(tHit, 1e9) : vec2(-1e9, tHit);
}

// True when the brick containing `pos` is fully empty (negligible alpha).
bool brickEmpty(vec3 pos)
{
    vec3 uvw = pos * 0.5 + 0.5;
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
        // Iso-surface: march until density crosses uIsoValue, shade and stop.
        float prevDensity = texture(uVolume, pos * 0.5 + 0.5).r;
        for (int i = 1; i < uSteps; ++i) {
            vec3 nextPos = pos + rayDir * stepSize;
            float density = texture(uVolume, nextPos * 0.5 + 0.5).r;
            if (prevDensity < uIsoValue && density >= uIsoValue) {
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
        discard;
    }

    // DVR mode: front-to-back alpha-composited ray march.
    vec3 accumColor = vec3(0.0);
    float accumAlpha = 0.0;
    float brickWorldSize = 2.0 / float(uSkipGridN);

    for (int i = 0; i < uSteps; ++i) {
        if (uSkipMode == 2 && brickEmpty(pos)) {
            pos += rayDir * brickWorldSize;
            continue;
        }

        vec3 texCoord = pos * 0.5 + 0.5;
        float density = texture(uVolume, texCoord).r;
        vec4 sampleColor = transferFunction(density);
        if (sampleColor.a > 0.01) {
            sampleColor.rgb = shadeSample(sampleColor.rgb, texCoord, rayDir);
        }

        accumColor += (1.0 - accumAlpha) * sampleColor.a * sampleColor.rgb;
        accumAlpha += (1.0 - accumAlpha) * sampleColor.a;

        if (accumAlpha >= 0.97) break;
        pos += rayDir * stepSize;
    }

    fragColor = vec4(accumColor, accumAlpha);
}
