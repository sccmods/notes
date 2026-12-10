# Sound masking (ConvictionSoundMask)

How guards hear noises, and **ConvictionSoundMask** (`mods/SoundMask/`), which drops the player's noises made close to a recent loud sound. RE helpers: `scripts/mask-re/` (`t_bc.py [ids]` lists every broadcast / PostEvent call with the event ids before it, `t_mn.py` lists MakeNoise callers, `t_vt.py fn slot off` reads a slot of every vtable holding `fn`).

Addresses are retail 1.04. Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end; see also [ubi2015-addresses.md](ubi2015-addresses.md) and [game-builds.md](game-builds.md).

## Two ways a noise reaches guards

**1. MakeNoise.** AActor vf **+0x314 = 0x7CFA22** (the same in all 37 weapon vtables and every actor), `void __thiscall(actor, float radius, int event, FVector* loc, AActor* instigator, AActor* source)`, ret 0x14. Radius must be > the constant at 0x11DC3E4. It fills a 0x20-byte record and dispatches it through the noise signal **0x142E02C** with `0x593B45(signal, &record)` (thiscall, ret 4) at **0x7CFA87**, the only call that dispatches that signal.

| Record | |
|---|---|
| +0x00 | instigator (the argument, or the actor itself when null) |
| +0x04 | source |
| +0x08 | radius |
| +0x0C | event id |
| +0x10 | LevelInfo TimeSeconds |
| +0x14 | location |

0x593B45 is a generic multicast (listener table at signal +0, count +4; each entry +8 object, +0xC callback). The noise signal's listeners are registered at 0x4E34E1 (callback 0x4E3465: merges records into a list at obj +0x7C) and 0x677BF0 area (callback 0x67762B: builds an AI event from the record, type 0x13 / 0xC1 also logged at obj+0x78, then `[obj+0x74]` vf+0x90). Not followed further: the mod drops records before the dispatch, so every listener misses a masked noise.

Senders (call `[reg+0x314]` with an event pushed nearby): gunfire **0x5409FA** (radius = weapon +0x848; event 0x35 when IsSilenced, else weapon +0x7F1, 0xDD for a player with +0xA28 & 4, 0x33 when the instigator +0x68 & 0x14000), explosions / shatter 0x51D1C4 and 0x51DDF0 (0x31, 0x32, 0xF, 0x16), trap impact 0x5201BE, car alarm 0x529249, broken light 0x53157E, windows 0x53296F / 0x532990 / 0x537CB1 / 0x537CD2, light switch 0x5389FE, ricochet 0x541275, footsteps 0x54E794 / 0x59A3CB / 0x6FED4D, SWAT turn 0x54E83A / 0x55D052, disturbed citizen 0x666827 / 0x67069E, and 13 sites with computed ids.

