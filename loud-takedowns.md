# Shooting takedowns and the silencer check

Why an unsilenced pistol never gets the takedowns where Sam fires, and **ConvictionLoudTakedowns** (`mods/LoudTakedowns/`), which allows them in combat.

## BulletCount (anim variable 0xA4)

In the takedown move graph (see [non-lethal.md](non-lethal.md) "Move graph"), `Lethal → OneHanded → Enemy2H / EnemyOther` splits on `McII BulletCount`:

- `2BulletsAndOver`: BulletCount in [3, 99999999]. Clips in which Sam shoots the guard. Anim event 6 fires the player's weapon (vf+0x320).
- `0Bullet`: BulletCount in [0, 2]. Clips without shots.

The variable is declared in the graph's table with id byte **0xA4**. All 8 `McII BulletCount` blocks are in the standing / stairs takedown section (0x9C75D4..), and nothing else in the graph reads it.

The only writer is the UStealthKillState anim setup 0x75BB08 (the `push 0xA4` sites that call 0x7645A5 / 0x7646BD were checked across the whole exe):

```
0x75BB4B  mov eax,[esi+0x5C] ; mov edi,[eax+0x664]   ; player pawn -> weapon
0x75BB5C  mov ecx,edi ; call 0x53ED04                ; IsSilenced
0x75BB65  je  (BulletCount = 0)
0x75BB6B  call [weapon vt+0x6F8]                     ; 0x53C422: return [ecx+0x82C] (magazine)
0x75BBEF  push [esp+0x10] ; push 0xA4 ; call 0x7645A5
```

**0x53ED04 IsSilenced** `BOOL __thiscall(weapon)`: true if weapon +0x854 bit 0x10 is set (built-in silencer), else `0x53D62F(weapon, ASuppressor::StaticClass 0x41C688)`. 0x53D62F walks the weapon's upgrade list +0xDA0 / +0xDA4 and calls IsA on each entry. The class name string at 0xFFD154 is `ASuppressor`.

So without a silencer BulletCount is always 0, and only the no-shot pool can be picked. With a silencer it is the magazine count, so a magazine with 0-2 rounds also gets the no-shot pool.

Other callers of 0x53ED04 (not changed by the mod): 0x4C2751 (death bark), 0x53F10C / 0x53F14F / 0x53FC9D / 0x5406B9 / 0x540997 (fire / noise path), 0x71EB12, 0x7204D0, 0x766788 and 0x767E69 (anim / HUD variables).

## ConvictionLoudTakedowns

- The `E8` at **0x75BB5E** now calls a naked stub (`mov edx, esi; jmp hook`). The hook gets the weapon and the takedown state and calls the real 0x53ED04 first. A silenced gun is unchanged.
- An unsilenced gun is reported as silenced for this takedown when `Require` holds:
  - `Combat` (default): the victim, or any guard on the AI pawn list (`GetLevelInfo` **0x592735** → +0xC64), is alive and active, has perception mode +0x568 == 2, and has an enemy-info stage of at least `MinStage` (default 4, REAL_LKP) toward a player.
  - `Target`: the victim only.
  - `Always`: no check.
  - `Off`: vanilla.
- Networked sessions are vanilla unless Coop=1. The answer depends only on synced state, so it is deterministic when both players run the mod with the same settings.
- Log: `scripts\.log\ConvictionLoudTakedowns.log`, one line per takedown (silenced / not in combat / allowed, with the reason).
- To verify in game: the shooting clips play with an unsilenced gun; the shot uses a round and makes gunfire noise (expected, since it is the normal fire path); nothing else in the takedown reacts to the "silenced" answer (only BulletCount reads it).

## `Require=Reinforcements` (default): "combat" = reinforcements called in

"Combat" here means the area's reinforcements have been called in. That is the Deniable Ops spawner mechanism ([hunter-infiltration.md](hunter-infiltration.md), [more-guards.md](more-guards.md)):

- **0x6ADEB1** (detection reinforcements) runs only when spawner +0x38C has 0x400 (`m_bSpawnReinforcementsOnDetection`), bit1 is clear and the alarm `[0x5817C7()+0x390] & 0x100000` is up. It then sets **+0x38C |= 2** and queues the reinforcement wave.
- **0x6AD515** clears bit1 again, but only if the spawner has 0x800 (reset on vanish), bit1 is set and the alarm is down. So bit1 = "reinforcements active" until you vanish.
- The alarm itself is cleared by the BB transition 0x550EC5, and at 0x5914E2 and 0x625325. No direct `or ..., 0x100000` writer was found in native code, so it is probably set as a script bool.

With `Require=Reinforcements` the mod reads the current BB's spawner: match manager `[0x141E8FC]` (one of the six MM vtables), `0x550A93()`, then `0x550EA7(mm, bb)`, validated by vf+0x490 == 0x6AFE7A. Shots are allowed when the spawner has 0x400 and (bit1 or the alarm).

