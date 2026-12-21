// CS427 Project - Direct Volume Rendering via GPU ray marching.
// freeGLUT + GLEW window, GLM for matrices, InitShader() compiles the shaders.
//
// Controls (after the startup benchmark finishes):
//   Left mouse drag   - orbit camera
//   Mouse wheel / +/- - zoom
//   1/2/3/4           - ray-march quality (32/64/128/256 steps)
//   [ / ]             - shift transfer function
//   M                 - toggle DVR / iso-surface mode
//   ; / '             - lower/raise iso-surface threshold
//   C                 - toggle clipping plane
//   < / >             - move clipping plane
//   K                 - cycle empty-space-skip mode (none/sphere/min-max grid)
//   B                 - toggle brick-grid overlay
//   ESC               - quit
//
// Verification flags:
//   --snapshot, --snapshot-out=, --snapshot-steps=, --snapshot-tf=,
//   --snapshot-mode=, --snapshot-clip, --snapshot-bricks,
//   --skip-mode=, --synthetic, --dataset=

#include <GL/glew.h>
#include <GL/freeglut.h>
#include <Windows.h>
#include <cstdio>

// Course's GLEW predates GL 4.3; load the missing entry points manually.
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

static void loadGL43Functions()
{
    pglDispatchCompute = (PFNGLDISPATCHCOMPUTEPROC_)wglGetProcAddress("glDispatchCompute");
    pglMemoryBarrier = (PFNGLMEMORYBARRIERPROC_)wglGetProcAddress("glMemoryBarrier");
    if (!pglDispatchCompute || !pglMemoryBarrier) {
        fprintf(stderr, "[VolumeRenderer] GPU/driver has no GL 4.3 compute support\n");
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

// Min-max brick grid, built by minmax.comp into an SSBO; read by fshader.glsl.
static GLuint gMinMaxComputeProgram = 0;
static GLuint gSkipSSBO = 0;

// Instanced brick-grid overlay (key 'B'), reads the same gSkipSSBO.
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

// Skip mode (key 'K'): 0 = none, 1 = sphere bound, 2 = min-max grid.
static int gSkipMode = 1;
static bool gSkipModeExplicit = false; // set once --skip-mode= is used

static float gTFShift = 0.0f;

static int gRenderMode = 0; // 0 = DVR composite, 1 = iso-surface
static float gIsoValue = 0.5f;

static bool  gClipEnabled = false;
static float gClipOffset = 0.0f;
static const glm::vec3 kClipNormal(1.0f, 0.0f, 0.0f);

// orbit camera, spherical coordinates around the origin
static float gAzimuthDeg = 35.0f;
static float gElevationDeg = 20.0f;
static float gRadius = 3.0f;
static bool  gDragging = false;
static int   gLastMouseX = 0, gLastMouseY = 0;

static const int gStepOptions[4] = { 32, 64, 128, 256 };
static int gStepIndex = 1; // default 64 steps

// --- startup FPS benchmark ---
static bool  gBenchmarking = true;
static int   gBenchIndex = 0;
static int   gBenchFrameCount = 0;
static int   gBenchPhaseStartMs = 0;
static const int kBenchPhaseDurationMs = 1500;
static FILE* gBenchLog = nullptr;

static int gVolumeN = 64; // synthetic volume resolution

static int gVolumeNX = 64, gVolumeNY = 64, gVolumeNZ = 64;

static bool gUseRealDataset = true;
static std::string gRealDatasetPath = "dataset/head256x256x109";
static const int kRealDatasetDims[3] = { 256, 256, 109 };

// Scale applied so a non-cubic dataset isn't stretched into a cube.
static glm::vec3 gVolumeAspectScale(1.0f, 1.0f, 1.0f);

static bool gSnapshotMode = false;
static std::string gSnapshotOutName = "render_snapshot.ppm";
static int gSnapshotStepsOverride = -1;
static float gSnapshotTFOverride = -999.f;
static int gSnapshotModeOverride = -1;
static bool gSnapshotClipOverride = false;
static bool gSnapshotBricksOverride = false;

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
    // PPM wants row 0 at the top; glReadPixels gives row 0 at the bottom.
    for (int row = gWindowH - 1; row >= 0; --row) {
        fwrite(pixels.data() + static_cast<size_t>(row) * gWindowW * 3, 1, gWindowW * 3, f);
    }
    fclose(f);
    printf("[snapshot] wrote %s (%dx%d)\n", gSnapshotOutName.c_str(), gWindowW, gWindowH);
}

// ---------------------------------------------------------------- synthetic volume
// Simple hash-based value noise (textbook: hash 8 lattice corners, trilerp).
static float hash3(int x, int y, int z)
{
    unsigned int h = (unsigned int)(x * 374761393 + y * 668265263 + z * 2147483647);
    h = (h ^ (h >> 13)) * 1274126177u;
    h = h ^ (h >> 16);
    return (float)(h & 0xFFFFFF) / (float)0xFFFFFF;
}

static float valueNoise3D(glm::vec3 p)
{
    glm::ivec3 i0 = glm::ivec3(glm::floor(p));
    glm::vec3 f = glm::fract(p);
    glm::vec3 u = f * f * (glm::vec3(3.0f) - 2.0f * f);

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

// Compiles and links a standalone compute-shader program.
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

// Builds the min-max brick grid on the GPU into gSkipSSBO.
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
    glBindBufferBase(GL_SHADER_STORAGE_BUFFER, 0, gSkipSSBO);

    glUseProgram(gMinMaxComputeProgram);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_3D, gVolumeTex);
    glUniform1i(glGetUniformLocation(gMinMaxComputeProgram, "uVolume"), 0);
    glUniform3i(glGetUniformLocation(gMinMaxComputeProgram, "uVolumeDims"), nx, ny, nz);
    glUniform3i(glGetUniformLocation(gMinMaxComputeProgram, "uGridDims"), outGridNX, outGridNY, outGridNZ);
    glUniform1i(glGetUniformLocation(gMinMaxComputeProgram, "uBrickVoxels"), brick);

    GLuint groupsX = (outGridNX + 3) / 4, groupsY = (outGridNY + 3) / 4, groupsZ = (outGridNZ + 3) / 4;
    glDispatchCompute(groupsX, groupsY, groupsZ);
    glMemoryBarrier(GL_SHADER_STORAGE_BARRIER_BIT);

    glUseProgram(gProgram);
    printf("[VolumeRenderer] min-max skip grid built on GPU: %dx%dx%d bricks, %zu bytes\n",
           outGridNX, outGridNY, outGridNZ, totalBricks * sizeof(uint32_t));
}

