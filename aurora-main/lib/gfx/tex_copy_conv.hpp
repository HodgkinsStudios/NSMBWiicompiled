#pragma once

#include "common.hpp"

#include <array>
#include <dolphin/gx/GXEnum.h>

namespace aurora::gfx::tex_copy_conv {

enum class SampleFilter : uint8_t {
  Nearest,
  Linear,
};

struct ConvRequest {
  GXTexFmt fmt;
  wgpu::TextureView srcView; // View of resolved EFB / offscreen color/depth
  Range uniformRange;        // UV transform uniform (offset + scale)
  TextureHandle dst;         // Destination texture
  SampleFilter sampleFilter = SampleFilter::Nearest;
  bool forceOpaqueAlpha = false;
};

// Per command-encoding batch. The batch ends before old framebuffer views
// would otherwise be kept alive across a resize.
struct BindGroupCache {
  struct Entry {
    WGPUTextureView view = nullptr;
    WGPUBuffer uniforms = nullptr;
    WGPUSampler sampler = nullptr;
    uint32_t uniformSize = 0;
    wgpu::BindGroup group;
  };

  std::array<Entry, 16> entries;
  size_t next = 0;
  uint32_t requested = 0;
  uint32_t created = 0;
  uint64_t cpuNanos = 0;
  bool measure = false;
};

bool needs_conversion(GXTexFmt fmt);

void initialize();
void shutdown();
void run(const wgpu::CommandEncoder& cmd, const ConvRequest& req, BindGroupCache* cache = nullptr);
void blit(const wgpu::CommandEncoder& cmd, const ConvRequest& req, BindGroupCache* cache = nullptr);

} // namespace aurora::gfx::tex_copy_conv
