# Non-lethal takedowns (knockout)

Conviction has a complete knockout takedown, with prompt, animations and result. It is used only for Police-class NPCs (the Banya raid SWAT). **ConvictionNonLethal** (`mods/NonLethal/`) adds a knockout key that triggers it on any guard.

## The knockout takedown: pawn vfunc +0x730 "IsNonLethalTarget"

AEAIPawn / AEAICitizenPawn / AESecurityDevicePawn +0x730 = **0x4B4A46**. It returns 1 when `m_iNPCClass` (+0xA50) == 1 (Police), or when +0xA64 == 1, or when `m_bForcedFriendly` is set. Callers (call site → return address):

| Call | Return | Caller | Effect when true |
|---|---|---|---|
| 0x755AD1 | 0x755AD7 | PrepareAttackState +0xFC (0x755A8F) | button tip **0x84 Knockout** (else 0x32 / 0x45 / 2) |
| 0x7566E1 | 0x7566E7 | PrepareAttackState start | state +0x1C4 = +0x1C4 OR 0x100 |
| 0x75BC09 | 0x75BC0F | UStealthKillState anim setup 0x75BB08 (vt 0x10A6064 +0x1E0) | anim variable **0x57 (HitType) = 2 (NonLethal)** |
| 0x703F3C | 0x703F42 | death-from-above setup 0x703E47 | anim variable 0x1F = 1 |
| 0x704587 | 0x70458D | death-from-above prompt 0x704564 | 0x84 Knockout (else 0x71) |
| 0x73F2F1 | 0x73F2F7 | ledge prompt 0x73F2DD | 0x84 Knockout (else 0x71) |
| 0x7772D2 | 0x7772D8 | mark manager 0x777252 | mark entry flag 4 → HUD **`NonLethal`** marker |
| 0x4BF53A, 0x4BF56B | +6 | execute checks 0x4BF4E9 / 0x4BF547 | target cannot be executed |
| 0x53EAD0, 0x54282F | +6 | result ignored | — |

So the `NonLethal` Mark & Execute icon is this same flag: a target you can knock out but not execute.

**Animation choice.** (Graph format, pools and the real file: see "Move graph" below.) `data\Animations\MoveMgrNamed.bin` is the named copy of the move-manager graph, big-endian with length-prefixed names (`MvMg`, `MvVC`, `MvGr`, `MCEE` / `CENE` blocks); `scripts/nokill-re/mvvc.py` reads its enum table. Its groups `Lethal` and `NonLethal` test variable 0x57 of enum type `HitType` (Normal, Spin, NonLethal). The `NonLethal` group holds `sam_h2h_pregrabstnd{1,3,5,7}_nonlethalkill1_npc*oneh_b_{0,1}` with `npc_h2h_pregrabbedstnd*_nonlethalkilled*_sam1{oneh,noh}_b_1` (b_0 = Sam empty-handed, b_1 = pistol drawn). Other StealthKill anim variables set at 0x75BB08 via 0x7646BD / 0x7645A5 / 0x7645E7: 0x8C = 3, 0x56 (`SpeedType`) = 2 when fast, 0x5C = height difference, 0xE = random 0..100, 0x30 = the target weapon's +0x83C, 0xA4 = the player weapon. The anim request id is 0x1BB (0x769038).

**Takedown states.** UPrepareAttackState vt 0x10A516C. UStealthKillState vt 0x10A6064: +0xA4 begin 0x75C15E (target = player pawn +0xC28 → state +0x120, sends `STEALTH_KILL_BEGIN`), +0xAC end 0x75C425 (`STEALTH_KILL_END`), +0x158 anim events 0x75B706. Event 7 calls target `Kill` vf5E0(player, **2**, 1, 0). Event 6 fires the player's weapon (vf320); that is the gunshot in the pistol takedowns, so those can arrive as damage type 0. UGeoDeathFromAboveState vt 0x109FCAC, UAttackFromLedgeState vt 0x10A09EC.

**Melee input.** The melee button is `eActionType_PressB` = 7 (`HoldB` 8, `ReleaseB` 0x1F). The engine.u `eActionType` enum is read as u32 name refs from offset 9 of the export. The action scheme INI maps PressB → `PrepareAttackState` (TTYPE_Enemy). UPlayerActionSelector vt **0x10A90D4**: +0x5C init(controller), **+0x60 per-frame 0x765EF0** (thiscall, ret 4; dispatches `eActionType_Tick` 0x2D and clears the one-action-per-frame flag +0x50 bit 8), **+0x84 OnAction(eActionType) 0x765FEC** (ret 4; records press time, dispatches through 0x765E5C → 0x7658CB). Script field `m_ActionSelector` (echelon.u).