When there is no such spawner (the story campaign, where `[0x141E8FC]` is null, or a spawner without 0x400), `NoReinforcements=` is used instead (default Combat, the guard check above).

## Automatic guns (Skorpion)

Anim event 6 (0x75B851) calls weapon StartFire vf+0x6C0(1, 1) at **0x75B974**, then StopFire vf+0x6C4. StartFire **0x541D71** fires a round through Fire vf+0x71C(1) (0x53F641, the only `dec [+0x82C]`) only when fire mode **+0x7EF** == 0. Any other mode (Skorpion: RF_Auto) only arms auto fire for the weapon tick (+0xC84), and StopFire zeroes that at once: no round, no ammo, no shot noise. Event 6 then only plays the auto tail +0x8A0 and the muzzle / tracer effects (vf+0x710, vf+0x70C). Vanilla never gets there, since no silencer fits an automatic one-handed gun.

StartFire for a player also calls 0x53F076(mode), which sets the fire sound +0x89C (single 0x9D8 / auto loop 0x9DC) and the tail +0x8A0 (0, or 0x9E0 for auto). In auto mode Fire starts the loop and sets +0x85C |= 0x40; StopFire's 0x53CCF6 plays the tail and clears it.

The mod chains the 6-byte call at 0x75B974 (`scc::ChainCall6`): after StartFire, for a gun whose takedown it let shoot, with mode != 0 and firing (+0x854 & 0x4000) just started, it calls Fire(1) once.

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: weapon / pawn / spawner fields (+0x82C, +0x854, +0xDA0 / +0xDA4, spawner +0x38C) and vtable slots (+0x6F8)); the rest were not re-checked. ConvictionLoudTakedowns supports both builds (`mods/LoudTakedowns/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- IsSilenced 0x53ED04 is 0x53F433. The ASuppressor class-name string is 0xFFD18C.
- Look-alike functions: GetCurrentBlackBox 0x550A93 is 0x5511D7. Its twin 0x5511F3 matches the short retail pattern too; it takes an argument and calls slot +0x1BC.

| retail | Ubisoft | how |
|---|---|---|
| 0x41C688 | 0x41D273 | call |
| 0x4C2751 | 0x4C2B4E | fn |
| 0x53C422 | 0x53CB51 | ref `mov eax, [ecx+0x82C]` |
| 0x53CCF6 | 0x53D425 | shape +0x85C, 0x40 |
| 0x53D62F | 0x53DD5E | nbr |
| 0x53ED04 | 0x53F433 | map |
| 0x53F076 | 0x53F7A5 | nbr |
| 0x53F10C | 0x53F83B | nbr |
| 0x53F14F | 0x53F87E | nbr |
| 0x53F641 | 0x53FD50 | map |
| 0x53FC9D | 0x5403AC | nbr |
| 0x5406B9 | 0x540DC8 | nbr |
| 0x540997 | 0x5410A6 | nbr |
| 0x541D71 | 0x5423BC | nbr |
| 0x550A93 | 0x5511D7 | map |
| 0x550EA7 | 0x5515E4 | map |
| 0x550EC5 | 0x551602 | nbr |
| 0x5817C7 | 0x581D3F | map |
| 0x5914E2 | 0x5919FC | nbr |
| 0x592735 | 0x592CA9 | map |
| 0x625325 | not mapped | |
| 0x6AD515 | 0x6AD7B9 | nbr |
| 0x6ADEB1 | 0x6AE155 | nbr |
| 0x6AFE7A | 0x6B011E | map |
| 0x71EB12 | 0x71EE4F | ref call to 0x53F433 (0x53ED04) |
| 0x7204D0 | 0x720806 | ref call to 0x53F433 (0x53ED04) |
| 0x75B851 | 0x75BBAB | fn |
| 0x75B974 | 0x75BCCE | map |
| 0x75BB08 | 0x75BE62 | nbr |
| 0x75BB4B | 0x75BEA5 | map |
| 0x75BB5C | 0x75BEB6 | nbr |
| 0x75BB5E | 0x75BEB8 | map |
| 0x75BB65 | 0x75BEBF | nbr |
| 0x75BB6B | 0x75BEC5 | nbr |
| 0x75BBEF | 0x75BF49 | map |
| 0x7645A5 | 0x7648F2 | nbr |
| 0x7646BD | 0x764A0A | nbr |
| 0x766788 | 0x766AD5 | fn |
| 0x767E69 | 0x7681B1 | nbr |
| 0xFFD154 | 0xFFD18C | str "ASuppressor" |
| 0x141E8FC | 0x141F9BC | map |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `fn` = same offset inside a mapped function, instruction boundary checked; `call` = called from a function this note names, at its neighbours' delta; `ref` = read out of matched Ubisoft code; `shape` = the only function nearby with the struct offsets / constants the note gives (checked by hand, not byte-checked); `str` = the string; `not mapped` = not located in the Ubisoft exe.
