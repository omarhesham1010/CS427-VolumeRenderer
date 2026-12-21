#version 430 core
// Instanced overlay: one wireframe box per min-max grid brick.

layout(location = 0) in vec3 vPosition;

uniform mat4 model, view, projection;
uniform ivec3 uGridDims;

layout(std430, binding = 0) readonly buffer SkipGridBuffer {
    uint uSkipGrid[];
};

out float vEmpty;

void main()
{
    int idx = gl_InstanceID;
    ivec3 brick;
    brick.x = idx % uGridDims.x;
    brick.y = (idx / uGridDims.x) % uGridDims.y;
    brick.z = idx / (uGridDims.x * uGridDims.y);

    uint cell = uSkipGrid[idx];
    float maxDensity = float((cell >> 8) & 0xFFu) / 255.0;
    vEmpty = (maxDensity < 0.02) ? 1.0 : 0.0;

    vec3 gridDimsF = vec3(uGridDims);
    vec3 brickSizeObj = 2.0 / gridDimsF;
    vec3 center = (vec3(brick) + 0.5) * brickSizeObj - 1.0;

    vec3 objectPos = center + vPosition * brickSizeObj;
    gl_Position = projection * view * model * vec4(objectPos, 1.0);
}
