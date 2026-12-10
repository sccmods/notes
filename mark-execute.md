# Mark & Execute (`UEPLMarkManager`)

Player mark manager: RTTI `.?AVUEPLMarkManager@@`, vtable **0x10A9A9C** (base `UEMarkManager` 0xF5EECC). One per player controller, at controller+0x11F0 (the SEQ jobs read `pawn+0x5F0 → controller`, then `+0x11F0`). None of the functions below is called directly; every call goes through the vtable. Decompile them with `scripts/nokill-re/dec.ps1` (see [README.md](README.md#tools)).

## Fields

| Offset | Meaning |
|---|---|
| +0x2C / +0x30 | `TArray` of marks (data / count), 0x18-byte entries: +0 pawn, +8 flags (1 = valid, 2 = new, 4, 8, 0x10), +0x14 byte |
| +0x3C, +0x40 | max marks = `[+0x40] + [+0x3C]` (slot +0x78, 0x49B211; +0x3C copied from controller+0xC58 at Init) |
| +0x5C | execution tokens. +1 at 0x774574 (capped by `[+0x124]`), −1 at 0x774587, zeroed by 0x77427B and SetEnabled 0x776137. Serialized by slot +0xBC |
| +0x64 | controller, +0xB8 pawn (set in Init, slot +0x68) |
| +0xC0 | flags: 0x1 executing, 0x20 **execute without tokens**, 0x80, 0x100, 0x200, 0x1000 |
| +0xCC | flags: 0x1 marking allowed, 0x4, 0x8, 0x40 forced execute available |
| +0x174 / +0x178 | second pawn array searched by slot +0x124 |

## Vtable slots

| Slot | VA | ret | What |
|---|---|---|---|
| +0x068 | 0x775405 | 8 | Init(controller, pawn) |
| +0x06C | 0x776167 | 4 | Tick(float dt). Called from the controller tick 0x575901 (call 0x575B97, controller+0x11F0), so at the same sim point on both co-op PCs. Calls Execute (+0xC4) through the vtable |
| +0x070 | 0x7763A0 | 8 | FindMarkTarget(int, int): candidate under the reticle (also scores already-marked pawns), traces visibility |
| +0x074 | 0x7742AD | 0 | TryMark(): mark button. FindMarkTarget → unmark (+0x80) when already marked, else AddMark (+0x128); plays the fail sound `[+0xA0]`/`[+0xA4]` |
| +0x078 | 0x49B211 | 0 | MaxMarks |
| +0x080 | 0x775950 | 8 | Unmark(pawn, playSound) |
| +0x084 | 0x773F9F | 4 | IsMarked(pawn) |
| +0x0A0 | 0x77422A | 0 | **CanExecute**: `flags+0xC0 & 0x20 || tokens > 0`. The CE "Execute On" cheat nops the `jle` at 0x774238 |
| +0x0B0 | 0x77423E | 0 | IsExecuteAvailable: pawn busy checks (0x5548EF, 0x56686E) → 0; `+0xCC & 0x40` → 1; else CanExecute |
| +0x0B8 | 0x776137 | 8 | SetEnabled(on, clear): clear → ClearAllMarks (0x7759DD) and tokens = 0; bit 1 of +0x60 |
| +0x0C4 | 0x7777BA | 4 | Execute(int): starts the execution (0x775A9F) |
| +0x0CC | 0x7740F4 | 0 | IsExecuting (`+0xC0 & 1`) |
| +0x0D8 | 0x774D42 | 0 | mark count (`[+0x30]`) |
| +0x110 | 0x776162 | — | jmp ClearAllMarks 0x7759DD (thiscall, no args, plain ret: sends SAM_ACTION_UNMARK_ALL to the controller if any mark, then removes the last mark (0x7755B9) until +0x30 = 0) |
| +0x120 | 0x77478B | 8 | FindMark(pawn, int* index) |
| +0x128 | 0x777252 | 8 | **AddMark(pawn, force)**: the only code that appends to the mark array (0x77729D). Calls CanMark |
| +0x12C | 0x7747C0 | 0xC | **CanMark(pawn, force, int* reason)**: needs `+0xCC & 1` or force, slots free (reason 1 = full), not marked by the coop partner (reason 2) |

## Retribution mode

Slot +0x100 (0x77524E) `StartRetribution(int rage, float duration)`: with `rage != 0` it sets `+0xCC |= 0x40` (execute available without tokens), pawn+0x68C |= 2, slow motion and the RetributionRage sound; it always sets pawn+0xC74 = FLT_MAX and the duration at +0x15C. Slot +0x104 (0x775D72) stops it (pawn+0xC74 = −1, clears 0x40, ClearAllMarks). The retribution tick 0x775E92 runs only while `+0xCC & 0x40` and calls +0x104 when the duration runs out. Callers: `UEPLSEQJobStartRetributionMode` / `…Stop…` (0x723C10 / 0x723CE9) and the console handler 0x598FD6. Story use: 03_Airfield, 06_WindowlessBuilding (`WithRageMode=0`), 08_ThirdEchelon_B `BB10_Retribution` (`WithRageMode=1`). No sequence waits for an execution there.

## Script jobs

`UEPLSEQJob*` vtables are 0x90 bytes; parse is slot +0x5C, execute +0x60 (reading +0xEC/+0xF0 lands in the next class's vtable).

| Job | vtable | execute | What it does to the manager (`controller+0x11F0`) |
|---|---|---|---|
| PlayerMark | 0x10998D4 | 0x722EAD | `Object` empty → TryMark (+0x74), else AddMark(obj, force=1) (+0x128) |
| PlayerForceMarkAlways | 0x1098D94 | 0x721679 | ClearAllPreviousMark → +0x110; `+0x54` bit 1 = Enable (CanMark accepts while set); Enable → max slots +0xE4(NbrMark), +0x9C × NbrToken |
| PlayerExecute | 0x10989A4 | 0x721132 | Execute(1) (+0xC4) |
| PlayerAddExecuteToken | 0x1097C24 | 0x720531 | +0x9C(0) |

## Story scenes that need Mark & Execute

Found by unpacking every story map's `sequences/` folder from its UMD (`scripts/nokill-re/seqdump.py` prints one sequence XML compactly):

| Map | Sequence | Waits for |
|---|---|---|
| 01_Market | `SE190_NewFlashback` | the flashback; plays `se200`, the execution itself is an animation on a raw Y press (`RAW_BUTTON_INPUT`) |
| 01_Market | `se200_Tuto_MarkAndExecute` | `MAE_NPC_WAS_MARKED` on EAIGramkosThug_2 and _4 (marks made through the PlayerMark job) |
| 01_Market | `BB03_MAE` | all buttons off; `MAE_NPC_WAS_MARKED` on EAIGramkosThug_5 and _6 with the normal mark button, then `SAM_ACTION_EXECUTE` and `SAM_ACTION_EXECUTE_FINISHED` before control returns |
| 11_WhiteHouse_B | `se280_Spec_BeforeInterrogateReed` | ForceMarkAlways(Enable=1, NbrMark=5, NbrToken=1); 5 × `SAM_ACTION_MARK`; then interrogation by button |
| 05_WashingtonMonument | `SpotterMark` | nothing; the script marks the three spotters (PlayerMark with Object) |

The `Global_Tutorial_*` sequences in every map only show tutorial text on M&E events.

## Sequences (SEQ)

- `SEQSequence` vtable **0x11475CC**. Every start goes through `SEQSequence::Start` **0xAD1819** (`__thiscall`, no args; callers 0xABC3E5, 0xABDCED, PlaySequence 0xAE1ADA, StartSequence job 0xAE2553). StopSequence job → 0xAD047C(1).
- `+0x40` FName dword (index in the low 19 bits, number << 19), the XML `name`. `+0x44`/`+0x4C` indexes of related objects in the SEQ object table. `+0xD0` state: Start sets 2; 0xAD0537 treats 2, 3, 5 as active.
- SEQ object table: `TArray` data `[0x148C474]`, count `[0x148C478]` (entries may be null).
- `FName(const char*, EFindName)` = 0x458F10, `__thiscall(FName* out, …)`, ret 8. Find mode 0 never adds a name.

## ConvictionNoMarkExecute

Source: `mods/NoMarkExecute/`.

Points slots +0x70, +0x74, +0xA0, +0xB0, +0xC4, +0x128 and +0x12C at gates and puts a jmp to the same gate on each vanilla entry. A gate calls the vanilla code (through a trampoline built from the known vanilla prologue bytes, so another plugin's entry hook is bypassed) only while a sequence named in `AllowDuringSequences` is active; otherwise it returns 0 (CanMark sets `*reason = 0`). Active sequences are recorded by a hook on SEQSequence::Start, with a throttled scan of the SEQ object table as a fallback (for example after a checkpoint load). `AllowRetribution=1` also lets everything through for a manager in retribution mode: slots +0x68 (Init, 0x775405), +0x100 (StartRetribution) and +0x104 (StopRetribution) are wrapped (vtable only) to keep the set of managers in retribution; Init removes a manager so a new object at a reused address does not inherit it. `AllowSpotterMarks=1` adds `SpotterMark` in a scripted-marks-only mode: AddMark / CanMark pass when `force != 0` (PlayerMark with an Object; the mark button's TryMark passes 0), everything else stays blocked; needed because that sequence never stops. 07_LincolnMemorial has no scripted marks or M&E waits (all 139 sequences checked). A watchdog re-asserts the slots and entries every `WatchdogMs`. Melee takedowns still work (they only earn a token, which can no longer be spent).

Leftover marks (made in an exempt sequence, or before a live DisableMarkExecute 0 → 1) could be neither executed nor removed. Slot +0x6C (Tick) is wrapped (vtable only): when the manager has marks and is blocked even for scripted marks, ClearAllMarks runs before the vanilla Tick. Retribution's Stop clears them itself.

The HUD's IsExecuteAvailable calls (+0xB0 at 0xD97EC9, 0xD983ED, 0xD983FA, 0xD98807) and any FindMarkTarget call from 0xD96000–0xD99000 never run the sequence scan, so the scan stays on sim ticks. The +0x70 call at 0xD962F3 is a Flash object's, not the mark manager's.

## HUD mark counters (`FlashHudMarkerManager`, `hud_bar.gfx`)

The chevrons above the weapon panel are `_root.HUDBar.HUDMarkersMod.Marks.HudMarkCounter1..9`; `HUDMarkersMod.execText` is the "execute available" text. All the code that drives them is in 0xD96000–0xD99000, and the counter count always comes from the mark manager's MaxMarks (slot +0x78, 0x49B211, `[+0x40] + [+0x3C]`; the function is shared with the `UEMarkManager` vtable 0xF5EF44):

- 0xD97E96 (called from the update 0xD980F7 at 0xD98212 and from 0xD7FB4A) polls MaxMarks every tick. When it differs from the cached `hud+0x8C`, it slides `Marks._x` (only if IsExecuteAvailable), stores it, and calls 0xD9771A.
- 0xD9771A hides all nine counters (element vf+0xB8, visible 0), shows 1..MaxMarks (`Unmarked` state unless `hud+0x84`), then maps the existing marks onto counters `hud+0x8C − i`.
- 0xD980F7 also reads +0x78 into `hud+0x8C` (0xD981AF, 0xD981E3) and skips the execText slide when `hud+0x8C <= 0`.

MaxMarks = 0 for these callers therefore removes every chevron, and a later non-zero value brings them back on the next tick. Missing counter clips (index ≤ 0) come back null and are skipped.

ConvictionNoMarkExecute `HideMarkCounters=1`: points slot +0x78 at a gate (slot only, never the shared entry) that returns 0 when the return address is in 0xD96000–0xD99000 and the manager is not allowed (same `Allowed()` as the other gates). Every other caller gets the vanilla value.

## Ubisoft Connect 2015

Ubisoft Connect 2015: no offset in this note was found to differ. The ported mod's byte checks confirm the ones they contain (this note uses: fields, vtable slots (UEPLMarkManager vtable 0x10A9AF4), job vtable layout); the rest were not re-checked. ConvictionNoMarkExecute supports both builds (`mods/NoMarkExecute/`). Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).

- The HUD mark-counter code moved by a constant −0x15F: 0xD96000–0xD99000 is 0xD95EA1–0xD98EA1 on Ubisoft. That is the return-address range the `HideMarkCounters` gate tests.
- ClearAllMarks 0x7759DD is 0x775D31. The SEQ object table `[0x148C474]` / count `[0x148C478]` is `[0x148D574]` / `[0x148D578]`; this is the least certain global the mods use.
- The two SEQSequence::Start callers 0xABC3E5 / 0xABDCED were not matched to function starts. Their Ubisoft calls to 0xAD1F31 are at 0xABCECB and 0xABE630; 0xAD1F31 has only four callers.

| retail | Ubisoft | how |
|---|---|---|
| 0x458F10 | 0x4596CE | map, weak |
| 0x49B211 | 0x49B5CC | map |
| 0x5548EF | 0x55502F | call |
| 0x56686E | 0x566F91 | ref 2nd busy check called from IsExecuteAvailable 0x774592 |
| 0x575901 | 0x575E4A | nbr |
| 0x575B97 | 0x5760E0 | nbr |
| 0x598FD6 | not mapped | |
| 0x720531 | 0x720867 | slot |
| 0x721132 | 0x721425 | slot UEPLSEQJobPlayerExecute execute +0x60 |
| 0x721679 | 0x72196C | slot |
| 0x722EAD | 0x7231E3 | slot |
| 0x723C10 | 0x723F46 | slot UEPLSEQJobStartRetributionMode execute +0x60 |
| 0x723CE9 | 0x72401F | slot UEPLSEQJobStopRetributionMode execute +0x60 |
| 0x773F9F | 0x7742F3 | slot |
| 0x7740F4 | 0x774450 | slot |
| 0x77422A | 0x77457E | map |
| 0x774238 | 0x77458C | fn |
| 0x77423E | 0x774592 | map |
| 0x77427B | 0x7745CF | fn |
| 0x7742AD | 0x774601 | map |
| 0x774574 | 0x7748C8 | shape +0x5C += 1, capped by +0x124 |
| 0x774587 | 0x7748DB | map |
| 0x77478B | 0x774ADF | nbr |
| 0x7747C0 | 0x774B14 | map |
| 0x774D42 | 0x775096 | nbr |
| 0x77524E | 0x7755A2 | map |
| 0x775405 | 0x775759 | map |
| 0x7755B9 | 0x77590D | nbr |
| 0x775950 | 0x775CA4 | slot UEPLMarkManager +0x80 |
| 0x7759DD | 0x775D31 | map |
| 0x775A9F | 0x775DF3 | nbr |
| 0x775D72 | 0x7760C6 | map |
| 0x775E92 | 0x7761E6 | nbr |
| 0x776137 | 0x77648B | nbr |
| 0x776162 | 0x7764B6 | nbr |
| 0x776167 | 0x7764BB | map |
| 0x7763A0 | 0x7766F4 | map |
| 0x777252 | 0x7775A6 | map |
| 0x77729D | 0x7775F1 | fn |
| 0x7777BA | 0x777B0E | map |
| 0xABC3E5 | not mapped | Ubisoft call to SEQSequence::Start at 0xABCECB |
| 0xABDCED | not mapped | Ubisoft call at 0xABE630 |
| 0xAD047C | 0xAD0BA1 | slot |
| 0xAD0537 | 0xAD0C4F | call |
| 0xAD1819 | 0xAD1F31 | map |
| 0xAE1ADA | 0xAE21E0 | ref calls SEQSequence::Start at 0xAE2220 |
| 0xAE2553 | 0xAE2C92 | ref calls SEQSequence::Start at 0xAE2C99 |
| 0xD7FB4A | 0xD7F7FF | ref call to 0xD97D37 |
| 0xD96000 | 0xD95EA1 | map, weak |
| 0xD962F3 | 0xD96194 | range `call [eax+0x70]` |
| 0xD9771A | 0xD975BB | nbr |
| 0xD97E96 | 0xD97D37 | nbr |
| 0xD97EC9 | 0xD97D6A | range HUD-marker code moved -0x15F; `call [eax+0xB0]` |
| 0xD980F7 | 0xD97F98 | nbr |
| 0xD981AF | 0xD98050 | range `call [eax+0x78]` |
| 0xD981E3 | 0xD98084 | range `call [eax+0x78]` |
| 0xD98212 | 0xD980B3 | nbr |
| 0xD983ED | 0xD9828E | range `call [eax+0xB0]` |
| 0xD983FA | 0xD9829B | range `call [eax+0xB0]` |
| 0xD98807 | 0xD986A8 | range `call [eax+0xB0]` |
| 0xD99000 | 0xD98EA1 | map, weak |
| 0xF5EECC | 0xF5EF04 | vt UEMarkManager |
| 0xF5EF44 | 0xF5EF7C | slot |
| 0x1097C24 | 0x1097C7C | vt |
| 0x10989A4 | 0x10989FC | vt |
| 0x1098D94 | 0x1098DEC | vt |
| 0x10998D4 | 0x109992C | vt |
| 0x10A9A9C | 0x10A9AF4 | map |
| 0x11475CC | 0x114759C | map |
| 0x148C474 | 0x148D574 | map |
| 0x148C478 | 0x148D578 | glob count, [0x148D574]+4 |

how: `map` = in ubi2015-addresses (byte-checked against the Ubisoft exe; `weak` = only partly); `nbr` = inferred: the nearest mapped addresses on both sides moved by the same amount and an instruction starts there (not byte-checked; right for every mapped address it was tested on); `fn` = same offset inside a mapped function, instruction boundary checked; `slot` = read from the Ubisoft vtable slot; `vt` = the class's RTTI vtable; `call` = called from a function this note names, at its neighbours' delta; `ref` = read out of matched Ubisoft code; `shape` = the only function nearby with the struct offsets / constants the note gives (checked by hand, not byte-checked); `range` = inside a block that moved by a constant amount, instruction checked; `glob` = global used by a function this note names, at the usual .data delta; `not mapped` = not located in the Ubisoft exe.
