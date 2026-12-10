# Sound propagation (ConvictionPropagation)

Source: `mods/Propagation/`. Walls, air absorption with distance, speed-of-sound delay, on this PC's audio output only (never the sim). Audio path basics: [tinnitus.md](tinnitus.md) "Audio path".

Addresses are retail 1.04. Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end. On Ubisoft the X3DAudio import slots are swapped. See also [ubi2015-addresses.md](ubi2015-addresses.md) and [game-builds.md](game-builds.md).

## The game's own occlusion

- `[Init] EnableOcclusion=True` in Conviction.ini (read at 0x47B657, GConfig "Init"). It is zone based: FNames `zoneVis` 0x10D7348, `zoneOcclusionSound` 0x10D7350, `OcclusionMaster` 0x10D7338, set up in 0x7E4A65. A sound in another zone is muffled, one in the same zone is not, whatever the walls between.
- `USoundOcclusionManager` (class reg 0x7B71D4, size 0x20C, vtable 0x10C18F4). Not followed yet.

## Dare sound instance (ecx in 0xBB5A20 / 0xBB6780 / 0xBB68A0)

| Offset | |
|---|---|
| +0x194 | mode (9 = positioned through the panner switch 0xB817A0) |
| +0x384 | positioned (set in 0xBB58A0 from emitter kind +0x16C +0x24) |
| +0x394 | position (vec3), refreshed in 0xBB5A20 from the emitter object (0xB9F210 / 0xB78820) or +0x50 |
| +0x3A0 | orientation copy of +0x5C |
| +0x3B0 | 0x1A dwords copied from +0x6C (bus sends, read by 0xBB65E0) |
| +0x414 | 0..1, gain x (1 - it) in 0xBB4FA0 unless +0x378 / +0x380 |
| +0x418 | linear gain of dB (+0x40 + +0x48), 0xBB5D25 |
| +0x154 | last gain written to the panner |

- **0xBB6780** `bool __thiscall(sound, float* gain)`: gain = +0x418 x +0x338 x bus mix (0xBB65E0) x (1 - +0x414) (0xBB4FA0) x +0x198 x fade dB (0xB6D840 / +0x1A8). Clamped 0..1, kept at +0x154, returns changed. No distance term here.
- 0xB809B0: dB -> linear (-96 = 0). 0xB80E20 `panner.SetGain` (+0x18, clamped).
- **0xBB68A0**: per-sound update; for mode 9 calls 0xB80E20(gain) then 0xB817A0(panner, sound+0x394).
- 0xB817A0 panner switch -> 0xB816A0 -> **X3DAudioCalculate** (IAT 0xF29B18, only call 0xB8173E, cdecl, flags 1 = matrix only, z negated, emitter at panner+0x5C, listener at <device>+0x1DC, DSP at panner+0xC0). The matrix goes to panner +0x1C..+0x58.
- X3DAudioInitialize at 0xB82613: mask 0x3F, speed of sound [0x100AF58]. Mastering voice created at 0xB825D5: 6 ch, 48000.

## Dare voice <- panner

- Interface vtable **0x115B320**, slot 0xC = **0xBA6420** `void __thiscall(voice, panner)`, ret 4: builds the output matrix from the panner's gains (0xB80910) per channel layout (+0xC4), sends it with 0xBA6330 (`SetOutputMatrix(voice+0xC, master [device+0x1B4], ...)`), then `SetVolume(panner gain 0xB80900)`. IXAudio2SourceVoice at **this+0xC** (0xBA65FA, 0xBA660D).
- CreateSourceVoice: only call 0xBA670D, flags 0 (no USEFILTER), sends null, callback [voice]+0x20.

## ConvictionPropagation

- Hooks: X3DAudioCalculate import (scales the matrix by the wall loss), vtable 0x115B32C (voice low-pass), UGameEngine::Tick vtable (traces), CoCreateInstance import -> engine CreateSourceVoice (adds USEFILTER 0x8), source voice Start / Stop / DestroyVoice (held starts). Every hook chains what was there.
- Sounds keyed by panner (emitter - 0x5C); voice from the panner hook. A voice playing a sound with no position gets its filter opened again (Dare reuses voices).
- Mapping X3D -> UE: samples of (pawn + 50 up, listener) every 60 units walked; after 8 m, per UE X / Y the X3D axis with the highest |correlation| of moves (>= 0.85), scale = mean slope, Z the remaining axis (sign measured after 2 m of climbing, else flips handedness: Dare negates z for X3D, listener 0xB81A60-0xB81AD8 front / top / position, emitter 0xB81708), origin 0 when the mean pawn - listener offset is under 4 m. Logged as `Coordinates: ...`. A listener that doesn't move: relative positions, effects off.
- Walls: `ULevel::SingleLineCheck` 0x7D7553 (pawn +0x134 XLevel, flags 0x8400004 as 0x5438AA / 0x75B967, tag 0x1001DC0, extent 0x1408050), pawn head -> source pulled back min(50, 10 %); rays at z 0 / +35 / -35, one per 150 ms per sound, 24 per tick; wall amount = share blocked, glide 0.12 s. Not traced: under 1.5 m from the listener or the pawn's ear, over 150 m.
- v1 kept handedness for Z: heights mirrored around the calibration height, so sounds elsewhere traced into floors / ceilings (guards muffled, camera-attached sounds varying with the camera).
- Model: gain 10^(-Walls x amount / 20); cutoff min(20 kHz x (450 / 20 k)^(Muffle x amount), max(20 kHz x exp(-d x Air / 60 m), 2.5 kHz)); delay d / 343 s when >= 15 ms (max 0.6 s), only when the panner reached the voice within 100 ms before Start.

## To check in game

