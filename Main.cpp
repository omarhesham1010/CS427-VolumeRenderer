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
//   ESC               - quit
//
// Non-interactive verification flags (see README.md "Verification"):
//   --snapshot                   render one frame, dump it, exit
//   --snapshot-out=FILE.ppm      output filename (default render_snapshot.ppm)
//   --snapshot-steps=N           force uSteps to N (bypasses the 1-4 presets, for PSNR tests)
//   --snapshot-tf=F              force the TF shift to F (bypasses [ /], for TF-control proof)
//   --snapshot-mode=iso|dvr      force the render mode (bypasses M, for iso-surface proof)
//   --snapshot-clip              force the clipping plane on (bypasses C, for clip-plane proof)
//   --skip-mode=none|sphere|grid force the empty-space-skip technique (bypasses K; also sets the
//                                 technique used by the startup FPS benchmark, for the Phase 3
//                                 "none vs sphere vs min-max grid" comparison)
//   --synthetic                  use the synthetic phantom even if the real dataset is present
//   --dataset=PATH                override the real dataset's file path (default dataset/head256x256x109)

#include <GL/glew.h>
#include <GL/freeglut.h>

#define GLM_ENABLE_EXPERIMENTAL
#include <glm/glm.hpp>
#include <glm/ext.hpp>
#include <glm/gtc/matrix_transform.hpp>
#include <glm/gtc/type_ptr.hpp>

#include <vector>
#include <cmath>
#include <cstdio>
#include <cstdlib>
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
static GLuint gSkipTex = 0; // min-max brick grid, see buildMinMaxGrid()

static GLint gLocModel = -1, gLocView = -1, gLocProjection = -1;
static GLint gLocVolume = -1, gLocCameraPos = -1, gLocSteps = -1;
static GLint gLocTFShift = -1, gLocVoxelStep = -1;
static GLint gLocRenderMode = -1, gLocIsoValue = -1;
static GLint gLocClipEnabled = -1, gLocClipNormal = -1, gLocClipOffset = -1;
static GLint gLocSkipMode = -1, gLocSkipTex = -1, gLocSkipGridN = -1;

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

// Builds a (gridN)^3 min-max brick grid from whatever N^3 voxel buffer is
// passed in -- deliberately generic over the buffer's CONTENT (synthetic
// phantom today, a real scanned dataset once that lands): each brick stores
// the min and max density among the voxels it covers, in two channels
// (R=min, G=max) of a small GL_RG8 3D texture. The fragment shader uses the
// max channel to decide "is there anything visible at all in this whole
// brick" (see brickEmpty() in fshader.glsl) and skips the entire brick in
// one step if not -- a real, portable empty-space-skip technique, unlike
// the analytic-sphere bound above which only works because THIS PARTICULAR
// phantom happens to be radially zero outside r>1.
// Generalized over arbitrary (possibly non-cubic, possibly not evenly
// divisible by the brick size) NX x NY x NZ volumes -- needed once a real
// dataset (256x256x109, not a multiple of 8 along Z) replaced the synthetic
// 64^3 cube this function was first written for. `brick` is a FIXED voxel
// count per axis (not a fixed grid-cell count); the grid dimensions are
// derived as ceil(N/brick) per axis, with the last brick on each axis
// clamped to whatever voxels actually remain (a partial brick, not a
// skipped one -- its min/max still correctly cover its real voxels).
static std::vector<unsigned char> buildMinMaxGrid(const std::vector<unsigned char>& voxels,
    int nx, int ny, int nz, int brick, int& outGridNX, int& outGridNY, int& outGridNZ)
{
    outGridNX = (nx + brick - 1) / brick;
    outGridNY = (ny + brick - 1) / brick;
    outGridNZ = (nz + brick - 1) / brick;
    std::vector<unsigned char> grid(
        static_cast<size_t>(outGridNX) * outGridNY * outGridNZ * 2, 0);

    for (int bz = 0; bz < outGridNZ; ++bz) {
        int z0 = bz * brick, z1 = std::min(z0 + brick, nz);
        for (int by = 0; by < outGridNY; ++by) {
            int y0 = by * brick, y1 = std::min(y0 + brick, ny);
            for (int bx = 0; bx < outGridNX; ++bx) {
                int x0 = bx * brick, x1 = std::min(x0 + brick, nx);
                unsigned char lo = 255, hi = 0;
                for (int z = z0; z < z1; ++z) {
                    for (int y = y0; y < y1; ++y) {
                        for (int x = x0; x < x1; ++x) {
                            unsigned char v = voxels[(static_cast<size_t>(z) * ny + y) * nx + x];
                            lo = std::min(lo, v);
                            hi = std::max(hi, v);
                        }
                    }
                }
                size_t bi = (static_cast<size_t>(bz) * outGridNY + by) * outGridNX + bx;
                grid[bi * 2 + 0] = lo;
                grid[bi * 2 + 1] = hi;
            }
        }
    }
    return grid;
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

    // Min-max brick grid for the skip-mode comparison (key 'K'): built from
    // THIS SAME voxel buffer, so it automatically covers whatever dataset is
    // actually loaded (synthetic phantom or the real scan) instead of
    // assuming a spherical phantom like the analytic-sphere bound does.
    // Fixed 8-voxel brick size on every axis (not a fixed brick COUNT), so it
    // degrades gracefully on a non-cubic, non-power-of-2 dataset (109/8 ->
    // 14 bricks, last one partial).
    const int kBrickVoxels = 4;
    std::vector<unsigned char> grid = buildMinMaxGrid(voxels, gVolumeNX, gVolumeNY, gVolumeNZ,
        kBrickVoxels, gSkipGridNX, gSkipGridNY, gSkipGridNZ);
    glGenTextures(1, &gSkipTex);
    glBindTexture(GL_TEXTURE_3D, gSkipTex);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_3D, GL_TEXTURE_WRAP_R, GL_CLAMP_TO_EDGE);
    glTexImage3D(GL_TEXTURE_3D, 0, GL_RG8, gSkipGridNX, gSkipGridNY, gSkipGridNZ, 0,
                 GL_RG, GL_UNSIGNED_BYTE, grid.data());
    printf("[VolumeRenderer] min-max skip grid uploaded: %dx%dx%d bricks (%.1f KB)\n",
           gSkipGridNX, gSkipGridNY, gSkipGridNZ, grid.size() / 1024.0f);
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
    gLocSkipTex = glGetUniformLocation(gProgram, "uSkipTex");
    gLocSkipGridN = glGetUniformLocation(gProgram, "uSkipGridN");

    initVolumeTexture();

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

    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_3D, gVolumeTex);
    glUniform1i(gLocVolume, 0);

    glActiveTexture(GL_TEXTURE1);
    glBindTexture(GL_TEXTURE_3D, gSkipTex);
    glUniform1i(gLocSkipTex, 1);

    glBindVertexArray(gVao);
    glDrawArrays(GL_TRIANGLES, 0, 36);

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
                       "C = clip plane, </> = clip offset, ESC = quit\n");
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
