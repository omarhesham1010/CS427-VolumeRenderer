#version 430 core
// Pairs with brickvshader.glsl -- see that file's header comment.
in float vEmpty;
out vec4 fragColor;

void main()
{
    // Occupied bricks (the ray-marcher must fine-march these): warm amber.
    // Empty/skippable bricks (the grid skip-mode jumps straight over these):
    // dim cyan -- deliberately low-alpha so the overlay stays a wireframe aid,
    // not a thing that obscures the DVR render underneath it.
    vec3 color = mix(vec3(1.0, 0.55, 0.1), vec3(0.2, 0.9, 0.9), vEmpty);
    fragColor = vec4(color, 0.6);
}
