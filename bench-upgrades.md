# Weapon upgrades / attachments (ConvictionBenchUpgrades)

Source: `mods/BenchUpgrades/`. History: a first version that skipped the apply call for every give left field pickups bare and upgraded both guns at a stash (0 -> 2, 0 -> 3 attachments), but respawn and checkpoint loadouts came out bare too. The current version keys on the pickup states instead (below).

## Weapon upgrade fields (ABasicWeapon)

| Offset | Meaning |
|---|---|
| +0x7F4 | byte `m_eWeaponType` (WPT_*), passed to the profile lock query |
| +0xD90 / +0xD94 | supported upgrade classes (`m_SupportedUpgrades` in weapontuning.ini) / count |
| +0xDA0 / +0xDA4 | attached upgrade instances, one slot per supported class (null = not attached) / count |

Upgrade class +0x24 (`piVar[9]`) = its class; +0x1C0 → default object, +0x7DC byte = upgrade type (WUT_*).

## Functions (thiscall, ecx = weapon)

| Address | What |
|---|---|
| **0x53ED77** | ApplyProfileUpgrades(pawn, removeLocked), `ret 8`. Profile = 0x5189E4 after 0x558161 on the pawn; profile vtable +0x88(weaponType, upgradeType) != 0 means locked. Unlocked and not attached → 0x53EC45(index). removeLocked=1 also detaches locked ones (+0x6D0, then level destroy) |
| 0x53EC45 | Spawn the upgrade class at index (level vtable +0xA4) → 0x53EC0A attach (stores in +0xDA0, 0x53D6AD mesh attach, upgrade +0x6CC) |
| 0x53E9EC | Reattach existing instances (0x53D6AD each); returns 1 if there were any |
| 0x53D62F / 0x53D672 | find attached instance by class / free slot for class |
| **0x53F53C** | ABasicWeapon::GiveTo, vtable +0x4E4. For a player pawn: `if (!0x53E9EC()) 0x53ED77(owner, 0)` (call at **0x53F5A4**). So every pickup by the player gets the profile's unlocked upgrades unless it already has some |
| 0x53EA44 | vtable +0x4F0: 0x53DC66 (detach + destroy instances whose +0x46C 0x4A46CF "alive" test fails, clear the slot), then reattach |
| **0x5A9CCA** | Player inventory serialize (this = inventory, pawn +0x11F4; inventory +0x2C pawn, +0x48/+0x4C the two guns). Archive +0x14 == 0: loading. On load each gun is the saved object or a fresh spawn of its class, then 0x53ED77(pawn, 0) (call at **0x5AA226**). Only caller: AEPlayerPawn vtable +0x540 (0x575011), call at **0x575078** |
| 0x779EB7 | Stash rack display weapon: 0x53ED77(…, 1) (direct call 0x779EDC), from UEPLArmoryPage |
| 0x77BD83 | Buy an upgrade at the stash: spawns it on the rack weapon and on a carried gun of the same type |

## Weapon stash

- `UUseWeaponStashState` vtable **0x10A8214**: +0x98 0x762FC5 can-enter ("WeaponStash"), **+0xA4 0x763148 begin**, +0xA8 0x7626FB tick (stick), **+0xAC 0x7627F9 end** (`WEAPON_STASH_END`, ends with `jmp [stash+0x4A0]`), +0xBC 0x762BFC input (SelectUp/Down/Left/Right, SelectItem, Upgrade, Equip → stash +0x4C0, PrevPage/NextPage). State +0x5C = player pawn, +0x120 = AEPLWeaponStash (vtable 0x10B1144).
- Armory pages `UEPLArmoryPage` (0x10A9CE4) slot +0x60 0x77C384 handles pending flags (buy upgrade / refresh rack).

## How the player gets guns (from the first version's log)

- Respawns and ConvictionCheckpoints jumps make a new player pawn and give it its loadout through GiveTo (both guns in the same millisecond). The inventory serialize 0x5A9CCA / 0x575078 never ran during a session with about 12 respawns, so checkpoints don't go through it.
- The loadout follows the stash choice: after taking a Desert Eagle, respawns gave Desert Eagle + UMP45.
- Field pickups (one gun at a time) happen in one of two states:
  - `UPickUpState`, vtable **0x10A951C**. Slots: +0x98 0x76729C can-enter ("Pickup"), **+0xA4 0x76788E begin**, **+0xAC 0x767175 end**, +0x144 0x767C53 anim event (→ swap 0x767AF9 / 0x767A9A, or add 0x577861). State +0x130 = target.
  - `UAutoPickUpState`, vtable **0x10A9164**. Slots: **+0xA4 0x766400 begin** (adds the gun itself via 0x5776F1, or takes its ammo), **+0xAC 0x766244 end**.

