# Conviction_game.exe — addresses and structures

Image base 0x400000, no ASLR. CE-style `Conviction_game.exe+X` = `0x400000 + X`.

Addresses on this page are **retail 1.04**. The Ubisoft Connect 2015 build has other addresses: see
[Ubisoft Connect 2015](#ubisoft-connect-2015) below, [ubi2015-addresses.md](ubi2015-addresses.md) (every
address the mods use, both builds, how each was verified) and [game-builds.md](game-builds.md).

## Global objects and getters

| What | Address | Signature / notes |
|---|---|---|
| `GetGameInfo()` | `sub_592735` (cdecl, returns GameInfo* or null) | Call site AOB: `E8 ?? ?? ?? ?? 85 C0 74 0C 8B 10 8B C8 FF 92 04 01 00 00` (resolve the E8 rel32) |
| GameInfo difficulty | `[GameInfo+0x68C]` (byte/int) | 0 Rookie, 1 Normal, 2 Realistic (loc keys ROOKIE / NORMAL / REALISTIC; RPC icons MISC_LEVEL1–3) |
| `g_pSession` | `[0x0142DFB8]` | Found via `8B 0D B8 DF 42 01` at 0x7C5C25 (inside sub_7C5C22, which builds the travel URL) |
| `Session::GetInt(idx)` | `0x845154` (thiscall, ecx = session) | AOB `8B 41 28 85 C0 74 18 8B 40 5C 8B 4C 24 04`. Index 0 = map, 3 = EGameMode, 8 = difficulty |
| `GetPlayerInfo(primary)` | `sub_D79BD1` (ecx unused, one stack arg) | AOB `56 57 E8 ?? ?? ?? ?? 8B F0 8B 06 8B CE FF 90 F0 01 00 00` |
| PlayerInfo character | `[PlayerInfo+0x101]` byte | 0 = Archer (US), 1 = Kestrel (RU). Confirmed by 0x4F14EA `8A 81 01 01 00 00 33 D2 3A C2` |
| PlayerInfo class names | FStrings from `+0x30`, stride 0x14 | e.g. "FaceFx_Archer.Archer" |
| `l3d::GetOptions` import | IAT `0xF2959C` | Used by the console handler; see [lead3d-renderer.md](lead3d-renderer.md) |
| GConfig | `[0x13A0FE0]` | |
| Video options global | `0x127CC30`, 0x54 bytes | CullDistance at `+0x44`; copied into `Options+0x21C` at 0x78D83A |
| `m_byLastSelectedDifficulty` | referenced at 0x790D4E | Per-profile struct 0x148 bytes, difficulty at +0x140 |
| GetEngine | `sub_792C63` | |

Travel URL format: `open %s?#%u?GameMode=%s` (built by sub_7C5C22).

More globals (resolved against the installed exe):

| What | Address |
|---|---|
| GFileManager | `0x1265EE4` (vtbl+0x10 = CreateFileReader) |
| GError | `0x1265EDC` |
| GFileManagerWindows | `0x1394F30` |
| padsFound (number of gamepads) | `0x1430E4C`; padXInput[] at `0x1430E34` |
| D3DPRESENT_PARAMETERS store | `0x141DB68` |
| Engine vtbl+0x1F0 | GetProfileManager (called by GetPlayerInfo) |

### EGameMode (Session index 3)

| Value | Mode |
|---|---|
| 0 | SinglePlayer (story) |
| 1 | Hunter |
| 2 | CoopStory |
| 3 | LastStand |
| 4 | FaceOff |
| 5 | PureStealth ("Infiltration") |

### Other

- Game window class: `ConvictionUnrealWWindowsViewportWindow`
- Map detection without memory reads: hook `CreateFileA/W` in the exe's IAT and watch for `UMDS\<map>.umd` (used by ConvictionRPC, see `mods/RPC/src/ConvictionRPC.cpp`)
- Character models: `CHARM-COOP-scUSA.coop_AmericanSplinter`, `CHARM-COOP-scRU.coop_RussianSplinter`

## Console command handler (`l3d-*`)

