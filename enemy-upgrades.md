# Guard attachments (ConvictionEnemyUpgrades)

Source: `mods/EnemyUpgrades/`. Weapon upgrade fields and the player apply path: [bench-upgrades.md](bench-upgrades.md).

## Retail

- GiveTo 0x53F53C only touches upgrades for a player owner (`+0x64 & 0x100000`). Guards' guns never get any.
- NPC pawns: `+0x68 & 0x4000` (the damage code tests `& 0x14000`). Player `+0x68 = 0x2018`, NPC corpse `0xE018`.
- 0x53EC45 (thiscall, index, ret 4) spawns `+0xD90[index]` through XLevel (+0x134) vtable +0xA4 and attaches it. It works with any owner. The laser's on-attach (+0x6CC 0x54E27F) switches the beam on when the weapon has an owner.

## How guards get their guns

- Not through GiveTo 0x53F53C: v1 hooked it and logged nothing for guards in Hunter C01 (2026-11-13), while the player's gives went through it.
- **0x55D631** AEPawn equip, `thiscall(pawn; item, attach, bone)`, `ret 0xC`, prologue `53 8B 5C 24 08 56`. It calls 0x55D3C8, which attaches the item and ends with item vtable +0xFC(pawn) (SetOwner). For a weapon (`item +0x574 & 4`) it then sets pawn **+0x664** = current weapon, and for an NPC (`+0x68 & 0x4000`) tells the controller (+0x3D0, vtable +0x4C0). Callers: 0x4BFEC1 (AI pawn equip, next to its drop-weapons 0x4BF57C), 0x4D978E (an inventory record: +0x44 item, +0x3C attach), 0x61B794.
- Weapon begin-play **0x5427C4**: serial `+0xE18` = a counter (`[[LevelInfo]+0x7FC]+0x418`, LevelInfo from 0x592735, read at 0x5427CD)++, which restarts every map, then vtable +0x72C **0x5413D2**, which sizes the slot array `+0xDA0/+0xDA4` to the supported count.
- Live scan of the running game (read-only), Hunter C01 area 4: 11 `AGI_Gun_*` owned by `AEAIPawn` (`+0x64 0x200000`, `+0x68 0x6018`), all with 0 attachments. Live guards point at theirs from pawn +0x664. Guns with serial 0 also had 0 slots (begin-play never ran). Turrets: `ATurretFireWeapon` owned by `AESecurityDevicePawn` (`+0x68 0x32018`, 10 supported, 0 slots).

## What each upgrade does for an NPC

| Upgrade | Overrides | NPC effect |
|---|---|---|
| Suppressor | +0x6CC 0x54E62B → 0x53F076 | IsSilenced 0x53ED04 is owner-independent (fire 0x53F641 calls it) |
| ExtendedMagazine | +0x6B8 capacity, +0x6CC/+0x6D0 | Capacity 0x53D98D; NPC CanReload 0x53E55B compares against it, so fewer reloads |
| LaserSight | +0x6C0 dispersion, +0x6C8, +0x6CC | Beam on; spread only matters to the player (0x53DFBA returns 0 for NPCs) |
| HollowPointAmmo | +0x6B0 damage by ammo type (0x54DF68) | Only through the player damage formula |
| MatchGradeAmmo, Scope2X/4X | +0x6C4 extra shooting / precision range | Range 0x53D9E5 / 0x53DA38: player formula and max-range check 0x53E370 |
| ReflexSight, GunStock | marking slots / dispersion | None (mesh only) |

## Bullet damage 0x53E593 (ebx = weapon)