// ---------------------------------------------------------------- real dataset
// Loads a raw headerless 8-bit volume; empty vector on failure.
static std::vector<unsigned char> loadRealVolume(const std::string& path, int nx, int ny, int nz)
{
    size_t expectedBytes = static_cast<size_t>(nx) * ny * nz;
    FILE* f = nullptr;
    fopen_s(&f, path.c_str(), "rb");
    if (!f) {
        printf("[VolumeRenderer] real dataset not found at '%s' -- using synthetic phantom\n",
               path.c_str());
        return {};
    }
    std::vector<unsigned char> raw(expectedBytes);
    size_t got = fread(raw.data(), 1, expectedBytes, f);
    fclose(f);
    if (got != expectedBytes) {
        printf("[VolumeRenderer] real dataset '%s' is %zu bytes, expected %zu (%dx%dx%d) "
               "-- using synthetic phantom\n", path.c_str(), got, expectedBytes, nx, ny, nz);
        return {};
    }

    // The raw file only uses the low end of the 8-bit range; rescale to
    // [0,255] so the transfer function (tuned for a 0-255 phantom) applies.
    unsigned char lo = 255, hi = 0;
    for (unsigned char v : raw) { lo = std::min(lo, v); hi = std::max(hi, v); }
    printf("[VolumeRenderer] real dataset '%s' loaded: %dx%dx%d voxels, raw range [%d,%d] "
           "-- rescaling to [0,255]\n", path.c_str(), nx, ny, nz, (int)lo, (int)hi);
    if (hi > lo) {
        float scale = 255.0f / (float)(hi - lo);
        for (unsigned char& v : raw) v = static_cast<unsigned char>((v - lo) * scale + 0.5f);
    }
    return raw;
}

