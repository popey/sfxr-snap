// Exercise the real callback when a sound ends part-way through its output buffer.
#include <cstdlib>
#include <cstring>
#include <new>
#include <cstdio>
static void require(bool ok, const char* message) {
    if (!ok) { std::fprintf(stderr, "%s\n", message); std::abort(); }
}
void* operator new[](std::size_t size) {
    void* p = std::malloc(size);
    if (!p) throw std::bad_alloc();
    // Make an unwritten float buffer produce obvious non-silent output.
    std::memset(p, 0x3f, size);
    return p;
}
void operator delete[](void* p) noexcept { std::free(p); }
#include "main.cpp"
static void check_tail(int remaining) {
    ResetParams();
    PlaySample();
    mute_stream = false;
    env_stage = 2;
    require(env_length[2] > remaining, "decay envelope too short for fixture");
    env_time = env_length[2] - remaining;
    Sint16 output[512];
    std::memset(output, 0x7f, sizeof(output));
    SDLAudioCallback(NULL, reinterpret_cast<Uint8*>(output), sizeof(output));
    require(!playing_sample, "sound did not finish inside buffer");
    if (remaining) {
        bool audible = false;
        for (int i = 0; i < remaining; ++i) audible |= output[i] != 0;
        require(audible, "fixture did not write audio before finishing");
    }
    for (int i = remaining + 1; i < 512; ++i)
        require(output[i] == 0, "unwritten buffer tail is not silent");
    SDLAudioCallback(NULL, reinterpret_cast<Uint8*>(output), sizeof(output));
    for (int i = 0; i < 512; ++i) require(output[i] == 0, "idle callback is not silent");
}
int main() {
    check_tail(0);
    check_tail(64);
}
