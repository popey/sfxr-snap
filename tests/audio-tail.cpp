// Exercise the real callback when a sound ends part-way through its output buffer.
#include <cstdlib>
#include <cstring>
#include <new>
#include <cassert>
void* operator new[](std::size_t size) {
    void* p = std::malloc(size);
    if (!p) throw std::bad_alloc();
    // Make an unwritten float buffer produce obvious non-silent output.
    std::memset(p, 0x3f, size);
    return p;
}
void operator delete[](void* p) noexcept { std::free(p); }
#include "main.cpp"
int main() {
    ResetParams();
    PlaySample();
    mute_stream = false;
    env_stage = 2;
    env_time = env_length[2];
    Sint16 output[512];
    std::memset(output, 0x7f, sizeof(output));
    SDLAudioCallback(NULL, reinterpret_cast<Uint8*>(output), sizeof(output));
    assert(!playing_sample);
    for (int i = 1; i < 512; ++i) assert(output[i] == 0);
    SDLAudioCallback(NULL, reinterpret_cast<Uint8*>(output), sizeof(output));
    for (int i = 0; i < 512; ++i) assert(output[i] == 0);
}
