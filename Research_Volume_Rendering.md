# Volume Rendering - is it a safe and distinctive path? (research notes, 2026-10-06)

## Verdict
Yes, a good path, if we frame it as a **comparative study of GPU acceleration for interactive volume ray casting** and not as "another volume viewer".
Only items marked (verified) were opened and read; the rest come from search results only.

## Why it is a real, current research area
- Empty-space skipping + early ray termination is the classic acceleration pair (Krüger & Westermann, IEEE Vis 2003, up to ~3x on the hardware of that time) (search result).
- Still active in 2024: Rauter, Zimmermann, Zeilinger, "Accelerating Transfer Function Update for Distance Map based Volume Rendering", IEEE VIS 2024. Distance maps are described as the fastest known empty-space skipping, but they must be recomputed when the transfer function changes; partitioned distance maps make that up to 30x faster. arXiv 2407.21552 (verified). Their code uses OpenGL/GLSL compute shaders (search snippet) = exactly the course stack.
- The "hot" direction is neural / Gaussian splatting for volumes: TexGS-VolVis (Tang, Ai, Han, Wang, IEEE VIS 2025, arXiv 2507.13586, verified) and ECoNGS (Tang & Wang, arXiv 2607.18466, July 2026, verified; compares against iVR-GS: up to 2.2 dB PSNR, 6.1x smaller model, 5.9x faster training). These need training pipelines (usually CUDA/PyTorch) -> NOT our main track; only related work / "future work".
- Illumination: Ambient Volume Scattering (Ament et al., Heidelberg; search result) = ambient occlusion + scattering with interactive transfer-function editing.
- Web3D (an authorised source in the lecture) has volume rendering papers: "Interactive visualization of volumetric data with WebGL in real-time", Web3D 2011 (search result).
- Review of large micro-CT visualisation, arXiv 2601.15098, Jan 2026 (verified): good for the motivation section.

## Data we can use legally
- Stanford volume data archive: CThead 256x256x113, MRbrain 256x256x109, bunny 512x512x360 (16-bit). Public domain; asked to credit University of North Carolina / Stanford (verified).
- OME-Zarr Open SciVis datasets (NumFOCUS, AWS S3 bucket `ome-zarr-scivis`, CC-BY-4.0 unless stated otherwise) (verified).
- Open SciVis Datasets by Klacansky (klacansky.com/open-scivis-datasets): listed by search, but the site did not open when I tried -> re-check from the browser before relying on it.

## Where we can stand out (realistic)
1. Implement 3 acceleration modes in OpenGL compute shaders: none, min-max brick grid, distance map (+ the partitioned update from VIS 2024 if time allows).
2. Live transfer-function editor -> show why the update cost matters (recompute time on every edit).
3. Experiments on a GTX 1060: FPS and update time vs step size, volume size and transfer function; image quality vs a high-quality reference (PSNR/SSIM).
4. Visual extras after the core works: gradient (Phong) lighting, iso-surface mode, clipping planes, ambient occlusion.

## Risks
- Partitioned distance maps are the hardest part -> keep the min-max grid as the safe baseline; distance map is a stretch goal.
- Large volumes vs 6 GB VRAM: stay within roughly 512^3 16-bit (~256 MB) or crop.
- Do not claim our results match the paper: report our own measurements.
- Neural methods are out of scope for the OpenGL requirement.

## Reading list (needs >= 5 papers for the report)
1. Krüger & Westermann, Acceleration Techniques for GPU-based Volume Rendering, IEEE Vis 2003.
2. Rauter et al., Accelerating Transfer Function Update for Distance Map based Volume Rendering, IEEE VIS 2024.
3. Ament et al., Ambient Volume Scattering (check exact venue/year before citing).
4. Tang et al., TexGS-VolVis, IEEE VIS 2025.
5. Tang & Wang, ECoNGS, arXiv 2607.18466 (2026).
6. Congote et al., Interactive visualization of volumetric data with WebGL in real-time, Web3D 2011.
7. Yin et al., 3D visualization of X-ray micro-CT with large-scale datasets, arXiv 2601.15098 (2026).
8. Book: Real-Time Volume Graphics (Engel et al.) as the main reference.
