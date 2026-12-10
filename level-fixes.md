# Level fixes (Deniable Ops maps)

Findings from writing ConvictionLevelFix (`mods/LevelFix/`) and from scanning the eight Deniable Ops maps (`notes/scripts/levelfix-scan/`). Addresses are `Conviction_game.exe` VAs (base 0x400000). Not tested in game yet.

## How the mod applies a fix

- **Hook:** AEchelonLevelInfo vtable **0x1000FB4** slot **+0x554** = `0x594270`, post-hooked.
  - It reads mode `[[LI+0x7FC]+0x3FC]`: 0 SP, 1 Hunter, 2 co-op story, 3 Last Stand, 4 Face-Off, 5 Infiltration.
  - It runs `0x4CD13A(mode)` on every actor of `[LI+0x1028]` (count +0x102C). On co-op levels that tests Availability at obj+0x140 with `0x7E07F6`, then enables (`0x4CD026`) or disables (`0x4CC86B`) the actor.
  - It then calls `SetCurrentGameMode` `0x7C8C29`.
- **Callers:** LoadMap `0x7A0800` (call at 0x7A11F3), plus `0x4EF8C3` / `0x4EF8D5`.
  - LoadMap takes the checkpoint baseline later (0x7A1A6A), so the fixes should be part of the baseline. Unconfirmed in game.
  - The hook can run more than once per level, and a reloaded map can keep its baked meshes. So Move keeps each object's start position by map and name, and always puts it at start + offset (no stacking; a changed offset replaces the old one). The start is taken again when the object is a new one or is no longer where the mod put it.
  - `@modes` may stand anywhere after the action. Move's first three other tokens must be numbers, or the line is skipped. Before this, `Move @12345 0 0 1 X` read the @ token as dx, so the Mafia Club podium lines moved nothing and lost their modes.
- **Map name:** the name of the top outer of LevelInfo's outer, as an FName. The text comes from `0x45BBCC` with `[0x14180B0]`.
- **Actors:** `StaticFindObject 0x44E286(nullptr, LI outer, name, 0)`. The result must have the same outer.
- **Property offsets:** each comes from the UProperty object, at +0x44. `Engine.Actor.Location` must give 0x94 and `Rotation` 0xA0 before `AmbientPlaySound` / `AmbientStopSound` are trusted.
- **Move** works the way USEQJobSetLocation's execute (`0x8AC004`) does:
  1. `0x7E1252(actor; &vec, 0)`
  2. actor vfunc +0xE0
  3. `0x84B330(actor)`
  4. if `[actor+0x29C]` is set, its vfunc +0xBC(1) (physics teleport)
- **Silence:** clears both ambient sound fields, then stops the playing copy the way USEQJobStopSound (`0x8ACF7D`) does: `[GetEngine()+0x48]` vfunc +0x74(actor, sound, 0.0, 0).
- **Disable** clears the mode's Availability bit (actor +0x140; bit per mode from `0x7E07F6`: 0→0, 1→3, 2→4, 3→2, 4→5, 5→1), so later mode passes keep the actor off. If the actor is still enabled (+0xA8 & 2), it then calls the game's own disable `0x4CC86B(actor; 0)`, the call `0x4CD13A` makes for actors of other modes. The offset is checked against UProperty `Engine.Actor.Availability`.
- **Block** calls `AEAccessNode::SetCrossable(0)` (`0x86CB0E`, thiscall, ret 4), the same call `USEQJobSetCrossable` (execute `0x85C7D8`) makes.
  - `m_bCrossable` is +0x3F8 bit 0.
  - For `false`, the call sets the bit and then recomputes both areas' links (`0x86C9EE` → `0x7FB78E` for each area at +0x39C, stride 0x2C, when +0x3E4 is set).
  - `0x7FB78E` reads +0x3E8 bit 0 and +0x3F8 bit 0 of every access node of an area, so the area graph sees the change live.
- **Co-op:** the fixes depend only on map, mode and INI, and are applied at the same point of the load on both PCs. The mod is `server`, because Move, Disable and Block change the simulation.

## Spawner weapon templates

Coop spawners hold their guards' weapons as template actors placed in the level:
- `m_arrStartingInventory` is at +0x3FC, count +0x400.
- The other template arrays are at +0x3B0, +0x3C0, +0x3D0 and +0x410.

When a guard spawns (`0x6AEF07`), the spawner picks a template. It calls the template's vfunc +0x6B0(0) to make a copy, then adds the copy to the pawn's inventory (pawn vfunc +0x6B4, then +0x5C).

