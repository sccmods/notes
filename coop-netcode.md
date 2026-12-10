# Co-op / multiplayer netcode (Quazal Net-Z SyncSim lockstep)

Exe addresses are absolute VAs (base 0x400000), retail 1.04. Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end; see also [ubi2015-addresses.md](ubi2015-addresses.md) and [game-builds.md](game-builds.md).

## Model

Co-op and MP use Quazal Net-Z **SyncSim**: deterministic lockstep. Peers don't replicate any world state. They exchange only inputs, and every machine runs the full simulation (AI, Havok, animation).

- Duplicated object `NetInputSync` (vtable 0x10E98BC; `_DO_NetInputSync` 0x10E5F1C) has 6 datasets: `ControllerAxisDataset`, `GameInputsDataset`, `KeyInputsDataset`, `MouseAxisDataset`, `SoundInfoDataset`, `SyncEventDataset`. Members: `m_InputQueue`, `m_MouseQueue`, `m_GameInputs`, `m_ControllerAxis`, `m_SyncEventQueue`, `m_StopSoundQueue`.
- `NetClientInfo` (vtable 0x10E6114) holds RMCs: `RMCSyncSimCreated`, `RMCSyncSimLogsDumped`, `RMCSyncDebugState`, `RMCKickPlayer`, `RMCVoiceDataPacket`, …
- Divergence detection uses checksums (`StationChecksum` dataset). Debug output goes to `DivergenceTracking\%s\Station%u\`, plus `Replay_Divergence` and `DivergenceReport`.

## `[NetZ]` keys (ConvictionSettings.ini, retail values)

`SyncMinInputDelay=70`, `SyncMaxInputDelay=200`, `SyncInitialInputDelay=100` (ms), `SyncInitialStepFrequency=10`, `SyncMaxStepFrequency=30` (Hz = sim steps/s = co-op frame rate), `NbStepBundling=2` (each packet carries current + 2 past steps), `MaxBufferedSteps=7`, `EnableCheckSum=true`, `UseCheckSumLogging=true`, `FullChecksumLogs=false`, `AssertOnDivergence=false`, `EnablePackageCRC=true`, `DoMSAssetsCRC=false`, `DoHavokXML=false`, `DoAnimModelBoneChecksum=true`. They're read in the code around 0x7C372F (Ghidra has no function there). **Ubisoft:** the exe holds strings for only six of them, pushed at 0x7C3BDC–0x7C3CA9: `DefaultLobbyMap`, `SyncMinInputDelay`, `SyncMaxInputDelay`, `SyncInitialInputDelay`, `SyncMaxStepFrequency`, `NbStepBundling`. Two more are read elsewhere: `DoMSAssetsCRC` at 0x79EA88 and `DoAnimModelBoneChecksum` at 0x8448EC. `SyncInitialStepFrequency`, `MaxBufferedSteps`, `EnableCheckSum`, `UseCheckSumLogging`, `FullChecksumLogs`, `AssertOnDivergence`, `EnablePackageCRC` and `DoHavokXML` have no string in the Ubisoft exe, so editing them does nothing there. The retail exe was not re-checked for these. FusionFix raises the step frequency to uncap co-op FPS.

## Frame delta (main loop 0x42CE22)

- `g_SyncSim = [0x142DBA0]`. `IsSyncSimRunning` 0x7C0B5F: `g_SyncSim && [g_SyncSim+0x7C] == 3`. `GetSyncStepDelta` 0x7C09BD: `1.0 / float[g_SyncSim+0x90]` (0.033 if no SyncSim).
- **Running SyncSim:** delta = 1/stepFrequency, one engine tick per rendered frame. If `float [0x142DFD8] > 0`, the loop sleeps until that frame time has passed and uses it as the delta. That global is cleared by 0x7C409F (SyncSim teardown), 0x79D7E7 and 0x7A0433 (level load), and is also written near 0x550691. **So in co-op, sim dt is already fixed, but render rate == sim rate and the slowest peer paces everyone.**
- **Offline:** delta = real frame time clamped to [1/MaxFPS, 0.1] (MaxFPS read from `Engine.Display`, User.ini, clamped 30–1000), averaged over the last 6 frames (ring at 0x12653A0, index 0x1394F64).
- Engine Tick 0x79F0D9 (`__thiscall(engine, float dt)`) runs the sim and the frame in one function. `Level->Tick(2 /*LEVELTICK_All*/, dt)` is level vtbl +0x60. It sets LevelInfo+0x70C bit 0x40000 when dt > 0.042 and LevelInfo+0x72C bit 0 when dt > 0.05.

## Cross-machine determinism risks

- **D3DX vendor paths (known cause of Intel/AMD desync):** the exe imports d3dx10_41 `D3DXVec3Normalize`, `D3DXVec3TransformCoord/Normal`, quaternion/matrix helpers, and `D3DXCpuOptimizations`. With optimizations on, D3DX uses vendor-specific SSE/3DNow paths whose rsqrt differs bitwise between Intel and AMD. DesyncFix forces every `D3DXCpuOptimizations` call to FALSE (`D3DXMath=1`).
- x87 transcendental instructions in the exe (linear sweep counts): fsin 79, fcos 111, fsincos 7, fptan 25, fpatan 95, fyl2x 12, f2xm1 2. Their last bits are microarchitecture-dependent. fldcw 746. Ubisoft (same sweep): fsin 79, **fcos 112**, fsincos 7, fptan 25, fpatan 95, fyl2x 12, f2xm1 2, **fldcw 747**, rsqrtss 3. The extra fcos is not code: Ubisoft 0xD6F478 is the `D9 FF` inside the rel32 of `call 0xB05F40` at 0xD6F475. DesyncFix's generator skips it (a function-start decode runs through it inside the call), so both builds have the same 331 real sites. The extra fldcw is not checked.
- `rsqrtss` ×3, all in one function 0xBC02E0 (not identified yet).
- Threads: `CSCAnimThreading`, Lead3D particle/soft-body/render threads, `SetProcessAffinityMask` (vanilla mask 1; FusionFix `ForceCPUAffinityToAllCores`). Any sim result that depends on thread count or scheduling is a risk.
- DXVK d3d9 `SetupFPU()` copies native behaviour (PC_24, RC_NEAR, exceptions masked, unless `D3DCREATE_FPU_PRESERVE`), so DXVK and native D3D9 peers get the same x87 state.
- Unverified: does any render-thread result feed the sim? For example `SampleBoneLighting` (stealth light level?), GPU vis queries, or a shared RNG advanced by particles. If so, GPU, driver or frame differences would desync.

## CPU-dependent float paths in the exe (what ConvictionDesyncFix removes)

Source: `mods/DesyncFix/`. Plugin: `ConvictionDesyncFix.asi` + `.ini` in `scripts\`. It writes `MathHash=XXXXXXXX` to its log (`scripts\.log\ConvictionDesyncFix.log`), and every peer must show the same value.

The plugin patches retail 1.04 and, from its `ubi2015` branch on, Ubisoft Connect 2015, each with its own generated tables (`x87_sites_ubi2015.h`, `crt_sites_ubi2015.h`). Any other build is left alone. Retail is PE timestamp `0x4BF6EA5E`, SizeOfImage `0x1121000` (an early build checked `SizeOfImage > 0x1400000` and so never patched anything; the log then says "base/size mismatch, nothing patched").

- **D3DX switch-on:** besides the explicit `D3DXCpuOptimizations` import, the game enables the vendor paths itself whenever every station reports the same CPU class byte (0x7C5957 reads station +0x434). Intel and Ryzen report the same byte, so the paths stay on in mixed sessions. Wine/Proton ship a different d3dx10_41, so even the reference path differs between Windows and Proton. The plugin's `D3DXMath=2` replaces the 19 imported helpers (exe + Lead3DEngine.dll) with scalar-SSE versions, all within 2.7e-6 of real D3DX.
- **Inline x87 trig:** 331 FSIN/FCOS/FSINCOS/FPTAN/FPATAN/FYL2X/F2XM1. 326 are redirected through trampolines (323 windows; `mods/DesyncFix/tools/gen_x87_sites.py`, report in `x87_sites_report.txt` next to it). Not patched:
  - 0xDB7E62: decode disagreement;
  - 0xDC159D, 0xDC16CD, 0xDC1D0D: CRT x87 sin/cos/tan, where `fnstsw` reads C2 afterwards;
  - 0xDC1BEF: a branch target.

  The four CRT ones are unreachable once the next two fixes are in. **0xDB7E62 is not one of them.** The DesyncFix header calls all five skipped sites "dead x87 fallbacks in the CRT", and that is wrong for this one. It is a real `fsin` in game code: `fld st(0) / fsin / fmul [const]`. On Ubisoft it is at 0xDB7DD3, in FlashHudReticle's vtable slot +0xEC (function 0xDB786E). The `fsin` 0x12 bytes later (retail 0xDB7E74, Ubisoft 0xDB7DE5) is patched. The generator skips it on both builds only because its trial decodes disagree there. So this one x87 `fsin` stays CPU-dependent. It is HUD code and probably display-only, but nobody has checked whether its result reaches the sim. Treat it as an open desync risk, not as dead code.
- **Static CRT dispatchers (23 entries, flag `__use_sse2_mathfcns` = 0x14A5EBC):** each one checks that the flag is set, that `MXCSR & 0x1F80 == 0x1F80`, and that `CW & 0x7F == 0x7F`. Otherwise it runs the x87 version. The plugin sets the flag and NOPs the final JNE (`mods/DesyncFix/tools/gen_crt_sites.py`). The cdecl entry's SSE2 body starts with `movlpd xmm0,[esp+4]`, and the `_CIxxx` one with `push ebp; … fstp [esp]`.
- **Large arguments in SSE2 sin/cos/tan still go to x87.** The bodies test the high word of x and jump back to the x87 version:

  | Function | Threshold | Back-jump |
  |---|---|---|
  | sin | `(hi&0x7FFF)-0x3030 > 0x10C5`, i.e. \|x\| ≥ 2^16·1.3125 = 86016 | 0xDD60F2 → 0xDC157F |
  | cos | same as sin | 0xDD62A4 → 0xDC16AF |
  | tan | `-0x3820 > 0x8A8`, i.e. \|x\| ≥ 12288 | 0xDD69DD → 0xDC1CEF |

  Results there are bit-identical to FSIN and wrong by up to 1e7 ulp at 2^40. The plugin retargets the three jumps to its own Cody-Waite reduction (fdlibm 33-bit pi/2 pieces, exact products for \|x\| < 2^20·π/2, fmod(x, 2π) above that). Accuracy is ≤ 2 ulp (tan ≤ 4) against Python/UCRT. No other SSE2 body jumps back into x87 code. In the modern MSVC static CRT (the plugin's own), log/acos fall back only on the MXCSR/CW check, and atan2/exp never do.
- **MSVC pitfall:** an RAII guard that does `ldmxcsr`/`fldcw` in `__asm` in its ctor/dtor does not protect a call. `/O2` emitted the dtor's restore *before* `call DSin` in `{ Guard g; return DSin(x); }`. Switch the FPU state in a naked asm wrapper that makes the call itself (`detmath::Det1`).
- Not covered: MXCSR FTZ/DAZ are not part of the CRT check, so SSE math runs under whatever FTZ/DAZ the game thread has. That matches across peers unless a third-party DLL (overlay, driver) changes it on one machine.

## Community projects

| Project | Approach |
|---|---|
| [Ododo/scc-lan-restore](https://github.com/Ododo/scc-lan-restore) | Python: hosts `gconnect.ubi.com`→127.0.0.1 + local HTTP on 3074. pydivert rewrites the IP list in the host's session reply (UDP broadcast 255.255.255.255:46000) to the packet's source IP. Game traffic goes over UDP 9103. Broadcast leaves the lowest-metric interface (Radmin sets its metric to 1) |
| Steam "Co-op 30 fps unlocker" (2017) | Changes the sync config at runtime; takes effect when the host returns to lobby |

Radmin VPN: join the network, set the Radmin adapter IPv4 metric to 1 (other adapters automatic or higher). Ports in use: UDP 9100, 9103, 10196, 46000.

## Ubisoft Connect 2015

The co-op structures are identical. SyncSim keeps state +0x7C (3 = running), step frequency +0x90, +0x70, the RNG at +0xC0 (index +0x9C0, mag01 +0x9C4) and size 0x9CC. The station CPU class byte is still +0x434. NetInputSync still has all 6 datasets, and `StationChecksum` is there. A Ubisoft peer and a retail peer run different exes, so whether they can play together was not tested. The `[NetZ]` and x87 differences are above.

Retail → Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md); *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0x10E98BC | 0x10E9894 | NetInputSync vtable | *code*: RTTI `.?AVNetInputSync@@` |
| 0x10E5F1C | 0x10E5FAC | `_DO_NetInputSync` | *code*: RTTI `.?AV_DO_NetInputSync@Quazal@@` |
| 0x10E6114 | 0x10E61A4 | NetClientInfo vtable | *code*: RTTI `.?AVNetClientInfo@@` |
| 0x7C372F | 0x7C3BDC–0x7C3CA9 | `[NetZ]` reads | *code*: the string pushes |
| 0x42CE22 | 0x42D6A9 | main loop | *code*: the function that calls 0x7C0FD1 / 0x7C0E2F (0x42D850 / 0x42D859) and holds 0x42D818 |
| 0x142DBA0 | 0x142EC60 | g_SyncSim | *map*; `mov eax,[0x142EC60]` in both functions below |
| 0x7C0B5F | 0x7C0FD1 | IsSyncSimRunning (`[+0x7C] == 3`) | *map* |
| 0x7C09BD | 0x7C0E2F | GetSyncStepDelta (`1.0 / [+0x90]`) | *code*: `divss xmm0,[eax+90h]` |
| 0x142DFD8 | 0x142F098 | SyncSim frame time | *code*: read in the main loop |
| 0x7C409F / 0x79D7E7 / 0x7A0433 / 0x550691 | 0x7C46E4 / 0x79DD2C / 0x7A0994 / 0x550DAF | its writers (teardown / level load ×2 / other) | *code*: the four `movss [0x142F098],xmm0` |
| 0x12653A0 / 0x1394F64 | 0x1266460 / 0x1396024 | frame-time ring / index | *code*: their only refs are in the main loop |
| 0x79F0D9 | 0x79F601 | engine Tick | *map* |
| 0xBC02E0 | 0xBC07D0 | the function with the 3 `rsqrtss` | *code*: 0xBC0947 / 0xBC097A / 0xBC09B2 |
| 0x7C5957 | 0x7C5E53 | station CPU class byte read (+0x434) | *code*: `mov dl,[eax+434h]` |
| 0x14A5EBC | 0x14A6DFC | `__use_sse2_mathfcns` | *map* (DesyncFix table) |
| 0xDBDA40 … 0xDC2C00 | 0xDBDAB0 … 0xDC2AE0 | the 23 CRT dispatchers | DesyncFix `crt_sites_ubi2015.h` (the CRT blocks moved +0x70 / −0x120) |
| 0xDD60F2 → 0xDC157F | 0xDD60E2 → 0xDC145F | sin large-argument back-jump | DesyncFix table |
| 0xDD62A4 → 0xDC16AF | 0xDD6294 → 0xDC158F | cos | DesyncFix table |
| 0xDD69DD → 0xDC1CEF | 0xDD69CD → 0xDC1BCF | tan | DesyncFix table |
| 0xDB7E62 | 0xDB7DD3 | unpatched `fsin` (see the correction above) | DesyncFix reports |
| 0xDC159D / 0xDC16CD / 0xDC1D0D | 0xDC147D / 0xDC15AD / 0xDC1BED | CRT x87 sin / cos / tan (`fnstsw` follows) | DesyncFix reports |
| 0xDC1BEF | 0xDC1ACF | branch-target fpatan | DesyncFix reports |
| — | 0xD6F478 | false fcos hit inside a call rel32 (Ubisoft only) | *code* |

D3DX: the Ubisoft exe imports 17 of the 19 replaced helpers plus `D3DXCpuOptimizations` from d3dx10_41 (IAT 0xF29B74–0xF29BB8). Lead3DEngine imports 6, including `D3DXMatrixTranspose` and `D3DXMatrixMultiplyTranspose`, which the exe lacks.
