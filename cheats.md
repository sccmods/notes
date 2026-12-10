# Cheats: god mode, invisibility, the player's weapon-raise logic

## Native flags (used by the level scripts' SEQ jobs)

| Flag | Field | Writer | Readers |
|---|---|---|---|
| Godmode | EPawn **+0x698 bit 0x1** | `UESEQJobSetGodmode` (vt 0xF5977C) execute +0x60 **0x4D60AF**; parameter read +0x5C 0x4D60CC ("Godmode" 0x1004C68). Job +0x38 = target pawn, +0x3C bit 0 = value | IsGodMode **0x4AA5F6** = `+0x680 & 0x4000000 \|\| +0x698 & 1`; callers 0x4CFF68 (health), 0x4D1127 (regen, `RegenDelayGodMode`), 0x555576, 0x569FF6, 0x56D3D6, 0x4AA6F3. PlayerForceStanding also copies its job bit 4 into +0x698 |
| Invisible | Actor **+0x3D4 bit 0x40000** | `UESEQJobSetInvisible` (vt 0xF5989C) execute +0x60 **0x4D61C9**; parameter "Invisible" 0x1004C7C. 0x5148B6 sets it with a timer at +0x7AC; 0x51488x toggles it (console) | IsInvisible = AEPawn vtable **+0x618 0x4AA63F** (`+0x3D4 & 0x40000 \|\| +0x680 & 0x2000000`); AI perception tests at 0x53ACF1, 0x64CAB8, 0x64DE29, 0x65AF33 |

**Health with godmode** (0x4CFF1B, health component = `[pawn+0x668]`, health float +0x50, critical threshold int +0x60): damage that would bring a godmode *player* pawn (+0x64 bit 0x100000) to 0 sets health to **1.0** instead. So godmode alone leaves you on the near-death screen; ConvictionCheats refills health.

`convictioninputsretail.ini` can bind the `Invisible` / `Invincibility` console commands to keys (see [current-ini-edits.md](current-ini-edits.md)); their exec handlers were not located in the exe (likely script).

## Player weapon raise / lower (checked for the "near-enemy pose", not the cause)

- **Pawn +0xC22** gun-up override: 0 = automatic, **1 = forced down**, **2 = forced up**. Written by `UEPLSEQJobPlayerForceGunUp` (vt 0x1098D04, execute 0x7215C0: 2 / end 0x7215ED: 0), `PlayerForceGunDown` (vt 0x1098C74, 0x721527: 1), `PlayerForceStanding` (0x721B6C, job bits 0x400 → 1, 0x8000 → 2), geo-nav start 0x74F3A0 (0). Those PL jobs take a controller and use `[ctrl+0x5F0]` as the pawn.
- C22 = 1 also makes **0x56A722** (pawn: aim-allowed check, needs +0xA3F bit 1 and a weapon) return 0, so forcing it blocks aiming.
- **UMovementState +0x1E8 (0x6FAE4D)** recomputes pawn **+0xA40 bit 0x10000 = weapon lowered** every frame (state +0x5C = pawn, +0x78 = controller). The weapon is raised only by: pawn +0xA3F bit 1 (A3C bit 0x1000000, set by aim states 0x6F4259 / 0x6F5993 / 0x714A35 / 0x7523AA / 0x75DD1C), **controller +0x60C (fire input; setter ACharacterControl vtable 0xF6DB44 +0x530 0x4A5558)**, weapon +0x854 bit 0x4000, state +0xB0 > 0 (0.5 s timer re-armed while firing, 0x6F7658), state +0xB8 bit 1, state +0x174 bit 0x100; then C22 overrides. None of them depends on enemies.
- Also shared by UMarkExecutionState, UPartnerMovementState, UConstraintMovementState, UMarkExecutionMissState, UGunpointMovementState (same slot).
- WeaponUtilityState draw path +0x1F0 (0x71E3CA) sets request var 0x32 (gun up) unless C22 == 1 and no aim / fire.
- Anim request variables set by index with 0x7645A5 (int), 0x7645E7 (float), 0x764631, 0x76467B, 0x7646BD, 0x7646FF (lookup 0x764228; object +0x7C array of 0x1C-byte entries). No call site writes the MvVC graph variables `Stance` (4), `Attitude` (5: Normal / Search / Combat / Approach) or `SamSituation` (0x24: Default / Stealth / Action / DodgingBullets / CloserThanEver / Narrative) for normal movement with an immediate index; 0x24 is only written by geo-jump states (0x7054B6 / 0x705595) from their +0x230 (vfunc +0x218, -1 for jumps). The near-enemy pose is probably chosen inside the move manager; ConvictionCheats' pose diagnostics are there to find it at runtime.

