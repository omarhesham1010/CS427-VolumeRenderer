// CS427 - 3D Visualization - Course Project
// Direct Volume Rendering (DVR) via GPU ray marching
// Team: Omar Hesham (247469) + Lekaa (246683)
//
// Built the same way the course's own labs are: freeGLUT + GLEW window/
// context, InitShader() to compile vshader.glsl/fshader.glsl, GLM for the
// model/view/projection matrices (same library the Lab 6 camera solution
// already uses). The one thing none of the labs covered yet is a 3D texture
// + a ray-marching fragment shader -- that part is this project's own
// contribution, built from the course's "Week 1, project list" requirement
// and the 5 papers surveyed in Phase 1 (see Phase1_Papers_Evaluation/).
//
// WHAT THIS BUILD DOES:
//   - Generates a synthetic volumetric "phantom" dataset in code (concentric
//     density shells + value noise -- see buildSyntheticVolume() below).
//     We tried to source a real open CT/MRI volume first; see README.md for
//     why we fell back to a procedural dataset for this checkpoint instead.
//   - Uploads it as one GL_R8 3D texture.
//   - Draws a single proxy cube and ray-marches through the texture in the
//     fragment shader (fshader.glsl) with a 5-stop transfer function.
//   - An orbit camera (mouse drag + keyboard) lets you view it from any
//     angle -- this is the Week 5-9 lecture material (perspective
//     projection, homogeneous coordinates, camera parameters) in action.
//   - Runs a short automatic FPS-vs-step-count benchmark on startup (the
//     Idea_Decision.md Phase 3 "performance experiments" plan, started
//     early since the numbers are cheap to collect) and logs it to
//     fps_benchmark_results.csv next to the .exe.
//
// Controls (after the ~6s auto-benchmark finishes):
//   Left mouse drag   - orbit the camera
//   Mouse wheel / +/- - zoom in/out
//   1 / 2 / 3 / 4     - set ray-march quality (32/64/128/256 steps)
//   [ / ]             - live transfer-function shift (reveal denser/sparser structure)
//   M                 - toggle render mode: DVR composite <-> iso-surface
//   ; / '             - lower/raise the iso-surface threshold (iso mode only)
//   C                 - toggle the clipping plane on/off
//   < / >             - slide the clipping plane along its normal
//   K                 - cycle the empty-space-skip technique: none -> sphere -> min-max grid
//   B                 - toggle the instanced min-max-brick-grid wireframe overlay (see
//                        buildMinMaxGridGPU()/minmax.comp and brickvshader.glsl)
//   ESC               - quit
//
// Non-interactive verification flags (see README.md "Verification"):
//   --snapshot                   render one frame, dump it, exit
//   --snapshot-out=FILE.ppm      output filename (default render_snapshot.ppm)
//   --snapshot-steps=N           force uSteps to N (bypasses the 1-4 presets, for PSNR tests)
//   --snapshot-tf=F              force the TF shift to F (bypasses [ /], for TF-control proof)
//   --snapshot-mode=iso|dvr      force the render mode (bypasses M, for iso-surface proof)
//   --snapshot-clip              force the clipping plane on (bypasses C, for clip-plane proof)
//   --snapshot-bricks            force the instanced brick-grid overlay on (bypasses B, for
//                                 compute-shader/SSBO/instanced-rendering proof)
//   --skip-mode=none|sphere|grid force the empty-space-skip technique (bypasses K; also sets the
//                                 technique used by the startup FPS benchmark, for the Phase 3
//                                 "none vs sphere vs min-max grid" comparison)
//   --synthetic                  use the synthetic phantom even if the real dataset is present
//   --dataset=PATH                override the real dataset's file path (default dataset/head256x256x109)

#include <GL/glew.h>
#include <GL/freeglut.h>
#include <Windows.h> // wglGetProcAddress, see loadGL43Functions() below
#include <cstdio>

// The course-provided GLEW copy (include/GL/glew.h, from the labs' own
// Libraries & Includes.zip -- confirmed the SAME old version is still
// bundled in the newer Lab 8&9/Lab 10 zips too, so there is no newer
// course-provided copy to switch to) predates OpenGL 4.3 and has ZERO
// compute-shader/SSBO support (checked: grep for GL_COMPUTE_SHADER,
// glDispatchCompute, GL_SHADER_STORAGE_BUFFER in glew.h all return nothing).
// Rather than replace the course's own unmodified library copy (see
// README.md's file map: "unmodified copies ... reused rather than
// re-downloaded"), the handful of GL 4.3 entry points/enums this project's
// compute-shader + SSBO work actually needs are declared and loaded here
// manually with wglGetProcAddress -- literally the same mechanism GLEW uses
// internally, just written out explicitly for the few symbols this older
// GLEW is missing.
#ifndef GL_COMPUTE_SHADER
#define GL_COMPUTE_SHADER 0x91B9
#endif
#ifndef GL_SHADER_STORAGE_BUFFER
#define GL_SHADER_STORAGE_BUFFER 0x90D2
#endif
#ifndef GL_SHADER_STORAGE_BARRIER_BIT
#define GL_SHADER_STORAGE_BARRIER_BIT 0x00002000
#endif
#ifndef GL_DYNAMIC_COPY
#define GL_DYNAMIC_COPY 0x88EA
#endif

typedef void (APIENTRY* PFNGLDISPATCHCOMPUTEPROC_)(GLuint, GLuint, GLuint);
typedef void (APIENTRY* PFNGLMEMORYBARRIERPROC_)(GLbitfield);

static PFNGLDISPATCHCOMPUTEPROC_ pglDispatchCompute = nullptr;
static PFNGLMEMORYBARRIERPROC_ pglMemoryBarrier = nullptr;
// glBindBufferBase (GL 3.0, from transform-feedback/UBO support) and
// glGenBuffers/glBindBuffer/glBufferData (generic GL 1.5+, any GLenum
// target) are ALL already in this GLEW -- only these two GL-4.3-specific
// entry points are actually missing and need manual loading.

static void loadGL43Functions()
{
    pglDispatchCompute = (PFNGLDISPATCHCOMPUTEPROC_)wglGetProcAddress("glDispatchCompute");
    pglMemoryBarrier = (PFNGLMEMORYBARRIERPROC_)wglGetProcAddress("glMemoryBarrier");
    if (!pglDispatchCompute || !pglMemoryBarrier) {
        fprintf(stderr, "[VolumeRenderer] this GPU/driver does not expose GL 4.3 "
                "compute-shader/SSBO entry points -- cannot continue\n");
        exit(EXIT_FAILURE);
    }
}
#define glDispatchCompute pglDispatchCompute
#define glMemoryBarrier pglMemoryBarrier