- 0x53E5CA: `test [owner+0x68], 0x14000; jne 0x53E697`.
- AI shooter (0x53E697): weapon vtable +0x6EC(distance), ftol 0xDB9D20 → `m_NPCBulletDamage*` (weapontuning_npc, per-map `AICustomParameter_Map_*`). No upgrades.
- Otherwise (0x53E5D6): falloff between 0x53D9E5 (shooting range + upgrades) and +0x808, factor `(+0x80C − 1)·t + 1`, times 0x53D8F5 (ammo damage, max over upgrades' +0x6B0) times +0x850. Weapon fields only, nothing player-specific.
- Later in the function the damage type still tests the shooter's AI flag; only the amount differs between the paths.
- Values: player ammo 200 / 250 / 300 (light / medium / strong), hollow point 230 / 280 / 340, buckshot 230 / 510. NPC table 500 close, 240 medium, 150 minimum (pistols 500 / 250 / 100). Player health 1000, NPC 800.

## ConvictionEnemyUpgrades

- Equip entry hook (6-byte prologue to a trampoline, or chained onto an existing `E9`). After the original, an `AGI_Gun_*` owned by the guard gets N of its supported upgrades, in `Order`. A kind's class is matched by the upgrade type byte of its default object (`[class+0x1C0]+0x7DC`, as the bench reads it). RTTI on the default object never matched (v3 attached nothing). Each gun is handled once (its serial). The list empties on a map load (`scc::LevelWatch`: LevelGen, LevelInfo or level time going back), since serials restart every map.
- Only when the slot count equals the supported count and the slot is empty; capped at what the gun takes (3), one per kind. The attach call 0x53ECCA is guarded against a failed spawn (null).
- Upgrade type byte, from a live scan (Hunter C01, 2026-11-13): 1 ReflexSight and PistolReflexSight, 2 ExtendedMagazine, 4 Suppressor, 5 GunStock, 6 Scope2X, 7 Scope4X, 8 HollowPointAmmo, 9 MatchGradeAmmo. 3 = LaserSight by elimination: no gun in the installed `update\weapontuning.ini` supports a laser.
- N: FirstMission → LastMission over story 01..11 (and C01..C05) in the story modes (session mode 0 / 2), OtherMaps elsewhere (Hunter on C01 too), +LateBonus at level time ≥ LateAfter. The fraction is a deterministic roll from (map name, gun serial).
- PlayerDamage: the jne at 0x53E5D0 is replaced with a jmp to a stub. A guard's gun takes 0x53E5D6, others 0x53E697.
- Map name: session map id → map list (+0x44), or outside networked sessions the last `UMDS\*.umd` opened.
- Co-op: off when networked unless Coop=1. All inputs are sim state (session map, gun serial, level time).

## How to verify

1. The log shows `Hooks installed` and `Map: 01_Market (from session|file)`.
2. Guards' guns: `guard gun #<serial> <gun> (t=..): k of n (gun takes 3) -> LaserSight, ...`, with the attachments visible on the gun. `slots not ready` means the gun had no slot array at equip.
3. A guard with a laser shows a beam; a suppressed guard's shots sound suppressed.
4. Damage: compare health lost per hit with PlayerDamage 0 and 1. Up close it should be about half.
5. Take a guard's gun: it keeps his attachments.

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: weapon / inventory fields (+0xDA0 / +0xDA4, +0xE18, record +0x3C / +0x44) and vtable slots (+0x6B0, +0x6CC, +0x72C)); the rest were not re-checked. ConvictionEnemyUpgrades supports both builds (`mods/EnemyUpgrades/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- `ftol` 0xDB9D20 is the CRT's `_ftol2_sse`, 0xDB9CA0 on Ubisoft. It tests the SSE2 flag `[0x14A6E00]` first and has 768 callers. CRT code moved by a constant per block (+0x70, −0xA0, −0x120, here −0x80).

| retail | Ubisoft | how |
|---|---|---|
| 0x4BF57C | 0x4BF979 | nbr |
| 0x4BFEC1 | 0x4C02BE | nbr |
| 0x4D978E | 0x4D9B5F | shape +0x3C/+0x44 |
| 0x53D8F5 | 0x53E024 | nbr |
| 0x53D98D | 0x53E0BC | map |
| 0x53D9E5 | 0x53E114 | map |
| 0x53DA38 | 0x53E167 | nbr |
| 0x53DFBA | 0x53E6E9 | map |
| 0x53E370 | 0x53EA9F | nbr |
| 0x53E55B | 0x53EC8A | map |
| 0x53E593 | 0x53ECC2 | nbr |
| 0x53E5CA | 0x53ECF9 | map |
| 0x53E5D0 | 0x53ECFF | map |
| 0x53E5D6 | 0x53ED05 | map |
| 0x53E697 | 0x53EDC6 | map |
| 0x53EC45 | 0x53F374 | map |
| 0x53ECCA | 0x53F3F9 | map |
| 0x53ED04 | 0x53F433 | map |
| 0x53F076 | 0x53F7A5 | nbr |
| 0x53F53C | 0x53FC6B | map |
| 0x53F641 | 0x53FD50 | map |
| 0x5413D2 | 0x541AE1 | slot ABasicWeapon +0x72C |
| 0x5427C4 | 0x542EEB | shape +0xE18, +0x7FC/+0x418, vt+0x72C |
| 0x5427CD | 0x542EF4 | fn same offset in 0x542EEB |
| 0x54DF68 | 0x54E62C | slot AHollowPointAmmo +0x6B0 |
| 0x54E27F | 0x54E943 | slot ALaserSight +0x6CC |
| 0x54E62B | 0x54ECEF | slot ASuppressor +0x6CC |
| 0x55D3C8 | 0x55DA94 | map |
| 0x55D631 | 0x55DCFD | map |
| 0x592735 | 0x592CA9 | map |
| 0x61B794 | not mapped | |
| 0xDB9D20 | 0xDB9CA0 | ref _ftol2_sse: called right after vf+0x6EC in the AI shooter 0x53EDC6; tests the SSE2 flag [0x14A6E00] |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `fn` = same offset inside a mapped function, instruction boundary checked; `slot` = read from the Ubisoft vtable slot; `ref` = read out of matched Ubisoft code; `shape` = the only function nearby with the struct offsets / constants the note gives (checked by hand, not byte-checked); `not mapped` = not located in the Ubisoft exe.
