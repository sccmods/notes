# Audio settings menu and 5.1 surround

Addresses are retail 1.04. Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end; see also [ubi2015-addresses.md](ubi2015-addresses.md) and [game-builds.md](game-builds.md).

## Symptom

In the main menu's Audio Settings, picking 5.1 Surround does not stick: leave the page, come back, and it shows 2.0 Stereo again. The in-game pause menu does not have this bug.

## Menu → engine path

- The Flash page sends `FlashMenu.sendCommand("SetAudioSetting", "INDEX=<row> VALUE=<v>")`. The rows are 0 = 5.1, 1 = Test 5.1, 2 = 2.0, 3 = Test 2.0, 4-6 = Music / SFX / Ambiance sliders, 7 = preset (`SetPreset` sends `INDEX=7 VALUE=n`), 8 = Reset.
- Exe Flash command handler `0xD8B1D9`. The `GetAudioSettings` branch is at 0xD8B91D, `SetAudioSetting` at 0xD8BB36.
  - INDEX 0 / 2: `Parse(args,"VALUE=",int&)` at call **0xD8BC42**, then `0x4D7C29(ecx=[x+0x47C], 0, 5, value, 0, 0)`.
  - INDEX 4-6: float Parse at **0xD8BC04**, then 0x4D7E69 (settings index+3 = 7..9).
  - INDEX 7: float Parse at **0xD8BBBD**, then 0x4D8085 (setting 6).
- `Parse` int `0x443E52` / float `0x443E1C` = `appStrfind` 0x4439C0 (case-insensitive) + `atoi` / `atof`. It returns 1 whenever the key exists, so `VALUE=NaN` parses as 0.
- Setting 5 in `0x4D7C29`: calls engine `+0x48` (UDareAudioSubsystem, vtable 0xF4A494) slot **+0x174** = 0x47099F, which runs Dare `SetSpeakerMode(on ? 2 : 1)` (0xB587B0 → 0xB78CA0; it stores mode 1/2 at `[0x148F6D0]+0x108`). It also sets the profile `+0x20` bit 0 (`m_bSound5dot1SurroundOn`).
  - Slot **+0x170** = 0x470992 returns `GetSpeakerMode() == 2`. GetAudioSettings sends this to the menu as `sound51On`.
- Audio init `0x47A176` calls `SetSpeakerMode(2)`. The profile apply `0x4D8136` then sets it from the profile bit. Profile defaults are read at 0x790D8B (ProfileDefaultsPC.ini `m_bSound5dot1SurroundOn=false`). ResetAudioSettings is 0xD85617.
- In the exe, only the getter reads the speaker-mode field (scan of 0xB50000-0xC10000). Output goes through XAudio2 / X3DAudio (`Dare::XAudio2VoiceManager`), so the real channel count probably follows the Windows device configuration. Not verified.

## The bug (menu.umd `flash\ingame\3d_mainmenu_1024.gfx`)

The AudioPage input handler is at AVM1 0x35265. After `handleInput`, if the selected index changed (arrow keys or mouse hover), it sends:

    SetAudioSetting "INDEX=" + newIndex + " VALUE=" + convertToEngineValue(Slider(menu.getChildAt(newIndex)).getValue())

It does no `InstanceOf Slider` check. On a radio row the cast is null and `convertToEngineValue(undefined) = (undefined/100-1)*96 = NaN`, so moving the highlight onto 5.1 or 2.0 sends `VALUE=NaN`. The engine reads that as 0, which means stereo. The pause menu (`3d_sp_pause.gfx`, in each map UMD) guards every slider send with `InstanceOf Slider`.

Tools: `scripts/surround-re/avm1.py <gfx> <out.asm>` is a minimal AVM1 disassembler (DoAction / DoInitAction / sprites). Extract the `.gfx` from `menu.umd` with an EPCK unpacker (format: [archive-loading.md](archive-loading.md)).

## ConvictionSurround

Redirects the three Parse calls (0xD8BC42 int, 0xD8BC04 / 0xD8BBBD float) to strict versions. These return 0 (the command is skipped) when the VALUE text does not start with a number. Each call target is checked first. Source: `mods/Surround/`. The log is `scripts\.log\ConvictionSurround.log`, and every accepted 5.1 on/off is logged.

## Ubisoft Connect 2015

Same command strings, INDEX rows and offsets. Retail → Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md); *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0xD8B1D9 | 0xD8AF14 | Flash command handler | *map* (weak there); it holds all the sites below |
| 0xD8B91D | 0xD8B658 | `GetAudioSettings` branch | *code*: `push "GetAudioSettings"` (0x11B0FCC) at 0xD8B65B |
| 0xD8BB36 | 0xD8B871 | `SetAudioSetting` branch | *code*: `push "SetAudioSetting"` (0x11B0F68) at 0xD8B874 |
| 0xD8BC42 | 0xD8B97D | int Parse call (INDEX 0 / 2) | *map* |
| 0x4D7C29 | 0x4D8028 (likely) | settings setter `(0, 5, value, 0, 0)` | *code*: function start at the settings delta, 16 callers in the settings code |
| 0xD8BC04 → 0x4D7E69 | 0xD8B93F → 0x4D8268 | float Parse (INDEX 4-6) → setting index+3 | *map* / *code*: the next call, 0xD8B969 |
| 0xD8BBBD → 0x4D8085 | 0xD8B8F8 → 0x4D8484 | float Parse (INDEX 7) → setting 6 | *map* / *code*: the next call, 0xD8B91C |
| 0x443E52 / 0x443E1C | 0x444715 / 0x4446DF | Parse int / float | *map* |
| 0x4439C0 | 0x444283 | appStrfind | *map* |
| 0xF4A494 | 0xF4A4D4 | UDareAudioSubsystem vtable | *map* |
| 0x47099F (+0x174) | 0x470F48 | SetSpeakerMode wrapper | *code*: the vtable slot; calls 0xB58BB0 |
| 0x470992 (+0x170) | 0x470F3B | GetSpeakerMode() == 2 | *code*: the vtable slot; calls 0xB58C00 |
| 0xB587B0 | 0xB58BB0 | Dare SetSpeakerMode | *code*; Dare delta +0x400, as SetBusVolume |
| 0xB78CA0 | not mapped | its callee | |
| 0x148F6D0 (+0x108) | 0x14907D0 (+0x108) | speaker-mode holder | *code*: `mov eax,[0x14907D0]` in 0xB58BB0 |
| 0x47A176 | 0x47A9BB | audio init's SetSpeakerMode(2) call | *code*: the other caller of 0xB58BB0 (in 0x47A67D) |
| 0x4D8136 | not mapped | profile apply | |
| 0x790D8B | 0x7910E7 | profile defaults read of `m_bSound5dot1SurroundOn` | *code*: the only push of that string (0x10B67C8) |
| 0xD85617 | 0xD85341 (likely) | ResetAudioSettings | *code*: the function that references `"ResetAudioSettings"` outside the handler |
