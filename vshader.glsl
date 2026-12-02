#version 420 core
// Note: labs so far (InitShader/Lab2 Sierpinski) used #version 110 compatibility
// shaders. This project needs sampler3D + the texture() built-in, which require
// a real Core Profile GLSL version, so we moved up to #version 420 core (the
// version Course_Notes/Course_Summary.md says project-level work is expected
// to use, since it's the same generation that adds compute shaders / SSBOs).
//
// The proxy geometry is just a unit cube [-1,1]^3 drawn with GL_TRIANGLES.
// We pass the cube's own object-space position straight through to the
// fragment shader: that position IS the entry point of the view ray into the
// volume's local [-1,1]^3 box, which is exactly what the ray marcher needs.

layout(location = 0) in vec3 vPosition;

uniform mat4 model;
uniform mat4 view;
uniform mat4 projection;

out vec3 vObjectPos;

void main()
{
    vObjectPos = vPosition;
    gl_Position = projection * view * model * vec4(vPosition, 1.0);
}