// Builds an N^3 density field: three concentric shells plus light noise.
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
// Unit cube [-1,1]^3, positions only, 36 verts (non-indexed).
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

// Unit wireframe cube [-0.5,0.5]^3, 12 edges as GL_LINES (non-indexed).
static const float kBrickWireVerts[] = {
    // bottom face (z = -0.5)
    -.5f,-.5f,-.5f,  .5f,-.5f,-.5f,   .5f,-.5f,-.5f,  .5f, .5f,-.5f,
     .5f, .5f,-.5f, -.5f, .5f,-.5f,  -.5f, .5f,-.5f, -.5f,-.5f,-.5f,
    // top face (z = +0.5)
    -.5f,-.5f, .5f,  .5f,-.5f, .5f,   .5f,-.5f, .5f,  .5f, .5f, .5f,
     .5f, .5f, .5f, -.5f, .5f, .5f,  -.5f, .5f, .5f, -.5f,-.5f, .5f,
    // vertical edges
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
    } else {
        printf("[VolumeRenderer] real dataset uploaded: %dx%dx%d voxels (%.1f KB)\n",
               gVolumeNX, gVolumeNY, gVolumeNZ, voxels.size() / 1024.0f);
        // The sphere skip only matches the synthetic phantom's shape; "none"
        // is the honest default here, grid/sphere stay available via key K.
        if (!gSkipModeExplicit) gSkipMode = 0;
    }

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
    initVolumeTexture();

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

    glBindVertexArray(gVao);
    glUseProgram(gProgram);

    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glEnable(GL_CULL_FACE);
    glCullFace(GL_FRONT); // draw back faces only, so the proxy cube still
                          // renders when the camera is inside the volume
    glClearColor(0.07f, 0.09f, 0.14f, 1.0f);

    fopen_s(&gBenchLog, "fps_benchmark_results.csv", "a");
    if (gBenchLog) {
        fseek(gBenchLog, 0, SEEK_END);
        if (ftell(gBenchLog) == 0) fprintf(gBenchLog, "steps,avg_fps,skip_mode\n");
    }
    if (gSnapshotMode) {
        gBenchmarking = false;
        gStepIndex = 2;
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
    glUseProgram(gProgram);

    glm::vec3 eye = cameraPosition();
    glm::mat4 model = glm::scale(glm::mat4(1.0f), gVolumeAspectScale);
    glm::vec3 eyeObject = eye / gVolumeAspectScale; // camera into the same
                                                     // unscaled cube space
                                                     // the shader marches in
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
    glUniform3f(gLocVoxelStep, 2.0f / (float)gVolumeNX, 2.0f / (float)gVolumeNY, 2.0f / (float)gVolumeNZ);
    glUniform1i(gLocRenderMode, gRenderMode);
    glUniform1f(gLocIsoValue, gIsoValue);
    glUniform1i(gLocClipEnabled, gClipEnabled ? 1 : 0);
    glUniform3fv(gLocClipNormal, 1, glm::value_ptr(kClipNormal));
    glUniform1f(gLocClipOffset, gClipOffset);
    glUniform1i(gLocSkipMode, gSkipMode);
    int skipGridMax = std::max(gSkipGridNX, std::max(gSkipGridNY, gSkipGridNZ));
    glUniform1i(gLocSkipGridN, skipGridMax);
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
        glUseProgram(gProgram);
    }

    if (gSnapshotMode) {
        glFinish();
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
                gStepIndex = 1;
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
    } else if (button == 3) { // wheel up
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
    glutInitContextVersion(4, 3);
    glutInitContextProfile(GLUT_CORE_PROFILE);
    glutCreateWindow("CS427 Project - Direct Volume Rendering (ray marching)");

    glewExperimental = GL_TRUE;
    GLenum err = glewInit();
    if (err != GLEW_OK) {
        fprintf(stderr, "glewInit failed: %s\n", glewGetErrorString(err));
        return 1;
    }
    loadGL43Functions();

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
