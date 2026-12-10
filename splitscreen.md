# Split screen (ConvictionSplitscreen)

Local two-player split screen in one game, offline. Built from RE of retail 1.04 and Ubisoft Connect 2015. Source: `mods/Splitscreen/`. Ubisoft Connect 2015 was tested in Windows Sandbox on 2026-12-03; retail runtime remains unverified.

Addresses are retail 1.04. Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end; the mod supports both builds. See also [ubi2015-addresses.md](ubi2015-addresses.md) and [game-builds.md](game-builds.md).

## Design

The Ubisoft front end uses `FlashMenu3DManager`, which calls its base command
handler directly. Its own command slot is also hooked so session setup actually
runs. Player 2's lobby input is detached before each map load and created again
on return: the engine can destroy the object while leaving `vp1+0x60` dangling.
Stale pointers are checked against the viewport's input array before use/cleanup.

The Sandbox run loaded all 48 mods and covered Player2 sign-in and its separate
save, two story-map loads/returns, live layout changes, resize and leaving split
screen for solo Hunter. A guest-only simulated XInput controller moved and turned
P2 independently, opened pause, and edited P2's equipment after returning. In the
lobby, **Change Character** selects whose controls are active; **B** backs out of
an equipment row before **X** switches back to P1. Physical pads/rumble, a full
mission and other game executables were not tested. See the manager's
`harness/sandbox/README.md` for the complete test record.

- **Start.** CO-OP gets a SPLIT SCREEN connection type (id 2). The game's own `InitMPConnection TYPE=SPLIT` branch sets the pre-game manager's split flags. The mod watches those flags after every menu command and starts or ends its session.
- **Session start.** If the net flag is set, the session is refused. Otherwise:
  - P2's profile is signed in to slot 1 (`pm+0x234`).
  - vp1 gets a real second UInput at `+0x60`, built the way the UViewport ctor builds its own.
  - Input ids are set: P1 = 0, P2 = 1.
  - From here the game's 360 lobby code runs as is.
- **Session end.** It ends on UnInit or another InitMPConnection (split flag cleared), on a networked LoadMap, or on a story map (mode 0).
  - vp1 vtbl+0xE4 removes the second input.
  - The ids go back to -1 and the pad tables are restored.
- **Input.** Every split player's input carries its virtual pad id, the same as its profile slot (the PEC at 0x5189A5 uses the id as the profile index).
  - XInputGetState/SetState (IAT) map virtual id → `Player1`/`Player2` XInput user. KB/M gets "not connected".
  - `is-XInput[id]` is forced on. The acquired byte is cleared when there is no DI device (avoids a null Unacquire).
  - The pad gate passes while the window is foreground.
  - The DI poll is skipped.
  - In game the lobby's second input on vp1 is skipped, because P2 reads through vp2's own input.
  - Keyboard and mouse stay with vp1.
- **Pause.** P2's START edge, in game, posts Esc (WM_KEYDOWN/UP) to the game window and is masked from P2's state.
- **Layout.** The call to the game's halving (0x798577) is replaced with an absolute layout from GetClientRect of the game window:
  - Side by side (`Vertical`) or top / bottom (`Horizontal`).
  - It is re-checked on every P1 input read. A window, resize or Alt+Enter change re-lays out, and there is no width creep.
  - The menu-size doubling at 0x858E1D follows the layout (`+4` width / `+8` height).
  - A viewport resize (0x849AE8) sets the Flash manager size (`vp+0x7C` +4/+8) to that viewport's own size. After every split / single layout the mod sets it back to the whole client under the Flash lock and refits the movies (0x8590E2). Without this a live layout switch shrinks the HUD further each time.