#define GLM_ENABLE_EXPERIMENTAL
#include <glm/glm.hpp>
#include <glm/ext.hpp>
#include <glm/gtc/matrix_transform.hpp>
#include <glm/gtc/type_ptr.hpp>

#include <vector>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <string>
#include <algorithm>

namespace Angel { GLuint InitShader(const char* vShaderFile, const char* fShaderFile); }

static const char* skipModeName(int mode)
{
    switch (mode) {
    case 0: return "none";
    case 1: return "sphere";
    case 2: return "minmax-grid";
    default: return "unknown";
    }
}

// ---------------------------------------------------------------- globals
static int gWindowW = 900, gWindowH = 700;

static GLuint gProgram = 0;
static GLuint gVao = 0, gVbo = 0;
static GLuint gVolumeTex = 0;

// Phase 3 (Week 13) GPU rewrite: the min-max brick grid used to be a CPU
// array uploaded as a GL_RG8 3D texture (see git history / README.md). It is
// now computed BY a compute shader (minmax.comp) directly INTO a shader
// storage buffer that fshader.glsl reads with a plain indexed lookup -- the
// course's explicit "compute shaders + SSBOs" requirement, applied to a
// feature the project already needed rather than bolted on separately.
static GLuint gMinMaxComputeProgram = 0;
static GLuint gSkipSSBO = 0;

// Phase 3 (Week 13) instanced-rendering demo (key 'B'): draws one wireframe
// box per min-max grid brick in a single glDrawArraysInstanced call, reading
// the SAME gSkipSSBO the ray marcher uses -- see brickvshader.glsl.
static GLuint gBrickProgram = 0;
static GLuint gBrickVao = 0, gBrickVbo = 0;
static GLint gBrickLocModel = -1, gBrickLocView = -1, gBrickLocProjection = -1, gBrickLocGridDims = -1;
static bool gShowBrickOverlay = false;

static GLint gLocModel = -1, gLocView = -1, gLocProjection = -1;
static GLint gLocVolume = -1, gLocCameraPos = -1, gLocSteps = -1;
static GLint gLocTFShift = -1, gLocVoxelStep = -1;
static GLint gLocRenderMode = -1, gLocIsoValue = -1;
static GLint gLocClipEnabled = -1, gLocClipNormal = -1, gLocClipOffset = -1;
static GLint gLocSkipMode = -1, gLocSkipGridN = -1, gLocSkipGridDims = -1;

// Phase 3 acceleration-structure comparison (key 'K' cycles through modes):
// this is the actual "technique vs technique" comparison the Phase 1 papers
// were chosen for -- see Idea_Decision.md ("none vs min-max grid vs distance
// map"). 0 = no empty-space skip at all (just the cube bound). 1 = the
// original analytic-sphere bound (dataset-specific: only correct while the
// loaded volume is radially zero outside r>1, as the synthetic phantom is).
// 2 = a real, DATASET-AGNOSTIC min-max brick grid (see buildMinMaxGrid()):
// built on the CPU from whatever voxel buffer is actually loaded, so it
// keeps working once a real scanned dataset replaces the synthetic phantom.
static int gSkipMode = 1; // default matches the project's previous always-on sphere skip
static bool gSkipModeExplicit = false; // true once --skip-mode= is used on the command line, so
                                        // the real-dataset auto-default below doesn't clobber it
// (per-axis brick-grid dimensions, gSkipGridNX/NY/NZ, are computed once the
// volume is loaded -- see initVolumeTexture() -- since they now depend on
// the loaded dataset's actual, possibly non-cubic, per-axis voxel counts.)

// live transfer-function control (keys '[' / ']'): a real, keyboard-driven
// TF-editor MVP per the course's no-GUI-toolkit constraint -- see fshader.glsl.
static float gTFShift = 0.0f;

// Phase 2 (Weeks 8-9): render mode (key 'M' toggles DVR/iso-surface) and the
// iso-surface threshold (keys ';' / '\'' to lower/raise it).
static int gRenderMode = 0; // 0 = DVR composite, 1 = iso-surface
static float gIsoValue = 0.5f;

// Phase 2 (Weeks 8-9): one clipping plane (key 'C' toggles it on/off, '<'/'>'
// slides it along its own normal). Fixed normal pointing back at the camera's
// starting azimuth is overkill for a demo -- a simple +X plane already proves
// clipping works and is trivial to see rotate as the user orbits around it.
static bool  gClipEnabled = false;
static float gClipOffset = 0.0f; // signed distance along +X, in [-1,1] object space
static const glm::vec3 kClipNormal(1.0f, 0.0f, 0.0f);

// orbit camera, spherical coordinates around the origin (where the volume cube sits)
static float gAzimuthDeg = 35.0f;
static float gElevationDeg = 20.0f;
static float gRadius = 3.0f;
static bool  gDragging = false;
static int   gLastMouseX = 0, gLastMouseY = 0;

// ray-march quality: index into gStepOptions, changeable live with keys 1-4
static const int gStepOptions[4] = { 32, 64, 128, 256 };
static int gStepIndex = 1; // default 64 steps

// --- startup benchmark state (Idea_Decision.md Phase-3 "FPS vs step size") ---
static bool  gBenchmarking = true;
static int   gBenchIndex = 0;
static int   gBenchFrameCount = 0;
static int   gBenchPhaseStartMs = 0;
static const int kBenchPhaseDurationMs = 1500;
static FILE* gBenchLog = nullptr;

static int gVolumeN = 64; // NxNxN synthetic volume resolution (synthetic-phantom mode only)

// Phase 3 real-dataset swap-in: the actually-loaded volume's per-axis voxel
// counts. Equal to (gVolumeN,gVolumeN,gVolumeN) in synthetic mode; set to the
// real dataset's true (possibly non-cubic) dimensions once loaded. Needed
// because glTexImage3D and the gradient voxel-step must use the REAL per-axis
// size, not assume a cube.
static int gVolumeNX = 64, gVolumeNY = 64, gVolumeNZ = 64;

// --dataset=PATH / --synthetic (default: load the real dataset if present,
// documented fallback to the synthetic phantom otherwise -- see README.md
// "Real dataset swap-in"). Default path is the MNI ICBM152 T1 MRI template
// (256x256x109, 8-bit raw, no header) sourced from three.js's own bundled
// teaching volume (itself re-licensed from McGill/MNI, see dataset/Readme.txt).
static bool gUseRealDataset = true;
static std::string gRealDatasetPath = "dataset/head256x256x109";
static const int kRealDatasetDims[3] = { 256, 256, 109 };

// Anisotropic display scale (see displayModelMatrix()): the real dataset's
// voxels are isotropic (MNI template is resampled to 1mm^3), but it has fewer
// slices (109) than in-plane resolution (256x256), so its PHYSICAL extent is
// not a cube -- the short axis must be drawn shorter, or the head looks
// stretched/squashed. Computed once after the volume is loaded.
static glm::vec3 gVolumeAspectScale(1.0f, 1.0f, 1.0f);

