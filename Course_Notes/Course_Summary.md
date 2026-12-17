# CS427 - 3D Visualization: what the course asks (read from Lectures and Labs, 2026-10-17)

## Grading and project rules (Week 1 L1, slides 4, 5, 17, 18)
- Practical focus 63%. Report 5 marks, presentation 5 marks.
- Roadmap: Project Phase 1 = Week 4, Phase 2 = Weeks 8-9, Final = Week 13. (The doctor announced Phase 1 = "Papers Evaluation", due Mon 2026-10-19 23:59, one submission per team.)
- Article reading: at least 5 papers; submit a survey of the articles and the list of articles.
- Project: an article with introduction, methods, experiments, results, discussion, conclusion; project code (OpenGL), readme, testing samples for validation.
- Projects need OpenGL mastery: compute shaders, SSBOs, instanced rendering.
- **Authorized sources (slide 18):** Journals: ScienceDirect, "MDPI Buildings" (as written on the slide), Image and Vision Computing. Conferences: Web3D, ACM Multimedia, 3DV.
  - The "MDPI Buildings" wording is ambiguous. We treated it as "MDPI journals" (Journal of Imaging). Ask the doctor or TA if unsure.

## Project list shown on slides 6-16 (10 ideas)
1 Volume Rendering (medical/scientific), 2 LOD terrain (ROAM/chunked), 3 particle systems and fluid approximation, 4 PBR shader, 5 GPU ray tracer, 6 skeletal animation and GPU skinning, 7 deferred shading, 8 global illumination approximation (voxel cone tracing / LPV), 9 procedural city, 10 stereoscopic / multi-view.
- **Volume Rendering is Project 1 on the list**, so other teams may pick it. Our angle (comparing empty-space skipping structures and TF-update cost) is what makes ours different. The earlier note saying "not on the lecture list" was wrong.

## Lectures so far
- Week 1: course intro. Week 2: 2D/3D transformations (translation, scaling, rotation, shear, reflection, homogeneous coordinates). Week 3: colour fundamentals and models (radiance, luminance, RGB, HSI, YIQ), human visual system. Useful for the transfer-function editor (colour/opacity mapping, HSI is a natural way to describe colours).

## Labs
- Lab 1: Visual Studio C++ empty project, x64, **freeGLUT + GLEW** from "Libraries & Includes.zip" (also contains Angel.h, vec.h, mat.h, GLM). 
- Lab 2: first OpenGL program (shaders, VAO/VBO, InitShader, red triangle, Sierpinski gasket). Cube_Solution.zip = a later lab (cube).
- Consequence for the project: build on the course stack (VS 2022, x64, freeGLUT, GLEW, GLM, GLSL 4.3+ for compute shaders and 3D textures) so the TA can build it. GLFW/ImGui from the earlier plan are optional, not required.
