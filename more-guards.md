# More enemies per area (ConvictionMoreGuards)

Source: `mods/MoreGuards/`.

Where the vanilla limits come from:
- The "10 starting / 20 total" are map properties of each Hunter spawner: `m_iInitialWaveNb=10`, `m_iTotalNPCNumber=20` (properties stored in the map packages).
- `m_iMaxActiveNpcs=12` comes from HunterMatchManager.ini.

None of them is an engine cap. Spawned pawns go into TArrays, and the SpawnManager spawns actors on demand.

## AECoopSpawner fields

| Offset | Field |
|---|---|
| +0x38C | Flags: bit0 enabled, bit1 detection reinforcements sent, 0x20 grouped, 0x80 random initial, **0x200 spawn-group caps**, 0x400 reinforce on detection, 0x800 reset on vanish |
| +0x390 | Total pool (m_iTotalNPCNumber; -1 = unlimited; counts down) |
| +0x394 | Initial wave (m_iInitialWaveNb) |
| +0x398 / +0x39C | Wave size / kills for a new wave |
| +0x3A0 | Spawn points |
| +0x3B0 / +0x3C0 | Initial groups / reinforcement groups (TArrays) |
| +0x420 | Detection reinforcement size |
| +0x430 / +0x434 | Live pawns |
| +0x444 | Pending spawns |
| +0x448 | Max active (m_iMaxActiveNpcs) |
| +0x4D0 / +0x4D4 / +0x4D8 / +0x4E0 | Hunter solo ratios: initial, wave, total, kills |
| +0x4DC | Hunter solo detection reinforcement (float, copied to +0x420 at start) |
| +0x4E4 | MultiBB: saved +0x390, restored by the reset 0x6B09C1 |

## Functions

| Address | What |
|---|---|
| **0x6AD807** | Spawn count = `min(initial or wave, pool, max active - alive)` |
| 0x6ADDA5 | Spawn loop: 1 per tick; failed spawns stay pending |
| 0x6ADEB1 | Detection reinforcements |
| vf+0x4A0 | Start. Coop/Spy 0x6AF9DE; Hunter 0x6B0672 (applies the solo ratios); MultiBB 0x6B09B0; FaceOff 0x6B04FE (applies density) |
| vf+0x168 | Init, 0x6AFEB8 in all five classes |

## Spawn limits

A spawn point (0x6AD976) is usable when:
- it is enabled,
- at least 1 s has passed since its last spawn (+0x4C8),
- its state +0x3D0 ≠ 2,
- and, if it is linked to a patrol, no live pawn is already on that patrol.

Group caps (spawn group +0x3AC cap vs +0x3E4 active, 0x6A20AF) are only enforced when flag 0x200 is set.

## Plugin

- It replaces vtable slot +0x168 of Coop 0x104D834, FaceOff 0x104DD2C, Hunter 0x104E224, MultiBB 0x104E71C and RussianSpy 0x104EC14. DeniableOpsNPCs hooks the 0x6AFEB8 entry instead; the two work together.
- After init it rewrites the fields of the spawners the current mode uses: Hunter classes in modes 1 and 5, FaceOff in mode 4, Coop/Spy in mode 2.
- Each value takes keep / n / x<f> / +n / auto / unlimited.
- Defaults: Hunter and Infiltration get x2 initial and x2 total, MaxActive auto, ScaleGroups 1 (IgnoreGroupCaps 0; see below).

`ConvictionMoreGuards.log` (Log=1) has one line per spawner.

## Checkpoint reloads re-run the spawner init

Init (vtable +0x168) is called from two actor loops:
- LoadMap 0x7A0800: call at 0x7A138A (returns to **0x7A1390**), before `scc::LevelGen()` is bumped (0x7A186A).
- Checkpoint load 0x7A2016 → 0x79FECD: call at 0x79FF81 (returns to **0x79FF87**), on the **same** spawner objects. Both loops run with LevelInfo+0x70C |= 0xA0000 (0x20000 cleared after), so the flags don't tell them apart.

After a checkpoint load the fields hold what they were at the save: the plugin's values, then changed by start and play:
- Start (+0x4A0) runs once, from the spawner tick while state byte +0x388 is 0 (0x6AF935 → 0x6AF987, then state 5). Hunter start 0x6B0672 in solo (engine vf+0x11C) sets +0x394/+0x398/+0x39C/+0x390 = max(1, (int)(x × ratio)) (retail ratios 1.0 / 0.5 / 0.5 / 1.0) and +0x420 = (int)+0x4DC.
- The pool +0x390 counts down as enemies spawn.
- MultiBB start 0x6B09B0 saves +0x390 at +0x4E4; reset 0x6B09C1 puts it back and sets the state to 0 (start runs again).