// --- one-shot screenshot mode: run with --snapshot to render a single frame,
// dump it to render_snapshot.ppm next to the .exe, and exit immediately.
// This is how we visually verify the render from a non-interactive shell
// (no live window is ever shown to a human) -- see README.md "Verification".
static bool gSnapshotMode = false;
static std::string gSnapshotOutName = "render_snapshot.ppm";
static int gSnapshotStepsOverride = -1;   // --snapshot-steps=N : drive uSteps directly, for PSNR tests
static float gSnapshotTFOverride = -999.f; // --snapshot-tf=F   : drive gTFShift directly
static int gSnapshotModeOverride = -1;     // --snapshot-mode=iso|dvr : drive gRenderMode directly
static bool gSnapshotClipOverride = false; // --snapshot-clip        : force the clip plane on
static bool gSnapshotBricksOverride = false; // --snapshot-bricks   : force the instanced brick overlay on

static void dumpSnapshotPPM()
{
    std::vector<unsigned char> pixels(static_cast<size_t>(gWindowW) * gWindowH * 3);
    glReadBuffer(GL_BACK);
    glPixelStorei(GL_PACK_ALIGNMENT, 1);
    glReadPixels(0, 0, gWindowW, gWindowH, GL_RGB, GL_UNSIGNED_BYTE, pixels.data());

    FILE* f = nullptr;
    fopen_s(&f, gSnapshotOutName.c_str(), "wb");
    if (!f) { fprintf(stderr, "[snapshot] could not open %s for writing\n", gSnapshotOutName.c_str()); return; }
    fprintf(f, "P6\n%d %d\n255\n", gWindowW, gWindowH);
    // glReadPixels gives row 0 = bottom of the image; PPM expects row 0 = top.
    for (int row = gWindowH - 1; row >= 0; --row) {
        fwrite(pixels.data() + static_cast<size_t>(row) * gWindowW * 3, 1, gWindowW * 3, f);
    }
    fclose(f);
    printf("[snapshot] wrote %s (%dx%d)\n", gSnapshotOutName.c_str(), gWindowW, gWindowH);
}

// ---------------------------------------------------------------- synthetic volume
// Deterministic hash -> value noise, so the phantom looks organic without
// pulling in an external noise library. Pure textbook value noise: hash the
// 8 lattice corners of the cell containing p, trilinearly interpolate.
static float hash3(int x, int y, int z)
{
    unsigned int h = (unsigned int)(x * 374761393 + y * 668265263 + z * 2147483647);
    h = (h ^ (h >> 13)) * 1274126177u;
    h = h ^ (h >> 16);
    return (float)(h & 0xFFFFFF) / (float)0xFFFFFF; // [0,1)
}

static float valueNoise3D(glm::vec3 p)
{
    glm::ivec3 i0 = glm::ivec3(glm::floor(p));
    glm::vec3 f = glm::fract(p);
    glm::vec3 u = f * f * (glm::vec3(3.0f) - 2.0f * f); // smoothstep blend

    float c000 = hash3(i0.x, i0.y, i0.z);
    float c100 = hash3(i0.x + 1, i0.y, i0.z);
    float c010 = hash3(i0.x, i0.y + 1, i0.z);
    float c110 = hash3(i0.x + 1, i0.y + 1, i0.z);
    float c001 = hash3(i0.x, i0.y, i0.z + 1);
    float c101 = hash3(i0.x + 1, i0.y, i0.z + 1);
    float c011 = hash3(i0.x, i0.y + 1, i0.z + 1);
    float c111 = hash3(i0.x + 1, i0.y + 1, i0.z + 1);

    float x00 = glm::mix(c000, c100, u.x);
    float x10 = glm::mix(c010, c110, u.x);
    float x01 = glm::mix(c001, c101, u.x);
    float x11 = glm::mix(c011, c111, u.x);
    float y0 = glm::mix(x00, x10, u.y);
    float y1 = glm::mix(x01, x11, u.y);
    return glm::mix(y0, y1, u.z);
}

// Reads a whole file into a NULL-terminated heap buffer, same contract as
// InitShader.cpp's private readShaderSource() -- duplicated rather than
// shared because that one is file-local (static) inside a course-provided
// file we deliberately leave unmodified (see README.md's file map).
static char* readWholeFile(const char* path)
{
    FILE* fp = nullptr;
    fopen_s(&fp, path, "rb");
    if (!fp) return nullptr;
    fseek(fp, 0, SEEK_END);
    long size = ftell(fp);
    fseek(fp, 0, SEEK_SET);
    char* buf = new char[size + 1];
    fread(buf, 1, size, fp);
    buf[size] = '\0';
    fclose(fp);
    return buf;
}

// Compiles a single standalone compute-shader program. Angel::InitShader
// (InitShader.cpp) only handles vertex+fragment pairs, so compute shaders
// need their own small loader -- same compile/link error-checking style,
// just for one GL_COMPUTE_SHADER stage instead of two.
static GLuint compileComputeProgram(const char* path)
{
    char* source = readWholeFile(path);
    if (!source) {
        fprintf(stderr, "Failed to read %s\n", path);
        exit(EXIT_FAILURE);
    }

    GLuint shader = glCreateShader(GL_COMPUTE_SHADER);
    glShaderSource(shader, 1, (const GLchar**)&source, NULL);
    glCompileShader(shader);
    delete[] source;

    GLint compiled = 0;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &compiled);
    if (!compiled) {
        GLint logSize = 0;
        glGetShaderiv(shader, GL_INFO_LOG_LENGTH, &logSize);
        std::vector<char> log(logSize);
        glGetShaderInfoLog(shader, logSize, NULL, log.data());
        fprintf(stderr, "%s failed to compile:\n%s\n", path, log.data());
        exit(EXIT_FAILURE);
    }

    GLuint program = glCreateProgram();
    glAttachShader(program, shader);
    glLinkProgram(program);

    GLint linked = 0;
    glGetProgramiv(program, GL_LINK_STATUS, &linked);
    if (!linked) {
        GLint logSize = 0;
        glGetProgramiv(program, GL_INFO_LOG_LENGTH, &logSize);
        std::vector<char> log(logSize);
        glGetProgramInfoLog(program, logSize, NULL, log.data());
        fprintf(stderr, "%s failed to link:\n%s\n", path, log.data());
        exit(EXIT_FAILURE);
    }
    glDeleteShader(shader);
    return program;
}