## ConvictionCheats

Source: `mods/Cheats/`.

- Engine tick hook (UGameEngine vt 0x10B7FEC +0x5C), chained if already wrapped. It loads before ConvictionCheckpoints (alphabetical), which then chains behind it.
- Each tick: local controller (vt +0x128 0x796F8A) → pawn +0x388 (player pawn bit +0x64 & 0x100000). Flags are set only on the local player's objects and cleared only if the plugin set them. RefillHealth keeps `[pawn+0x668]+0x50` at the highest value seen for that pawn.
- Never applied in a networked session (`[0x142DFC4] != 0`): flags cleared, code patches restored, keys ignored. Every INI key is `solo`.
- Key actions (EMP, points) and the gadget refill only run while the game clock `[pawn+0x130]+0x688` moves (not paused / menu / loading).
- Each feature has its own signature list; a mismatch disables only that feature. Code patches use `WriteCodeAtomic`, check the bytes before each write and restore the vanilla bytes when off.
- `[Cheats]` God / Invisible = state at start (restart). The other switches are the live state: ConvictionReload applies a value that changed, so a reload doesn't undo a key toggle. They are `local solo` in the INI, so Conviction.Sync never copies a host's [Cheats] values over a guest's toggles.
- 2026-11-13 (untested):
  - A null pawn (cutscene, loading) is not a pawn change.
  - On a real change in the same level (LevelGen), the bits the mod set are cleared on the old pawn (vtable check, SEH) and on its guns (owner = old pawn or none).
  - A flag that a save brings back on the new pawn still counts as the mod's. The mark manager is handled the same way.
  - A key rebound by a reload while the new key is held doesn't fire until it is pressed again.
- `[Diagnostics] Pose=1`: while invisible, logs changes of pointer fields of controller / pawn +0x300..+0x1400 that point to player state objects (object +0x5C == pawn; class from RTTI), and of pawn +0xA3C / +0xA40 / +0xA44 / +0xC22 and controller +0x60C.

### v2 features (none tested in game)

