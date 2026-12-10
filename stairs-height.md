# Character height smoothing on stairs (ConvictionStairs)

## Symptom

When going up stairs the legs fold at odd angles into the steps. When going down, even a crouched character looks like it is standing up.

## Cause

`CSCAnimModel` (vtable `0x10DAB54`, factory TFactory<CSCAnimModel>) is the per-character animation model. Its property list is described at `0x8416C3`. Relevant fields:

| Offset | Field |
|---|---|
| +0xB90 | timer object (+0x20 "has previous time", +0x24 double previous time) |
| +0xC68 | `m_pActor` (the pawn) |
| +0xCC5 | `m_bEnableFeetIK` (constructor 0x843F95 sets it to 1; read at 0x6FD150 with the 0x100000 pawn flag and player move states 0x19E..0x1A6) |
| +0xCE0 | `m_bEnableHeightCorrectionFromFeetIK` (set to 1 in the constructor, never read: dead) |
| +0xCE4 | `m_characterHeightSmoother`: FFloatSmoother `{value, vel, k, c}` |
| +0x10EE | `m_bHeightResolutionEnabled` (set by many player states 0x70xxxx); +0x10F0 `m_rgRootInfluences` (TArray, 0x28-byte items), +0x1100 / +0x1120 root smoothers, +0x1140 `m_vAccumulatedDeltaRoot`, +0x114C `m_eRABehavior` |
| +0x11B0 | `m_IKControlData` (Havok hkbFootIkControlData) |
| +0x12E0 | `m_bFeetSocketToStart` |

Update `0x83BE5C` is called from 0x840B1C, with `param_1` set to the pose / root transform, translation at +0xC8:

- `target = Pawn.Location.Z (+0x9C) - CollisionHeight (+0x278)`, the cylinder base.
- When the pawn has root influences (player with `m_bHeightResolutionEnabled`), a separate vector smoother path sets +0xCE4 directly.
- Otherwise (normal walking), from 0x83C8A1:
  - k = 300 for player pawns (`Pawn+0x64 & 0x100000`), 150 in move state 1 and 100 in state 13. The move state is `*(Controller(+0x210)->+0xC4 + 0x580 + 0x130)`.
  - k = 150 for NPCs, and 1e6 when Physics (+0x53) != 1.
  - c = 1.4·√k, which is damping ratio 0.7.
  - The `call 0x454FFD` at **0x83C97F** (`mov ecx, model+0xCE4`, args: target, dt, 0) is the generic spring. It is thiscall, `ret 0xC`, returns the value in st0, and has 56 callers.
  - The mesh root then gets `Z += value - target`.
  - NPCs only: snap if the offset is over 80, clamp to ±40. Players get no clamp.

A spring chasing a target that moves at a steady rate trails it by v·c/k. With k = 300 that is about 0.08 s, and 0.11–0.14 s in states 1 and 13. On stairs the mesh therefore sits 10–30 units below the cylinder base going up, where feet IK (Havok `hkbFootIkModifier`) bends the legs into the steps. Going down it sits above, so the legs stretch and the character looks upright.

## How stairs actually move the pawn (from in-game logs)

- The collision cylinder's base moves up stairs in **discrete jumps of about 10 units per step**, not continuously (one second of walking up: 3 jumps adding up to 30.9 units, almost no smooth movement). So easing each jump out (the first design) still shows a snap at every step; the mesh must follow a ramp instead.
- **Crouched movement never reaches the spring at 0x83C97F**, because of the crouch floor-foot IK:
  - 0x6FD0BC turns it on when model+0xCC5 is set, the pawn has the player flag 0x100000, and the crouch states 0x19E..0x1A6 are active.
  - Turning it on (0x7FE0E3) creates two `CIKSocketAnimModel`s at controller+0x1678 / +0x167C; turning it off (0x7FD02C) releases them.
  - Their per-frame virtual method 0x8CDC30 (vtable 0x10E6AB4 slot 0x48) calls AddRootInfluence 0x84148F (TArray at model+0x10F0, under a critical section).
  - So 0x83BE5C takes the root-influence path (vector smoother model+0x1120, k 600..1200) instead.
- The game keeps switching between the spring path and the root-influence path (up to 84 updates a second, even with crouch feet IK cleared). Anything that replaces only the spring is re-initialised on each switch and jumps.
- On steep stairs (slope 0.84–0.88, radius 35, height 90 standing / 48 crouched) the vanilla spring sits about −29 below the base going up and about +38 above it going down.
- For a flat-bottomed cylinder the base equals the **highest step under its footprint**. Averaged along the stairs, that is the floor under the centre plus `slope·radius`, in both directions. A ramp therefore has to be lowered by about `slope·radius`.

## ConvictionStairs