// Builds the (gridNX x gridNY x gridNZ) min-max brick grid ON THE GPU: one
// compute-shader invocation per brick (minmax.comp), each scanning its own
// small voxel block of `uVolume` and writing a packed (min,max) uint straight
// into `gSkipSSBO` -- replaces the old CPU triple-nested-loop version (see
// git history) with the course's required compute-shader + SSBO pipeline,
// applied to an acceleration structure the project already needed rather
// than bolted on as a separate demo. Deliberately generic over the volume's
// actual (possibly non-cubic, possibly not evenly divisible by `brick`)
// NX x NY x NZ, same as the CPU version it replaces: the grid dimensions are
// ceil(N/brick) per axis, and the compute shader itself clamps each brick's
// scan range to whatever voxels actually remain on the last, partial brick.
static void buildMinMaxGridGPU(int nx, int ny, int nz, int brick,
    int& outGridNX, int& outGridNY, int& outGridNZ)
{
    outGridNX = (nx + brick - 1) / brick;
    outGridNY = (ny + brick - 1) / brick;
    outGridNZ = (nz + brick - 1) / brick;
    size_t totalBricks = static_cast<size_t>(outGridNX) * outGridNY * outGridNZ;

    glGenBuffers(1, &gSkipSSBO);
    glBindBuffer(GL_SHADER_STORAGE_BUFFER, gSkipSSBO);
    glBufferData(GL_SHADER_STORAGE_BUFFER, totalBricks * sizeof(uint32_t), nullptr, GL_DYNAMIC_COPY);
    // Binding point 0: the SAME binding both minmax.comp (write) and
    // fshader.glsl / brickvshader.glsl (read) declare in their
    // `layout(std430, binding = 0) buffer` blocks. SSBO bindings are global
    // GL state, not tied to one program, so this one glBindBufferBase call
    // is enough for every later program that uses binding 0.
    glBindBufferBase(GL_SHADER_STORAGE_BUFFER, 0, gSkipSSBO);

    glUseProgram(gMinMaxComputeProgram);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_3D, gVolumeTex);
    glUniform1i(glGetUniformLocation(gMinMaxComputeProgram, "uVolume"), 0);
    glUniform3i(glGetUniformLocation(gMinMaxComputeProgram, "uVolumeDims"), nx, ny, nz);
    glUniform3i(glGetUniformLocation(gMinMaxComputeProgram, "uGridDims"), outGridNX, outGridNY, outGridNZ);
    glUniform1i(glGetUniformLocation(gMinMaxComputeProgram, "uBrickVoxels"), brick);

    // One work group per 4x4x4 block of bricks (local_size in minmax.comp is
    // 4x4x4); round up so a non-multiple-of-4 grid (e.g. 28 bricks along Z)
    // still gets full coverage -- the shader itself discards invocations past
    // uGridDims via its own bounds check.
    GLuint groupsX = (outGridNX + 3) / 4, groupsY = (outGridNY + 3) / 4, groupsZ = (outGridNZ + 3) / 4;
    glDispatchCompute(groupsX, groupsY, groupsZ);
    glMemoryBarrier(GL_SHADER_STORAGE_BARRIER_BIT);

    glUseProgram(gProgram);
    printf("[VolumeRenderer] min-max skip grid built on GPU (compute shader + SSBO): "
           "%dx%dx%d bricks, %zu bytes\n", outGridNX, outGridNY, outGridNZ, totalBricks * sizeof(uint32_t));
}

// ---------------------------------------------------------------- real dataset
// Loads a raw, headerless, 8-bit-per-voxel volume (exactly the MNI
// head256x256x109 layout: X fastest-varying, then Y, then Z -- the standard
// convention glTexImage3D itself expects, confirmed against this exact file
// by inspecting its per-slice content: see README.md "Real dataset swap-in"
// for the brightness-profile check that verified the axis order rather than
// assuming it). Returns an empty vector on any failure (missing file, wrong
// size) so the caller can fall back to the synthetic phantom instead of
// crashing or silently rendering garbage.
static std::vector<unsigned char> loadRealVolume(const std::string& path, int nx, int ny, int nz)
{
    size_t expectedBytes = static_cast<size_t>(nx) * ny * nz;
    FILE* f = nullptr;
    fopen_s(&f, path.c_str(), "rb");
    if (!f) {
        printf("[VolumeRenderer] real dataset not found at '%s' -- falling back to synthetic phantom\n",
               path.c_str());
        return {};
    }
    std::vector<unsigned char> raw(expectedBytes);
    size_t got = fread(raw.data(), 1, expectedBytes, f);
    fclose(f);
    if (got != expectedBytes) {
        printf("[VolumeRenderer] real dataset '%s' is %zu bytes, expected %zu (%dx%dx%d) "
               "-- falling back to synthetic phantom\n", path.c_str(), got, expectedBytes, nx, ny, nz);
        return {};
    }

    // The MNI template's raw intensities only use the low end of the 8-bit
    // range (measured max = 159, not 255 -- see README.md), which would make
    // the existing transfer function's upper stops (tuned for a 0-255
    // phantom) never trigger. Linearly rescale the ACTUAL [min,max] found in
    // this file to the full [0,255] range -- a standard, honestly-disclosed
    // normalization step (not fabricating any structure: every voxel's
    // relative ordering and the shape of the intensity distribution are
    // preserved exactly, only the scale changes), so the unmodified 5-stop
    // transfer function sees the same kind of normalized-density range it
    // was designed for.
    unsigned char lo = 255, hi = 0;
    for (unsigned char v : raw) { lo = std::min(lo, v); hi = std::max(hi, v); }
    printf("[VolumeRenderer] real dataset '%s' loaded: %dx%dx%d voxels, raw intensity range [%d,%d] "
           "-- rescaling to [0,255]\n", path.c_str(), nx, ny, nz, (int)lo, (int)hi);
    if (hi > lo) {
        float scale = 255.0f / (float)(hi - lo);
        for (unsigned char& v : raw) v = static_cast<unsigned char>((v - lo) * scale + 0.5f);
    }
    return raw;
}