## ConvictionBenchUpgrades

- Call 0x53F5A4 → Hook_GiveApply: the gun stays bare only when the receiving pawn is in UPickUpState or UAutoPickUpState and not at a stash. "In the state" means between begin and end, or inside either call. A pickup state that never ends times out after 8 s.
- Every other give gets the retail apply: the map-load loadout, a respawn, a checkpoint load or jump, the stash. A respawn makes a new pawn, so an old pickup state never matches it.
- The begin/end of the stash, pickup and auto-pickup states are hooked through their vtable slots. Each open state is keyed by its pointer and its pawn (state +0x5C).
- Stash begin/end: 0x53ED77(pawn, 0) on both carried guns (`UpgradeCarriedGuns=1`).
- An earlier save record (a `.state` file, KeepAfterLoad and hooks at 0x575078 / 0x5AA226) was dropped.
- Confirmed in game: field gives happen inside the pickup state window (`field pickup ... stays bare`).
- A dropped gun can come back with no instances: in game, an SC3000 with 2 attachments was swapped for a UMP45 and picked up again 1 s later, and GiveTo reached the apply (0x53E9EC found none). Which path empties the slots is not pinned down: only 0x53DC66 and 0x53ED77(removeLocked=1) clear them. Retail hides it by applying the profile on every pickup.
- So guns carried with attachments are remembered for the level (pointer + vtable + a mask of filled slots): carried guns at pickup state begin, and every gun after an apply. A remembered gun on a field pickup gets exactly those slots back through 0x53EC45(index) (`picked up again`); the profile apply only if none could be put back.
- The profile apply was wrong for a gun taken from a guard: it swapped the guard's set (G36C HollowPoint + Scope2X) for the profile's after a drop and re-pickup (2026-11-13).
- The open-state and kept-gun tables are emptied by `scc::LevelWatch` (map load, LevelInfo change, level time going back on a checkpoint load), not by the LevelInfo pointer alone: a new map's LevelInfo can land at the old address.
- Enabled 1 → 0 in ConvictionReload, offline only: both carried guns of every player pawn (LevelInfo 0x592735 → +0x7FC GameInfo → +0x3C0/+0x3C4 controllers → +0x388 pawn) get 0x53ED77(pawn, 0), so field pickups don't stay bare. Not from the INI watcher (it runs inside gives).

## How to verify