- **HUD.** Side by side keeps the game's split movies. Top / bottom:
  - The split movies can't be used: `HUD_SplitScreen` has an unnamed divider shape (id 35, depth 440, x 635..645, full height) and unnamed masks (depth 3 → 7 over HealthFeedback, depth 280 → 377 over HUDBar); `HUD_SplitScreen2` a mask at depth 3. Not reachable from Flash variables.
  - So both split HUD objects get `Ingame\HUD_Multi.swf` (the co-op full-screen HUD, no divider or masks): the path pushes at 0xD838D1 / 0xD83915 are switched at map load (the layout choice at HUD creation wins; a live switch changes the HUD from the next map).
  - Each frame, after the GViewport call (0x858F12 / 0x858FB8, chained), the clips of a split-flagged HUD_Multi are moved into that player's viewport (`hud+0xBC`; stage units, the movie spans the client): `_x` anchored left / centre / right, `_y` centred, scale k = min(areaW/1280, areaH/720) (0.5). Original + offset, re-taken whenever the game writes a new value.
  - Classes: fill (stretched to the area) SuppressionHalo, HealthFeedback, BlackFlash. Centre Turret, HudReticule, HudSubtitle, HudTimer, GodModeFeedback, InstructionMessage2, PECMain, LastStandMod, HunterMod. Left PiP_Bar, InstructionMessage, CameraInformation. Right CoopObjectives, Challenge, HUD_GameMessage, EMPHealthObjectives, Hacking, HUDBar, FaceOffMod, CosteReload. Prompts (Hud*Button, 18) left for P1, right for P2.
  - Markers (Markers*, WaypointLocator, TeamLocator, EmpLocator, OpponentLocator) are not moved: 0xDACA36 places them in screen space (identity mapping), and the movie duplicates them at runtime, so no `_root` transform is possible.
  - Movie → HUD: movie `+0x58` owner list, first = the HUD (vtbl 0x11B42D4). HUD `+0x94` split, `+0x90` = P2 (its viewport is engine vtbl+0x114), set at 0xDA11F2.
- **Prompt widths.** The prompt HUD rebuild (vtbl+0xD4 0xDA3D88) appends to `+0x64` / `+0x74` on every viewport size change without clearing them. Jmp at 0xDA3E2D clears both counts (`+0x68`, `+0x78`) first.
- **Prompt glyphs.** Glyph text (0xD791FE via 0x4EE841 and others) reads player 1's settings only (0x790FEE, `pm+0x230`, `+0x10` use controller). The HUD element calls in the table below run through a per-slot thunk that sets `+0x10` for the element's player (`el+0x38` = HUD, `+0x90`) and puts it back after: P2 always pad, P1 pad when `Player1` is a controller.
- **Map URL.** During a session the LoadMap `?splitscreen` test returns 1 for non-entry, non-story maps, so the split survives map changes inside co-op. A story map ends the session.
- **FOV.** The split multiplier (0x51AF67) has three cases:
  - `FOVMultiplier` > 0: that value.
  - AUTO side by side: the game's value. This is ConvictionCamera.ini `m_splitscreenFOVmultiplier`, which Sights edits.
  - AUTO top / bottom: 1.0 (a half is wider than the full screen).