// Builds an N^3 density field: three concentric shells ("skin", "skull",
// "brain core" -- a stand-in for real CT bands, NOT real anatomy) plus a
// touch of value noise so it isn't perfectly smooth/synthetic-looking.
// See README.md for why this is a documented fallback for a real dataset.
static std::vector<unsigned char> buildSyntheticVolume(int n)
{
    std::vector<unsigned char> voxels(static_cast<size_t>(n) * n * n);
    for (int z = 0; z < n; ++z) {
        for (int y = 0; y < n; ++y) {
            for (int x = 0; x < n; ++x) {
                glm::vec3 p(
                    (x + 0.5f) / n * 2.0f - 1.0f,
                    (y + 0.5f) / n * 2.0f - 1.0f,
                    (z + 0.5f) / n * 2.0f - 1.0f);
                float r = glm::length(p);

                auto gaussianBand = [](float r, float center, float width) {
                    float t = (r - center) / width;
                    return std::exp(-t * t);
                };

                float skin = gaussianBand(r, 0.85f, 0.07f) * 0.55f;
                float skull = gaussianBand(r, 0.62f, 0.05f) * 0.95f;
                float core = (r < 0.42f) ? (0.42f - r) / 0.42f * 0.35f : 0.0f;

                float n3 = valueNoise3D(p * 4.0f + glm::vec3(10.0f)) * 0.18f - 0.09f;

                float density = skin + skull + core + n3;
                if (r > 1.0f) density = 0.0f;
                density = glm::clamp(density, 0.0f, 1.0f);

                voxels[(static_cast<size_t>(z) * n + y) * n + x] =
                    static_cast<unsigned char>(density * 255.0f);
            }
        }
    }
    return voxels;
}

// ---------------------------------------------------------------- geometry
// A unit cube [-1,1]^3, positions only (36 verts, no shared index buffer --
// matches the simple non-indexed style Lab 2/3's cube solutions use).
static const float kCubeVerts[] = {
    // -X
    -1,-1,-1,  -1,-1, 1,  -1, 1, 1,   -1,-1,-1,  -1, 1, 1,  -1, 1,-1,
    // +X
     1,-1,-1,   1, 1,-1,   1, 1, 1,    1,-1,-1,   1, 1, 1,   1,-1, 1,
     // -Y
     -1,-1,-1,   1,-1,-1,   1,-1, 1,   -1,-1,-1,   1,-1, 1,  -1,-1, 1,
     // +Y
     -1, 1,-1,  -1, 1, 1,   1, 1, 1,   -1, 1,-1,   1, 1, 1,   1, 1,-1,
     // -Z
     -1,-1,-1,  -1, 1,-1,   1, 1,-1,   -1,-1,-1,   1, 1,-1,   1,-1,-1,
     // +Z
     -1,-1, 1,   1,-1, 1,   1, 1, 1,   -1,-1, 1,   1, 1, 1,  -1, 1, 1,
};

// A unit wireframe cube [-0.5,0.5]^3, 12 edges as a GL_LINES list (24 verts,
// no index buffer -- same non-indexed style as kCubeVerts above). Shared by
// every brick instance in the instanced-rendering overlay (key 'B');
// brickvshader.glsl scales+translates this per gl_InstanceID.
static const float kBrickWireVerts[] = {
    // bottom face (z = -0.5)
    -.5f,-.5f,-.5f,  .5f,-.5f,-.5f,   .5f,-.5f,-.5f,  .5f, .5f,-.5f,
     .5f, .5f,-.5f, -.5f, .5f,-.5f,  -.5f, .5f,-.5f, -.5f,-.5f,-.5f,
    // top face (z = +0.5)
    -.5f,-.5f, .5f,  .5f,-.5f, .5f,   .5f,-.5f, .5f,  .5f, .5f, .5f,
     .5f, .5f, .5f, -.5f, .5f, .5f,  -.5f, .5f, .5f, -.5f,-.5f, .5f,
    // vertical edges connecting the two faces
    -.5f,-.5f,-.5f, -.5f,-.5f, .5f,   .5f,-.5f,-.5f,  .5f,-.5f, .5f,
     .5f, .5f,-.5f,  .5f, .5f, .5f,  -.5f, .5f,-.5f, -.5f, .5f, .5f,
};

// ---------------------------------------------------------------- init
static int gSkipGridNX = 8, gSkipGridNY = 8, gSkipGridNZ = 8;

static void initVolumeTexture()
{
    std::vector<unsigned char> voxels;
    bool loadedReal = false;
    if (gUseRealDataset) {
        voxels = loadRealVolume(gRealDatasetPath, kRealDatasetDims[0], kRealDatasetDims[1], kRealDatasetDims[2]);
        if (!voxels.empty()) {
            gVolumeNX = kRealDatasetDims[0];
            gVolumeNY = kRealDatasetDims[1];
            gVolumeNZ = kRealDatasetDims[2];
            loadedReal = true;
        }
    }
    if (!loadedReal) {
        voxels = buildSyntheticVolume(gVolumeN);
        gVolumeNX = gVolumeNY = gVolumeNZ = gVolumeN;
        printf("[VolumeRenderer] synthetic volume uploaded: %dx%dx%d voxels (%.1f KB)\n",
               gVolumeNX, gVolumeNY, gVolumeNZ, voxels.size() / 1024.0f);
        // Sphere-bound empty-space skip (uSkipMode==1) is only geometrically
        // valid for THIS shape (radially zero outside r>1); default to it
        // for parity with earlier passes' measurements.
    } else {
        printf("[VolumeRenderer] real dataset uploaded: %dx%dx%d voxels (%.1f KB) -- "
               "MNI ICBM152 T1 MRI template, see dataset/Readme.txt for license\n",
               gVolumeNX, gVolumeNY, gVolumeNZ, voxels.size() / 1024.0f);
        // The analytic-sphere bound is WRONG for this dataset (the head's
        // actual empty region is not a sphere -- using it would clip away
        // real anatomy near the box corners/edges); still selectable via
        // key 'K' / --skip-mode=sphere specifically to DEMONSTRATE that
        // failure for the report. The min-max grid is dataset-agnostic and
        // correct, but was found (see README.md "Real dataset swap-in") to
        // leave a faint brick-grid banding artifact on this dataset's skin
        // shell even after tightening its skip threshold -- so "none" (the
        // clean, artifact-free brute-force march) is the honest default for
        // the real dataset; grid stays fully available for the Phase 3
        // none-vs-sphere-vs-grid comparison.
        if (!gSkipModeExplicit) gSkipMode = 0;
    }

    // Physical-aspect correction (see gVolumeAspectScale's declaration):
    // scale each axis by its voxel count relative to the LARGEST axis, so a
    // non-cubic real dataset (256x256x109) is not stretched into a cube on
    // screen. A no-op (1,1,1) for the synthetic phantom, which is already cubic.
    int maxN = std::max(gVolumeNX, std::max(gVolumeNY, gVolumeNZ));
    gVolumeAspectScale = glm::vec3((float)gVolumeNX / maxN, (float)gVolumeNY / maxN, (float)gVolumeNZ / maxN);

    glGenTextures(1, &gVolumeTex);
    glBindTexture(GL_TEXTURE_3D, gVolumeTex);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_BORDER);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_BORDER);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_R, GL_CLAMP_TO_BORDER);
    float borderColor[4] = { 0.f, 0.f, 0.f, 0.f };
    glTexParameterfv(GL_TEXTURE_3D, GL_TEXTURE_BORDER_COLOR, borderColor);

    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage3D(GL_TEXTURE_3D, 0, GL_R8, gVolumeNX, gVolumeNY, gVolumeNZ, 0,
                 GL_RED, GL_UNSIGNED_BYTE, voxels.data());

    // Min-max brick grid for the skip-mode comparison (key 'K'): built on the
    // GPU from THIS SAME volume texture (buildMinMaxGridGPU() -> minmax.comp,
    // a compute shader writing into gSkipSSBO), so it automatically covers
    // whatever dataset is actually loaded (synthetic phantom or the real
    // scan) instead of assuming a spherical phantom like the analytic-sphere
    // bound does. Fixed 4-voxel brick size on every axis (not a fixed brick
    // COUNT), so it degrades gracefully on a non-cubic, non-power-of-2
    // dataset (109/4 -> 28 bricks, last one partial).
    const int kBrickVoxels = 4;
    buildMinMaxGridGPU(gVolumeNX, gVolumeNY, gVolumeNZ, kBrickVoxels,
        gSkipGridNX, gSkipGridNY, gSkipGridNZ);
}