1. The log `scripts\.log\ConvictionBenchUpgrades.log` shows `Hooks installed`.
2. Map load, respawn, checkpoint jump: two `given (spawn / load)` lines, and the guns have their attachments.
3. Take a gun off a guard, or walk over one: `field pickup: ... stays bare`.
4. Open a stash: `stash open: slot N ... attachments 0 -> K`.
5. Drop the upgraded gun and pick it up again: it keeps its attachments (`picked up again`, or no line if the instances survived the drop).

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: profile / armory-page / state fields and vtable slots); the rest were not re-checked. ConvictionBenchUpgrades supports both builds (`mods/BenchUpgrades/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- State vtables on Ubisoft: stash 0x10A826C, pickup 0x10A9574, auto-pickup 0x10A91BC, UPlayerActionSelector 0x10A912C. Their begin / end functions are rated weak in the map: the short patterns match several functions, and only the vtable slot ties them down. SpawnUpgrade, ApplyProfileUpgrades and GiveTo are 0x53F374 / 0x53F4A6 / 0x53FC6B.

| retail | Ubisoft | how |
|---|---|---|
| 0x4A46CF | 0x4A4AC8 | slot |
| 0x5189E4 | 0x5190B1 | nbr |
| 0x53D62F | 0x53DD5E | nbr |
| 0x53D672 | 0x53DDA1 | map |
| 0x53D6AD | 0x53DDDC | nbr |
| 0x53DC66 | 0x53E395 | nbr |
| 0x53E9EC | 0x53F11B | map |
| 0x53EA44 | 0x53F173 | nbr |
| 0x53EC0A | 0x53F339 | map |
| 0x53EC45 | 0x53F374 | map |
| 0x53ED77 | 0x53F4A6 | map |
| 0x53F53C | 0x53FC6B | map |
| 0x53F5A4 | 0x53FCD3 | map |
| 0x558161 | 0x55882D | nbr |
| 0x575011 | 0x57555A | nbr |
| 0x575078 | 0x5755C1 | nbr |
| 0x5776F1 | 0x577C3A | nbr |
| 0x577861 | 0x577DAA | nbr |
| 0x592735 | 0x592CA9 | map |
| 0x5A9CCA | 0x5A9EE7 | nbr |
| 0x5AA226 | 0x5AA443 | nbr |
| 0x7626FB | 0x762A43 | nbr |
| 0x7627F9 | 0x762B41 | map |
| 0x762BFC | 0x762F49 | slot |
| 0x762FC5 | 0x763312 | slot |
| 0x763148 | 0x763495 | map, weak |
| 0x766244 | 0x766591 | map |
| 0x766400 | 0x76674D | map |
| 0x767175 | 0x7674BD | map, weak |
| 0x76729C | 0x7675E4 | slot |
| 0x76788E | 0x767BD6 | map, weak |
| 0x767A9A | 0x767DE2 | call called from the anim event 0x767F9B |
| 0x767AF9 | 0x767E41 | nbr |
| 0x767C53 | 0x767F9B | slot |
| 0x779EB7 | 0x77A341 | ref contains the call 0x77A366 |
| 0x779EDC | 0x77A366 | ref call to 0x53F4A6 (0x53ED77) |
| 0x77BD83 | 0x77C20D | nbr |
| 0x77C384 | 0x77C80E | slot |
| 0x10A8214 | 0x10A826C | map |
| 0x10A9164 | 0x10A91BC | map |
| 0x10A951C | 0x10A9574 | map |
| 0x10A9CE4 | 0x10A9D3C | vt UEPLArmoryPage |
| 0x10B1144 | 0x10B119C | vt |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `slot` = read from the Ubisoft vtable slot; `vt` = the class's RTTI vtable; `call` = called from a function this note names, at its neighbours' delta; `ref` = read out of matched Ubisoft code.

## Taking attachments off (ConvictionAttachments, Ubisoft exe)

Read from the Ubisoft exe; retail addresses not mapped yet. Source: `mods/Attachments/`. Not tested in game.

- **Owning = equipped.** Buying (page 0x77BD0A) sets the weapon-upgrade record's bit 0 (P.E.C. inventory list +0x98, see [cheats.md](cheats.md)) and the price to -1; nothing stores "equipped". Every attach path asks the inventory's lock query (vtable +0x88) inside ApplyProfileUpgrades 0x53F4A6 (the call at **0x53F518**): GiveTo 0x53FCD3, inventory 0x5AA443, and the stash rack refresh **0x77A341** (thiscall(page, weapon); `ApplyProfileUpgrades(weapon, [page+0x30]+0x5F0, 1)`, skipped when `[0x13A3238]` is set). A gun taken from the stash copies the rack's attachments (0x77A979: 0x53F409 has-class, then 0x53F374 spawn). Buying spawns on the rack and on carried guns of the same type (0x77C20D: inventory `[[page+0x30]+0x5F0]+0x11F4` +0x48, two slots).
- **Armory page HUD data** 0x77AA4F (thiscall(page, data), called at 0x785D40 = AEPLWeaponStash vtable slot +0x4BC, and 0x787476): per upgrade box a state byte at data +0xD8 + i, 0 = for sale, 2 = owned (0x77ACAA from the record, 0x77AE5E from the lock query); price at data +0x8C + 4·i, -1 when owned. Page: +0x30 user, +0x34 / +0x5C rack slots / selected, +0x68 item, +0x70 selected box, +0x74 its price, +0x88 flags.
- **HUD glue** (the stash's Flash page, 0xD9CE40..0xD9D320; +0x124 weapon mode, +0x128 gadget mode, +0x1D4 the state bytes, +0x170 the selection): box label "Equipped" for state 2, cost for 0. Button: state 0 "Buy", state 1 "Equip" (weapon / gadget mode: "Sell", jump **0xD9D073**), state 2 "Unequip" (weapon / gadget mode: no button, jump **0xD9D124**). The game never makes state 1 for weapon upgrades, so "Sell" is unused.
- **Stash input "Upgrade"** (state input 0x76A2AD): rack object = 0x785C67(stash), `call 0x784D4D` (**0x76A2D5**) → page 0x77C597 "can buy" (item set, price ≥ 0, affordable); 0 means nothing happens but the input counts as handled (0x76A125 returns 1). Then stash vtable +0x4C0(1) does the buy. A Flash click on the button (cmd 200, jump table 0xD817D1) sends "Upgrade" when `[hud+0x428]` is set, and "Equip" if that returns 0 (not traced further).

ConvictionAttachments answers "locked" at 0x53F518 for the pairs (weapon type, upgrade type) the player took off, shows them as state 1, patches the two jumps for Equip / Unequip buttons, and toggles an owned box on the Upgrade input (or its key). On the next engine tick it refreshes the rack with 0x77A341 and detaches (as 0x53F546) or spawns (0x53F374) the attachment on carried guns of that type. Off in networked sessions. Known gap: ConvictionBenchUpgrades puts remembered slots back on a re-picked gun through 0x53F374 directly.
