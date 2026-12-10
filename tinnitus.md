# Tinnitus (ConvictionTinnitus)

Gunfire builds up ear ringing and muffles the game's sound. Source: `mods/Tinnitus/`. Audio output only; the simulation is only read.

Addresses are retail 1.04. Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end; see also [ubi2015-addresses.md](ubi2015-addresses.md) and [game-builds.md](game-builds.md).

## The game's own ringing

- DareStudio.uax names one ear-ringing event pair, `Play_sfx_S3_EarShred` 0x7B0514 / `Stop_Play_sfx_S3_EarShred` 0x7B0515. No shipped bank (`data\Sounds\PC\HDD\Packages\**`, raw search for the id) holds either id, so the event plays nothing: it was cut.
- A tonality scan of every decoded clip (vgmstream, 2-12 kHz peak / median and peak stability per 4096-sample frame) found only alarms, hums, light strips, phones and the Third Echelon ring tone; no ringing.
- Visual effects with no sound: disorientation `0x518009` (pawn +0x774 bit 0, duration +0x778, post preset 0xB "GP_Disoriented", tick 0x5180D3; native `ApplyDisorientationEffect` = `UEPLSEQJobPlayerApplyDisorientation`), flashbang stun on players `0x517D8C` (+0x758, preset 0xC "GP_Stunt") and flash `0x517F50` (+0x764, preset 0x11 "GP_Stunt_Flash"), both from the flashbang explosion 0x5495D8.

## Hearing shots