static void init()
{
    glGenVertexArrays(1, &gVao);
    glBindVertexArray(gVao);

    glGenBuffers(1, &gVbo);
    glBindBuffer(GL_ARRAY_BUFFER, gVbo);
    glBufferData(GL_ARRAY_BUFFER, sizeof(kCubeVerts), kCubeVerts, GL_STATIC_DRAW);

    gProgram = Angel::InitShader("vshader.glsl", "fshader.glsl");
    glUseProgram(gProgram);

    GLint locPos = glGetAttribLocation(gProgram, "vPosition");
    glEnableVertexAttribArray(locPos);
    glVertexAttribPointer(locPos, 3, GL_FLOAT, GL_FALSE, 0, (void*)0);

    gLocModel = glGetUniformLocation(gProgram, "model");
    gLocView = glGetUniformLocation(gProgram, "view");
    gLocProjection = glGetUniformLocation(gProgram, "projection");
    gLocVolume = glGetUniformLocation(gProgram, "uVolume");
    gLocCameraPos = glGetUniformLocation(gProgram, "uCameraPos");
    gLocSteps = glGetUniformLocation(gProgram, "uSteps");
    gLocTFShift = glGetUniformLocation(gProgram, "uTFShift");
    gLocVoxelStep = glGetUniformLocation(gProgram, "uVoxelStep");
    gLocRenderMode = glGetUniformLocation(gProgram, "uRenderMode");
    gLocIsoValue = glGetUniformLocation(gProgram, "uIsoValue");
    gLocClipEnabled = glGetUniformLocation(gProgram, "uClipEnabled");
    gLocClipNormal = glGetUniformLocation(gProgram, "uClipNormal");
    gLocClipOffset = glGetUniformLocation(gProgram, "uClipOffset");
    gLocSkipMode = glGetUniformLocation(gProgram, "uSkipMode");
    gLocSkipGridN = glGetUniformLocation(gProgram, "uSkipGridN");
    gLocSkipGridDims = glGetUniformLocation(gProgram, "uSkipGridDims");

    gMinMaxComputeProgram = compileComputeProgram("minmax.comp");
    initVolumeTexture(); // dispatches gMinMaxComputeProgram once the volume texture exists

    // Phase 3 (Week 13) instanced brick overlay (key 'B') -- a second,
    // independent vertex+fragment program (Angel::InitShader handles any
    // vertex/fragment pair, not just the main one), its own tiny unit
    // wireframe-cube VAO/VBO, drawn with ONE glDrawArraysInstanced call
    // (gSkipGridNX*NY*NZ instances) in display(). See brickvshader.glsl.
    gBrickProgram = Angel::InitShader("brickvshader.glsl", "brickfshader.glsl");
    glUseProgram(gBrickProgram);
    gBrickLocModel = glGetUniformLocation(gBrickProgram, "model");
    gBrickLocView = glGetUniformLocation(gBrickProgram, "view");
    gBrickLocProjection = glGetUniformLocation(gBrickProgram, "projection");
    gBrickLocGridDims = glGetUniformLocation(gBrickProgram, "uGridDims");

    glGenVertexArrays(1, &gBrickVao);
    glBindVertexArray(gBrickVao);
    glGenBuffers(1, &gBrickVbo);
    glBindBuffer(GL_ARRAY_BUFFER, gBrickVbo);
    glBufferData(GL_ARRAY_BUFFER, sizeof(kBrickWireVerts), kBrickWireVerts, GL_STATIC_DRAW);
    GLint brickLocPos = glGetAttribLocation(gBrickProgram, "vPosition");
    glEnableVertexAttribArray(brickLocPos);
    glVertexAttribPointer(brickLocPos, 3, GL_FLOAT, GL_FALSE, 0, (void*)0);

    glBindVertexArray(gVao); // restore the main cube's VAO as current
    glUseProgram(gProgram);  // restore the main program as current

    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA); // let low-density regions
                                                        // show the clear color
                                                        // behind them instead of
                                                        // rendering as near-black
    glEnable(GL_CULL_FACE);
    glCullFace(GL_FRONT); // rasterize only the cube's BACK faces: unlike the
                          // front faces, these never disappear even if the
                          // camera ends up INSIDE the volume box (gRadius can
                          // go below the cube's half-diagonal). The fragment
                          // shader re-derives the true ray ENTRY point from
                          // uCameraPos analytically -- see rayBoxIntersect()
                          // in fshader.glsl -- rather than assuming this
                          // rasterized (exit-side) position is the entry.
    glClearColor(0.07f, 0.09f, 0.14f, 1.0f);

    fopen_s(&gBenchLog, "fps_benchmark_results.csv", "a");
    if (gBenchLog) {
        fseek(gBenchLog, 0, SEEK_END);
        if (ftell(gBenchLog) == 0) fprintf(gBenchLog, "steps,avg_fps,skip_mode\n");
    }
    if (gSnapshotMode) {
        gBenchmarking = false;
        gStepIndex = 2; // 128 steps: good quality for a one-off verification render
        gAzimuthDeg = 35.0f; gElevationDeg = 20.0f; gRadius = 3.0f;
        if (gSnapshotTFOverride > -998.f) gTFShift = gSnapshotTFOverride;
        if (gSnapshotModeOverride >= 0) gRenderMode = gSnapshotModeOverride;
        if (gSnapshotClipOverride) gClipEnabled = true;
        if (gSnapshotBricksOverride) gShowBrickOverlay = true;
        printf("[VolumeRenderer] snapshot mode: rendering one frame "
               "(steps=%d, tfShift=%.3f, renderMode=%s, clip=%s, skipMode=%s) -> %s\n",
               gSnapshotStepsOverride > 0 ? gSnapshotStepsOverride : gStepOptions[gStepIndex],
               gTFShift, gRenderMode == 1 ? "iso" : "dvr",
               gClipEnabled ? "on" : "off", skipModeName(gSkipMode), gSnapshotOutName.c_str());
        return;
    }

    gBenchPhaseStartMs = glutGet(GLUT_ELAPSED_TIME);
    gStepIndex = 0;
    printf("[VolumeRenderer] running startup FPS benchmark (step counts: 32/64/128/256)...\n");
}

