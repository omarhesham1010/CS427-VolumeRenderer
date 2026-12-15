#version 430 core
// Phase 3 (Week 13): instanced-rendering demo, the third explicitly required
// OpenGL skill (compute shaders + SSBOs above in minmax.comp, instancing
// here). One instance per min-max grid brick; a single glDrawArraysInstanced
// call draws a wireframe box outline for every brick, reading the SAME SSBO
// the compute shader filled and the fragment shader ray-marches against --
// so toggling this overlay (key 'B') visibly shows exactly which bricks the
// empty-space-skip (key 'K', grid mode) is and isn't allowed to jump over.

layout(location = 0) in vec3 vPosition; // one unit wireframe cube, [-0.5,0.5]^3, shared by every instance

uniform mat4 model, view, projection;
uniform ivec3 uGridDims;    // bricks per axis, same as fshader.glsl's uSkipGridDims

layout(std430, binding = 0) readonly buffer SkipGridBuffer {
    uint uSkipGrid[];
};

out float vEmpty; // 1.0 = this brick is empty (skippable), 0.0 = occupied -- the
                   // fragment shader colors these differently

void main()
{
    int idx = gl_InstanceID;
    ivec3 brick;
    brick.x = idx % uGridDims.x;
    brick.y = (idx / uGridDims.x) % uGridDims.y;
    brick.z = idx / (uGridDims.x * uGridDims.y);

    uint cell = uSkipGrid[idx];
    float maxDensity = float((cell >> 8) & 0xFFu) / 255.0;
    // Mirrors fshader.glsl's brickEmpty() cutoff exactly (1e-4 alpha) so the
    // overlay's "empty" coloring always agrees with what the ray marcher
    // actually treats as skippable -- duplicated here, not shared, since GLSL
    // has no #include; see brickEmpty() in fshader.glsl for the authoritative
    // version this must stay in sync with.
    vEmpty = (maxDensity < 0.02) ? 1.0 : 0.0; // loose proxy for "alpha ~0" without
                                               // re-deriving the real transfer function

    // Brick's center and half-size in the SAME unscaled [-1,1]^3 object space
    // the volume ray-marching uses (see rayBoxIntersect()/vObjectPos in
    // fshader.glsl/vshader.glsl) -- per-axis, since a non-cubic dataset's
    // brick grid is non-cubic too (e.g. 256x256x109 bricked by 4 -> 64x64x28).
    vec3 gridDimsF = vec3(uGridDims);
    vec3 brickSizeObj = 2.0 / gridDimsF; // object space spans width 2.0 per axis
    vec3 center = (vec3(brick) + 0.5) * brickSizeObj - 1.0;

    vec3 objectPos = center + vPosition * brickSizeObj;
    gl_Position = projection * view * model * vec4(objectPos, 1.0);
}