- **Safety.**
  - Every site is byte-checked.
  - Core hooks install all or nothing.
  - The menu entry, FOV and menu height hooks are optional.
  - Nothing acts while `0x142DFC4` != 0.
  - The mod steps aside when `scc::DoneByOther(Job::Splitscreen)` names another mod.
  - Shared 5-byte call sites go through `scc::ChainCall5`: DI poll, layout, LoadMap split option, both FOV calls, both GViewport calls (also used by Widescreen). Glyph vtable slots chain too (another module's pointer is kept as next).
  - `ConvictionReload` re-reads everything but `Enabled` (restart).

## Addresses (1.04)

| What | Address | Notes |
|---|---|---|
| Pre-game menu command | vtbl 0x11ACE64 +0x2C → 0xD7C2EA | thiscall(mgr, cmd, args, int) ret 0xC; split flags mgr+0x2F8 / +0x300 (set 0xD7CF10, cleared 0xD7CE78 / 0xD7CDB7) |
| GetConnectionTypes | 0xD7E679; mid-hook 0xD7E83C `68 D4 DA 1A 01` → 0xD7E841 | labels TArray<FString> ebp+0x44 (AddItem 0x444F8B), ids ebp+4 / availability ebp+0x34 (AddItem 0x457A2D), PLAYERMATCH ebp+0x7C |
| Localize | 0x445AEA cdecl(sect, key, "Localization\\Menus", 0, 0) | `CONNECTIONTYPE.SplitScreen` |
| UWindowsViewport vtbl | 0x10EAB3C | +0x60 rumble 0x8EFD29, +0x68 ReadInput 0x8F0A90, +0x8C fullscreen, +0x90 resize, +0xD0 main-pad assign 0x8EFE6D, +0xE4 remove 2nd input, +0xE8 init |
| UViewport fields | | +0x54 input class, +0x58/+0x5C input, +0x60 2nd input, +0x64 inputs TArray, +0xD8/+0xDC size, +0xE8/+0xEC origin, +0xF0/+0xF4 full size, +0x3F4 window (+4 HWND), +0x414 focus |
| UInput | vtbl 0x10C195C | +0x60 Init(vp), +0xA4 / +0xA8 get / set pad id (+0x52CC) |
| Input construction | StaticConstructObject 0x44D2AC, transient package 0x4489DE, warn device [0x1265ED8] | as in the UViewport ctor 0x84AB58 (0x84AC4D) |
| Pad gate | 0x8F0009 (callers 0x8F0B7C, 0x8F1090 keep edx) | replaced by a jmp to a stub |
| DI poll | call 0x8F0BB7 → 0x8EFE88 | non-zero → XInput read |
| Pad tables | 0x1430E34 is-XInput[2], 0x1430E28 DI device[2], 0x1430E18 acquired[2], 0x1430E4C pad count, 0x1430E1A main pad | only 2 slots |
| XInput IAT | 0xF29B20 GetState (ord 2), 0xF29B24 SetState (ord 3) | XINPUT1_3 |
| Engine | GetEngine 0x792C63; +0x44 client (+0x2C viewports), +0x1FC & 0x100 split, +0x210 vp2, vtbl+0x1F0 profile manager, +0x128 local controller 0x796F8A | |
| Layout | call 0x7A187A → 0x798577 | client vtbl+0x7C new viewport, TArray remove 0x824DB6, resize 0x849ACC |
| LoadMap split option | call 0x7A083F → HasOption 0x871DFB; IsEntry 0x872422 | |
| Session mode | Session::GetInt 0x845154 (idx 3), g_pSession [0x142DFB8] | 0 = story |
| Profiles | pm vtbl 0xF3BD9C +0x14 SignIn(FString*, slot, 0); GetProfile 0x790A89; slots pm+0x230 / +0x234 | |
| Split FOV | 0x51AF67, calls 0x5B3312 / 0x5BA3F4 | cam+0x25AD8 != 0 = not split |
| Menu size | 0x858E1D `D1 66 04` | `D1 66 08` doubles height |
| Flash manager | E+0x58 = vp+0x7C; lock 0x85830D(m,1), unlock 0x858342, refit 0x8590E2; +4/+8 size | bound 0x858DCD |
| GViewport | ctor 0x858264 thiscall(7) ret 0x1C; calls 0x858F12 (loop), 0x858FB8 (one), edi = movie | movie +0x04 path, +0x20 desc (+8/+0xC stage), +0x28 view, +0x58 owners |
| HUD creation | 0xD83877 (mode 5 = split): push 0xD838D1 / 0xD83915 → 0x11AED88 / 0x11AED6C; HUD_Multi 0x11AEDA4 | HUD init loads its own movie (0xDA08C9) |
| Prompt HUD | rebuild 0xDA3D88, loop 0xDA3E2D `33 F6 39 7B 10 0F 8E`, layout 0xDA3B59 | +0x64 / +0x74 width arrays |
| Glyph slots | 0x11B25B4, 0x11B27FC, 0x11B32D4, 0x11B4E58 (updates); SetText 0xDAAED2 / 0xDAAF0B at 0x11B25B8/BC, 0x11B2800/04, 0x11B32D8/DC, 0x11B3470/74, 0x11B4178/7C, 0x11B4498/9C | |
| Selector owner | UPlayerActionSelector +0x44 = controller (init 0x765143) | used by NonLethal |

## Other mods with two players

Done:
- **NonLethal**: in split screen the knockout key goes only to the selector whose controller is GetLocalController (player 1). Solo is unchanged.

Already fine:
- **Cheats, Taser, Whistle**: they act on GetLocalController, so only player 1 gets them. Split screen is offline, so there is no desync.
- **ShadowGlow**: it handles every player pawn.
- **Sights**: its `SplitscreenFOVMultiplier` is what AUTO uses side by side.
- **Windowed**: resizes are re-laid out by this mod.

Checklist (not changed):
- **Sonar**: renderer-global. Both views get one player's sonar state; check which.
- **NoMarkExecute**: the HUD counters are hidden per call. Check that both HUDs hide them.
- **Cheats, Taser, Whistle, NonLethal keys for player 2**: a pad binding or a second key set would be needed.
- **Checkpoints**: the reload keys act on the whole game. Fine, but both players respawn.
- **Smooth / frame interpolation**: only one camera is smoothed per frame. Check both views.
- **RPC**: shows one player.

## In-game test checklist

1. Log: `Core hooks installed`, `Menu entry hook installed`, `FOV multiplier hook installed`, no `Unexpected code`.
2. CO-OP shows SPLIT SCREEN; the log shows `Connection type SplitScreen (id 2) added`.
3. Pick it: `Split session started`, `Player 2 profile ... signed in to slot 1 (ok)`, `Lobby inputs: ...`. P2's pad navigates the lobby. P1 KB/M still works.
4. Start a mission or Deniable Ops map: `Layout (map load): side by side ...`, `Split match: both viewports active`. Each pad moves only its own Sam. P1 KB/M moves P1.
5. Rumble: each pad rumbles only for its own player.
6. P2 START opens the pause menu; P1 Esc / START too. Can P2 navigate the pause menu?
7. Alt+Enter / F11 (Windowed) and a resolution change: halves stay exact (log `Layout (size changed)`).
8. `Layout=Horizontal` live (mod menu): top / bottom at once, menus scaled, FOV = full-screen view. Switch back and forth several times: the HUD size stays the same each time.
9. HUD side by side: the game's split HUDs, unchanged.
10. HUD top / bottom (map loaded with `Horizontal`): log `Split HUD movies: full-screen co-op HUD`, `Player 1 HUD ... moved`, `Player 2 HUD ... moved`; no divider, no `neither player's`. Check each clip class: health bar / weapon bottom right of each half, timer top centre, objectives right, prompts left (P1) / right (P2), damage effects cover only the own half, markers on the right targets, reticule at each view's aim point. PEC / challenge popups, Hunter / Last Stand / Face-off HUDs.
11. Prompts after a window resize: no wrong spacing (width arrays).
12. Prompt glyphs: P2 shows pad buttons; P1 keyboard keys with `Player1=KBM`, pad buttons with a controller.
13. Back to the menu, start another split map: `New menu manager ...: split flags restored` if needed, the split still works.
14. Leave split, play online or LAN: no split, `Split session ended`.
15. Challenges / Deniable Ops with P2's profile: no crash at challenge map start (0x580F8C).
16. A story map from the split lobby: it loads single and the session ends.
17. P2's profile file `<Player2Profile>@profile.sav` is created and saved.

## Open questions / assumptions

- Can P2 navigate the pause menu? Only START → Esc is wired, and pause input may only read vp1's main input.
- Glyphs: only the listed HUD element calls are wrapped; text set from elsewhere (pause menu, world prompts, `PC+0x604 & 2` pad mode) still follows player 1.
- Top / bottom HUD: clip classes are from frame-1 positions; AS tweens that add to `_x` could drift. A clip the game moves in screen space would be misplaced (reticule?).
- SignIn of slot 1 is called directly. Its UI events, and whether P2's profile is saved at the end, are unknown.
- Re-arming a new pre-game manager after a split match is a guess (the flags start at 0 on a new manager).
- Re-layout runs inside P1's ReadInput. The game itself lays out only at LoadMap.
- Esc through WM_KEYDOWN assumes the game's key-down path takes posted messages for vp1.
- vp2+0x388 (the gate's second test) is not set by us, and the gate stub doesn't need it.
- No story-map split. No KB/M for P2. No challenge-map guard (offsets unverified).

## Ubisoft Connect 2015

ConvictionSplitscreen supports both builds: 96 `scc::VA(retail, Ubisoft)` uses (86 distinct pairs) and a second copy of every byte pattern that holds an absolute address. On any other build nothing installs. The design above is unchanged. No struct offset in this note was found to differ: the menu-manager split flags are still +0x2F8 / +0x300, and the viewport, input, profile-manager and HUD fields are the same. The co-op structures are identical too.

- **Glyph / HUD vtables moved by a uniform +0x228.** That covers every glyph update and SetText slot below and the HUD vtable 0x11B42D4. They belong to the same classes: FlashHudCoste, MarkerManager, Inventory, PEC, Revive, Objectives and Buttons.
- **.data:** the pad tables moved by +0x10C8, GWarn (warn device) by +0x10A0, the net flag and g_pSession by +0x10C0. The HUD movie path strings moved +0x228 like the vtables.
- **The pad-gate stub has a per-build copy** (`Stub_PadGateUbi`). The gate compares globals by absolute address: pad count 0x1431F14 and 0x13A323C on Ubisoft.
- **The split flags are written at 0xD7CBE9 / 0xD7CBEF** in the `TYPE=SPLIT` branch, and cleared at 0xD7CB2D / 0xD7CA6C.
- The `TransientPkg`, `IsEntryUrl`, `HasSplit`, connection-type and HUD-path checks carry Ubisoft operands, e.g. `68 FC DC 1A 01` for the mid-hook's push and `68 B0 EF 1A 01` / `68 94 EF 1A 01` for the HUD paths.

Retail → Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md), byte-checked by the mod; *code* = read from the Ubisoft exe; *slot* = read from the Ubisoft vtable slot; *nbr* = at the delta of the mapped addresses on both sides, instruction checked; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0x11ACE64 → 0xD7C2EA | 0x11AD08C → 0xD7BF9F | pre-game manager vtbl, +0x2C command handler | *map* |
| 0xD7CF10 | 0xD7CBE9 / 0xD7CBEF | split flags set (+0x2F8, +0x300) | *code*: the two `mov [edi+…],eax` in the `SPLIT` branch |
| 0xD7CE78 / 0xD7CDB7 | 0xD7CB2D / 0xD7CA6C | split flag cleared | *nbr*: `mov [edi+2F8h],ebx` / `mov [esi+2F8h],ebx` |
| 0xD7E679 | 0xD7E32E | GetConnectionTypes command | *nbr*: the handler's `push "GetConnectionTypes"` compare |
| 0xD7E83C → 0xD7E841 | 0xD7E4F1 → 0xD7E4F6 | connection-type mid-hook | *map* |
| 0x11ADAD4 | 0x11ADCFC | the mid-hook's `push` operand | *map* |
| 0x444F8B / 0x457A2D | 0x44586A / 0x46001D | TArray AddItem (labels / ids) | *map* (weak: merged helpers) |
| 0x445AEA | 0x4463C9 | Localize | *map* |
| 0x10EAB3C | 0x10EAB14 | UWindowsViewport vtbl | *map*; slots unchanged |
| 0x8EFD29 / 0x8F0A90 / 0x8EFE6D | 0x8F0330 / 0x8F1097 / 0x8F0474 | rumble +0x60 / ReadInput +0x68 / main-pad assign +0xD0 | *map* |
| 0x10C195C | 0x10C19B4 | UInput vtbl | *slot*: RTTI |
| 0x44D2AC / 0x4489DE / 0x1265ED8 | 0x44DB07 / 0x4492DA / 0x1266F78 | StaticConstructObject / transient package / warn device | *map* |
| 0x84AB58 | 0x84AD3E | UViewport ctor | *code*: the function holding 0x84AE33 at the same delta |
| 0x84AC4D | 0x84AE33 | its input construction | *map* |
| 0x8F0009 | 0x8F0610 | pad gate | *map* |
| 0x8F0B7C / 0x8F1090 | 0x8F1183 / 0x8F1697 | the gate's two callers (`call`) | *code*: `call 0x8F0610`; the mod checks the `mov ecx,esi` before them, 0x8F1181 / 0x8F1695 (*map*) |
| 0x8F0BB7 → 0x8EFE88 | 0x8F11BE → 0x8F048F | DI poll call | *map* |
| 0x1430E34 / 0x1430E28 / 0x1430E18 | 0x1431EFC / 0x1431EF0 / 0x1431EE0 | is-XInput[2] / DI device[2] / acquired[2] | *map* (+0x10C8) |
| 0x1430E4C / 0x1430E1A | 0x1431F14 / 0x1431EE2 | pad count / main pad | *map*: the gate stub and the main-pad check carry them |
| 0xF29B20 / 0xF29B24 | 0xF29B24 / 0xF29B28 | XInputGetState / SetState IAT | *map* |
| 0x792C63 / 0x796F8A | 0x792ECC / 0x797210 | GetEngine / local controller (E vtbl+0x128) | *map* |
| 0x7A187A → 0x798577 | 0x7A1DA2 → 0x798AB7 | layout call | *map* |
| 0x824DB6 | 0x547B5B | TArray remove | *map* (weak: merged helper, −0x2DD25B) |
| 0x849ACC | 0x849CC5 | viewport resize | *map* |
| 0x849AE8 | 0x849CE1 | its Flash size update | *nbr*: reads vp+0x7C and calls the refit 0x85934F |
| 0x7A083F → 0x871DFB | 0x7A0D67 → 0x872061 | LoadMap split option, HasOption | *map* |
| 0x872422 | 0x872688 | IsEntry | *map* |
| 0x845154 / 0x142DFB8 | 0x845338 / 0x142F078 | Session::GetInt / g_pSession | *map* |
| 0xF3BD9C / 0x790A89 | 0xF3BDBC / 0x790CD8 | profile manager vtbl / GetProfile | *map* |
| 0x51AF67 | 0x51B634 | split FOV multiplier | *map* |
| 0x5B3312 / 0x5BA3F4 | 0x5B34C6 / 0x5BA5B3 | its two calls | *map* |
| 0x858E1D | 0x85908A | menu-size doubling | *map* |
| 0x858DCD | 0x85903A | Flash manager bound | *code*: the function holding 0x85908A at the same delta |
| 0x85830D / 0x858342 / 0x8590E2 | 0x858583 / 0x8585B8 / 0x85934F | Flash lock / unlock / refit | *map* |
| 0x858264 | 0x8584DA | GViewport ctor | *map* |
| 0x858F12 / 0x858FB8 | 0x85917F / 0x859225 | its loop / single calls | *map* |
| 0xD83877 | 0xD835A1 | MP HUD creation (mode 5 = split) | *code*: `cmp [ebp+8],5`, holds both path pushes at the same delta |
| 0xD838D1 / 0xD83915 | 0xD835FB / 0xD8363F | HUD path pushes | *map* |
| 0x11AED88 / 0x11AED6C / 0x11AEDA4 | 0x11AEFB0 / 0x11AEF94 / 0x11AEFCC | HUD_SplitScreen / HUD_SplitScreen2 / HUD_Multi paths | *map* |
| 0xDA08C9 | not mapped | HUD init's own movie load | FlashHud vtbl 0x11B4874 slot +0xC (0xDA0782) loads the movie at +0x50; the retail site in it was not matched |
| 0xDA11F2 | 0xDA1093 | FlashHud split / P2 setter | *slot*: FlashHud vtbl +0x8; writes +0x94 / +0x90 and pushes `_root.bIsSplitScreenEnabled` |
| 0x11B42D4 | 0x11B44FC | the HUD vtbl (movie owner test) | *map* |
| 0xDA3D88 / 0xDA3E2D | 0xDA3CF6 / 0xDA3D9B | prompt rebuild / its loop (the jmp site) | *map* |
| 0xDA3B59 | 0xDA3AC7 | prompt layout | *slot*: FlashHudButtons vtbl 0x11B4FAC +0xF0, same −0x92 as the rebuild |
| 0x11B25B4 / 0x11B27FC / 0x11B32D4 / 0x11B4E58 | 0x11B27DC / 0x11B2A24 / 0x11B34FC / 0x11B5080 | glyph update slots | *map* (+0x228) |
| 0x11B25B8/BC, 0x11B2800/04, 0x11B32D8/DC | 0x11B27E0/E4, 0x11B2A28/2C, 0x11B3500/04 | SetText slots | *map* (+0x228) |
| 0x11B3470/74, 0x11B4178/7C, 0x11B4498/9C | 0x11B3698/9C, 0x11B43A0/A4, 0x11B46C0/C4 | SetText slots | *map* (+0x228) |
| 0xDAAED2 / 0xDAAF0B | 0xDAAE48 / 0xDAAE81 | SetText targets | *map* |
| 0xDACA36 | 0xDAC9AC | marker placement | *nbr*: `call [edx+118h]` (IsSplitscreen) |
| 0x790FEE | 0x79123D | GetProfileSettings | *map* (weak) |
| 0xD791FE / 0x4EE841 | not mapped | glyph text and one of its callers | |
| 0x765143 | 0x765490 | UPlayerActionSelector init | *map* |
| 0x5189A5 | 0x519072 | PEC (pad id as profile index) | *code*: same offset in the mapped function, `mov eax,[ebx+430h]` |
| 0x580F8C | not mapped | challenge map start | not found by delta; 0x581504 has the shape but indexes `[ebx+2Ch]·0x58`, not checked further |
| 0x142DFC4 | 0x142F084 | net flag | *map* |