Source: `mods/Stairs/`. The mod leaves the spring at 0x83C97F alone and wraps only the update call at **0x840B1C** (`thiscall(model, pose = model+0x100, double time)`, ret 0xC; root Z at pose+0xD0):

- The game computes its pose as normal.
- The wrapper measures the pawn's horizontal travel and the change in base height, and keeps a signed slope over the last `SlopeWindow` units of travel (4-unit bins, step jumps included). The window slope is eased in over `SlopeSmooth` units of travel; without that, each step entering or leaving the 80-unit window moves the slope by about h/80, and the bias term by about 6 units in one frame.
- Ramp follower: `H += slope·ds`, then `H += (T−H)·a`, where `a` combines `ds/FollowDistance` and `dt/SettleTime`; the ramp offset is `H − FootBias·|slope|·CollisionRadius` relative to the base T.
- Afterwards the root Z is set to `preZ + lerp(gameOffset, rampOffset, w)`. The weight `w` is a smoothstep of |slope| between `FlatSlope` and `StairSlope`, rate-limited by `BlendSpeed`, so the result stays continuous whichever path the game took. The only clamp is a ±64 safety `Limit`; jumps over `SnapDistance` snap.
- Crouch feet IK (`CrouchFeetIKOnStairs=0`): while |slope| ≥ StairSlope, model+0xCC5 is cleared so the crouch floor-foot IK is released; it is restored below FlatSlope or when the mod is disabled. An evicted entry restores it too, under SEH and only if the model still has the CSCAnimModel vtable and +0xC68 is the stored actor (the model may be freed).

Per-model state lives in a 4096-slot table (8-slot probe, LRU eviction), all under one SRWLock, because anim updates run on several threads (ThreadConfig AnimThread1..4). `DebugLog=1` logs every second how many updates took each path, the ramp offset next to a vanilla shadow spring, and the total Z applied to the pose.

The math is deterministic (no wall clock, no transcendental CRT calls), but the mesh pose feeds bone positions, so co-op peers should run the same build and INI.

`scripts/stairs-re/sim.py <speed> <up|down> <SlopeSmooth>` simulates 30 steps (h 17, depth 20, radius 35, highest step under the footprint, vanilla k = 300). In steady state:
- **Body minus the floor under the centre:** the mod is about +6 in both directions; vanilla is +17..+27 going up and +33..+52 going down.
- **Largest per-frame jump:** about the same as vanilla (1–7 units depending on speed).
- **Without SlopeSmooth:** jumps of 5–11 units.

Other RE helpers in `scripts/stairs-re/`: `t_props.py` dumps a property-description function, `t_disp.py` finds every instruction with a given displacement.

History: the first design redirected the spring call 0x83C97F and eased each step pop with its own spring (snapped at every step, see above); the second replaced the spring with the ramp follower but clamped the offset at ±32 (`MaxBelow`), which steep stairs (bias ≈ 24 plus the per-step sawtooth) kept pinned, and it broke on every spring / root-influence path switch.

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: CSCAnimModel / CSCMoveModel fields (+0xCC5, +0xCE4, +0x10F0, controller +0x1678 / +0x167C) and vtable slots); the rest were not re-checked. ConvictionStairs supports both builds (`mods/Stairs/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- The hooked call at 0x840B1C is 0x840CD3 on Ubisoft and goes to 0x83C013 (retail 0x83BE5C). The generic spring 0x454FFD is 0x4557F8, called at 0x83CB36.

| retail | Ubisoft | how |
|---|---|---|
| 0x454FFD | 0x4557F8 | nbr |
| 0x6FD0BC | 0x6FD454 | nbr |
| 0x6FD150 | 0x6FD4E8 | nbr |
| 0x7FD02C | 0x7FD5BB | ref called from 0x6FD454 (0x6FD0BC) next to the on call; releases +0x1678/+0x167C |
| 0x7FE0E3 | 0x7FE68D | ref called from 0x6FD454 (0x6FD0BC); checks +0x1678/+0x167C are null, then creates them |
| 0x83BE5C | 0x83C013 | map, weak |
| 0x83C8A1 | 0x83CA58 | nbr |
| 0x83C97F | 0x83CB36 | nbr |
| 0x840B1C | 0x840CD3 | map, weak |
| 0x84148F | 0x841646 | call |
| 0x8416C3 | 0x841881 | slot |
| 0x843F95 | 0x844148 | ref sets +0xCC5 = 1 |
| 0x8CDC30 | 0x8CE3CB | slot |
| 0x10DAB54 | 0x10DABF4 | map |
| 0x10E6AB4 | 0x10E6B44 | vt CIKSocketAnimModel |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `slot` = read from the Ubisoft vtable slot; `vt` = the class's RTTI vtable; `call` = called from a function this note names, at its neighbours' delta; `ref` = read out of matched Ubisoft code.