- The `Coordinates:` line (or the relative-positions line) and that it appears after a few metres.
- Walls: doors and glass (movers / Havok objects may not be in flags 0x8400004).
- `Start held` lines: whether the panner reaches the voice before Start (if never, no delay).
- `SetFilterParameters failed`: a voice made outside the CreateSourceVoice hook.
- CPU: 24 traces per tick.

## Ubisoft Connect 2015

**The X3DAudio imports swapped places.** On Ubisoft, IAT **0xF29B18 is X3DAudioInitialize** and **X3DAudioCalculate is 0xF29B1C**. A hook that writes the retail slot 0xF29B18 would replace X3DAudioInitialize. Find the slot by import name, or use the build's value. The other hooked imports moved as well (CoCreateInstance 0xF29C0C → 0xF29C10). The Dare code, struct offsets, channel layout (6 ch, 48000) and X3D flags are the same. The Dare library moved by a constant amount per object file: +0xAF0 for the panner code (+0x9A0 for X3D init), +0x470 for the voice, +0x440 for the sound instance.

Retail → Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md); *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0x47B657 | 0x47BB60 | `EnableOcclusion` read | *code*: `push "EnableOcclusion"` (0xF4BA6C) to GConfig |
| 0x10D7348 / 0x10D7350 / 0x10D7338 | 0x10D73BC / 0x10D73C4 / 0x10D73AC | `zoneVis` / `zoneOcclusionSound` / `OcclusionMaster` names | *code*: string contents |
| 0x7E4A65 | 0x7E510E | where they become FNames | *code*: the function that pushes the three strings to the FName ctor 0x4596CE |
| 0x7B71D4 | 0x7B76E3 | USoundOcclusionManager class reg | *code*: pushes the class name and size 0x20C |
| 0x10C18F4 | 0x10C194C | USoundOcclusionManager vtable | *code*: RTTI |
| 0xBB5A20 | 0xBB5E60 | sound-instance refresh | *code*: function start at the instance delta (+0x440) |
| 0xBB58A0 | 0xBB5CE0 (likely) | sets +0x384 | *code*: function start at the same delta |
| 0xBB5D25 | 0xBB6165 | +0x418 = linear gain | *code*: `fstp [ebx+418h]` |
| 0xBB6780 | 0xBB6BC0 | gain (returns changed) | *code*: calls 0xBB6A20, 0xBB53E0, 0xB6DFF0, 0xB814A0 in that order |
| 0xBB65E0 / 0xBB4FA0 | 0xBB6A20 / 0xBB53E0 | bus mix / (1 − +0x414) | *code*: called from 0xBB6BC0; 0xBB53E0 tests +0x378 |
| 0xB6D840 | 0xB6DFF0 (likely) | fade dB | *code*: the call from 0xBB6BC0 in that position |
| 0xBB68A0 | 0xBB6CE0 | per-sound update | *code*: calls SetGain 0xB81910, then the panner switch 0xB82290 |
| 0xB9F210 / 0xB78820 | not mapped | emitter object getters | |
| 0xB809B0 | 0xB814A0 | dB → linear | *code*: function start, called from 0xBB6BC0 |
| 0xB80E20 | 0xB81910 | panner.SetGain (clamped) | *code*: `fldz / fcom` clamp; called from 0xBB6CE0 |
| 0xB817A0 | 0xB82290 | panner switch | *code*: calls 0xB82190; called from 0xBB6CE0 |
| 0xB816A0 | 0xB82190 | X3D panner | *code*: its X3DAudioCalculate call is at +0x9E, as in retail |
| 0xB8172B / 0xB8173E | 0xB8221B / 0xB8222E | emitter = panner+0x5C / the only X3DAudioCalculate call | *map* |
| 0xF29B18 | 0xF29B1C | X3DAudioCalculate IAT | *map* (import name) |
| 0xB82613 | 0xB82FB3 | X3DAudioInitialize call (mask 0x3F) | *code*: `push 3Fh / call [0xF29B18]` |
| 0x100AF58 | 0x100AFB8 | speed of sound | *code*: the `fld` before that call |
| 0xB825D5 | 0xB82F75 | mastering voice create (6, 48000) | *code*: `push 0BB80h / push 6 … call edx` |
| 0xB81A60–0xB81AD8 | 0xB82550–0xB825C8 | listener front / top / position | *code*: same delta as the panner (+0xAF0) |
| 0xB81708 | 0xB821F8 | emitter z negate | *code*: `fchs / fstp [esi+80h]` |
| 0x115B320 (slot 0xC) | 0x115B2E8 (slot 0xC) | Dare voice interface vtable | *map* |
| 0x115B32C | 0x115B2F4 | the slot Propagation hooks (vtable + 0xC) | *map* (vtable + 0xC) |
| 0xBA6420 | 0xBA6890 | apply panner | *map* |
| 0xB80910 | 0xB81400 | panner gain per channel | *code*: called 11+ times from 0xBA6890 |
| 0xB80900 | not mapped | panner gain getter | |
| 0xBA6330 | 0xBA67A0 | SetOutputMatrix wrapper | *map* |
| 0xBA65FA / 0xBA660D | 0xBA6A6A / 0xBA6A7D | voice at this+0xC | *code*: voice-file delta (+0x470) |
| 0xBA670D | 0xBA6B7D | the only CreateSourceVoice call (`call ecx`) | *code*: same delta |
| 0x7D7553 | 0x7D794A | ULevel::SingleLineCheck | *map* |
| 0x5438AA / 0x75B967 | 0x544088 / 0x75BCC1 | the game's own traces with flags 0x8400004 | *code*: both are `call 0x7D794A` at their functions' delta |
| 0x1001DC0 / 0x1408050 | 0x1001DF8 / 0x1409110 | trace tag `"GameNoInfo"` / zero extent | *map* |