## How death becomes "unconscious"

When a pawn dies, the damage code (`TakeDamage` 0x55B01D) calls pawn vfunc **+0x624** `OnKilled(killer, damageType, char, int)` at 0x55B52E (`FF 92 24 06 00 00`). Every other caller passes the same arguments: 0x4D17AA, 0x51DB56, 0x68F664, 0x69D45F, 0x69D7A5 and 0x6A1DE3.

- Damage type is the damage-record class with the largest amount (0x59E5A6). **Class 2** = hand-to-hand. Both the melee kill 0x75951E and `UESEQJobKill` use it, as does `Kill()` (vf5E0 → 0x55558D). **Class 0** = bullets.
- `AEAIPawn::OnKilled` = **0x4C217D**, a thiscall ending in `ret 0x10`. It is in slot +0x624 of AEAIPawn 0xFFDB2C, AEAICitizenPawn 0xFFE284 and AESecurityDevicePawn 0xFFE9DC. It calls `AEPawn::Died` 0x55B6C8, then fires COOP_SPAWNER_PAWN_UNCONSCIOUS or COOP_SPAWNER_PAWN_DEAD; the test is at 0x4C2267.
- `Died` sends **PAWN_UNCONSCIOUS** instead of PAWN_DEAD when (dead && `bDieUnconscious`) or (`bIsFriendly` && damageType == 2). The test is at 0x55B7D3.
- AI body handling treats dead && `bDieUnconscious` as an unconscious body. It sends the `AI_INVESTIGATE_UNCONSCIOUS_BODY` diversion (aiconfig: AL_SEARCH, range 3000) and not the dead-body one.
- **Banya raid**: the SWAT controller init 0x6BC748 (vf4B4) sets `bIsFriendly` on its pawn, so a SWAT melee takedown counts as a knockout. `seq_bb04_ondeath_swat` listens only for PAWN_DEAD before calling EndMission.
- `bIsFriendly` has side effects: target filtering in `f_56cf6f` and the mark manager. The mod therefore sets `bDieUnconscious` instead.

## Fields

| Where | Field |
|---|---|
| Actor +0x64 | bit 0x100000 player pawn, 0x200000 pawn |
| Actor +0x68 | bit 0x8000 dead, 0x4000 is pawn |
| EPawn +0x680 | 0x20 `m_bIsHumanShield`, 0x10000 `bKnockKills`, **0x20000 `bIsFriendly`** |
| EPawn +0x6A0 | **0x4 `bDieUnconscious`**, 0x10000 `m_bIsInCoopChoke` |
| EAIPawn +0xA38 | AI controller; +0xA28 `m_pNPCInventory`; +0xA50 `m_iNPCClass` |
| EAIPawn +0xA54 | 0x20 `m_bCanBeInterrogated`, 0x400 `m_bDealFriendlyFire` |
| EAIPawn +0xA58 | 0x8 `m_bNPCEnabled`, 0x80000 `m_bSpawnedWithCoopSpawner`, 0x8000000 `m_bDealInstantKillDamage`, 0x40000000 `m_bForcedFriendly` |
| EAIPawn +0xA5C | 0x2 `m_bDoNotRecover` |

AI event ids are the name-table index + 5: INVESTIGATE_DEAD_BODY 0x50, INVESTIGATE_UNCONSCIOUS_BODY 0xE8, CHANGED_DEAD 0x40, CHANGED_UNCONSCIOUS 0x41, DEAD 0xB4, UNCONSCIOUS 0xB5.

## Dead ends

- `SetWeaponLethalness` is an empty script stub.
- EAIPawn +0xA54 bit 0x20 is `m_bCanBeInterrogated`, not lethality.
- The `NonLethal` Mark & Execute marker (0xD980F7, mark flag bit 0x4) means the target can't be executed (interrogation target or friendly). It has nothing to do with lethality.
- 0x7646BD sets animation-graph variables; it does not set prompts.

## ConvictionNonLethal: the knockout key