// ---------------------------------------------------------------- camera helpers
static glm::vec3 cameraPosition()
{
    float az = glm::radians(gAzimuthDeg);
    float el = glm::radians(gElevationDeg);
    return glm::vec3(
        gRadius * std::cos(el) * std::sin(az),
        gRadius * std::sin(el),
        gRadius * std::cos(el) * std::cos(az));
}

// ---------------------------------------------------------------- display
static void display()
{
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    glUseProgram(gProgram); // two programs now exist (gProgram, gBrickProgram);
                            // always start the frame on the main one

    glm::vec3 eye = cameraPosition();
    // Non-uniform display scale for a non-cubic dataset (see
    // gVolumeAspectScale's declaration): the vertex shader passes vObjectPos
    // through UNSCALED (vObjectPos = vPosition, before `model` is applied),
    // so this scale only warps the proxy cube's SCREEN-SPACE shape into the
    // correct physical proportions -- the ray-marching math in the fragment
    // shader still operates in the clean, unscaled [-1,1]^3 cube space.
    // Consequently the camera, which orbits in WORLD space, must be
    // transformed into that SAME unscaled object space before being passed
    // to the shader as uCameraPos, or the ray math and the displayed
    // geometry would disagree about where the camera actually is. Since
    // `model` here is a pure diagonal scale, that transform is just a
    // componentwise divide (object = world / scale), not a full matrix
    // inverse.
    glm::mat4 model = glm::scale(glm::mat4(1.0f), gVolumeAspectScale);
    glm::vec3 eyeObject = eye / gVolumeAspectScale;
    glm::mat4 view = glm::lookAt(eye, glm::vec3(0.0f), glm::vec3(0, 1, 0));
    glm::mat4 projection = glm::perspective(glm::radians(45.0f),
        (float)gWindowW / (float)gWindowH, 0.1f, 100.0f);

    glUniformMatrix4fv(gLocModel, 1, GL_FALSE, glm::value_ptr(model));
    glUniformMatrix4fv(gLocView, 1, GL_FALSE, glm::value_ptr(view));
    glUniformMatrix4fv(gLocProjection, 1, GL_FALSE, glm::value_ptr(projection));
    glUniform3fv(gLocCameraPos, 1, glm::value_ptr(eyeObject));
    int steps = (gSnapshotMode && gSnapshotStepsOverride > 0) ? gSnapshotStepsOverride : gStepOptions[gStepIndex];
    glUniform1i(gLocSteps, steps);
    glUniform1f(gLocTFShift, gTFShift);
    // Per-axis texture-space gradient offset (see densityGradient() in
    // fshader.glsl): kept as the SAME "2.0 / voxel count" formula the
    // original cubic-volume code used (an intentional 2-texel-radius
    // central difference for a smoother gradient, not a bug -- see
    // README.md), just evaluated per axis now that the three axes can differ.
    glUniform3f(gLocVoxelStep, 2.0f / (float)gVolumeNX, 2.0f / (float)gVolumeNY, 2.0f / (float)gVolumeNZ);
    glUniform1i(gLocRenderMode, gRenderMode);
    glUniform1f(gLocIsoValue, gIsoValue);
    glUniform1i(gLocClipEnabled, gClipEnabled ? 1 : 0);
    glUniform3fv(gLocClipNormal, 1, glm::value_ptr(kClipNormal));
    glUniform1f(gLocClipOffset, gClipOffset);
    glUniform1i(gLocSkipMode, gSkipMode);
    // The brick-jump step in the DVR loop (see fshader.glsl) needs a single
    // scalar brick size along the ray; using the LARGEST per-axis grid count
    // (i.e. the SMALLEST brick) is the conservative choice -- it never
    // overshoots a thin feature on whichever axis has the finest brick grid.
    int skipGridMax = std::max(gSkipGridNX, std::max(gSkipGridNY, gSkipGridNZ));
    glUniform1i(gLocSkipGridN, skipGridMax);
    // Per-axis grid dims, for the SSBO-indexed lookup in brickEmpty()
    // (fshader.glsl) -- gSkipSSBO has no sampler/normalized-coordinate
    // support, so the actual per-axis brick counts have to be passed through
    // explicitly now (a plain texture() lookup used to do this implicitly).
    glUniform3i(gLocSkipGridDims, gSkipGridNX, gSkipGridNY, gSkipGridNZ);

    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_3D, gVolumeTex);
    glUniform1i(gLocVolume, 0);

    glBindVertexArray(gVao);
    glDrawArrays(GL_TRIANGLES, 0, 36);

    if (gShowBrickOverlay) {
        glUseProgram(gBrickProgram);
        glUniformMatrix4fv(gBrickLocModel, 1, GL_FALSE, glm::value_ptr(model));
        glUniformMatrix4fv(gBrickLocView, 1, GL_FALSE, glm::value_ptr(view));
        glUniformMatrix4fv(gBrickLocProjection, 1, GL_FALSE, glm::value_ptr(projection));
        glUniform3i(gBrickLocGridDims, gSkipGridNX, gSkipGridNY, gSkipGridNZ);
        glBindVertexArray(gBrickVao);
        GLsizei totalBricks = gSkipGridNX * gSkipGridNY * gSkipGridNZ;
        glDrawArraysInstanced(GL_LINES, 0, 24, totalBricks);
        glUseProgram(gProgram); // restore for next frame (also re-set at the top of display())
    }

    if (gSnapshotMode) {
        glFinish(); // make sure rendering is complete before reading the backbuffer
        dumpSnapshotPPM();
        exit(EXIT_SUCCESS);
    }

    glutSwapBuffers();
}