The handler is at **0x78C675**; it sets `esi = l3d::GetOptions()`. Each command toggles (xor 1) a byte or parses a value into an Options field. Full table: [lead3d-renderer.md](lead3d-renderer.md#l3doptions-field-table).

- `l3d-toggle-ao` calls `0x787601` with argument 2
- `l3d-stream-stats` string at 0x10B6254
- The capture-images function at **0x78A6CF** sets Options +0x105, +0x106 (name), +0x40, +0xD5=1, +0xD8=1, +0x117=0, +0x2E=0, +0xD0=0, +0x120=0, so it renders full LOD with no distance fade.

## Debug key bindings (via `convictioninputsretail.ini` in the UMD)

These console commands work when bound (an input-INI edit; see [current-ini-edits.md](current-ini-edits.md)): `l3d-post`, `Invisible`, `Invincibility`, `LOADINITIALCHECKPOINT`, `ToggleFreeFixCam`, `FIXCAM`, `CycleTestCameras`, and any `l3d-*` / `vidopt-*` command.

## Cheat-table offsets

See [cheats.md](cheats.md#cheat-engine-tables) for health (`[[pawn+0x668]+0x50]`), ammo (`+0x82C`), recoil (`+0xCA0`), AI detection branches and the challenge struct.

## Ubisoft Connect 2015

`Conviction_game.exe` TimeDateStamp 0x55DC9376 ([game-builds.md](game-builds.md)). Same code, other
addresses; struct offsets and vtable slot offsets unchanged. Every address any mod uses, with both builds
and how it was checked: [ubi2015-addresses.md](ubi2015-addresses.md) / [ubi2015-addresses.tsv](ubi2015-addresses.tsv)
(regenerate with `py -I scripts\port\addrmap.py`). The tables below are taken from it; `verified` is its
rating (`weak` = only "it is a function start" could be checked, see that file).

### This page's addresses

| What | retail | Ubisoft 2015 | How |
|---|---|---|---|
| `GetGameInfo()` (GetLevelInfo) | 0x592735 | **0x592CA9** | unique bytes; a look-alike at 0x7FBDD5 (reported) |
| `g_pSession` | 0x142DFB8 | **0x142F078** | read from the matched travel-URL bytes |
| `Session::GetInt(idx)` | 0x845154 | **0x845338** | unique bytes; 0x84535C is a look-alike with another return type (reported) |
| `GetPlayerInfo(primary)` | 0xD79BD1 | **0xD79886** | unique bytes |
| PlayerInfo character read | 0x4F14EA | **0x4F18DF** | unique bytes |
| `l3d::GetOptions` import | IAT 0xF2959C | **IAT 0xF2959C** | same slot, import name `?GetOptions@l3d@@YAPAUOptions@1@XZ` |
| GConfig / second config cache | 0x13A0FE0 / 0x13A0FE4 | **0x13A20A0 / 0x13A20A4** | stored at 0x44333E / 0x443378 and 0x445E0C / 0x445E36 |
| GetEngine | 0x792C63 | **0x792ECC** | unique bytes; globals 0x13A3238 / 0x13A342C |
| UGameEngine::Tick | 0x79F0D9 | **0x79F601** | unique bytes |
| GFileManager (vf+0x10 CreateFileReader) | 0x1265EE4 | **0x1266F84** | operand in matched bytes |
| GError | 0x1265EDC | **0x1266F7C** | pushed as CreateFileReader's FOutputDevice* |
| GFileManagerWindows* | 0x1394F30 | **0x1395FF0** | static init 0xEB6CCB → object 0x1396010, vtable 0xF3D60C (RTTI FFileManagerWindows) |
| padsFound / padXInput[] | 0x1430E4C / 0x1430E34 | **0x1431F14 / 0x1431EFC** | operands of the pad code |
| D3DPRESENT_PARAMETERS | 0x141DB40, store 0x141DB68 | **0x141EC00**, store **0x141EC28** | `memset(0x141EC00, 0, 0x38)` at 0x46F155; store in the matched present bytes |
| Video options global | 0x127CC30 | not mapped | no mod uses it |
| Travel URL builder | sub_7C5C22 | not mapped | its format string is 0x10D3194, referenced at 0x7C614D |
| Console command handler | 0x78C675 | not mapped | `l3d-stream-stats` string 0x10B62AC is referenced at 0x78C94D, `l3d-toggle-ao` 0x10B5FCC at 0x78CFC5 |
| Capture-images function | 0x78A6CF | not mapped | no mod uses it |

### Ubisoft-only code

| What | Ubisoft 2015 | Notes |
|---|---|---|
| SystemValidation popup | 0x443472 | `jne` around `RunValidation` (0x412D72: User.ini `[SystemValidation] RunValidation`) → 0x413613 (`systemdetection.dll` `GetHardwareInstance`); System's `kPopup` |
| SaveCheckpoint | 0x79BD97 | other prologue than retail: when its first argument (save id) != 0 it sets byte **0x142A774** (0x79BDA3) before the retail body; that byte is reported to be read only by Ubisoft Connect client code (not checked) |
| FastLoad XMem | XMemDecompress **0xD7051D** (retail 0xD7086D, one caller 0x4576E9); XMemCreateDecompressionContext 0xD705E0 (reported; a function start there, no mod uses it) | |

### Vtables (RTTI class; slot offsets unchanged)

| class | retail | Ubisoft | delta | used by |
|---|---|---|---|---|
| ?$TConfigCacheIni@D | 0xF40534 | 0xF40574 | +0x40 | INI, MaxQuality, Sights, SmartAI |
| ABasicWeapon | 0xFAD7FC | 0xFAD834 | +0x38 | BenchUpgrades, Magazines |
| AEAICitizenPawn | 0xFFE284 | 0xFFE2BC | +0x38 | NonLethal, Ragdoll |
| AEAIConversationPoint | 0x104F10C | 0x104F174 | +0x68 | Chatter |
| AEAIManager | 0x1000B14 | 0x1000B4C | +0x38 | SmartAI |
| AEAIPatrolConversationPoint | 0x104F5FC | 0x104F664 | +0x68 | Chatter |
| AEAIPawn | 0xFFDB2C | 0xFFDB64 | +0x38 | NonLethal, Ragdoll |
| AEAccessNode | 0x10DD6E4 | 0x10DD77C | +0x98 | LevelFix |
| AECoopFaceoffSpawner | 0x104DD2C | 0x104DD94 | +0x68 | DeniableOpsNPCs, MoreGuards |
| AECoopGateBBLVolume | 0xFF65D4 | 0xFF660C | +0x38 | Checkpoints |
| AECoopHunterSpawner | 0x104E224 | 0x104E28C | +0x68 | DeniableOpsNPCs, MoreGuards |
| AECoopLastStandSpawner | 0x1064574 | 0x10645DC | +0x68 | DeniableOpsNPCs |
| AECoopMultiBBHunterSpawner | 0x104E71C | 0x104E784 | +0x68 | DeniableOpsNPCs, MoreGuards, NoKill |
| AECoopRussianSpySpawner | 0x104EC14 | 0x104EC7C | +0x68 | DeniableOpsNPCs, MoreGuards |
| AECoopSpawner | 0x104D834 | 0x104D89C | +0x68 | DeniableOpsNPCs, MoreGuards |
| AECoopStoryMatchManager | 0xFF22F4 | 0xFF232C | +0x38 | Checkpoints, LoudTakedowns |
| AEFaceOffMatchManager | 0xFF2884 | 0xFF28BC | +0x38 | Checkpoints, LoudTakedowns |
| AEGameplayObjectLight | 0xF7E944 | 0xF7E97C | +0x38 | Taser |
| AEHunterMatchManager | 0xFF2E74 | 0xFF2EAC | +0x38 | Checkpoints, LoudTakedowns, NoDebrief, NoKill |
| AELastStandMatchManager | 0xFF39B4 | 0xFF39EC | +0x38 | Checkpoints, LoudTakedowns |
| AEMatchManager | 0xFF1D64 | 0xFF1D9C | +0x38 | Checkpoints, LoudTakedowns |
| AEMovingPoint | 0x104FAF4 | 0x104FB5C | +0x68 | Chatter |
| AEPlayerPawn | 0xFFF134 | 0xFFF16C | +0x38 | Taser, Whistle |
| AEPureStealthMatchManager | 0xFF3414 | 0xFF344C | +0x38 | Checkpoints, LoudTakedowns, NoDebrief, NoKill |
| AESaveTriggerVolume | 0xFF99BC | 0xFF99F4 | +0x38 | Checkpoints |
| AEchelonLevelInfo | 0x1000FB4 | 0x1000FEC | +0x38 | LevelFix, LoudTakedowns, MediaMix, SmartAI |
| AGI_LightFixture_Standard | 0xF7F004 | 0xF7F03C | +0x38 | Taser |
| CFlashMenuPreGameManager | 0x11ACE64 | 0x11AD08C | +0x228 | Splitscreen, System |
| CSCAnimModel | 0x10DAB54 | 0x10DABF4 | +0xA0 | Ragdoll, Stairs |
| FFileManagerArc | 0xF4009C | 0xF400DC | +0x40 | Loose |
| FFileManagerLinear | 0xF4020C | 0xF4024C | +0x40 | Loose |
| FFileManagerWindows | 0xF3D5AC | 0xF3D60C | +0x60 | Loose |
| FWinProfileManager | 0xF3BD9C | 0xF3BDBC | +0x20 | Splitscreen |
| FlashHudHunter | 0x11B70E4 | 0x11B730C | +0x228 | NoDebrief, NoKill |
| FlashMPHud | 0x11B42D4 | 0x11B44FC | +0x228 | Splitscreen |
| SEQSequence | 0x11475CC | 0x114759C | -0x30 | NoMarkExecute |
| UAutoPickUpState | 0x10A9164 | 0x10A91BC | +0x58 | BenchUpgrades |
| UD3DRenderDevice | 0xF4979C | 0xF497EC | +0x50 | Windowed |
| UDareAudioSubsystem | 0xF4A494 | 0xF4A4D4 | +0x40 | MediaMix |
| UEAIBarkManager | 0x1063F54 | 0x1063FBC | +0x68 | DeniableOpsNPCs, NoDebrief, NonLethal, RadioGhost |
| UEPLMarkManager | 0x10A9A9C | 0x10A9AF4 | +0x58 | Cheats, NoMarkExecute |
| UESEQJobDisplayTutorial | 0xF626C4 | 0xF626FC | +0x38 | NoDebrief |
| UESEQJobDisplayTutorialWithDuration | 0xF62754 | 0xF6278C | +0x38 | NoDebrief |
| UEUndercoverPerception | 0x1050B04 | 0x1050B6C | +0x68 | LoudTakedowns, MediaMix, SmartAI, Whistle |
| UEWarriorPerception | 0x105094C | 0x10509B4 | +0x68 | LoudTakedowns, MediaMix, SmartAI, Whistle |
| UGameEngine | 0x10B7FEC | 0x10B8044 | +0x58 | Chatter, Cheats, Checkpoints, MediaMix, Propagation, ShadowGlow, Sync, Taser, Tinnitus, Whistle, Windowed |
| UPickUpState | 0x10A951C | 0x10A9574 | +0x58 | BenchUpgrades |
| UPlayerActionSelector | 0x10A90D4 | 0x10A912C | +0x58 | NonLethal |
| UUseWeaponStashState | 0x10A8214 | 0x10A826C | +0x58 | BenchUpgrades |
| UWindowsClient | 0x10EA814 | 0x10EA7EC | -0x28 | Input |
| UWindowsViewport | 0x10EAB3C | 0x10EAB14 | -0x28 | Input, Splitscreen, Windowed |
| (no RTTI) VT_DareVoice | 0x115B320 | 0x115B2E8 | -0x38 | Propagation |
| (no RTTI) VT_LinReader | 0xF3D7AC | 0xF3D804 | +0x58 | Loose |

### Globals

| name (mod) | retail | Ubisoft | delta | used by | verified |
|---|---|---|---|---|---|
| G_Warn | 0x1265ED8 | 0x1266F78 | +0x10A0 | Splitscreen | strong |
| VA_GError | 0x1265EDC | 0x1266F7C | +0x10A0 | Loose | strong |
| G_FileManager | 0x1265EE4 | 0x1266F84 | +0x10A0 | NonLethal | strong |
| G_FrameNumber | 0x1266038 | 0x12670D8 | +0x10A0 | Smooth | strong |
| G_HavokGravityZ | 0x1282360 | 0x1283400 | +0x10A0 | Ragdoll | strong |
| mov operand at 0x79776C (FN_RequestLoadLast, Reque | 0x134827C | 0x134931C | +0x10A0 | Checkpoints | strong |
| operand in HEX_BootCall, push operand at 0x411F37  | 0x1383D90 | 0x1384E10 | +0x1080 | Widescreen | strong |
| VA_GFMW | 0x1394F30 | 0x1395FF0 | +0x10C0 | Loose | strong |
| VA_GConfig, kRetail/kUbi.gconfig | 0x13A0FE0 | 0x13A20A0 | +0x10C0 | INI, MaxQuality, Sights, SmartAI | strong |
| VA_GConfig2, kRetail/kUbi.gconfig2 | 0x13A0FE4 | 0x13A20A4 | +0x10C0 | INI, MaxQuality, Sights, SmartAI | strong |
| cmp operand at 0x792ECC (FN_GetEngine, GetEngine,  | 0x13A2178 | 0x13A3238 | +0x10C0 | Bloom, Checkpoints, DeniableOpsNPCs, LevelFix, MoreGuards, NonLethal, Whistle | strong |
| Stub_PadGate/Stub_PadGateUbi operand, operand in H | 0x13A217C | 0x13A323C | +0x10C0 | Splitscreen, Widescreen | strong |
| cmp operand at 0x555CBA (AEPawn::Kill, FN_PawnKill | 0x13A21FC | 0x13A32B8 | +0x10BC | NoKill | strong |
| VA_LinLoad | 0x13A2348 | 0x13A3404 | +0x10BC | DeniableOpsNPCs, Loose | strong |
| VA_LinSave | 0x13A234C | 0x13A3408 | +0x10BC | Loose | strong |
| VA_LinDirect | 0x13A2354 | 0x13A3410 | +0x10BC | Loose | strong |
| mov operand at 0x792EDE (FN_GetEngine, GetEngine,  | 0x13A236C | 0x13A3428 | +0x10BC | Whistle | strong |
| mov operand at 0x792ED5 (FN_GetEngine, GetEngine,  | 0x13A2370 | 0x13A342C | +0x10BC | NonLethal, Whistle | strong |
| VA_ErrorText | 0x13C6668 | 0x13C7728 | +0x10C0 | DeniableOpsNPCs | strong |
| mov operand at 0x4492DA (FN_TransientPkg) | 0x1407F54 | 0x1409014 | +0x10C0 | Splitscreen | strong |
| TRACE_ZeroExtent | 0x1408050 | 0x1409110 | +0x10C0 | Propagation | strong |
| mov operand at 0x45C38E (GNames) | 0x141807C | 0x141913C | +0x10C0 | Chatter, LevelFix | strong |
| VA_NameTable | 0x14180B0 | 0x1419170 | +0x10C0 | Chatter, DeniableOpsNPCs, LevelFix | strong |
| kRetail/kUbi.pp | 0x141DB40 | 0x141EC00 | +0x10C0 | Windowed | strong |
| kRetail/kUbi.ppInterval | 0x141DB68 | 0x141EC28 | +0x10C0 | Windowed | strong |
| G_MatchManager, MM_Global | 0x141E8FC | 0x141F9BC | +0x10C0 | Checkpoints, LoudTakedowns, NoDebrief, NoKill | strong |
| cmp operand at 0x4EDAA7 (FN_MapList, map list sing | 0x141EC40 | 0x141FD00 | +0x10C0 | DeniableOpsNPCs, EnemyUpgrades | strong |
| VA_StateMap | 0x1426844 | 0x1427904 | +0x10C0 | NoDebrief | strong |
| test operand at 0x766241 (FN_SelTick, UPlayerActio | 0x1428CA0 | 0x1429D60 | +0x10C0 | NonLethal | strong |
| G_Device | 0x14291C8 | 0x142A288 | +0x10C0 | Widescreen | strong |
| cmp operand at 0x41B1AF (FN_LegoPresetClass, ULego | 0x1429D28 | 0x142ADE8 | +0x10C0 | DeniableOpsNPCs | strong |
| VA_IsHost | 0x142DB26 | 0x142EBE6 | +0x10C0 | Sync | strong |
| G_SyncSim, VA_SyncSim | 0x142DBA0 | 0x142EC60 | +0x10C0 | CorpseHits, Smooth, Sync | strong |
| G_Session, VA_Session, VA_SessionGlobal | 0x142DFB8 | 0x142F078 | +0x10C0 | DeniableOpsNPCs, EnemyUpgrades, RPC, Splitscreen | strong |
| G_NetFlag, G_NetSession, VA_Networked, kVaNetSessi | 0x142DFC4 | 0x142F084 | +0x10C0 | BenchUpgrades, Cheats, Checkpoints, CorpseHits, DeniableOpsNPCs, EnemyUpgrades, LevelFix, Loose, LoudTakedowns, Magazines, NoDebrief, NonLethal, Ragdoll, SmartAI, Smooth, Sonar, Splitscreen, Stairs, Sync, Taser, Whistle, Windowed | strong |
| mov operand at 0x7CFE2B (SIG_NoiseCall, MakeNoise: | 0x142E02C | 0x142F0EC | +0x10C0 | SoundMask | strong |
| push operand at 0x872691 (FN_IsEntryUrl) | 0x142FCF8 | 0x1430DB8 | +0x10C0 | Splitscreen | strong |
| G_PadAcquired | 0x1430E18 | 0x1431EE0 | +0x10C8 | Splitscreen | strong |
| movzx operand at 0x8F047B (FN_AssignPad) | 0x1430E1A | 0x1431EE2 | +0x10C8 | Splitscreen | strong |
| G_PadDevice | 0x1430E28 | 0x1431EF0 | +0x10C8 | Splitscreen | strong |
| G_PadIsXInput | 0x1430E34 | 0x1431EFC | +0x10C8 | Splitscreen | strong |
| Stub_PadGate/Stub_PadGateUbi operand | 0x1430E4C | 0x1431F14 | +0x10C8 | Splitscreen | strong |
| VA_SeqObjects | 0x148C474 | 0x148D574 | +0x1100 | NoMarkExecute | strong |
| __use_sse2_mathfcns | 0x14A5EBC | 0x14A6DFC | +0xF40 | DesyncFix | strong |

### Import slots

| import | retail | Ubisoft | used by |
|---|---|---|---|
| KERNEL32.dll!ExitProcess | 0xF29258 | 0xF29254 | MediaMix |
| KERNEL32.dll!Sleep | 0xF2932C | 0xF2932C | Chatter, DeniableOpsNPCs, LevelFix |
| USER32.dll!ClipCursor | 0xF298D8 | 0xF298E4 | Windowed |
| WS2_32.dll!bind | 0xF29A70 | 0xF29A70 | LAN |
| WS2_32.dll!WSASendTo | 0xF29AAC | 0xF29AAC | Sync |
| WS2_32.dll!WSARecvFrom | 0xF29AB4 | 0xF29AB4 | LAN |
| WS2_32.dll!connect | 0xF29AC0 | 0xF29AD0 | LAN |
| WS2_32.dll!recvfrom | 0xF29AD8 | 0xF29ABC | LAN |
| WS2_32.dll!sendto | 0xF29ADC | 0xF29AC0 | LAN, Sync |
| WS2_32.dll!closesocket | 0xF29AF4 | 0xF29AE8 | LAN |
| X3DAudio1_6.dll!X3DAudioCalculate; | 0xF29B18 | 0xF29B1C | Propagation |
| XINPUT1_3.dll!#2 | 0xF29B20 | 0xF29B24 | Splitscreen |
| XINPUT1_3.dll!#3 | 0xF29B24 | 0xF29B28 | Splitscreen |
| ole32.dll!CoCreateInstance | 0xF29C0C | 0xF29C10 | Propagation, Tinnitus |

### Core functions (used by two or more mods, or called from 50+ places)

| name | retail | Ubisoft | delta | used by | verified |
|---|---|---|---|---|---|
| FN_StrCtorW | 0x40C356 | 0x40CA79 | +0x723 | Splitscreen | strong |
| FN_StrDtor2, FN_StrEmpty, ~FString (2) | 0x40C412 | 0x40CAEC | +0x6DA | NoKill, Splitscreen | strong |
| FN_FStringFree, FN_StrDtor, FN_StrDtor1 | 0x40C431 | 0x40CB0B | +0x6DA | NoDebrief, NoKill, NonLethal, Splitscreen | strong |
| FN_GameNew, operator new | 0x40C477 | 0x40CB3A | +0x6C3 | Checkpoints | strong |
| FN_StrCtor, FN_StrCtorA, FString(const char*) | 0x40C571 | 0x40C7B3 | +0x242 | DeniableOpsNPCs, NoKill, Splitscreen | strong |
| FN_StrAssign | 0x40D35D | 0x40DCC3 | +0x966 | Splitscreen | weak |
| call target at 0x6C241E | 0x40D60B | 0x40D090 | -0x57B | NonLethal | strong |
| call target at 0x53EDCF | 0x42D95F | 0x42E248 | +0x8E9 | EnemyUpgrades | strong |
| FN_MapFind, kRetail/kUbi.mapFind | 0x43DD0E | 0x43E85B | +0xB4D | INI, MaxQuality, Sights, SmartAI | strong |
| FN_ConfigFileRead, kRetail/kUbi.read | 0x43E7B0 | 0x43F072 | +0x8C2 | INI, MaxQuality, Sights, SmartAI | strong |
| FN_GetSectionPrivate, kCheckRetail/kCheckUbi.getSection, kRe | 0x43EFCC | 0x43F86F | +0x8A3 | INI, MaxQuality, Sights, SmartAI | weak |
| FN_SetString, kCheckRetail/kCheckUbi.setString, kRetail/kUbi | 0x43F0B1 | 0x43F954 | +0x8A3 | INI, MaxQuality, Sights, SmartAI | weak |
| kRetail/kUbi.setArray | 0x43F3E7 | 0x43FC8A | +0x8A3 | INI, SmartAI | weak |
| FN_ParseInt | 0x443E52 | 0x444715 | +0x8C3 | Surround | weak |
| FN_Localize | 0x445AEA | 0x4463C9 | +0x8DF | Splitscreen | weak |
| FN_FindObject, StaticFindObject | 0x44E286 | 0x44EAE1 | +0x85B | DeniableOpsNPCs, LevelFix, Taser, Whistle | strong |
| FN_LoadObject, StaticLoadObject | 0x44EBB0 | 0x44F40B | +0x85B | DeniableOpsNPCs | weak |
| FN_RotToVector, rotator to vector | 0x450EF5 | 0x451749 | +0x854 | Taser | strong |
| FN_ArrayAdd | 0x457A2D | 0x46001D | +0x85F0 | Splitscreen | weak |
| FN_FNameCtor | 0x458F10 | 0x4596CE | +0x7BE | NoMarkExecute | weak |
| FN_NameStr, FName -> string | 0x45BBCC | 0x45C373 | +0x7A7 | Chatter, DeniableOpsNPCs, LevelFix | strong |
| call target at 0x4C98A7 | 0x465724 | 0x465CBE | +0x59A | RadioGhost | strong |
| FN_CheckResultInit, FCheckResult() | 0x486B6A | 0x48708F | +0x525 | Propagation | weak |
| AEAIPawn::OnKilled, FN_AIOnKilled, AEAICitizenPawn OnKilled  | 0x4C217D | 0x4C257A | +0x3FD | NonLethal, Ragdoll | strong |
| event location +0x08, event+0x8 location, +0x14 fallback | 0x4C948D | 0x4C989E | +0x411 | RadioGhost, SmartAI | strong |
| FN_IdListHas, id list contains | 0x4C9EE6 | 0x47296D | -0x57579 | Checkpoints | strong |
| FN_MapList, map list singleton | 0x4ED6C8 | 0x4EDAA7 | +0x3DF | DeniableOpsNPCs, EnemyUpgrades | strong |
| FN_PostEvent, AIController::PostEvent (+0x5E8 brain), AICont | 0x5121E3 | 0x512976 | +0x793 | RadioGhost, SmartAI, Whistle | strong |
| controller+0x704 accessor | 0x514702 | 0x514DCF | +0x6CD | Taser | strong |
| call target at 0x5AA766 | 0x51AA64 | 0x51B131 | +0x6CD | Taser | strong |
| FN_Unlimited, Unlimited, IsUnlimited: +0x854 & 0x40 | 0x53CEBF | 0x53D5EE | +0x72F | Cheats, Magazines | strong |
| FN_SpawnUpgrade, spawn upgrade at index | 0x53EC45 | 0x53F374 | +0x72F | BenchUpgrades, EnemyUpgrades | strong |
| FN_IsSilenced, IsSilenced, IsSilenced (+0x854 & 0x10 / ASupp | 0x53ED04 | 0x53F433 | +0x72F | LoudTakedowns, SoundMask, Tinnitus | strong |
| FN_CurrentBB, FN_CurrentBlackBox, GetCurrentBlackBox | 0x550A93 | 0x5511D7 | +0x744 | Checkpoints, LoudTakedowns, NoKill | strong |
| FN_BlackBoxSpawner, MM::GetBlackBoxSpawner | 0x550EA7 | 0x5515E4 | +0x73D | LoudTakedowns, NoKill | strong |
| FN_PawnPlaySound, pawn PlaySound | 0x556576 | 0x556C42 | +0x6CC | Taser, Whistle | strong |
| FN_AIManager, FN_GetAIManager, FN_GetELI | 0x5817C7 | 0x581D3F | +0x578 | LoudTakedowns, NoDebrief, NoKill, NoMarkExecute, NonLethal, Propagation, RadioGhost, SoundMask, Taser, Tinnitus, Whistle | strong |
| FN_Broadcast, AI event broadcast | 0x586161 | 0x586684 | +0x523 | NonLethal, SoundMask, Whistle | strong |
| FN_GetLevelInfo, FN_LevelInfo, GetLevelInfo | 0x592735 | 0x592CA9 | +0x574 | BenchUpgrades, Chatter, DeniableOpsNPCs, LoudTakedowns, MediaMix, MoreGuards, NoDebrief, RPC | strong |
| FN_SignalDispatch, signal dispatch | 0x593B45 | 0x63BAAE | +0xA7F69 | SoundMask | strong |
| FN_CamStep, FN_CameraStep | 0x5B32D0 | 0x5B3484 | +0x1B4 | Sights, Widescreen | strong |
| ECoopSpawner::SetEnabled, FN_SpawnerSetEnabled | 0x6AFE7A | 0x6B011E | +0x2A4 | LoudTakedowns, NoKill | strong |
| FN_SpawnerInit, ECoopSpawner class/preset init, ECoopSpawner | 0x6AFEB8 | 0x6B015C | +0x2A4 | DeniableOpsNPCs, MoreGuards | strong |
| BarkManager::Request, FN_BarkRequest | 0x6C1D67 | 0x6C211C | +0x3B5 | NoDebrief, NonLethal | strong |
| CanExecute (fn), CanExecute: +0xC0 & 0x20 // tokens | 0x77422A | 0x77457E | +0x354 | Cheats, NoMarkExecute | strong |
| FN_GetEngine, GetEngine, kVaGetEngine | 0x792C63 | 0x792ECC | +0x269 | Bloom, Checkpoints, DeniableOpsNPCs, LevelFix, MoreGuards, NonLethal, Smooth, Splitscreen, Whistle, Widescreen | strong |
| orig | 0x795364 | 0x7955A6 | +0x242 | Chatter, Cheats, Magazines, NonLethal, RadioGhost, SmartAI, Taser, Whistle, scc.h | strong |
| FN_LocalController, GetLocalController | 0x796F8A | 0x797210 | +0x286 | Cheats, Checkpoints, NonLethal, Propagation, ShadowGlow, Taser, Tinnitus, Whistle | strong |
| FN_Tick, UGameEngine::Tick, kRetail/kUbi.fnTick | 0x79F0D9 | 0x79F601 | +0x528 | Chatter, Cheats, Checkpoints, MediaMix, Propagation, ShadowGlow, Sync, Taser, Tinnitus, Whistle, Windowed | strong |
| call target at 0x4F3521 | 0x7D3445 | 0x7D3815 | +0x3D0 | NoDebrief | strong |
| FN_SingleLineCheck, ULevel::SingleLineCheck | 0x7D7553 | 0x7D794A | +0x3F7 | Propagation | weak |
| FN_SetLocation, Actor SetLocation | 0x7E1252 | 0x7E16F6 | +0x4A4 | LevelFix | strong |
| event+0x14 player instigator | 0x7E26AC | 0x7E2B72 | +0x4C6 | RadioGhost, SmartAI | strong |
| FN_ArrayRemove, TArray::RemoveItem | 0x824DB6 | 0x547B5B | -0x2DD25B | NoKill, Splitscreen | weak |
| FN_SessionGetInt, Session::GetInt, VA_SessionGetInt | 0x845154 | 0x845338 | +0x1E4 | DeniableOpsNPCs, EnemyUpgrades, RPC, Splitscreen | strong |
| call target at 0x7C612B | 0x8452EB | 0x8454CF | +0x1E4 | DeniableOpsNPCs | strong |
| FN_MapListFind, map list find by id | 0x8554CB | 0x855770 | +0x2A5 | DeniableOpsNPCs, EnemyUpgrades | strong |
| FN_GViewport | 0x858264 | 0x8584DA | +0x276 | Splitscreen, Widescreen | strong |
| FN_FlashLock | 0x85830D | 0x858583 | +0x276 | Splitscreen, Widescreen | strong |
| FN_FlashUnlock | 0x858342 | 0x8585B8 | +0x276 | Splitscreen, Widescreen | strong |
| FN_ArrayAdd, FN_IdListAdd, TArray<ptr>::AddItem | 0x87D941 | 0x7F9EE3 | -0x83A5E | Checkpoints, DeniableOpsNPCs | weak |
| FN_OsLog | 0xC1239A | 0xC1259D | +0x203 | LAN | strong |
| FN_LogLevel | 0xC1244F | 0xC12652 | +0x203 | LAN | strong |
| FN_Command | 0xD7C2EA | 0xD7BF9F | -0x34B | Splitscreen, System | strong |
| call target at 0x83CD3F | 0xDBC090 | 0xDBC100 | +0x70 | Ragdoll | strong |