- The template itself stays where it was placed.
- Designers keep templates out of sight: above the ceiling, under the floor, or in the void.
- Their zone fields show where they ended up:
  - `currentZoneVis` and `currentZoneOoB` both `LevelInfo0`: outside the map.
  - Either one set to a real zone: inside the map.
  - Vis `LevelInfo0` with an OoB zone set: inside a wall or floor.
- Hiding a template might carry over to the copies, so the mod moves templates instead of hiding them.

### Mafia Club, section 4 (BB3)

- ECoopHunterSpawner_3 (also used by ECoopFaceoffSpawner_3) keeps all 11 templates at floor height z -448: Shotgun500_27-29, UMP45_14-16, G36C_15-18, Frag_21.
- Every other spawner on the map keeps its templates at z 0. Here z 0 is above the ceiling (-296).
- Frag_21 sits at x -14472, past the end of the gun column (-14456), and is the grenade seen sticking out of the wall. It is the only unhidden grenade in BB3 that is not inside a weapon stash.
- Fix: move all 11 templates by +448 in z.

## Ambient sounds of story-only scenes

`DareStudio.Play_Rnd_sfx_JunkieProstitutes` (women's moans and coughs) is the ambience of the co-op story women.

- **Story-mode sources:** sequences se169_spec_WomenOnMattress (ESoundTrigger_21/22/23) and Init_GameMode_Story_2 (ESoundTrigger_14). Both run only in story.
- **Mafia Club BB4:** these actors have it as their own `AmbientPlaySound`, in every mode:
  - SM_C01_Mattress_01_594, _387 and _576 (tag StaticMeshActor_se169_Mattress_C)
  - ESoundTrigger_26, next to the story-only sofa SM_C01_ClubSofa3Seat_02_448
- **Jail (T07, Deniable Ops only), BB0:** six mattresses copied from Mafia Club kept the same sound: SM_C01_Mattress_01_15, _2065, _13, _3, _2 and _471.

## Spawner templates inside the map (fixed)

Deniable Ops spawner templates that sat inside a room, a wall or a floor ("template" = guard weapon template, see above). Each group is moved straight down, under the map, as the DLC maps (T05-T08) keep theirs. The DLC maps keep theirs 2,000-5,400 below the lowest mesh, so the targets here stay in that range and above z -10000:

| Map | Section | Spawner | Templates | Was | Now z |
|---|---|---|---|---|---|
| Mafia Club | 3 (BB2) | Hunter/FaceOff 0 | 11 | corridor, z 0 / 120 | -7500 |
| Mafia Club | 5 (BB4) | Hunter/FaceOff 4 | Shotgun500_35-37 | wall, z -536 | -7500 |
| Embassy | 4 (BB3) | Hunter/FaceOff 3 | 11 | wall, z 880-888 | -9000 |
| Embassy | 5 (BB4) | Hunter/FaceOff 4 | 11 | vis zone 429/471, z 0-1436 | -9000 |
| Bunker | 2 (BB1) | MultiBB Hunter 0 / FaceOff 1 | 11 | wall, z 1288 | -5000 |
| Bunker | 3 (BB2) | Hunter 0 / FaceOff 2 | 10 | vis zone 202, z 35-42 | -5000 |
| Bunker | 4 (BB3) | Hunter 2 | Frag_25 | vis zone 317, z -414 | -5000 |
| Bunker | 5 (BB4) | Hunter 3 / FaceOff 4 | 11 | vis zone 459, z ~1620 | -5000 |
| Research Base | 3 (BB2) | Hunter/FaceOff 0 | 11 | wall, z -2136 | -9000 |
| Research Base | 5 (BB4) | Hunter 2 / FaceOff 4 | 11 | vis zone 371, z -333 | -9000 |

Research Base ECoopSpawner_3-8 also have templates inside the map, but those spawners are story-only (SPC).

## Story doorways walled in Deniable Ops (fixed)

The AI area graph is shared by every mode:
- **Areas:** EAreaNode objects, which have no Availability.
- **Links:** EAccessNode actors, all SPLHCF, each with `m_pLinkedActor` = the door frame.
- **Room points:** EPositionNode actors.

Where a story door becomes a wall in some modes, the link stays crossable, so guards path into the wall. Search points are filtered by mode (some are PLHCF).

C01 strip club, the reported bug:
- At (-14224, 128, -704), the story door DoorFrameObject_19 / GI_NonInteractiveDynActor_281 (SC) leads into Private_Room_03, whose floor is SC.
- In Deniable Ops, SM_C01_CellarWall_03b_34 (PLHF) replaces the door.
- The link AEAccessNode_0_PrivateHall_Private_Room_03 stayed, and so did area 75 (EAreaNode_262: max 2 guards, 1 searching) and EAISearchPoint_55 / _56 (PLHCF).
- Fix: block the link and disable the two search points.

The EAreaNode guard limits were left alone. Large open areas keep the default value, so 0 may mean "no limit".

Found by `walled.py`: an access node whose door frame is unavailable in a mode, with a wall mesh that is available in that mode (and is not in both S and C) within 80 units:

| Map | Access node(s) | Door | Wall in | Fix |
|---|---|---|---|---|
| Mafia Club | 0_PrivateHall_Private_Room_03 | DoorFrameObject_19 (SC) | PLHF | Block + Disable EAISearchPoint_55/_56 |
| Mafia Club | 0/1_lesovsky_office_Garage_Office02 | DoubleDoorFrameObject_11 (SC) | PLHF | Block (both rooms reachable other ways) |
| Mafia Club | 0/1_lockers_gatingpost_fromBB00 | DoubleDoorFrameObject_5 | LF | Block @34 |
| Mafia Club | 0/1_EntranceHall_BB03_Gating | DoubleDoorFrameObject_9 | LF | Block @34 |
| Mafia Club | 0_BB04_Gating_PrivateHall_B | DoorFrameObject_34 | LF | Block @34 |
| Mafia Club | 0_HoldingPens_BB04_Gate | DoorFrameObject_48 | LF | Block @34 |
| Embassy | 0_bb01_Expo1b_bb01_MC07 (monster closet) | DoorFrameObject_6 (SC) | PLHF | Block + Disable PatrolPoint_439 (attraction set BB01_MonsterCloset_6, inside) |
| Embassy | 0_bb01_armory_bb01_security01 | DoorFrameObject_11 | L | Block @3 |
| Bunker | 0_BB1_Link_To_Intel_BB1_Office_3_Room1 | DoubleDoorFrameObject_15 | LF | Block @34 |
| Research Base | EAccessNode_60, 0_BB0_Garage_BB0_Trans01 | DoubleDoorFrameObject_3 | F | Block @4 |
| Research Base | 0/1_EmpLoadingArea_TransitionCorr_04In | DoubleDoorFrameObject_2 | LF | Block @34 |

## Research Base sliding doors in Face-Off (fixed)

BB3 "PlayerDoor" sliding doors are each two copies of C00_SlidingDoor_01, front and back:
- **Story (SC):** front _306 / _307. Their back halves _377 / _378 are based on them and are SCF.
- **Deniable Ops (PLHF):** _389-_392, 208 units higher, i.e. open.

So in Face-Off the closed back halves stand in the doorway under the open doors. Fix: Disable @4 _377 / _378.

## Checked, left alone

- **FakeDynamicOccluder of story-only doors:**
  - Instances: Mafia Club GI_Door_Metal_13 / GI_NonInteractiveDynActor_605, Embassy GI_Door_MonsterCloset_12, Bunker GI_Door_Metal_8 / _9.
  - `m_pRealDynamicOccluder` is +0x388. The class getter `0x4181A0` is used only by class registration and a build pass (`0x47B380`) that makes these actors from dynamic occluders. No runtime code reads them.
  - The Mafia Club and Embassy ones also sit at doorways that are walls in Deniable Ops.
- **Bunker EAccessNode_177 → DoubleDoorFrameObject_1 (SC):**
  - In Deniable Ops this doorway is open: neither the story doors nor the co-op armored doors (_700-705, C) are there, and no wall is either. The link is right.
- **Rally points:**
  - EAICoopSpawnPointGroup `m_pRallyPoint` → co-op-only EAIAttractionPoints: Mafia Club _48 and 13 groups in Research Base.
  - They are 150-1200 units from the group and are used by the story spawners.
- **Conversation and other links:**
  - PatrolPoint `m_CurrentGroupPoint` → co-op-only EAIPatrolConversationPoints: Embassy _741 / _935, Bunker _456.
  - Embassy PatrolPoint_178 `m_pHandAttachment` → GI_NonInteractiveDynActor_3 (C).
  - `m_pCoopSpawnerSpecificPatrolPoint` → co-op points.
  - EZoneInfo view rails / targets (C).
  - The referenced actors still exist, only disabled, so these were left alone. To check in game.

## Wall-damage decals in vanilla sonar (Mafia Club)

`C01_BathWallDecal_02/05/06` (90 placements) use `PKT-COOP_C01-Objects.All.C01_BathWallDecal_01` (plaster torn off down to brick and rebar). Every decal on the map is an `SCX_glass_material` with `IsDecal`. The user confirmed they look normal except in vanilla sonar, where the overlay's DrawVisibleTransparent repaints them. Fixed in ConvictionSonar `[Sonar] SkipDecals` (sonar.md).

l3d GlassMaterial (Impl vtable 0x48EEC, props builder 0xEA02): +0x55 Alpha, +0x58 Spec Fresnel, +0x67 Env Autolink (default 1), +0x68 Receive Shadows (default 0), +0x23 Decal. Setup +0xE645 uploads PS b12..b14 = (Receive Shadows, Env Autolink && view+0x6310, Spec Fresnel < 255) and draws with SRCBLEND ONE.

## Baked meshes: Hide and Move (render bugs)

Most StaticMeshActors are no live actors (C01: 723 of 15,199); they are Lead3DEngine GeomNodes
(vtable Lead3DEngine+0x3F75C, 0x180 bytes each). Found live in Mafia Club Hunter:
- +0x04 is the engine NameCRC of `<package>.<actor name>` (CRC-32 0x04C11DB7, MSB first, lower case,
  final xor). 15,072 of the 15,199 C01 meshes match, no collisions.
- `ResourceDB::GetGeomNode(NameCRC const&, void* ctx)` (export) looks objects up by {crc, ctx = +0x10};
  with a null ctx the key compare (0x18B5B) checks the CRC only.
- +0x44 HGrid, +0x48/+0x50 cell links. `HGrid::RemoveNode(GeomNode*)` (export 0x15546) clears all
  three; `GeomNode::ForceRelocation` (0x1B015) is RemoveNode + SpatialUpdate(grid), which rebuilds the
  bounds (+0xC0 centre, +0xD0 half size, +0xE4 radius) from the world matrix at +0x70 (origin +0xA0).
- The fade bytes (+0xEC geometry, +0xED shadow) are no way to hide a node: UpdateFading, called per
  visible node every frame by the renderer (LeadD3DRender+0x31293), resets them to 0xFF in fade mode 0.
- Mode filtering of story-only nodes is not a node field: they stay in the grid. Not found how yet.

Live actors are hidden with USEQJobSetHide's per-actor step 0x8ABB05 (actor, 1).

Fixes come from the 2026-11-13 content scan (ConvictionModding-work\render-hunt\content).
Left alone: editor-grid blockout walls (might be the only thing closing a gap), partially
overlapping walls and pipes (hiding one opens a gap), mesh variants placed together (which one is
meant is unclear), the Lincoln Memorial garage cars and Printing Press closet doors (scripted pairs?),
doubled light fixtures and screens in Windowless Building (scripts may target them).

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: actor / spawner fields (+0xA8, +0x140 Availability, LevelInfo +0x7FC / +0x3FC) and vtable slots); the rest were not re-checked. ConvictionLevelFix supports both builds (`mods/LevelFix/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- Look-alike functions: the retail pattern for StaticFindObject 0x44E286 also matches 0x44EB44 on Ubisoft, a variant with one more argument. The real one is 0x44EAE1.

| retail | Ubisoft | how |
|---|---|---|
| 0x4181A0 | 0x418D8B | nbr |
| 0x44E286 | 0x44EAE1 | map |
| 0x45BBCC | 0x45C373 | map |
| 0x47B380 | not mapped | |
| 0x4CC86B | 0x4CCC37 | map |
| 0x4CD026 | 0x4CD3F2 | map |
| 0x4CD13A | 0x4CD506 | map |
| 0x4EF8C3 | not mapped | |
| 0x4EF8D5 | not mapped | |
| 0x594270 | 0x59475B | map |
| 0x6AEF07 | 0x6AF1AB | nbr |
| 0x7A0800 | 0x7A095B | slot LoadMap start on Ubisoft (UGameEngine +0x280). 0x7A0800 is not the retail start: the retail site 0x7A0433 (coop-netcode.md) is already inside this function |
| 0x7A11F3 | 0x7A171B | nbr |
| 0x7A1A6A | 0x7A1F92 | map |
| 0x7C8C29 | 0x7C900B | map |
| 0x7E07F6 | 0x7E0C9A | map |
| 0x7E1252 | 0x7E16F6 | map |
| 0x7FB78E | 0x7FBC7B | shape |
| 0x84B330 | 0x84B533 | map |
| 0x85C7D8 | 0x85CA5D | nbr |
| 0x86C9EE | 0x86CC84 | nbr |
| 0x86CB0E | 0x86CDA4 | map |
| 0x8ABB05 | 0x8ABF2C | map |
| 0x8AC004 | 0x8AC42B | nbr |
| 0x8ACF7D | 0x8AD391 | fn its GetEngine call 0x8AD3A0 is the mapped site 0x8ACF8C, +0xF on both builds |
| 0x1000FB4 | 0x1000FEC | map |
| 0x14180B0 | 0x1419170 | map |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `fn` = same offset inside a mapped function, instruction boundary checked; `slot` = read from the Ubisoft vtable slot; `shape` = the only function nearby with the struct offsets / constants the note gives (checked by hand, not byte-checked); `not mapped` = not located in the Ubisoft exe.
