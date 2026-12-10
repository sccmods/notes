# Video options and user config

Exe addresses are retail 1.04; Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end (also [ubi2015-addresses.md](ubi2015-addresses.md), [game-builds.md](game-builds.md)).

## File

`C:\ProgramData\Ubisoft\Conviction\ConvictionUserPC.ini`

The game reads section `[UserVideoOptions.<profile>]` and falls back to `[DefaultVideoOptions]`.

| Key | Notes |
|---|---|
| VisualQuality | preset |
| UseVSync | |
| UseHDR | |
| MonitorAspect | |
| ShadowQuality | |
| TextureQuality | |
| EnvDetail | |
| RealtimeReflections | |
| MaxAnisotropy | |
| DynamicAmbientOcclusion | |
| MultiSampleType | |
| **CullDistance** | cm. Default 4000. **0 = unlimited** |
| TransparentDOF | |
| ParticleVertexLighting | |

## In memory

- Global struct at exe `0x127CC30`, 0x54 bytes. CullDistance is at `+0x44`.
- `0x78D83A` copies CullDistance into `l3d::Options+0x21C`. The renderer reads it there (see [lead3d-renderer.md](lead3d-renderer.md)).

## Window mode (ConvictionWindowed)

Alt+Enter / F11 switch between borderless fullscreen and a normal window without asking the D3D9 device for exclusive fullscreen, so it works under DXVK and with FusionFix `WindowedMode=1` (which forces the device windowed in SetRes, so the game's own Alt+Enter → `ToggleFullscreen` does nothing useful there). Source: `mods/Windowed/`.

- The plugin subclasses the game window (class `convictionUnrealWWindowsViewportWindow`, compared case-insensitively) and re-subclasses it if it is recreated.
- It eats Alt+Enter (WM_SYSKEYDOWN/UP + WM_SYSCHAR) and F11 (WM_KEYDOWN/UP) before the game's ToggleFullscreen exec (**0x8EF363**) and the F11 "Brightness +" path see them. F11 is also unbound in `ConvictionINI_ConvictionInputs.ini`.
- SetWindowPos sends WM_SIZE to the game's window procedure (**0x8F1A20**). Its windowed path (**0x8F1CD3..0x8F1D06**, viewport resize 0x849ACC) resizes the viewport to the new client size, so the backbuffer and the menu mouse mapping follow the window.

## Console

- `vidopt-culldistance <n>` clamps n to **1000–100000**, so you cannot set 0 (unlimited) from the console. Use the INI, or write `Options+0x21C` directly as ConvictionMaxQuality does.
- Other commands: `vidopt-high`, `vidopt-medium`, `vidopt-low`, `vidopt-save`, and more.

## Ubisoft Connect 2015

Same file, keys and struct layout (ConvictionUserPC.ini is in the same `C:\ProgramData\Ubisoft\Conviction\`). Exe addresses (retail → Ubisoft; *map* = in [ubi2015-addresses.md](ubi2015-addresses.md), *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0x127CC30 | 0x127DCD0 | video options struct (0x54 bytes, CullDistance +0x44) | *code*: the `vidopt-texture` handler copies 0x15 dwords from 0x127DCD0 (0x78E4B7) |
| 0x78D83A | 0x78DA96 | CullDistance → `l3d::Options+0x21C` | *code*: `mov eax,[esi+44h] / mov [edi+21Ch],eax` |
| 0x8EF363 | 0x8EF964 | `push "ToggleFullscreen"` | *code*: the only reference to the string 0x10EA674 |
| 0x8F1A20 | 0x8F2027 | window procedure | unique pattern |
| 0x8F1CD3..0x8F1D06 | 0x8F22DA..0x8F230D | windowed WM_SIZE path | *code*: `test cl,90h` … `call 0x849CC5` (w, h, flags, -1) |
| 0x849ACC | 0x849CC5 | viewport resize | *map*; the call above confirms it |

### Keys, ranges and presets (Ubisoft exe, read from code; retail addresses not mapped yet)

The file path comes from `SHGetFolderPathA(CSIDL_COMMON_APPDATA = 0x23)` + `"\Ubisoft\Conviction\"` (0x4175DF, string 0xF3D6D4). Reader 0x78D20C, writer 0x78D53B (both through GConfig 0x13A20A0). Struct 0x127DCD0 (0x15 dwords):

| off | key | values (max) | apply 0x78D880 → `l3d::Options` |
|---|---|---|---|
| +0x00 | VisualQuality | 0 low, 1 medium, 2 high, 3 custom | +0x188 = (VQ > 0) |
| +0x08 / +0x0C | FullscreenViewportX / Y | any mode | |
| +0x10 | MaxRefreshRate | Hz (also read at 0x8F008E) | requested refresh in exclusive fullscreen |
| +0x14 / +0x18 | WindowedViewportX / Y | | |
| +0x1C | UseVSync | bool | via renderer vtbl+0x68 |
| +0x20 | UseHDR | bool | picks the MSAA list (0x142A3D0 + 16·HDR) |
| +0x24 | MonitorAspect | float, 0 = auto (`vidopt-monitor` 0..3 → 0x412B3A) | renderer vtbl+0x80 |
| +0x28 | ShadowQuality | 0..3 (`vidopt-shadow` clamp 0x78E44D) | +0x1C8/+0x1CC/+0x1D0/+0x1D4, below |
| +0x2C | TextureQuality | 0..2 | +0x214 mips dropped 2/1/0, +0x218 min size 512/512/4096 |
| +0x30 | EnvDetail | 0..2 | +0x1D8 = (≠ 0), engine flag at [0x13A3428]+0xFC |
| +0x34 | RealtimeReflections | bool | +0x124 |
| +0x38 | MaxAnisotropy | 1..16 | +0x16C = min(value, device max) |
| +0x3C | DynamicAmbientOcclusion | bool | +0x1D9 |
| +0x40 | MultiSampleType | sample count (< 100: +0x1DC = n, +0x1E0 = 0), or CSAA-style 100 (4 / 2), 101 (4 / 4), any other ≥ 102 (8 / 2) as +0x1DC / +0x1E0 | looked up in the device list (0x8A669C); not in it → +0x1DC = 0 (off) |
| +0x44 | CullDistance | cm, 0 = unlimited | +0x21C |
| +0x48 | (no key) lighting mode, `vidopt-lightingmode`; 3 → -1 | | +0x220 |
| +0x4C | TransparentDOF | bool | +0x17C (forced on with +0x1C4) |
| +0x50 | ParticleVertexLighting | bool (0 = per-pixel, the better one) | +0xD9 |

Shadow tiers (+0x1D0 min screen coverage of a shadowed light, +0x1D4 distance scale, +0x1CC map scale, +0x1C8): 0 = 2.0 / 1.0 / 0.5 / 3, 1 = 1.5 / 1.0 / 0.75 / 3, 2 = 1.0 / 1.0 / 1.0 / 4, 3 = 0.75 / 1.25 / 2.0 / 4. So 3 is above the High preset: twice the map scale, smaller lights keep shadows and they reach 1.25× farther.

Presets (0x412A95, `vidopt-low/medium/high` at 0x78E8E3, then 0x78D759 queues the apply): Low = HDR 0, Shadow 0, Texture 0, Env 0, Reflections 0, Aniso 1, AO 0, MSAA 0, Cull 4000, TransparentDOF 0, ParticleVertexLighting 1. Medium = 1, 1, 1, 1, 1, 4, 0, 0, 10000, 1, 0. High = 1, 2, 2, 2, 1, 16, 1, 0, 0, 1, 0. VisualQuality 3 only stores 3.

MAX QUALITY `[Video]` writes the maximum of each into every `[DefaultVideoOptions]` / `[UserVideoOptions.*]` section at start-up (VisualQuality 3, Shadow 3, MSAA 8, the rest as High, UseHDR True), plus the primary monitor's preferred mode and its highest progressive refresh. UseVSync is never written.