- Gunfire: weapon MakeNoise call **0x5409FA** `call [edx+0x314]` inside the trace handler 0x540808. Args: radius (weapon +0x848), event (0x35 silenced, weapon +0x7F1, 0xDD, 0x33), location*, instigator, source. It runs once per shot (not per pellet) and is skipped when the owner has +0x68 & 0x14000 or the instigator +0x64 & 0x80000. See [sound-masking.md](sound-masking.md).
- The instigator +0x68 & 0x14000 test (0x54098C, guards) comes before IsSilenced (0x540997), so every guard shot is 0x33, silencer or not. The mod asks the source weapon: IsSilenced **0x53ED04** (see [loud-takedowns.md](loud-takedowns.md)).
- Explosions: MakeNoise call **0x51DDF0** `call [eax+0x314]` in 0x51DD96, event 0x31 (0x32 = shatter), radius constant 1500 at 0x1007ADC.
- Both sites become `call thunk; nop`. The thunk reads the arguments and jumps on to `[reg+0x314]` (or to another mod's E8 target found at the site).
- Listener: local controller (UGameEngine vf+0x128 = 0x796F8A) +0x388 pawn, +0x94 location, read in the chained UGameEngine::Tick (vf+0x5C).
- Game time: AIManager +0x130 LevelInfo +0x688 TimeSeconds. Game time frozen for 250 ms (pause, menus), the game window not in front, or no engine tick for 150 ms (loading, minimised; a watchdog thread sets the voices) mutes the ringing and lifts the filter; a new LevelInfo clears the ears.

## Audio path

- XAudio2 **2.4**: the exe calls `CoCreateInstance(CLSID {03219e78-5bc3-44d1-b92e-f63d89cc6526}, IID_IXAudio2)` at 0xBA8ED0 through the import at **0xF29C0C**, then Initialize (vf+0x14). Dare's voice code is `Dare::XAudio2VoiceManager`; X3DAudio 1.6 for 3D.
- 2.4 uses the 2.4-2.7 layout (send descriptors, output filters), checked against XAudio2_4.dll by `mods/Tinnitus/tests/xa24.cpp`:
  - IXAudio2: 2 Release, 5 Initialize, 8 CreateSourceVoice, 9 CreateSubmixVoice, 10 CreateMasteringVoice (channels, rate, flags, device index, effects).
  - IXAudio2Voice: 0 GetVoiceDetails, 1 SetOutputVoices, 8/9 Set/GetFilterParameters, 10/11 Set/GetOutputFilterParameters, 12/13 Set/GetVolume, 16/17 Set/GetOutputMatrix, 18 DestroyVoice. Source voice: 19 Start, 21 SubmitSourceBuffer, 25 GetState.
  - Filter and volume changes apply on the next audio pass (Get returns the old value until then).
- The mod patches the engine vtable (shared by every 2.4 engine in the process) and the source / submix voice vtables:
  - After CreateMasteringVoice: a submix "world" (master's channels and rate, XAUDIO2_VOICE_USEFILTER, stage 0xFFFFFFF0) sending to the master, and a looping ringing source voice sending to the master.
  - Create*Voice, SetOutputVoices, Set/GetOutputFilterParameters and Set/GetOutputMatrix of every other voice: the mastering voice (or the default null send list) becomes "world".
  - Master DestroyVoice destroys ours first; engine Release to 0 forgets them.
  - Originals are kept per vtable (engine, mastering voice, voices; up to 8 each). A new engine or voice is hooked again when its vtable is new, or when a known one holds the DLL's own functions again (XAudio2 reloaded at the same address).
- Not followed: the engine's own DSP effect classes (`CLowPassEffect`, `UELowPassFilter` and the other `UE*Filter` script objects, `ESoundUserEffect`, `AmbianceFilterPreset`).

## Model

- Each shot within reach (gunfire: max(1.5 x radius, 40 m), silenced (event 0x35 or IsSilenced(source)): max(radius, 15 m), explosions: max(2 x radius, 60 m)) adds dose = 0.035 x Sensitivity x weight / (1 + Distance x metres / 10); level = 1 - (1 - level)(1 - dose). Weight: 1, Silenced %, Explosions x.
- 0.75 s after the last shot the level falls linearly, full to zero in Fade s. Heard level follows it with a 0.12 s lag.
- Ringing volume 0.30 x Ringing% x h^1.5. World volume 1 - 0.5 x Muffle% x h; low-pass cutoff 20 kHz x (350 / 20000)^(Muffle% x h^0.8), 1/Q 1.
- Ringing: a 2 s loop of the Pitch tone (whole cycles), a second tone 2.5 Hz above it at 0.22 and the octave at 0.05; or `ConvictionTinnitus.wav` (16-bit PCM).

## To check in game

- The log shows `XAudio2 engine ... hooked`, `Mastering voice ...: filter voice ..., ringing voice ...`, and `Shot 0x.. n m away` lines when firing.
- Whether every game voice reaches "world" (sounds that stay crisp at full ringing were created with sends to a voice other than the master, or before the master).
- The gunfire radius values (log `radius`), and whether frag grenades come through 0x51DDF0.
- Whether the pause menu (time frozen) and cutscenes behave.

## Ubisoft Connect 2015

Same audio path (XAudio2 2.4 through CoCreateInstance, Dare, X3DAudio 1.6), struct offsets and event ids. `Play_sfx_S3_EarShred` 0x7B0514 / `Stop_…` 0x7B0515 are sound ids, not exe addresses. Note the swapped X3DAudio import slots ([sound-propagation.md](sound-propagation.md)). Retail → Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md); *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0x518009 | 0x5186D6 | disorientation (+0x774 / +0x778) | *code*: function start at the local delta (+0x6CD) |
| 0x5180D3 | 0x5187A0 | its tick | *code*: function start, same delta |
| 0x517D8C / 0x517F50 | 0x518459 / 0x51861D | flashbang stun (+0x758) / flash (+0x764) | *code*: same delta, the offsets appear there |
| 0x5495D8 | 0x549DEA | flashbang explosion | *code*: function start at the delta of the flashbang sends (+0x812) |
| 0x5409FA | 0x541109 | gunfire MakeNoise call | *map* |
| 0x540808 | not mapped | trace handler (holds 0x541109) | |
| 0x54098C / 0x540997 | 0x54109B / 0x5410A6 | guard-flag test / IsSilenced call | *code*: `test [eax+68h],14000h` / `call 0x53F433` |
| 0x53ED04 | 0x53F433 | IsSilenced | *map* |
| 0x51DDF0 | 0x51E4BD | explosion MakeNoise call | *map* |
| 0x51DD96 | not mapped | its function | 0x51E4BD lies in 0x51E43D (a call target), whose offset doesn't match the retail start |
| 0x1007ADC | 0x1007B14 | radius 1500 | *map* |
| 0x796F8A | 0x797210 | local controller (UGameEngine vf+0x128) | *map* |
| 0xBA8ED0 | 0xBA9280 | XAudio2 create | *code*: pushes CLSID {03219e78-5bc3-44d1-b92e-f63d89cc6526}, `call [0xF29C10]` at 0xBA9296 |
| 0xF29C0C | 0xF29C10 | CoCreateInstance import | *map* (import name) |