The first build rescaled on every reload (10/20/12 → 20/40/20 → 40/80/40 on C01_MafiaClub). The second restarted from the map's values, which refilled the pool and undid the solo wave / kills / detection ratios on each reload.

Now: a table keyed by (spawner, GetLevelInfo()) holds the map's values (from the LoadMap init) and what the last init wrote.
- A LoadMap init (return 0x7A1390) is a new spawner. The first one of a map load (new LevelGen) drops the whole table.
- Re-init (0x79FF87, or another caller within one LevelGen of the entry): each field keeps the checkpoint's value when the setting is unchanged. When it changed: the new value if the field still holds the old one, else the current value scaled by new / old (pool, solo ratios). In solo after start, +0x420 follows the solo detection size.
- MultiBB: +0x4E4 is set to the new total when it still holds the old one.
- Only flag 0x200 is written; the other +0x38C bits are live state.
- Off on a re-init: the same rule with the map's values as the target.

ConvictionDeniableOpsNPCs keeps its own per-spawner snapshot (see deniable-ops-npcs.md).

## Spawn group quotas (why caps-off emptied the Banya plaza)

Initial spawn-point choice (0x6AE0xx) runs three passes:
1. Any group's spawn point in state `+0x3D0 == 1` (forced).
2. Only with spawner flag 0x200: groups that are enabled (`+0x3DC & 1`, 0x6A1F9A), below their **minimum** (`+0x3E4 < +0x3A8`, 0x6A20CB) and below their maximum (`+0x3E4 < +0x3AC`, 0x6A20AF) get a random spawn point of theirs.
3. Groups from a random start, each one enabled and (no caps, or below its max).

Pass 2 is what puts the designed number of guards in each spot. `IgnoreGroupCaps=1` cleared 0x200, which skipped it. The extra enemies then went to whichever group had usable points; patrol-linked points take only one pawn each. On C01 BB2 everyone ended up inside and the plaza was nearly empty.

The plugin now keeps caps on and scales each group's min by initial/initial0 and its max by the largest of the initial, max-active and total factors. This covers the initial groups (`+0x3B0`) and the reinforcement groups (`+0x3C0`), and it is reload-safe with the same (object, level) table. `ScaleGroups=1`, `IgnoreGroupCaps=0` are the defaults.

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: spawner / LevelInfo fields and vtable slots); the rest were not re-checked. ConvictionMoreGuards supports both builds (`mods/MoreGuards/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- LoadMap's actor-init call `call [vtable+0x168]` 0x7A138A is 0x7A18B2 and returns to 0x7A18B8. The `scc::LevelGen()` site 0x7A186A is 0x7A1D92, and it calls 0x7955A6 (retail 0x795364). All LoadMap sites moved +0x528. The Ubisoft LoadMap starts at 0x7A095B (UGameEngine +0x280). 0x7A0800, which the notes call LoadMap, is not the retail start: the retail site 0x7A0433 is already inside the function.

| retail | Ubisoft | how |
|---|---|---|
| 0x6A1F9A | 0x6A2230 | nbr |
| 0x6A20AF | 0x6A2345 | map |
| 0x6A20CB | 0x6A2361 | map |
| 0x6AD807 | 0x6ADAAB | map |
| 0x6AD976 | 0x6ADC1A | nbr |
| 0x6ADDA5 | 0x6AE049 | nbr |
| 0x6ADEB1 | 0x6AE155 | nbr |
| 0x6AF935 | 0x6AFBD9 | map |
| 0x6AF987 | 0x6AFC2B | nbr |
| 0x6AF9DE | 0x6AFC82 | nbr |
| 0x6AFEB8 | 0x6B015C | map |
| 0x6B04FE | 0x6B07A2 | nbr |
| 0x6B0672 | 0x6B0916 | nbr |
| 0x6B09B0 | 0x6B0C54 | map |
| 0x6B09C1 | 0x6B0C65 | map |
| 0x79FECD | 0x7A03F5 | nbr |
| 0x79FF81 | 0x7A04A9 | nbr |
| 0x79FF87 | 0x7A04AF | map |
| 0x7A0800 | 0x7A095B | slot LoadMap start on Ubisoft (UGameEngine +0x280). 0x7A0800 is not the retail start: the retail site 0x7A0433 (coop-netcode.md) is already inside this function |
| 0x7A138A | 0x7A18B2 | nbr |
| 0x7A1390 | 0x7A18B8 | map |
| 0x7A186A | 0x7A1D92 | map |
| 0x7A2016 | 0x7A253E | slot |
| 0x104D834 | 0x104D89C | map |
| 0x104DD2C | 0x104DD94 | map |
| 0x104E224 | 0x104E28C | map |
| 0x104E71C | 0x104E784 | map |
| 0x104EC14 | 0x104EC7C | map |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `slot` = read from the Ubisoft vtable slot.