**2. AI event broadcast 0x586161** (see [non-lethal.md](non-lethal.md) "Takedown noise"). 68 direct calls (list in the mod). Event: +0x00 type, +0x08 location (0,0,0 = use the +0x14 actor's), +0x14 actor, +0x18 controller.

| Calls | Events |
|---|---|
| 0x755A50, 0x75C092, 0x75B7B0, 0x7537EB, 0x7595B5, 0x705119 | HEAR_STEALTH_GRAB 0xDF, HEAR_H2H_DEATH 0x82 / HEAR_HUMAN_SHIELD_DEATH 0x51 (0x75B7B0 picks by a float test) |
| 0x753578, 0x759166 | HEAR_BASHING 0x29 |
| 0x702446 | HEAR_NPC_STRUGGLING 0x2A |
| 0x704056 / 0x70406C, 0x70484F / 0x704863 | HEAR_DFA_CLOSE 0xA7 / FAR 0xA8 |
| 0x4C09E3 | HEAR_BODY_FALL 0xE4 |
| 0x55D3A1 / 0x55D3B6 | HEAR_NPC_CLOSE_LANDING 0x27 / FAR 0x26 |
| 0x540577 / 0x540593 | HEAR_BULLET_IMPACT 0xF0 / _FAR 0xF1: +0x14 hit actor, +0x18 shooter's controller |
| 0x54067E | HEAR_BULLET_WHIZ 0xF2: +0x14 / +0x18 the shooter |
| 0x540749 | SEE_MUZZLE_FLASH 0xF6 / _BIG 0xB3 (visual) |
| 0x5413B2 | HEAR_NPC_HURT 0x1A / HEAR_NPC_SHOT_DEAD 0x1B (by the victim's vf+0x2D0) |
| 0x5498A1 / 0x5498B5 | HEAR_FLASHBANG 0xDC / _FAR 0x54 |
| 0x53AE24, 0x690E75 | HEAR_ALARM 0xB |
| 0x531966, 0x534C71 | HEAR_BROKEN_LIGHT 0xDE, HEAR_BROKEN_DOOR 0xC7 |
| 0x628806 | HEAR_FRIENDLY_GUNFIRE 0x33 |
| 0x546904 | HEAR_GRENADE_LANDING 0x37 |

Controller → pawn: AController.Pawn **+0x388** (player and AI). Actor +0x64 bit 0x100000 = player pawn, location +0x94.

## ConvictionSoundMask

- Hooks the E8 at 0x7CFA87 and all 68 broadcast calls with `scc::ChainCall5`, under the patch lock. Each call keeps its old target: a target in another module, such as ConvictionNonLethal's 7 knockout-noise sites, is chained. Each site has its own thunk that calls that site's next target, so the load order doesn't matter. Before 2026-11-13 the next target was found by return address, which failed for a hook that was not first in the chain.
- "By a player": MakeNoise record +0 is a player pawn; for events the +0x18 controller's pawn, else the +0x14 actor.
- Loud sounds (remembered: location, range, level time, kind; 32-entry ring, cleared when LevelInfo changes):
  - Explosions: 0x31, 0xC5, 0xE9, 0xEA, flashbang 0xDC / 0x54 (any source).
  - Enemy fire: 0x34, 0x33, 0xDD by a non-player. Guards' shots are 0x33 even when silenced (0x54098C tests the guard flag before IsSilenced), so a 0x33 / 0x34 noise whose source has +0x848 == the radius (the weapon) is asked IsSilenced 0x53ED04; for a broadcast event, the pawn's weapon +0x664. A silenced one uses the 0x35 rows' range (capped by its radius).
  - Alarms: 0x0B, 0xC6.
- Range = the largest diversion-row fRange (AIManager +0x5AC, +0x0C) of soldier classes 0-4 for that event; the MakeNoise radius or 2000 when the rows have none.
- Masked (dropped) when a loud sound is younger than its hold seconds and within `Distance x range` (3D):
  - Hand to hand: 0xDF, 0xE0, 0x82, 0x51, 0xB0, 0x29, 0x2A, 0xA7, 0xA8, 0xE2.
  - Body falls: 0xE4, 0x26, 0x27.
  - Silenced fire 0x35, loud fire 0x34 / 0x33 / 0xDD: by a player.
  - Bullet noise: 0xF0, 0xF1, 0xF2, 0x3A by a player; 0x1A, 0x1B from anyone.
  - Breakage: 0xDE, 0x12, 0xC9, 0x9D, 0xF, 0x32, 0xC7, 0xC8, 0x13, 0xC2-0xC4.
  - Footsteps: 0x08, 0x16, 0xE5 by a player.
- Visual events (SEE_*) are never touched, so muzzle flashes, seeing a guard shot and seeing Sam still work.
- Co-op: inputs are sim state only (noises, positions, TimeSeconds); same settings on both PCs via Conviction.Sync. `server` mod.
- Log: `scripts\.log\ConvictionSoundMask.log`, one line per loud sound and per masked noise (first 400).

## To check in game

- The explosion / alarm rows' fRange (logged as "masks n s within m m"); Distance's default 0.5 was picked for gunfire (5000 → 25 m).
- Which footstep ids Sam's own steps use, and whether MakeNoise footsteps carry the pawn as instigator.
- Whether 0xE0 / 0xB0 / 0xE2 are ever sent, and whether 0x1A / 0x1B is sent only for player shots.
- Whether a dropped noise record breaks anything other than hearing (listener 0x4E3465's list).

## Ubisoft Connect 2015

Same mechanism, struct offsets and event ids. The Ubisoft exe also has 35 `call [reg+0x314]` MakeNoise sends. Retail → Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md), where SoundMask's own byte checks pass; *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0x7CFA22 | 0x7CFDD0 | MakeNoise (AActor vf +0x314) | *map* |
| 0x11DC3E4 | 0x11B98E0 | minimum radius | *code*: the `comiss` in 0x7CFDD0 |
| 0x142E02C | 0x142F0EC | noise signal | *map* |
| 0x7CFA87 → 0x593B45 | 0x7CFE35 → 0x63BAAE | the dispatch call → multicast | *map* (the multicast is a shared helper, delta +0xA7F69) |
| 0x4E34E1 / 0x4E3465 | 0x4E387F / 0x4E37F5 | listener 1 registration / callback | *code*: `mov ecx,0x142F0EC` in 0x4E3716, entry +0xC = 0x4E37F5 |
| 0x677BF0 / 0x67762B | 0x677F0A / 0x67792C | listener 2 registration / callback | *code*: 0x677F0A registers `esi+0x88`, entry +0xC = 0x67792C |
| 0x5409FA | 0x541109 | gunfire send | *map* |
| 0x54098C / 0x540997 | 0x54109B / 0x5410A6 | guard-flag test / IsSilenced call | *code*: `test [eax+68h],14000h`, `call 0x53F433` |
| 0x540808 | not mapped | trace handler | it holds 0x541109; its retail start doesn't line up with a Ubisoft start |
| 0x53ED04 | 0x53F433 | IsSilenced | *map* |
| 0x51D1C4 / 0x51DDF0 | 0x51D891 / 0x51E4BD | explosions / shatter | *code* / *map* |
| 0x5201BE | 0x520845 (likely) | trap impact | *code*: the next MakeNoise send in order |
| 0x529249 | 0x52990F | car alarm | *code*: send at the local delta + 7 |
| 0x53157E | 0x531D80 | broken light | *code*: send at the local delta |
| 0x53296F / 0x532990 | 0x53315A / 0x53317B | windows | *code*: two sends 0x21 apart, as in retail |
| 0x537CB1 / 0x537CD2 | 0x538493 / 0x5384B4 | windows | *code*: send at the local delta |
| 0x5389FE | 0x5391E0 | light switch | *code* |
| 0x541275 | 0x541984 | ricochet | *code* |
| 0x54E794 / 0x54E83A | 0x54EE58 / 0x54EEFE | footstep / SWAT turn | *code*: two sends 0xA6 apart, as in retail |
| 0x59A3CB | 0x59A6CA (likely) | footsteps | *code*: the only send in that range |
| 0x6FED4D | 0x6FF0E5 | footsteps | *code* |
| 0x55D052 | 0x55D71E | SWAT turn | *code* |
| 0x666827 / 0x67069E | 0x666A1B (likely) / 0x670954 | disturbed citizen | *code* |
| 0x586161 | 0x586684 | AI event broadcast (68 calls) | *map* |
| 0x755A50, 0x75C092, 0x75B7B0, 0x7537EB, 0x7595B5, 0x705119 | 0x755DDA, 0x75C3EC, 0x75BB0A, 0x753B65, 0x75990A, 0x70547A | HEAR_STEALTH_GRAB … | *map* |
| 0x753578, 0x759166 | 0x7538F2, 0x7594BB | HEAR_BASHING | *map* |
| 0x702446 | 0x7027CE | HEAR_NPC_STRUGGLING | *map* |
| 0x704056 / 0x70406C, 0x70484F / 0x704863 | 0x7043B7 / 0x7043CD, 0x704BB0 / 0x704BC4 | HEAR_DFA_CLOSE / FAR | *map* |
| 0x4C09E3 | 0x4C0DE0 | HEAR_BODY_FALL | *map* |
| 0x55D3A1 / 0x55D3B6 | 0x55DA6D / 0x55DA82 | HEAR_NPC_CLOSE / FAR_LANDING | *map* |
| 0x540577 / 0x540593 | 0x540C86 / 0x540CA2 | HEAR_BULLET_IMPACT / _FAR | *map* |
| 0x54067E | 0x540D8D | HEAR_BULLET_WHIZ | *map* |
| 0x540749 | 0x540E58 | SEE_MUZZLE_FLASH | *map* |
| 0x5413B2 | 0x541AC1 | HEAR_NPC_HURT / SHOT_DEAD | *map* |
| 0x5498A1 / 0x5498B5 | 0x54A0B3 / 0x54A0C7 | HEAR_FLASHBANG / _FAR | *map* |
| 0x53AE24, 0x690E75 | 0x53B558, 0x69110F | HEAR_ALARM | *map* |
| 0x531966, 0x534C71 | 0x532168, 0x535741 | HEAR_BROKEN_LIGHT, HEAR_BROKEN_DOOR | *map* |
| 0x628806 | 0x6289B3 | HEAR_FRIENDLY_GUNFIRE | *map* |
| 0x546904 | 0x5470E2 | HEAR_GRENADE_LANDING | *map* |