// ---------------------------------------------------------------- idle / benchmark
static void idle()
{
    int now = glutGet(GLUT_ELAPSED_TIME);

    if (gBenchmarking) {
        gBenchFrameCount++;
        if (now - gBenchPhaseStartMs >= kBenchPhaseDurationMs) {
            float seconds = (now - gBenchPhaseStartMs) / 1000.0f;
            float fps = gBenchFrameCount / seconds;
            int steps = gStepOptions[gStepIndex];
            printf("[benchmark] steps=%d  avg FPS=%.1f\n", steps, fps);
            if (gBenchLog) { fprintf(gBenchLog, "%d,%.2f,%s\n", steps, fps, skipModeName(gSkipMode)); fflush(gBenchLog); }

            gBenchIndex++;
            if (gBenchIndex >= 4) {
                gBenchmarking = false;
                gStepIndex = 1; // settle back on the default 64-step quality
                printf("[VolumeRenderer] benchmark done -> fps_benchmark_results.csv\n");
                printf("[VolumeRenderer] controls: drag mouse = orbit, wheel/+/- = zoom, "
                       "1-4 = quality, [/] = TF shift, M = DVR/iso mode, ;/' = iso threshold, "
                       "C = clip plane, </> = clip offset, K = skip mode, B = brick overlay, ESC = quit\n");
            } else {
                gStepIndex = gBenchIndex;
                gBenchFrameCount = 0;
                gBenchPhaseStartMs = now;
            }
        }
    }

    glutPostRedisplay();
}

// ---------------------------------------------------------------- input
static void keyboard(unsigned char key, int, int)
{
    switch (key) {
    case 27: // ESC
        if (gBenchLog) fclose(gBenchLog);
        exit(EXIT_SUCCESS);
        break;
    case '1': gStepIndex = 0; break;
    case '2': gStepIndex = 1; break;
    case '3': gStepIndex = 2; break;
    case '4': gStepIndex = 3; break;
    case '+': case '=': gRadius = glm::max(1.2f, gRadius - 0.2f); break;
    case '-': case '_': gRadius = glm::min(10.0f, gRadius + 0.2f); break;
    case '[': gTFShift = glm::max(-0.3f, gTFShift - 0.05f);
              printf("[TF] shift = %.2f\n", gTFShift); break;
    case ']': gTFShift = glm::min(0.3f, gTFShift + 0.05f);
              printf("[TF] shift = %.2f\n", gTFShift); break;
    case 'm': case 'M':
        gRenderMode = gRenderMode == 0 ? 1 : 0;
        printf("[mode] render mode = %s\n", gRenderMode == 1 ? "iso-surface" : "DVR"); break;
    case ';': gIsoValue = glm::max(0.0f, gIsoValue - 0.03f);
              printf("[iso] threshold = %.2f\n", gIsoValue); break;
    case '\'': gIsoValue = glm::min(1.0f, gIsoValue + 0.03f);
              printf("[iso] threshold = %.2f\n", gIsoValue); break;
    case 'c': case 'C':
        gClipEnabled = !gClipEnabled;
        printf("[clip] plane = %s\n", gClipEnabled ? "on" : "off"); break;
    case '<': case ',': gClipOffset = glm::max(-1.0f, gClipOffset - 0.05f);
              printf("[clip] offset = %.2f\n", gClipOffset); break;
    case '>': case '.': gClipOffset = glm::min(1.0f, gClipOffset + 0.05f);
              printf("[clip] offset = %.2f\n", gClipOffset); break;
    case 'k': case 'K':
        gSkipMode = (gSkipMode + 1) % 3;
        printf("[skip] empty-space-skip technique = %s\n", skipModeName(gSkipMode)); break;
    case 'b': case 'B':
        gShowBrickOverlay = !gShowBrickOverlay;
        printf("[overlay] instanced brick-grid overlay = %s\n", gShowBrickOverlay ? "on" : "off"); break;
    }
}

static void mouseButton(int button, int state, int x, int y)
{
    if (button == GLUT_LEFT_BUTTON) {
        gDragging = (state == GLUT_DOWN);
        gLastMouseX = x; gLastMouseY = y;
    } else if (button == 3) { // wheel up (freeglut convention)
        gRadius = glm::max(1.2f, gRadius - 0.2f);
    } else if (button == 4) { // wheel down
        gRadius = glm::min(10.0f, gRadius + 0.2f);
    }
}

static void mouseMotion(int x, int y)
{
    if (!gDragging) return;
    int dx = x - gLastMouseX, dy = y - gLastMouseY;
    gAzimuthDeg += dx * 0.4f;
    gElevationDeg = glm::clamp(gElevationDeg - dy * 0.4f, -85.0f, 85.0f);
    gLastMouseX = x; gLastMouseY = y;
}

static void reshape(int w, int h)
{
    gWindowW = w; gWindowH = h > 0 ? h : 1;
    glViewport(0, 0, gWindowW, gWindowH);
}

// ---------------------------------------------------------------- main
int main(int argc, char** argv)
{
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--snapshot") gSnapshotMode = true;
        else if (arg.rfind("--snapshot-out=", 0) == 0) gSnapshotOutName = arg.substr(15);
        else if (arg.rfind("--snapshot-steps=", 0) == 0) gSnapshotStepsOverride = atoi(arg.substr(17).c_str());
        else if (arg.rfind("--snapshot-tf=", 0) == 0) gSnapshotTFOverride = (float)atof(arg.substr(14).c_str());
        else if (arg.rfind("--snapshot-mode=", 0) == 0) {
            std::string mode = arg.substr(16);
            gSnapshotModeOverride = (mode == "iso") ? 1 : 0;
        }
        else if (arg == "--snapshot-clip") gSnapshotClipOverride = true;
        else if (arg == "--snapshot-bricks") gSnapshotBricksOverride = true;
        else if (arg.rfind("--skip-mode=", 0) == 0) {
            std::string mode = arg.substr(12);
            gSkipMode = (mode == "none") ? 0 : (mode == "sphere") ? 1 : (mode == "grid" || mode == "minmax") ? 2 : gSkipMode;
            gSkipModeExplicit = true;
        }
        else if (arg == "--synthetic") gUseRealDataset = false;
        else if (arg.rfind("--dataset=", 0) == 0) gRealDatasetPath = arg.substr(10);
    }

    glutInit(&argc, argv);
    glutInitDisplayMode(GLUT_RGBA | GLUT_DOUBLE | GLUT_DEPTH);
    glutInitWindowSize(gWindowW, gWindowH);
    glutInitContextVersion(4, 3);           // need 4.x core for sampler3D / #version 420
    glutInitContextProfile(GLUT_CORE_PROFILE);
    glutCreateWindow("CS427 Project - Direct Volume Rendering (ray marching)");

    glewExperimental = GL_TRUE; // needed for core-profile contexts with some GLEW builds
    GLenum err = glewInit();
    if (err != GLEW_OK) {
        fprintf(stderr, "glewInit failed: %s\n", glewGetErrorString(err));
        return 1;
    }
    loadGL43Functions(); // glDispatchCompute/glMemoryBarrier -- see the shim's own comment above

    init();

    glutDisplayFunc(display);
    glutReshapeFunc(reshape);
    glutKeyboardFunc(keyboard);
    glutMouseFunc(mouseButton);
    glutMotionFunc(mouseMotion);
    glutIdleFunc(idle);

    glutMainLoop();
    return 0;
}
