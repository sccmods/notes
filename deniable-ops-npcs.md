# Deniable Ops enemy voices and models

Why every Deniable Ops (coop-mode) map sounds English and looks the same on every tier, and the hooks that `ConvictionDeniableOpsNPCs` uses to fix it. Source: `mods/DeniableOpsNPCs/`.

All addresses are `Conviction_game.exe` VAs (base 0x400000). The mod byte-checks every one at load. Layouts computed from the UnrealScript classes drift (Actor +8, LevelInfo +0x18, GameInfo +4), because FString is 0x14 bytes in memory, so every offset below comes from native code that uses it.

## Modes and helpers

- Mode: `LI = 0x592735()` (GetLevelInfo), `GI = [LI+0x7FC]`, `mode = [GI+0x3FC]`. 1 Hunter, 2 Story, 3 LastStand, 4 FaceOff, 5 Infiltration (PureStealth).
- `GetEngine` 0x792C63. `engine->vf11C` = IsSolo. `engine+0xD4` = bIsCoop, set at 0x7A0C6E from `LevelInfo+0x70C & 0x8000`. `LevelInfo+0x70C` bit 5 = m_bIsDLCMap.
- StaticFindObject 0x44E286: `__cdecl(UClass*, outer, const char* name, int exactClass)`.
- StaticLoadObject **0x44EBB0** (the mod's loader): `__cdecl(UClass*, outer, const char* name, const char* file, flags, sandbox)`. It makes an FName from the name and calls the object loader. Load errors (ObjectNotFound, PackageNotFound, ...) are formatted into the text buffer 0x13C6668; the mod clears that buffer before the call and logs it after. 0x44EC58 next to it takes the same arguments. Its path is the one where a failure only formats a warning (0x443C11) and returns NULL.
- ULegoPreset::StaticClass 0x41A5C4. `TArray<ptr>::AddItem` 0x87D941 (thiscall, arg = pointer to item). FString(const char*) 0x40C571 (thiscall, ret 4). FString is 0x14 bytes in memory.
- Map name from the session. The travel-URL builder 0x7C5C22 does `id = Session::GetInt(0)` (0x845154, ecx = `[0x142DFB8]`), then `list = 0x4ED6C8()` (singleton), then `entry = 0x8554CB(list, id)` (thiscall). The name is the FString at `entry+0x44` (char*, count at +0x48), and it goes into `open %s?#%u?GameMode=%s`. The list holds 0xAC-byte entries, each with sub-entries of 0x98 bytes at +0x9C (count +0xA0); the id is at +0x28 in both.
- **CreateFile import-table hooks don't stack.** ConvictionRPC (and the first version of this mod) saved `GetProcAddress(kernel32, CreateFileX)` as the original and then overwrote the import table entry. A plugin that loads later therefore removes an earlier plugin's hook. With both installed, RPC loads after DeniableOpsNPCs, so the first build of this mod never saw a UMD open ("map unknown"). This mod now reads the map from the session and keeps the file hook only as a fallback, chained to whatever the import table already held.
- The exe is **not** Large Address Aware (2 GB address space). Extra UMDs can be loaded at runtime: the PEC outfit packs use `UMDS\PEC-%s.umd` / `UMDS\PEC-%d-%s.umd` / `UMDS\PEC-Main.umd` (refs 0x4FDD5B, 0x4FE635, 0x4FF659). Each map's NPC packages are cooked into its own `.umd`, with textures in its `.ass` (30–40 MB + 60–110 MB per map).
- Deniable Ops maps: C01_MafiaClub, C02_Embassy, C03_Bunker, C04_ResearchBase, T04_ThirdEchelon (unlockable Third Echelon HQ), T05_Docks, T06_Cemetery, T07_Jail, T08_SecretLabs (T05-T08 are the Insurgency Pack). T01/T03 are versus maps. C05_Antonov has no spawners.

## Bark classes (EchelonLevelInfo.eBarkClass)

14 ArabicSoldier, 15 RussianSoldier, 16 RussianThug, 17 USElite, 18 USMerc, 19 USThug. Each has a bank `data\Sounds\PC\HDD\Packages\Barks_<CODE>.pk/.cpk` (about 150 KB each): ARABSO, RUSOLD, RUTHUG, USELIT, USMERC, USTHUG.

### Why solo is English

`AEAIController::SetType` 0x512770:
- It writes `pawn+0x6C5 = ctrl+0x44A` (m_BarkClass) at 0x5127AC.
- At 0x5127B2–0x5127E1: if `engine+0xD4` (coop level) is set and `GI+0x3C4` (pPlayerList.Num) == 1, it writes `pawn+0x6C5 = ctrl+0x441` (m_AlternateBarkClass) when that is non-zero.
- Every Russian coop controller has a US alternate. Solo Deniable Ops is therefore all USMerc / USElite.
- The 1-player test is the `jne` at **0x5127CF** (`75 16`). Patching it to `EB` keeps the native class.

### Bark bank loader 0x6C2EFA

The level's own list is a byte TArray at `bm+0x94` (count `+0x98`, level-list loop at 0x6C3C60). From it the loader loads 0xE ARABSO, 0x11 USELIT, 0x12 USMERC and 0x13 USTHUG.

The mode branch is at **0x6C3D12** (`mov eax,[ecx+2C]; mov eax,[eax+7FC]; movzx edi,[eax+3FC]`):
- Solo in modes 1/3/5: USELIT + USMERC.
- Coop on a DLC map, mode ≠ 3: USELIT + USMERC.
- Otherwise: RUTHUG + RUSOLD.
- It continues at 0x6C3DD2 (`xor ebx,ebx`).

Load call (vanilla at 0x6C3D94): `obj = [GetEngine()+0x48]; sub esp,14h; FString ctor(name) at esp; obj->vf198` (callee pops 0x14).

The mod mid-hooks 0x6C3D12 (9 bytes). In Deniable Ops it loads the configured list, minus banks already loaded from the level list, then jumps to 0x6C3DD4 with ebx = 0.

### barks.xml family filter 0x6C3447

`83 F9 11 74 E7 83 F9 12 75 20 EB E0`:
- Classes 0xF/0x10/0x11/0x12 (and 0xD, 0x15–0x19) are parsed when `engine+0xD4` is set.
- Other classes are parsed only if they are in the level list.
- ARABSO and USTHUG therefore have no lines in Russian coop levels even if their bank is loaded.
- Patch: `8D 41 F2 83 F8 05 76 E4 EB 20 90 90` (ecx-0xE ≤ 5 → keep), which covers 0xE..0x13.

### Bark play path and variations (for the solo line filter)

Request (bark manager vtable 0x1063F54 +0x5C = 0x6C1D67, see [hunter-infiltration.md](hunter-infiltration.md)) finds the state record (0x5C bytes) by key, then:
- `0x6C0574(state, pawn)` picks the state's family entry by `pawn+0x6C5`. Family entries are at `state+0x4C` (count `+0x50`), 0x1C bytes each: +0 bark class, +4 male count, +8 female count, +0xC person records, +0x10 person count.
- `0x6C07A2(pawn, family)` picks the person record (0x24 bytes, gender bit `+4 & 8`) as `pawn+0x850 % count`. Handler families (class 0x19/0x15/0x18) go by mode instead (BEN_HANSEN / MAYA_VALENTINA / TOM_REED / ANNA_GRIMSDOTTIR).
- vtable **+0xD8 = 0x6C1B11** `int __thiscall Play(mgr, state, person, pawn, a4, a5)`, `ret 0x14`. It refuses on Delay / Polyphony, then takes variation `person+0x08` and increments it (wrapping at `person+0x18`). **Variation choice is plain round robin.**
- Variation entries: `person+0x14`, 0x0C each: +0 USound* (object name at +0x20 = the barks.xml Filename without `DareStudio.`), +4 alternate USound* (used when the listener is a player on the radio), +8 play count.
- Class 0x19 entries skip +0xD8 and play `person+0x14[idx]` directly from Request.

All RUSOLD / RUTHUG lines are **Russian-accented English** (2,681 variations over 166 states, 4 voices: RUSOL1/2, RUTUG1/2). Many were written for two intruders: the co-op hostage states CO_CHK_DWE / SHO / WAI ("Drop your weapon or he's dead!"), CO_KILLSWI ("He's dead! That leaves one!"), and many ordinary FIG / PCO / INV / AWT lines with "them" / "they" / plural insults. The exclude list was built by decoding every variation, transcribing it with Whisper, flagging lines by keyword (`scripts/barks-re/rubarks_classify.py`) and reviewing them by hand (`rubarks_solo_list.py` holds the review decisions and writes `[SoloExcludeBarks]`; 417 lines are excluded). The transcripts themselves are game dialogue and are not included.

ConvictionDeniableOpsNPCs `SoloBarkFilter` replaces slot +0xD8. In solo Deniable Ops (`engine+0xD4` set, `GI+0x3C4 == 1`, mode 1/3/4/5) for pawn class 15/16, it moves `person+0x08` past variations whose sound name is in `[SoloExcludeBarks]`. If they are all excluded, it returns 0, which Request treats like any refusal (pawn vf+0x650). ConvictionNoDebrief replaces +0x5C and RadioGhost hooks the call at 0x6C2DA4, so all three coexist.

## NPC class (eSpawnerNpcClasses, spawner+0x38A)

0 Elite, 1 NSA, 2 Merc, 3 Thug, 4 RussianSpy, 5 Policeman, 6 RussianThug, 7 RussianSoldier, 8 RussianSwat, 9 Spetsnaz, 10 AzeriGuard, 11 CoopRussianElite, 12 CoopRussianSplinterCell, 13 CoopRussianPMC, 14 CoopRussianSoldier.

- Only the getters 0x6AD7CF / 0x6AD7EB read it. Last Stand writes it from `wave+0x20` at 0x6C4479.
- Vanilla Russian maps, per black box (tier):

  | Tier | Class | Voice |
  |---|---|---|
  | BB0 | RussianThug | RUTHUG |
  | BB1 | CoopRussianSoldier | RUSOLD |
  | BB2 | CoopRussianPMC | RUTHUG |
  | BB3 | CoopRussianElite | RUSOLD |
  | BB4 | Spetsnaz | RUSOLD |

- T04 (Hunter / Face Off): BB0 RussianThug (C01 thugs), BB1 CoopRussianPMC (M09 mercs 00-25), BB2 Spetsnaz (C04 spetnaz). Last Stand spawner: Thug.
- Insurgency Pack maps leave it at 0, so every tier is EliteController with USElite barks. Vanilla T06 BB0/BB1 use C04_MprovNPCspetnaz00 only.
- The class chooses the controller (AI tuning, health), so the mod leaves it alone unless `Class=` is set. Guns come from the spawner, not the class (below).

## Coop spawner

Vtables:

| Spawner | Vtable |
|---|---|
| Coop | 0x104D834 |
| Faceoff | 0x104DD2C |
| Hunter | 0x104E224 |
| MultiBBHunter | 0x104E71C |
| RussianSpy | 0x104EC14 |
| LastStand | 0x1064574 |

| Slot | Function | Notes |
|---|---|---|
| +0x168 init | 0x6AFEB8 | LastStand: 0x6C498D, which calls 0x6AFEB8 at 0x6C4AAB (`E8 08 B4 FE FF`) |
| +0x4AC spawn | 0x6AFAAE | thiscall(spawnPoint), `ret 4`, returns the pawn. Faceoff 0x6B04D1 and LastStand 0x6C3FD2 wrap it |
| +0x4B0 pick mesh | 0x6ADFF6 | LastStand: 0x6C4569 |
| +0x478 | 0x795B97 | returns `+0x40` m_iOriginalBlackBoxID (tier) |

Fields:
- `+0x3F8` m_iLastSelectedMesh, the round-robin index used by 0x6ADFF6 (0x6AE028).
- `+0x410` m_arrLegoPresets, a `TArray<ULegoPreset*>` {data, num, max}.
- `+0x4BC` SpawnManager.

Init:
- The end of init (0x6B03C1) calls RegisterPresets 0x59F463(&sp+0x410, …). That creates one spawn template per preset.
- Lookup: 0x59F37C (thiscall mgr, FName) → template. The preset FName is at obj+0x20.
- Replacing +0x410 before this call (the init entry hook) is enough for the spawner to use new models.
- 0x6ADFF6 can also use a spawn group's preset list instead of +0x410. The Deniable Ops maps don't use one.

Spawned pawn and controller:
- `pawn+0xA38` = controller (also `pawn+0x3D0`).
- `ctrl+0x388` = pawn, `ctrl+0x5D0` = EPawn.
- SetType has already run when 0x6AFAAE returns. The mod's voice is set afterwards: `ctrl+0x44A`, `ctrl+0x441 = 0`, `pawn+0x6C5`.

### Last Stand waves

- `+0x4D0` waves (0x50 each), `+0x4D4` count, `+0x524` current wave id.
- Each wave: `+0x20` m_eNpcClass, `+0x38` total percentage, `+0x3C` grenade type, `+0x40` mesh TArray.
- Each mesh entry is 0x2C bytes: `+0` FString "Pkg.Obj", `+0x14` FString short name, `+0x28` weight.
- Waves come from `laststandmatchmanager.ini` and are the same 20 on every map: M02 drug dealers, C01 bodyguards, C02 mibthugs, M05 workers, C03 security, M09 mercs, M11 eliHeavy, C03 rusSoldiers, C04 spetnaz, M11 usSoldiers.
- 0x6C4569 picks a weighted mesh entry and returns `mgr->Lookup(preset FName)`.
- The mod replaces that pick: it does the same weighted roll, then maps the entry's set through the map's `LastStand.Swap`. The swap targets are appended to +0x410 at init, so they get templates.

### Weapons

Guns and grenades are item templates placed in the level (`GI_Gun_Assault_M468_3`, `GI_Grenade_Frag_1`, ...), held by the spawner:
- `+0x3FC` m_arrStartingInventory (count +0x400). The spawn path copies it (0x6AFE50) and calls **0x6AEF07** `thiscall(pawn, &list)`: items with `+0x574 & 4` are weapons, the rest grenades / gadgets. The pawn gets **one** weapon (round robin on counter `+0x40C` when byte `+0x389 == 1`, else `rand % n`, 0x446820) and **every** non-weapon. Each copy is the template's vfunc +0x6B0(0), added through pawn vfunc +0x6B4 then +0x5C.
- Last Stand (0x6C4026): the wave's weights `+0x24/+0x28/+0x2C/+0x30` pick pistol / shotgun / SMG / assault, then `rand % n` from the spawner list at `+0x4E4 / +0x4F4 / +0x504 / +0x514` (count +4 each). All four must be non-empty or the enemy gets no gun.
- Vanilla mixes Russian and Western guns everywhere: T04's top tier uses the Spetsnaz kit (SC3000, UMP45, Shotgun500, gas); the Insurgency Pack's Last Stand lists include AK47, AKS74U, SR2M, Skorpion.

The mod collects every template any spawner of the level holds (walking `ULevel+0x28`, actor `+0x134` = ULevel), keyed by name without the instance number, preferring templates enabled in the current mode (`actor+0xA8 & 2`). `BB<n>.Weapons=` rebuilds +0x3FC from them (guns repeated by weight, grenades once); `LastStand.Weapons=` replaces the category lists it names guns for.

| Map | Guns any spawner holds (Hunter / Face Off / Last Stand) |
|---|---|
| T04 | P228, DesertEagle, Shotgun500, UMP45, AKS74U, SR2M, Skorpion, M468, G36C, SC3000, AK47; Frag, Flashbang, Gas |
| T05 | P228, DesertEagle, Shotgun500, UMP45, AKS74U, SR2M, Skorpion, M468, G36C, SC3000, AK47; Frag |
| T06 | as T05, plus Flashbang, Smoke, Glowstick |
| T07 | as T05, plus Gas |
| T08 | as T05, plus MP5 |

## Presets each map's UMD contains

Lego presets are named `<Set>NN` (for example `C01_BanyaNPCthugs03`, in package `C01_BanyaNPCthugs`). Only these sets load on each map (from each map UMD's import table):

| Map | Sets |
|---|---|
| C01 | C01 bodyguards/thugs/viceCops, C02 mibthugs, C03 mibthugs/rusSoldiers/security, C04 spetnaz, M02 drgdealers, M05 workers, M09 mercs, M11 eliHeavy/usSoldiers |
| C02 | C01 bodyguards/thugs, C02 mibthugs/pilots/securThugs, C03 rusSoldiers/security, C04 spetnaz, M02, M05, M09, M11 ×2 |
| C03 | C01 bodyguards/thugs, C02 mibthugs, C03 mibthugs/rusSoldiers/security/spetnaz/technician, C04 spetnaz, C04 NPSrusSoldiers, M02, M05, M09, M11 ×2 |
| C04 | C01 bodyguards/thugs, C02 mibthugs, C03 rusSoldiers/security, C04 MRtrucker/cargoCrew/scientist/spetnaz/welder/NPSrusSoldiers, M02, M05, M09, M11 ×2 |
| T05 | C01 bodyguards, C02 mibthugs, C03 rusSoldiers/security, C04 cargoCrew/forklift/spetnaz, M02, M03 mercs/workers, M05, M09, M11 ×2 |
| T06 | C01 bodyguards, C02 mibthugs, C03 rusSoldiers/security/spetnaz, C04 spetnaz, M02, M05, M09, M11 ×2 |
| T07 | as T06, plus C04 cargoCrew, minus C03 spetnaz |
| T08 | C01 bodyguards, C02 mibthugs, C03 rusSoldiers/security, C04 spetnaz, M02, M05, M09, M11 ×2 |

Full set names: C01_BanyaNPC*, C02_EmbasNPC*, C03_RedstNPC*, C04_MprovNPC*, C04_MprovNPSrusSoldiers, C04_MprovMRtrucker, M02_MusemNPCdrgdealers, M03_AirFiNPC*, M05_WasMoNPCworkers, M09_AbanRNPCmercs, M11_WhiteNPC*.

A set the map's level doesn't reference is loaded with StaticLoadObject (first tried with StaticFindObject) when `LoadMissingPresets` is set. **It crashes:** T04 Hunter, loading `M11_WhiteNPCeliHeavy` faulted inside the loader (EIP 0x4315AA, stack 0x431898 / 0x46D4CB / 0x46D78F), and the game died with a general protection fault right after (2026-11-13). Catching the fault does not help; the loader is left broken.
- Cause: the map UMD's linear stream is one recording for all modes. T04's Last Stand sets are read at its end (stream 69.6–80.9 MB of 86.8: drgdealers, bodyguards, mibthugs, workers, security, **eliHeavy at 75.6 MB**, rusSoldiers, usSoldiers). Hunter's spawners init after the stream passed them, so the read is behind the stream (0x4314F4 drains it, null chunk). The eliHeavy `.ulx` has 9 chunks, 21431 of 32137 bytes recorded.
- Fix: the load runs only when `scc::LinearRereadOn()` (a re-read fix serves reads behind the stream from the archive; ConvictionLoose's runs next to Fusion Fix now). Otherwise it logs `LoadMissingPresets off` and uses loaded sets. T04–T08 set `LoadMissingPresets=1`. Not run in game yet.
- With `LoadMissingPresets=0`, StaticFindObject also finds sets that are still in memory from the level played before. A set from another map can therefore work on one try and fall back to vanilla on the next (reported on C04 Mozdok with scientist, trucker and welder sets, 2026-12). Only the Loaded: sets are reliable.
- Each spawner's log entry has a `map presets:` line with the level's own presets in INI form (`Set:00/01/...`), read before the mod changes them. That is how to check maps without a section (T01_LumberMill, T03_PrintingPress, where a reporter's sections had no effect): no spawner lines there means the hook never reaches those enemies.

Every co-op and Insurgency Pack UMD also carries the Last Stand wave sets (`.ulx` in `animations\legopresets`): C01 bodyguards, C02 mibthugs, C03 rusSoldiers / security, C04 spetnaz, M02 drgdealers, M05 workers, M09 mercs, M11 eliHeavy / usSoldiers. `M11_WhiteNPCeliHeavy` (00-16) is the White House Third Echelon heavy: NSA suit, SWAT helmet and gear, goggled heads (`npc_MR_head_y0N_ncag`). Story-only sets (M08 eliLight / eliHeavy / nsaguards, M11 eliLight / eliHeavyNV / mib, M10 mercs) are not in any Deniable Ops UMD.

## Mod hooks (summary)

| Address | Kind | Purpose |
|---|---|---|
| 0x5127CF | `75` → `EB` | never use the alternate (English) bark class |
| 0x6C3447 | 12-byte rewrite | parse ARABSO / USTHUG barks.xml families on coop levels |
| 0x6C3D12 | 9-byte mid-hook | load the configured bark banks in Deniable Ops |
| 0x6AFEB8 | entry trampoline (5) | per map / mode / tier: replace +0x410 presets, +0x3FC weapons (Last Stand +0x4E4..+0x514), optionally +0x38A class; Last Stand swap presets |
| 0x6AFAAE | entry trampoline (6), post-call | set the spawned NPC's bark class |
| 0x6C4569 | entry trampoline (5) | Last Stand mesh pick with set swaps |
| 0x1063F54+0xD8 | vtable slot (bark Play 0x6C1B11) | solo: skip `[SoloExcludeBarks]` Russian lines |

Re-init and settings switched off:
- Spawner init also runs from the checkpoint load (see more-guards.md), on the same spawners, with the plugin's class / presets / Last Stand wave classes still in them.
- Per spawner, the first init keeps the map's +0x38A, +0x410 list, weapon lists and wave classes (+0x4D0, byte +0x20 each) and what it wrote.
- Re-init = same LevelInfo, `scc::LevelGen()` at most one higher (LoadMap bumps it after its inits), and the fields still hold what was written. It puts the map's values back first, then applies the settings. So `LastStand.ClassMap` chains (A:B, B:C) stay one step, and Models=0 / Voices=0 go back to vanilla.
- The voice and Last Stand tables (keyed by spawner pointer) are cleared on `scc::LevelWatch` and refilled by the inits. The spawn hook skips spawners of other classes.

Open questions: whether a network client takes the host's bark class or recomputes it, and whether StaticLoadObject with flags 0 loads every out-of-level set cleanly. `ConvictionDeniableOpsNPCs.log` (Log=1, LogSpawns=1) shows both.

## Black heads and clothes: per-mode texture masks

Symptom (C01 Hunter): bodyguards and C02 mibthugs rendered with **black heads, torsos and legs**, while hands and shoes were textured, even under direct light.

Cause: every texture in a map's `.ass` has a game-mode mask: the last dword (+0x3C) of its 64-byte resource row, also entry [4] of the 0x14-byte AssetPack texture entries. `l3d::AssetPack::LoadMips` (Lead3DEngine +0x12798) only creates a texture when the test at +0x11C81 passes against the current mode (`l3d::SetCurrentGameMode(AvailabilityFlags)`, +0x11FD2, global +0x529CC). The test is `(mask & cur & 0x7F) != 0 || mask & 1 || cur & 1`. CRC 0xB08608AD is always created. Textures of other modes are present in the file but never created, so they render black.

Per-preset masks on C01 (AND of the `.ass` masks over each preset's textures; parts with mask bit 0 ignored):

| Sets | Mask |
|---|---|
| thugs | 0x6E |
| M09 mercs, C03 security, C04 spetnaz | 0x74 |
| bodyguards (all ten, incl. story-spawner 07/08), viceCops | 0x1A / 0x18 / 0x10 |
| C02 mibthugs | 0x18 |

Every set the Hunter spawners use shares bits 0x64. The black ones have none of them. Shared parts (arms, feet: mask 0x7E) are textured in every mode, which is why hands and shoes looked fine.

Fix: the mod nops the `je` after the test (`74 65` → `90 90` at Lead3DEngine +0x12811, signature from +0x127F1). It is `BuildAllModeTextures=1` (default). Cost per map: all textures vs one mode's is 150 vs 119–134 MB on C01, 150 vs 118–141 MB on C02, and 151–158 vs 119–155 MB on T06/T08. With it on, every preset the level imports should render, so the INI uses whole sets again.

Earlier wrong theories, kept so they aren't retried:
- The `.ass` only holds textures the level uses. It holds all of them for every mode the level is played in, and every bodyguard material's textures are present in the map's UMD or `.ass`.
- Only presets the level's objects reference render. 07/08 are referenced, but only by Story spawners, and have the same mask.

`LoadMissingPresets=1` (StaticLoadObject of sets the level doesn't import) rendered black before the patch too. Its textures may well be in the `.ass` for some mode (mibthugs on C01 pass the check), so it may work with the patch.

Sets each level imports (presets found by StaticFindObject):

| Map | Sets (presets) |
|---|---|
| C01 | C01 thugs 9, bodyguards 7, viceCops 15, C03 security 10, M09 mercs 10, C03 rusSoldiers 10, C04 spetnaz 9 |
| C02 | C01 thugs 9, C02 securThugs 10, C02 mibthugs 10, C03 security 15, M09 10, C03 rusSoldiers 15, C04 spetnaz 9 |
| C03 | C01 thugs 9, C03 security 15, M09 10, C03 rusSoldiers 15, C03 spetnaz 9 |
| C04 | C01 thugs 9, C03 security 10, C04 cargoCrew 5, C04 NPSrusSoldiers 15, M09 10, C03 rusSoldiers 13, C04 spetnaz 9 |
| T05 | M05 workers 9, C04 cargoCrew 5, C04 forklift 1, M03 workers 4, M03 mercs 3, M09 9 |
| T04 | C01 thugs 9, C02 securThugs 1, M09 26, C04 spetnaz 9 |
| T06 | M09 18, C04 spetnaz 1 |
| T07 | C04 cargoCrew 5, C03 rusSoldiers 5, C04 spetnaz 1 |
| T08 | M09 9 |

The Insurgency Pack maps import almost nothing, so they get little model variety. More would need another map's UMD and `.ass` loaded next to the level's (the PEC outfit packs show the engine can load extra UMDs at runtime). Not attempted.

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: spawner / preset / level-info fields, 0xAC / 0x98 map-list entries, and vtable slots (+0x6B0, +0x198)); the rest were not re-checked. ConvictionDeniableOpsNPCs supports both builds (`mods/DeniableOpsNPCs/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- Loaders on Ubisoft: StaticLoadObject 0x44EBB0 is 0x44F40B, its sibling 0x44EC58 is 0x44F4B3, and the failure path of the sibling is 0x44F44B. 0x44F40B is rated weak: its bytes occur twice, and this one has 123 callers. The load-error text buffer 0x13C6668 is 0x13C7728.
- Look-alike functions: the retail pattern for StaticFindObject 0x44E286 matches twice on Ubisoft. The real one is 0x44EAE1; 0x44EB44 takes one more argument. Session::GetInt 0x845154 is 0x845338, and its twin 0x84535C returns a different type. GetLevelInfo 0x592735 is 0x592CA9; its look-alike is 0x7FBDD5.
- Merged helper: `TArray<ptr>::AddItem` 0x87D941 is 0x7F9EE3 (−0x83A5E) on Ubisoft. A neighbour's delta says nothing about it.

| retail | Ubisoft | how |
|---|---|---|
| 0x40C571 | 0x40C7B3 | map |
| 0x41A5C4 | 0x41B1AF | map |
| 0x4314F4 | 0x431DB9 | map |
| 0x4315AA | 0x431E6F | fn |
| 0x431898 | 0x432170 | fn |
| 0x443C11 | 0x4444D4 | ref called from 0x44F44B, the failure path of 0x44F4B3 |
| 0x446820 | 0x4470FF | ref calls [0x13C872C], else jumps to CRT rand 0xDBCAD1 |
| 0x44E286 | 0x44EAE1 | map |
| 0x44EBB0 | 0x44F40B | map, weak |
| 0x44EC58 | 0x44F4B3 | call |
| 0x46D4CB | not mapped | |
| 0x46D78F | not mapped | |
| 0x4ED6C8 | 0x4EDAA7 | map |
| 0x4FDD5B | 0x4FE1AC | ref ref to "UMDS\PEC-%s.umd" (0x10062B4) |
| 0x4FE635 | 0x4FEA86 | ref ref to "UMDS\PEC-%d-%s.umd" (0x10062C4) |
| 0x4FF659 | 0x4FFAAA | ref ref to "UMDS\PEC-Main.umd" (0x10062D8) |
| 0x512770 | 0x512F03 | nbr |
| 0x5127AC | 0x512F3F | map |
| 0x5127B2 | 0x512F45 | nbr |
| 0x5127CF | 0x512F62 | map |
| 0x5127E1 | not mapped | |
| 0x592735 | 0x592CA9 | map |
| 0x59F37C | 0x59F5FE | map |
| 0x59F463 | not mapped | |
| 0x6AD7CF | 0x6ADA73 | map |
| 0x6AD7EB | 0x6ADA8F | nbr |
| 0x6ADFF6 | 0x6AE29A | map |
| 0x6AE028 | 0x6AE2CC | map |
| 0x6AEF07 | 0x6AF1AB | nbr |
| 0x6AFAAE | 0x6AFD52 | map |
| 0x6AFE50 | 0x6B00F4 | map |
| 0x6AFEB8 | 0x6B015C | map |
| 0x6B03C1 | 0x6B0665 | map |
| 0x6B04D1 | 0x6B0775 | nbr |
| 0x6C0574 | 0x6C0A0B | nbr |
| 0x6C07A2 | 0x6C0C39 | nbr |
| 0x6C1B11 | 0x6C1EC6 | map |
| 0x6C1D67 | 0x6C211C | map |
| 0x6C2DA4 | 0x6C3159 | map |
| 0x6C2EFA | 0x6C32AF | nbr |
| 0x6C3447 | 0x6C37FC | map |
| 0x6C3C60 | 0x6C4015 | map |
| 0x6C3D12 | 0x6C40C7 | map |
| 0x6C3D94 | 0x6C4149 | map |
| 0x6C3DD2 | 0x6C4187 | map |
| 0x6C3DD4 | 0x6C4189 | map |
| 0x6C3FD2 | 0x6C4387 | slot |
| 0x6C4026 | 0x6C43E2 | shape wave weights +0x24..+0x30, +0x4E4/+0x4F4/+0x504 |
| 0x6C4479 | 0x6C482E | map |
| 0x6C4569 | 0x6C491E | map |
| 0x6C498D | 0x6C4D42 | map |
| 0x6C4AAB | 0x6C4E60 | map |
| 0x792C63 | 0x792ECC | map |
| 0x795B97 | 0x4A4AEF | map, weak |
| 0x7A0C6E | 0x7A1196 | nbr |
| 0x7C5C22 | 0x7C60FD | ref contains the Session::GetInt / map-list calls |
| 0x845154 | 0x845338 | map |
| 0x8554CB | 0x855770 | map |
| 0x87D941 | 0x7F9EE3 | map, weak |
| 0x104D834 | 0x104D89C | map |
| 0x104DD2C | 0x104DD94 | map |
| 0x104E224 | 0x104E28C | map |
| 0x104E71C | 0x104E784 | map |
| 0x104EC14 | 0x104EC7C | map |
| 0x1063F54 | 0x1063FBC | map |
| 0x1064574 | 0x10645DC | map |
| 0x13C6668 | 0x13C7728 | map |
| 0x142DFB8 | 0x142F078 | map |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `fn` = same offset inside a mapped function, instruction boundary checked; `slot` = read from the Ubisoft vtable slot; `call` = called from a function this note names, at its neighbours' delta; `ref` = read out of matched Ubisoft code; `shape` = the only function nearby with the struct offsets / constants the note gives (checked by hand, not byte-checked); `not mapped` = not located in the Ubisoft exe.