| Feature | Address / pattern (each matches once in 1.04) | Effect | Source |
|---|---|---|---|
| UnlimitedAmmo | weapon +0x854 bit 0x40 (`m_bUnlimitedAmmo`), read by IsUnlimited **0x53CEBF** `F6 81 54 08 00 00 40 75 19 8B 81 30 01 00 00` | Set on the carried guns (inventory +0x48 / +0x4C, pawn +0x664). ReloadAmount never takes from the reserve; total ammo reads 0x7FFFFFFF. Guns that already have it (vanilla pistols) are left alone | RE |
| NoReload | weapon +0x85C bit 0x200, read only by the fire path **0x53F944** `66 F7 83 5C 08 00 00 00 02 75 06 FF 8B 2C 08 00 00` | Same guns. The fire path skips `dec [weapon+0x82C]`: the magazine never empties. Same effect as the CTs' code patch, but only on the player's guns (NPCs still reload) | GrandPa "Lock Ammo" (`75 06` → `EB 06` at 0x53F94D), RebelMods "No Reload" (nop the `dec` at 0x53F94F) |
| ExecuteReady | mark manager (controller +0x11F0, vt 0x10A9A9C) +0xC0 bit 0x20; CanExecute **0x77422A** `F6 81 C0 00 00 00 20 75 07 33 C0 39 41 5C 7E 03 33 C0 40 C3` | Execute without tokens. Token −1 at 0x774587 clamps at 0. Nothing in 0x773000–0x778800 clears bit 0x20. ConvictionNoMarkExecute's gates still win | GrandPa "Execute On" (nop `jle` 0x774238) |
| UnlimitedGadgets | Inventory RefillGadgets **0x5A949F** (`__thiscall(inventory)`, `55 8B EC 83 EC 24 53 56 57 33 DB 53 53 53 8B F1 53 6A 2E 89 75 F4`) | When the gadget count (sum of stack counts + portable EMP charges) drops, 0.75 s later (at most 1/s) call the weapon stash's own refill (its caller 0x784F0A tail-jumps there after the ammo refill). It spawns the missing gadgets of the loadout (inventory +0x45 class mask over the 6-class table 0x1420864) up to max carry (0x576793; 0x7FFFFFFF → 5) and resets the portable EMP charges (0x544886). It also fires stat event 0x2E (0x59EB2E), as a stash does | RE (the request thread t=14358 has no table) |
| Undetectable | **0x697433** `0F 8E C6 08 00 00` → `E9 C7 08 00 00 90` (context 0x697424 `8B 87 EC 00 00 00 83 65 60 00 85 C0 89 45 50 0F 8E C6 08 00 00`); **0x6BA9EE** `75 65` → `EB 65` (context 0x6BA9E5 `8D BB 98 0A 00 00 F6 07 06 75 65 8B 46 74`) | 0x6973D3 is the NPC vision update: it loops over the vision targets (`[x+0xEC]` entries of 0x30C bytes, target actor +0xF8). The jmp skips the whole loop, so NPCs see nothing (player, bodies, other pawns). Invisible only hides the player in that loop (the `+0x618` IsInvisible test). 0x6BA959 (UEWarriorPerception / UEUndercoverPerception +0x118) target seen: the jmp skips the first-detection branch (`target+0xA98 & 6`, `AM_FIRST_DETECTION`). Noise still alerts. Risk: switched on while seen, vision entries keep their last state | GrandPa "Undetectable" (from Screw It's trainer, per the thread) |
| FreeUpgrades | **0x77B95D** `75 06` → `EB 06` (context 0x77B954 `F6 86 88 00 00 00 01 5F 5B 75 06 8B 46 74 29 45 5C`) | Upgrade buy 0x77B880 does `profile+0x5C -= [page+0x74]` unless `page+0x88 & 1`; the jmp always skips it | GrandPa "Lock Points" |
| PortableEMP key | PortableEMP SetActive **0x544EDC** (`__thiscall(item, bool)`, ret 4, `55 8B EC 83 EC 0C 80 7D 08 00 53 56 57 8B D9 74 19 F3 0F 10 83 2C 08 00 00 0F 2E 83`) | Item = first actor of inventory stack type 0xD (inventory +0x34 / +0x38 stacks: +0x28 type byte, +0x2C / +0x30 actors). Refused if +0x7EC bit 2 (on), bit 1 (story malfunction: UUsePortableEMPState begin 0x761055 plays the malfunction instead), charges +0x800 ≤ 0, or energy +0x82C ≠ max +0x830 (SetActive(1) then turns it off and uses a charge). The item's tick 0x545397 turns it off after the duration and decrements +0x800 (0x5450B0). Unverified: whether the item ticks while not in hand | RE; the CT "Portable EMP" skips the decrement at 0x5450B0 instead |
| AddPoints key | GetProfile **0x51895F** `__thiscall(controller)` (`53 56 57 8B D9 E8 FA A2 27 00 8B F8 8B CF`); profile +0x5C points, +0x60 total earned | Adds `AddPointsAmount` to both, like the challenge reward (0x4ED331 `8B 45 F0 01 43 60 01 43 5C`). Profiles live in a 5-slot array (+0x64) of their manager, matched by profile +0x30 = controller (0x4EB577) | RE; the CT challenge script adds rewards to `[esi+0x5C]` / `[esi+0x60]` |

Not added:
- No Recoil / No Spread: the CT's "No Recoil" zeroes the current spread `weapon+0xCA0`; ConvictionSights `[Accuracy] Accuracy=100` already removes spread (fire and reticle). No separate camera-recoil value was found.
- Bulletproof / Unlimited Health: same as God mode + RefillHealth.
- One-hit takedowns: melee takedowns already kill in one move. One-shot gun kills would need a damage hook upstream of HealthComponent::ApplyDamage 0x4CFF1B (`__thiscall(float amount)`, component +0x5C owner pawn, +0x50 health; no instigator there).
- RebelMods "Unlimited Money": not in the downloadable table (it only holds No Reload); Conviction has no money besides P.E.C. points.
- Challenge unlocks (CT "Online / All Challenges"): done on the Ubisoft exe as `CompleteChallenges` (see [below](#profile-pec-inventory-and-challenges-ubisoft-exe-read-from-code-retail-addresses-not-mapped-yet)).

### Unlock addresses (for later, need the game running)

| What | Where |
|---|---|
| Uniform upgrades | pawn +0x1310 object: +0x64 armour, +0x68 ammo, +0x6C gadget capacity; bits 1 / 2 / 4 = levels 1–3. Raisers 0x5AA2BE / 0x5AA2E4 / 0x5AA309 (console `UNIFORMUPGRADE ARMOUR / AMMO / GADGET`). Max carry adds 0x5AA3BB when the object exists (0x576793) |
| Weapon / uniform upgrade unlock | Upgrade buy 0x77B880: interface `0x5189E4(controller)`, vtable +0x70(weaponType `[weapon+0x7F4]`, upgradeType `[upgrade+0x7DC]`) for a weapon upgrade, +0x6C(`[page+0x68]+0x56D`, index+1) otherwise. Lock query: interface +0x88 (see [bench-upgrades.md](bench-upgrades.md)) |
| P.E.C. points | profile +0x5C current, +0x60 total earned; both zeroed at 0x4EC735 / 0x4ED547 |
| Dev console handler | `AEchelonLevelInfo::Exec` 0x59877D (vt 0x1000FB4 +0x4C8, `(const TCHAR* cmd, FOutputDevice&)`, ret 8): `ADD GRENADE FRAG/EMP/FLASH/STICKY/HE/SMOKE/GAS` (5 × SpawnActor + 0x5776F1), `ADD PROX`, `STICKYCAM`, `DETONATOR`, `MIRRORCAM`, `SNAKECAM`, `EMP` / `PORTABLE EMP` (+5 charges if carried), `SONARGOGGLES`, `KEVLARVEST`, `WEAPONUPGRADE`, `WEAPON`, `UNIFORMUPGRADE`, `RETRIBUTION`, `MARKMAX`, `ENEMY_INVINCIBLE` … Not called by the mod |
| Level-wide unlimited ammo | LevelInfo +0xC84 bit 0x10000000 (second test in 0x53CEBF, its only reader) |

## Cheat Engine tables

Credit: **GrandPa**'s table, posted by STN on FearLess Revolution ([t=2191](https://fearlessrevolution.com/viewtopic.php?t=2191), `Conviction_game.CT`, made for 1.03, AOB based; the post credits Team BReWErS for Bulletproof and Screw It for Undetectable), and **RebelMods**' table ([t=29027](https://fearlessrevolution.com/viewtopic.php?t=29027), `conviction_gamefrf.CT`, holds only "No Reload"). Neither table is included here; the mod re-implements the effects. Every AOB below matches exactly once in the retail 1.04 exe; addresses are absolute VAs.

| Entry | Address | AOB | Structure fact / patch |
|---|---|---|---|
| Bulletproof | 0x5104A3 | `8B 39 8B 88 68 06 00 00 E8` | Health = float `[[eax+0x668]+0x50]`; the script writes 1750 |
| Lock Ammo | 0x53F94D | `75 06 FF 8B 2C 08 00 00` | `jne` → `jmp`: skips `dec [ebx+0x82C]` (magazine) |
| No Reload (RebelMods) | 0x53F94F | `FF 8B 2C 08 00 00` | nops the same `dec` |
| No Recoil | 0x53E28B | `F3 0F 11 86 A0 0C 00 00` | float `[esi+0xCA0]` = the weapon's current spread, not recoil (see [sights-accuracy-fov.md](sights-accuracy-fov.md)) |
| Execute On | 0x774238 | `7E 03 33 C0 40 C3` | nops the `jle` of CanExecute (tokens `[ecx+0x5C]`) |
| Lock Points | 0x77B95D | `75 06 8B 46 74` | `jne` → `jmp`: upgrade price not subtracted |
| Undetectable (primary) | 0x697433 | `0F 8E C6 08 00 00 8B` | Patched to `E9 C7 08 00 00 90` (skips the vision target loop) |
| Undetectable (secondary) | 0x6BA9EE | `75 65 8B 46 74` | Patched to `EB 65` (skips first detection) |
| Portable EMP | 0x5450B0 | `FF 8B 00 08 00 00` | Patched to `EB 04` (skips the charge decrement at `[ebx+0x800]`) |
| Online Challenges / All Challenges | 0x4CD517 | `80 79 30 03 5F` | See below |

### Challenge record (`ecx` at 0x4CD517)

| Offset | Meaning |
|---|---|
| +0x30 | byte status / level: 0, 1, 2; **3 = completed** |
| +0x33 | byte, set to 4 on completion |
| +0x34 | byte: 0 = single-stage ("sng") challenge |
| +0x35 | byte challenge id. "Online Challenges" only touches ids 0x13, 0x14 and 0x27 |
| +0x36 | byte |
| +0x3C | int, set to -1 on completion |
| +0x40 + 4·n | per-stage values (`[ecx+eax*4+40]`, with eax = +0x34) |
| +0x48 → +0x58 | progress copy |
| +0x4C | single-stage reward points |
| +0x54 | level-2 reward points (levels 0 and 1 are hard-coded as 1400 and 1000 in the script) |
| +0x58 | current progress |

When the script completes a challenge it also adds the reward to `[esi+0x5C]` and `[esi+0x60]` (the profile's P.E.C. point totals).

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: pawn / controller / profile fields, job layouts and vtable slots); the rest were not re-checked. ConvictionCheats supports both builds (`mods/Cheats/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- IsGodMode 0x4AA5F6 is 0x4AA9EC; all its callers in the table call it there. The UEPLSEQJob vtables moved +0x58, and execute is still slot +0x60.
- Not mapped: the two perception tests 0x64CAB8 / 0x64DE29 (no `+0x680 & 0x2000000` test nearby; the third, 0x65AF33, is 0x65B1D2), and the challenge / profile helpers 0x4EB577 / 0x4EC735.

| retail | Ubisoft | how |
|---|---|---|
| 0x4A5558 | 0x4A5949 | slot |
| 0x4AA5F6 | 0x4AA9EC | map |
| 0x4AA63F | 0x4AAA35 | map |
| 0x4AA6F3 | 0x4AAAE9 | nbr |
| 0x4CD517 | 0x4CD8E3 | ref bytes `80 79 30 03 5F`, unique |
| 0x4CFF1B | 0x4D030A | shape health +0x50/+0x60/+0x64 |
| 0x4CFF68 | 0x4D0357 | fn |
| 0x4D1127 | 0x4D1516 | ref `call 0x4AA9EC` (IsGodMode) |
| 0x4D60AF | 0x4D6469 | map |
| 0x4D60CC | 0x4D6486 | fn |
| 0x4D61C9 | 0x4D6583 | map |
| 0x4EB577 | not mapped | |
| 0x4EC735 | not mapped | |
| 0x4ED331 | 0x4ED710 | map |
| 0x4ED547 | 0x4ED926 | nbr |
| 0x5104A3 | 0x510C36 | nbr |
| 0x5148B6 | 0x514F83 | nbr |
| 0x51895F | 0x51902C | map |
| 0x5189E4 | 0x5190B1 | nbr |
| 0x53ACF1 | 0x53B425 | nbr |
| 0x53CEBF | 0x53D5EE | map |
| 0x53E28B | 0x53E9BA | nbr |
| 0x53F944 | 0x540053 | map |
| 0x53F94D | 0x54005C | fn |
| 0x53F94F | 0x54005E | map |
| 0x544886 | not mapped | |
| 0x544EDC | 0x5456DC | map |
| 0x5450B0 | 0x5458B0 | fn |
| 0x545397 | 0x545B97 | shape +0x64C call, +0x7FC |
| 0x555576 | 0x555C9A | ref `call 0x4AA9EC` (IsGodMode) |
| 0x569FF6 | 0x56A73A | ref `call 0x4AA9EC` (IsGodMode) |
| 0x56A722 | not mapped | |
| 0x56D3D6 | 0x56D8FD | nbr |
| 0x576793 | 0x576CDC | nbr |
| 0x5776F1 | 0x577C3A | nbr |
| 0x59877D | 0x598A7C | slot |
| 0x59EB2E | 0x59EE13 | call stat event |
| 0x5A949F | 0x5A96BC | map |
| 0x5AA2BE | 0x5AA4DB | nbr |
| 0x5AA2E4 | 0x5AA501 | nbr |
| 0x5AA309 | 0x5AA526 | nbr |
| 0x5AA3BB | 0x5AA5D8 | nbr |
| 0x64CAB8 | not mapped | |
| 0x64DE29 | not mapped | |
| 0x65AF33 | 0x65B1D2 | shape `test [eax+0x680], 0x2000000` |
| 0x6973D3 | 0x69766D | nbr |
| 0x697424 | 0x6976BE | map |
| 0x697433 | 0x6976CD | map |
| 0x6BA959 | 0x6BADF9 | nbr |
| 0x6BA9E5 | 0x6BAE85 | map |
| 0x6BA9EE | 0x6BAE8E | map |
| 0x6F4259 | 0x6F45F1 | nbr |
| 0x6F5993 | 0x6F5D2B | nbr |
| 0x6F7658 | 0x6F79F0 | nbr |
| 0x6FAE4D | 0x6FB1E5 | nbr |
| 0x7054B6 | not mapped | |
| 0x705595 | not mapped | |
| 0x714A35 | 0x714D0C | shape `or [eax+0xA3C], 0x1000000` |
| 0x71E3CA | not mapped | |
| 0x721527 | 0x721844 | slot |
| 0x7215C0 | 0x7218B3 | slot UEPLSEQJobPlayerForceGunUp execute +0x60 |
| 0x7215ED | 0x7218FD | slot |
| 0x721B6C | 0x721E5F | shape job bits 0x400/0x8000 |
| 0x74F3A0 | not mapped | |
| 0x7523AA | 0x752724 | shape `or [eax+0xA3C], 0x1000000` |
| 0x75DD1C | 0x75E05C | shape `or [eax+0xA3C], 0x1000000` |
| 0x761055 | 0x76139D | map |
| 0x764228 | 0x764575 | nbr |
| 0x7645A5 | 0x7648F2 | nbr |
| 0x7645E7 | 0x764934 | nbr |
| 0x764631 | 0x76497E | nbr |
| 0x76467B | 0x7649C8 | nbr |
| 0x7646BD | 0x764A0A | nbr |
| 0x7646FF | 0x764A4C | nbr |
| 0x77422A | 0x77457E | map |
| 0x774238 | 0x77458C | fn |
| 0x774587 | 0x7748DB | map |
| 0x77B880 | 0x77BD0A | shape page+0x74, profile+0x5C/+0x88 |
| 0x77B954 | 0x77BDDE | map |
| 0x77B95D | 0x77BDE7 | map |
| 0x784F0A | 0x785257 | ref tail-jumps to the stash refill 0x5A96BC |
| 0x796F8A | 0x797210 | map |
| 0xF5977C | 0xF597B4 | vt |
| 0xF5989C | 0xF598D4 | vt |
| 0xF6DB44 | 0xF6DB7C | vt |
| 0x1000FB4 | 0x1000FEC | map |
| 0x1004C68 | 0x1004CA0 | str |
| 0x1004C7C | 0x1004CB4 | str |
| 0x1098C74 | 0x1098CCC | vt |
| 0x1098D04 | 0x1098D5C | vt |
| 0x10A9A9C | 0x10A9AF4 | map |
| 0x10B7FEC | 0x10B8044 | map |
| 0x1420864 | 0x1421924 | glob |
| 0x142DFC4 | 0x142F084 | map |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `fn` = same offset inside a mapped function, instruction boundary checked; `slot` = read from the Ubisoft vtable slot; `vt` = the class's RTTI vtable; `call` = called from a function this note names, at its neighbours' delta; `ref` = read out of matched Ubisoft code; `shape` = the only function nearby with the struct offsets / constants the note gives (checked by hand, not byte-checked); `glob` = global used by a function this note names, at the usual .data delta; `str` = the string; `not mapped` = not located in the Ubisoft exe.

### Profile, P.E.C. inventory and challenges (Ubisoft exe, read from code; retail addresses not mapped yet)

ConvictionCheats `[Cheats] UnlockAll` / `CompleteChallenges` use this (Ubisoft Connect only). These addresses have no retail pair yet, so they are only here, not in [ubi2015-addresses.md](ubi2015-addresses.md).

**Challenge manager** (`UEChallengeManager`, vtable 0xF5FB54; `[engine+0x268]`, getter 0x7957F8): five profile slots at +0x64 (vtable +0xA8 0x4EB1D0 by index, 0x4EB95C by controller = profile +0x30). Class pointers set up at 0x4EC109: +0x2C `EChallengeProfile`, +0x3C `EChallengeProfileExternal`, +0x30 `EPECInventory`, +0x88 `EPECInventoryManager`. GetProfile(controller) 0x51902C returns the local one; 0x5190B1 = its P.E.C. inventory (profile vtable +0x5C).

**Profile** (`UEChallengeProfile` 0xF5FC84, `UEChallengeProfileExternal` 0xF5FD3C):

| off | what |
|---|---|
| +0x30 | controller |
| +0x44 | P.E.C. inventory (vtable +0x5C 0x43163F) |
| +0x48 | stats object |
| +0x4C / +0x50 | challenge and achievement objects (data / count) |
| +0x5C / +0x60 / +0x64 | points / total earned / a third total (0x4ED5FA adds to it) |
| +0x7C | flags (bits 1, 3 from the save) |

Load 0x4ED250 (vtable +0x60): name, +0x60, +0x5C, a flag byte, the inventory (0x4F1535), every object's vtable +0x170 (with the second argument set, objects whose +0x184 returns 1, the achievements, are skipped), stats.

**P.E.C. inventory** (`UEPECInventory` 0xF623BC): seven record lists. Flags bit 0 = unlocked; the lock queries return `~flags & 1`, and "no record" counts as unlocked. Stored as one bit per record (load 0x4F1535 → 0x4F0C96 and the other list readers; save 0x4F15ED → 0x4F093D and the other packers).

| list (data / count) | record | key | flags | setter (vtable) | lock query (vtable) | what |
|---|---|---|---|---|---|---|
| +0x68 / +0x6C | 0x1C | byte 0 | +0x0C | +0x5C 0x4F16A5 | +0x78 0x4F0404 | uniforms (menu 0x782108: character +0x388) |
| +0x58 / +0x5C | 0x14 | byte 0 | +0x08 | +0x60 0x4F16EF | +0x7C 0x4F042F | weapons (weapon +0x7F4) |
| +0x78 / +0x7C | 0x10 | byte 0 | +0x04 (bit 1: query 0x4F045A) | +0x64 0x4F1739 | +0x80 0x4F0485 | gadgets / items (item +0x56D) |
| +0xA8 / +0xAC | 0x18 | bytes 1, 0 | +0x08 | +0x68 0x4F1783 | +0x8C 0x4F0516 | uniform variants (menu 0x7834A4: character, index + 1) |
| +0xB8 / +0xBC | 0x18 | bytes 1, 0 | +0x08 | +0x74 0x4F17DA | +0x90 0x4F0549 | uniform accessories (menu 0x78351D) |
| +0x88 / +0x8C | 0x14 | bytes 1, 0 | +0x08 | +0x6C 0x4F1831 | +0x84 0x4F04B0 | gadget / uniform upgrades (buy: item +0x56D, index + 1) |
| +0x98 / +0x9C | 0x14 | bytes 1, 0 | +0x08 | +0x70 0x4F1888 | +0x88 0x4F04E3 | **weapon upgrades** (weapon type, upgrade type; see [bench-upgrades.md](bench-upgrades.md)) |

Finders: 0x4F027B, 0x4F02AA, 0x4F02D9, 0x4F0308, 0x4F0347, 0x4F0386, 0x4F03C5. Each setter also stamps the record (0x4EB23C, local time as FILETIME) and sends event 0x17 to the inventory's listener `[+0xE4]` (0x4F100E). "Variants" and "accessories" are guesses from the uniform menu's use; the co-op player data has head / torso / legs / hands / feet selections with textures, and accessories 1–3.

**Challenge objects** (`UEChallengeBase` 0xF4D92C; every `UEChallenge*` class overrides only +0x164 init, BulletCount also +0x170 to save one more field):

| off | what |
|---|---|
| +0x2C | flags: bit 0, bit 3 (+0x17C), bit 1 (+0x180), bit 2 = reward pending |
| +0x30 | byte level 0..3 (3 = done) |
| +0x33 | byte state: 0..3 progress band, 4 = done |
| +0x34 | byte stages: 2 if threshold 3 or 2 is set, else 0 (single stage) |
| +0x35 / +0x36 | byte id / category |
| +0x3C | +0x15C result |
| +0x40 / +0x44 / +0x48 | progress thresholds (definition +0x00 / +0x04 / +0x18) |
| +0x4C / +0x50 / +0x54 | rewards (definition +0x08 / +0x0C / +0x10) |
| +0x58 | progress: the only field the load reads (vtable +0x170 0x4CD79F, which then recomputes; BulletCount also reads +0x60). The save side was not read |

Vtable: +0x154 level from progress 0x4CD5F7 (first threshold above it, else 3), +0x158 state 0x4CD613, +0x168 recompute 0x4CD755, +0x16C reset 0x4CD78C, +0x178 reward 0x4CD7BF (state 1 at level 1 / 2 pays +0x4C / +0x50; done pays `[+0x4C + 4·stages]`, so +0x4C or +0x54), +0x184 returns 1 on achievements (`UEAchievement*`, same list), +0x194 returns 1 on challenges. The profile pays the reward into +0x60 / +0x5C at 0x4ED710 and sends stat event 5.

Console commands (the exec around 0x79D3xx): `RESETCHALLENGES` (0x79D396, manager vtable +0xD0), `CHALLENGES +/-/…` (0x799C36), `UNLOCKMAPS` (0x79CDFD → 0x790B62; also the `-UNLOCKMAPS` command line 0x442FAB, which sets `+4` of the map list object). Not used by the mods.