- The knockout key sets "armed" (while held, plus `ArmMs` after the press). On the next selector tick it sends `PressB`, then `ReleaseB` 60 ms later, through the original +0x84.
- While armed, the +0x730 hook (AEAIPawn and AEAICitizenPawn) returns 1, but only when the return address is one of the six takedown sites above. The mark manager and execute checks keep the original answer. The "start" and "animation" sites remember the pawn.
- The +0x624 hook sets `bDieUnconscious` when a remembered pawn (15 s) dies from player damage type 2. With `OtherTakedowns=1` it also does this for any player melee kill while armed (ledge, human shield).
- Toggle / Always modes arm it permanently; the normal melee key then shows "Knockout".
- Seen in game (with a hold-to-knock-out key): with the key held, a takedown logged damage type 2 → KNOCKED OUT; without it, damage type 2 → dead; gunshots logged damage type 0.
- 2026-11-13 (untested):
  - Split screen: Key / Toggle are player 1's. Only player 1's selector PressB cancels. OtherTakedowns needs killer == P1's pawn. The +0x730 sites don't name the attacker, so the nearer player counts (P1 = GetLocalController's pawn, P2 = `[[E+0x210]+0x30]+0x388`). Always still applies to both players.
  - A mode change on reload clears the toggle and the key-mode counters.
  - The knockout and silent lists are emptied on a LevelWatch change (map load, LevelInfo change, time going back).

## Move graph (takedown clip pools)

- **The game loads `Animations\MoveMgr.bin` from Conviction.umd** (4,977,011 bytes in the retail UMD), not `data\Animations\MoveMgrNamed.bin` (11,446,135 bytes). The exe has no "Named" string. The Named file is the same graph with names kept: identical block counts (MvGr 7110, SyDe 2587, MCEE 3720, CENE 135, McIF 1169, McIA 1201, McII 20, SyPa 5227) and the 1169 McIF blocks byte-identical in order. So analyse the Named copy and map by McIF ordinal.
- Load: one call, `GFileManager(0x1265EE4)->CreateFileReader(sprintf("%s\Animations\MoveMgr.bin", "..\..\data"), 0, GError, 0)` at **0x7C722F** (`8B 0D E4 5E 26 01 50 FF 56 10`). The reader is wrapped in CFArchiveStream (vt 0x10835FC), loaded by 0xA560A0, then both are deleted.
- Format (big-endian): every block is `tag(4) 3A DE 68 B1 u32 ...`. `MvGr` = group (u32 2, u32 0, len-prefixed name, FF FF FF FF), followed by its condition. Conditions: `MCEE` var == value, `CENE` var != value (u32 1, u32 value, then hash, u32 1, var-id byte, len-prefixed var name), `McIF` float range (u32 1, float min, float max at **block +12**), `McII` / `McIA` int ranges. `SyDe` = sync definition (a paired Sam/NPC clip set; `SyPa` / `AnPa` hold the clip names). `FF FF FF FE` closes blocks. Many names end right before a hash in the Named file (`LinkOutStart:` + hash), so a naive tag scan over-counts there.
- Standing takedowns: `OnGround` and `InStairs` → `FromAnticipation` (SpeedType == 2) → **`Lethal` (MCEE HitType == 0)** / **`NonLethal` (CENE HitType != 0)** → Grip (TwoHanded / OneHanded / Unarmed) → EnemyGrip (Enemy2H / EnemyOther, NonLethal: Enemy1H unconditional) → (one-handed Lethal) BulletCount 0Bullet [0,2] / 2BulletsAndOver [3,∞) → `SyDe AnticipateKill<dir>_<n>` with `McIF RandomPercentage` (anim var 0x0E, random 0..100 per takedown) ranges splitting each direction (1/3/5/7). `FromHS` (from human shield) has no HitType split.
- Pools by clip name (`scripts/movegraph-re/table.py` prints the full table): **Lethal** = `kill*` clips only. **NonLethal** = `nonlethalkill1` / `nokill*` clips plus kill clips in 6 direction sets: on ground one-handed dir5 (50–100 `kill1_npc5oneh_b_1`), unarmed dir1 (60–100 `kill1_npc1genh_b_0`, `kill1v1_npc1oneh_b_0`), unarmed dir5 (50–100 `kill1v2_npc5genh_b_0`), and the same three on stairs. So vanilla knockouts sometimes play a kill clip.
- `HitType` is always written: 0x75BC13 pushes 2 when +0x730 says true, else ebp (0). A lethal takedown never inherits the knockout pool.

## Takedown noise

Takedown sounds are AI events broadcast by **0x586161** `void __cdecl(event*, int, int queued, int)` (loops the AI controllers, perception vf+0x120 / CanPerceive vf+0x124, then PostEvent; also the crowd manager +0x468 vf+0x90). The hearing range is the diversion row's +0xC (fRange) for the receiver's class, plus pawn+0x860. Senders (call → event, victim in event +0x14):

| Call | Event | Where |
|---|---|---|
| 0x755A50 | 0xDF HEAR_STEALTH_GRAB (200) | PrepareAttackState grab |
| 0x75C092 | 0x82 HEAR_H2H_DEATH (700) or 0x51 HEAR_HUMAN_SHIELD_DEATH (500) | UStealthKillState |
| 0x7595B5 | 0x82 | melee kill after Kill vf5E0 (0x759562) |
| 0x7537EB | 0x82 | another takedown state ([ebx+0x120] target) |
| 0x705119 | 0x82 | death from above |
| 0x702446 | 0x2A HEAR_NPC_STRUGGLING (300) | human shield ([ebx+0x9F4]) |
| 0x4C09E3 | 0xE4 HEAR_BODY_FALL (500) | the AI pawn itself on death |

SEE_NPC_GET_HIT_H2H 0x9B goes through 0x58DE72 (visual), not 0x586161. Row field reads (accessors 0x581E99..0x581FDD): +0xC fRange (CanPerceive), +0x10, +0x14, +0x18, +0x1C, +0x20, +0x24, +0x2C (squared by the builder 0x586D99), +0x30 floats; +0x28 iPriority; +0x34 bit0 bReactInCombat; bytes +1..+8. +0x10 is probably fCitRange (INI order), not verified.

## ConvictionNonLethal: lethal kill key, knockout noise, segregated clips

- **Kill key stays lethal.** Arming knockouts for ArmMs after a V press alone would make the normal melee button pressed within 1.5 s (or while V is held) knock out too. So a real PressB (the selector +0x84 hook only sees real input; the mod's own press is sent past it) cancels the knockout until the next V press. A lethal takedown commit also drops a guard from the knockout list (an aborted V takedown no longer makes a later kill a knockout).
- **KnockoutNoise=50**: the 7 sender calls above go through a wrapper. If the victim is being knocked out (on the knockout list, already `bDieUnconscious`, the game's own Police target, or a grab while armed), the event's fRange is scaled in all 5 class rows for the broadcast and restored after it. Lethal takedowns keep the vanilla range. Civilians (crowd manager) unchanged. A call that already targets another module (ConvictionSoundMask, see [sound-masking.md](sound-masking.md)) is chained. Since 2026-11-13 each site has its own thunk hooked with `scc::ChainCall5` (5-byte `E8` calls, under the patch lock), and it calls that site's previous target. The return-address lookup is gone: it broke for a hook that is not first in the chain.
- **SegregateAnimations=1**: 0x7C722F becomes `push eax; call hook; nop×4`. The hook calls the real CreateFileReader, checks TotalSize (vt +0x38) == 4,977,011, and gives that reader a private vtable copy with Serialize (+0x08) replaced. Each read uses Tell (+0x34) and rewrites the 16 McIF ranges of `src/segregate_table.h` (generated by `scripts/movegraph-re/gen.py`): knockout clips share 0..100 evenly, kill clips get 1000..1001 (unreachable). Each byte is checked against its vanilla value first. The read order through FFileManagerLinear is unchanged. Confirmed in game: 128 of 128 bytes patched.

## Death rattle

The dying voice line is a bark, not part of the clip. The NoDebrief bark log showed `ONO_DIE_ST` (class 16) 6 ms after a knockout OnKilled.

- **0x4C2717** `void __thiscall(pawn)` is the death bark. It reads the killer at +0xC08 and checks +0xA68 == 4, the killer's +0x664 → 0x53ED04, and the controller pawn's +0x6A4 & 0x2000. It then requests `ONO_DIE` (0x1001DB8) or `ONO_DIE_ST` (0x1001DAC) through AIManager +0x46C (bark manager) vtable +0x5C.
  - Called only from 0x60862C (UB_Sld_Void +0x6C 0x6085C0; +0xC08 is set from vf+0x728 just before) and 0x68FE82 (dying behavior, [esi+0x190] controller).
- **0x68FF8A** (UB_{Sld,Elt,Cop,HumanTurret,Kobin,Nsa,RSpy,Spt}_Default +0x78) posts event 0xB1, then requests `ONO_DIE` through the behavior bark helper 0x4D954F (→ [mgr]+0x5C). It skips this when controller +0x618 & 0x8000000 is set.
- **0x571241** AEPlayerPawn OnKilled: `ONO_LBRE` (last breath, when [0x792C63()+0xD4]) or `ONO_DIE`. Player only.
- Inside Request 0x6C1D67 at 0x6C204F: if pawn vf+0x2D0 (dead) is true, only `ONO_DIE` / `ONO_DIE_ST` are accepted; other keys are freed and refused. 0x6C1E46 gives `ONO_LBRE` / `ONO_DIE` a separate path.
- Nothing calls 0x6C1D67 directly; the only reference is the vtable slot 0x1063FB0.

## ConvictionNonLethal: NoDeathRattle

**NoDeathRattle=1.** Bark manager +0x5C is chained. NonLethal takes whatever the slot holds as long as it is 0x6C1D67 or code in another module, with the read and write under the patch lock. Since 2026-11-13 ConvictionNoDebrief does the same, so either mod may load first, and each works alone.

The hook refuses `ONO_DIE`, `ONO_DIE_ST` and `ONO_LBRE` for an AI or citizen pawn that has `bDieUnconscious`, or that Decide recorded as going down unconscious in the last 20 s (this includes friendly guards hit by melee, which the game rule makes unconscious). The refusal works like the game's own: pawn vf+0x650 BarkFailed, then free the key (0x40C431), then return 0.

Log line: `Death rattle ONO_DIE_ST of knocked-out ... muted`.

## Not done / open questions

- **Waking up.** `s_Unconscious`, `UnconsciousTimer` and `UnconsciousRevivePoint` exist in script (echeloncharacter.u), but the mod doesn't revive guards.
- **Whistle** (action prompt 0x77) is still unused here; a separate whistle key is ConvictionWhistle ([whistle.md](whistle.md)).
- Whether the non-lethal animation group covers crouched / cover takedowns (the police only get standing ones in Banya).
- Hunter / Infiltration counters may handle COOP_SPAWNER_PAWN_UNCONSCIOUS differently from DEAD (see [hunter-infiltration.md](hunter-infiltration.md)).

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: vtable slots (+0x730, +0x624, +0x6C, +0x78), pawn / controller fields); the rest were not re-checked. ConvictionNonLethal supports both builds (`mods/NonLethal/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- `animations\movemgr.bin` in the Ubisoft Conviction.umd is identical: the same size (4,977,011 bytes, so the TotalSize check passes) and the same 16 McIF ranges. `segregate_table.h` therefore serves both builds.
- The death bark 0x4C2717 is 0x4C2B14. UB_Sld_Default and UB_Elt_Default still share their +0x78 (0x690288).

| retail | Ubisoft | how |
|---|---|---|
| 0x40C431 | 0x40CB0B | map |
| 0x4B4A46 | 0x4B4E3C | map |
| 0x4BF4E9 | 0x4BF8E6 | nbr |
| 0x4BF53A | 0x4BF937 | nbr |
| 0x4BF547 | 0x4BF944 | nbr |
| 0x4BF56B | 0x4BF968 | nbr |
| 0x4C09E3 | 0x4C0DE0 | map |
| 0x4C217D | 0x4C257A | map |
| 0x4C2267 | 0x4C2664 | map |
| 0x4C2717 | 0x4C2B14 | map |
| 0x4D17AA | 0x4D1B8C | shape `call [eax+0x624]`, the only one nearby |
| 0x4D954F | not mapped | |
| 0x51DB56 | 0x51E223 | shape `call [eax+0x624]` |
| 0x53EAD0 | 0x53F1FF | nbr |
| 0x53ED04 | 0x53F433 | map |
| 0x54282F | 0x542F56 | fn |
| 0x55558D | 0x555CB1 | map |
| 0x55B01D | 0x55B6E9 | nbr |
| 0x55B52E | 0x55BBFA | map |
| 0x55B6C8 | 0x55BD94 | map |
| 0x55B7D3 | 0x55BE9F | map |
| 0x571241 | 0x57178A | nbr |
| 0x581E99 | 0x5823BC | nbr |
| 0x581FDD | not mapped | |
| 0x586161 | 0x586684 | map |
| 0x586D99 | 0x5872D5 | map |
| 0x58DE72 | 0x58E38C | nbr |
| 0x59E5A6 | not mapped | |
| 0x6085C0 | 0x6087CC | slot UB_Sld_Void +0x6C |
| 0x60862C | 0x608838 | fn `call 0x4C2B14` (death bark), after the +0xC08 store |
| 0x68F664 | 0x68F9B5 | shape `call [eax+0x624]` |
| 0x68FE82 | not mapped | |
| 0x68FF8A | 0x690288 | slot UB_Sld_Default / UB_Elt_Default +0x78 |
| 0x69D45F | 0x69D6F9 | shape `call [eax+0x624]` |
| 0x69D7A5 | 0x69DA3F | shape `call [eax+0x624]` |
| 0x6A1DE3 | 0x6A2079 | shape `call [eax+0x624]` |
| 0x6BC748 | not mapped | |
| 0x6C1D67 | 0x6C211C | map |
| 0x6C1E46 | 0x6C21FB | fn |
| 0x6C204F | 0x6C2404 | fn |
| 0x702446 | 0x7027CE | map |
| 0x703E47 | 0x7041A8 | fn same delta as its patch sites 0x703F3C / 0x703F42 |
| 0x703F3C | 0x70429D | map |
| 0x703F42 | 0x7042A3 | map |
| 0x704564 | 0x7048C5 | nbr |
| 0x704587 | 0x7048E8 | map |
| 0x70458D | 0x7048EE | map |
| 0x705119 | 0x70547A | map |
| 0x73F2DD | 0x73F612 | shape 0x84 / 0x71 |
| 0x73F2F1 | 0x73F626 | map |
| 0x73F2F7 | 0x73F62C | map |
| 0x7537EB | 0x753B65 | map |
| 0x755A50 | 0x755DDA | map |
| 0x755A8F | 0x755E19 | nbr |
| 0x755AD1 | 0x755E5B | map |
| 0x755AD7 | 0x755E61 | map |
| 0x7566E1 | 0x756A6B | map |
| 0x7566E7 | 0x756A71 | map |
| 0x75951E | 0x759873 | nbr |
| 0x759562 | 0x7598B7 | nbr |
| 0x7595B5 | 0x75990A | map |
| 0x75B706 | 0x75BA60 | slot |
| 0x75BB08 | 0x75BE62 | nbr |
| 0x75BC09 | 0x75BF63 | map |
| 0x75BC0F | 0x75BF69 | map |
| 0x75BC13 | 0x75BF6D | nbr |
| 0x75C092 | 0x75C3EC | map |
| 0x75C15E | 0x75C4B8 | slot |
| 0x75C425 | 0x75C77F | slot |
| 0x7645A5 | 0x7648F2 | nbr |
| 0x7645E7 | 0x764934 | nbr |
| 0x7646BD | 0x764A0A | nbr |
| 0x7658CB | 0x765C18 | nbr |
| 0x765E5C | 0x7661A9 | nbr |
| 0x765EF0 | 0x76623D | map |
| 0x765FEC | 0x766339 | map |
| 0x769038 | 0x769380 | call |
| 0x777252 | 0x7775A6 | map |
| 0x7772D2 | 0x777626 | fn |
| 0x7772D8 | 0x77762C | fn |
| 0x792C63 | 0x792ECC | map |
| 0x7C722F | 0x7C76E6 | map |
| 0xA560A0 | not mapped | |
| 0xD980F7 | 0xD97F98 | nbr |
| 0xFFDB2C | 0xFFDB64 | map |
| 0xFFE284 | 0xFFE2BC | map |
| 0xFFE9DC | 0xFFEA14 | vt |
| 0x1001DAC | 0x1001DE4 | map |
| 0x1001DB8 | 0x1001DF0 | map |
| 0x1063FB0 | 0x1064018 | slot |
| 0x10835FC | 0x1083654 | vt |
| 0x109FCAC | 0x109FD04 | vt |
| 0x10A09EC | 0x10A0A44 | vt |
| 0x10A516C | 0x10A51C4 | vt |
| 0x10A6064 | 0x10A60BC | vt |
| 0x10A90D4 | 0x10A912C | map |
| 0x1265EE4 | 0x1266F84 | map |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `fn` = same offset inside a mapped function, instruction boundary checked; `slot` = read from the Ubisoft vtable slot; `vt` = the class's RTTI vtable; `call` = called from a function this note names, at its neighbours' delta; `shape` = the only function nearby with the struct offsets / constants the note gives (checked by hand, not byte-checked); `not mapped` = not located in the Ubisoft exe.
