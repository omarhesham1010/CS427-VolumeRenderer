# CS427 - 3D Visualization - Project idea decision

Team: Omar Hesham (247469) + Lekaa (246683) + Hazem Ahmed (241407)
Course constraints (from Week 1 lecture): OpenGL project (compute shaders, SSBOs, instancing), 3 phases (Week 4, Weeks 8-9, Week 13),
report (intro, methods, experiments, results, discussion, conclusion), min. 5 papers surveyed, code + readme + test samples, presentation.
Hardware here: GTX 1060 6GB (OpenGL 4.6, compute shaders OK, no hardware ray tracing).

## Chosen topic (form answer)
**Volume Rendering (Medical / Scientific Visualization)**

## Why this one
- CORRECTION 2026-10-17: Volume Rendering IS Project 1 on the lecture list of 10 ideas (Week 1 L1, slide 7), so other teams may choose it too. We stand out through the comparison angle, not the topic itself.
- Uses exactly what the course asks for: OpenGL 3D textures, ray marching in a shader / compute shader, SSBOs for the acceleration structure.
- Looks impressive in a demo (real CT/MRI data, live transfer-function editor, cut planes) and has a real-world story (medical imaging).
- Easy to measure for the report: FPS vs step size, quality vs a reference (PSNR/SSIM), effect of empty-space skipping and early ray termination.
- Scope scales safely for 2 people: working MVP first, advanced features only if time allows.

## Rejected (and why)
- GPU Ray Tracing / Path Tracer: crowded and risky (BVH + noise) on a GTX 1060.
- PBR Shader / Terrain LOD / Particle-Fluid: likely to be the most popular, hard to stand out.

## Phase plan (draft)
1. Week 4: load datasets (e.g. .raw/.vol), 3D texture, basic ray-marched DVR + orbit camera.
2. Weeks 8-9: transfer function editor, gradient lighting (Phong), iso-surface mode, clipping planes, empty-space skipping, early termination.
3. Week 13: performance experiments + quality metrics, optional extras (ambient occlusion/shadows), report, presentation.

## Open points
- Pick open datasets (public CT/MRI volumes) and note their licences.
- Confirm with the instructor that the topic list in the form is final.
