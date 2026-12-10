# Media mix (ConvictionMediaMix)

Other programs' audio (music players, browsers) follows the game state, and the game's soundtrack can fade out while it plays. Source: `mods/MediaMix/`. Reads the simulation only; changes this PC's sound only.

Addresses are retail 1.04. Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end; see also [ubi2015-addresses.md](ubi2015-addresses.md) and [game-builds.md](game-builds.md).

## Game state

Read every 0.2 s in the chained UGameEngine::Tick (vf+0x5C of 0x10B7FEC). Guard fields as in [smart-ai.md](smart-ai.md) and [loud-takedowns.md](loud-takedowns.md):

- Level: `GetLevelInfo` 0x592735, vtable 0x1000FB4; players = LevelInfo +0x7FC game +0x3C0 controllers +0x388 pawn with +0x64 & 0x100000.
- Enemy in the area: an AI pawn (+0xC64 list) with a warrior / undercover perception (0x105094C / 0x1050B04) that is active (+0xA8 bit0, pawn +0x6A bit0 clear), not dead (vf+0x2D0), not `bIsFriendly` (+0x680 & 0x20000) and not `m_bForcedFriendly` (+0xA58 & 0x40000000). See [non-lethal.md](non-lethal.md) for the flags. Knocked-out guards are dead with `bDieUnconscious`, so they don't count.
- Combat: such a guard with perception mode +0x568 == 2 and an enemy info (+0xE8, 0x30C each, +0xF8 actor, +0x159 stage) toward a player at `MinStage` or above (4 REAL_LKP, 5 VISION). The detection-reinforcement alarm is not used. Combat lasts `CombatHold` s after the last such guard.
- Clear: no enemy for 2 s (and not in the first 3 s of a level, while guards spawn).
- Menu: no level / no player pawn, or LevelInfo +0x688 TimeSeconds frozen for 0.3 s (pause, loading, videos).
- When the game window is not in front, other programs get their full volume.

## Soundtrack

- The Music slider: setting 7 → `0x4D8040`: audio subsystem (engine +0x48, UDareAudioSubsystem vtable **0xF4A494**) slot **+0xBC** = `0x472103(BYTE category, float dB)`, `ret 8`, category **8**.
- 0x472103 clamps dB to [-96, 0], multiplies by 0.25 (0x1005420), turns exactly -24 into -96 (silent), and calls `0xB59660(bus, dB)` (cdecl). Category 8 uses bus `[sub+0x188]`; 0/5/2/7 use +0x18C, 4/1/0xB/0xC/0xD use +0x194, the rest +0x190. NaN becomes 0.
- 0xB59660 → 0xB84BC0 stores the dB value in the bus record (callback 0xB843F0). It is the only caller.
- The game also writes category 8 itself: `0x591FED(bool mute)` sets categories 8, 0, 9, 4, 6 to -96 or 0; 0x592101 (-96) and 0x592204 (0).
- The mod wraps slot +0xBC (chained). Every category-8 value the game sets is kept; while the soundtrack fade is below 1 the bus gets `x/4 + 20·log10(fade)` dB (floor -96) through 0xB59660 directly, so the fade continues below the game's own -24 dB limit. Not verified that Dare treats values between -24 and -96 as plain attenuation.

## Other programs

- Windows audio sessions on every active render device (`IMMDeviceEnumerator::EnumAudioEndpoints` → `IAudioSessionManager2` → sessions), re-listed every 2 s on a worker thread (COM MTA). Own process and the system sounds session are skipped; `Apps` / `Ignore` filter by exe name (`QueryFullProcessImageNameA`).
- Volume: `ISimpleAudioVolume` from the session control. The program's own volume is what it had when first seen; the mod sets own × fade every 50 ms. A volume more than 0.015 away from what the mod last set was changed by the user: own = current / fade.
- Playing: `IAudioMeterInformation` (session QI) peak above 0.0005 × the volume, session state Active, for at least 1 s (no notification sounds), held 3 s after the sound stops. Below 2 % volume the meter can't be trusted, so it stays playing while the stream runs.
- Echo: a program that stops while the soundtrack is faded out and plays again within 4 s, 3 times in a row, plays the game's sound back (OBS audio monitoring, mixers) and never counts as playing. Without this the soundtrack fades out and in every ~5 s.
- Restore: programs turned down are listed in `scripts\.log\ConvictionMediaMix.restore` (own volume, what was set, session identifier), at most once a second. On exit the `ExitProcess` import **0xF29258** (called by the CRT exit 0xDBF137 and 0x446E9B) is hooked: it stops the worker, which puts every program back (2 s wait). After a crash the next start reads the file and puts each program back when its session is seen with the volume the mod left. Windows keeps per-program volume, so a program closed while turned down starts turned down until the game runs again.

## Checks

- `tests/sessions.cpp`: read-only list of sessions and the QIs the mod uses.
- `tests/worker.cpp`: worker against its own -60 dB tone process: found, playing, duck to 40 %, user change, clean restore, crash restore. Passes (2026-11-13).

## To check in game

- Log: `Game music volume ...` once (the hook sees the slider), `State stealth -> combat` as guards engage and lose you, `clear` once every guard in the area is down, `menu` on pause.
- Music fades out while a player plays and back in when it stops; no step at the end of the fade.
- The slider still works while media plays (moves the base; the bus stays faded).

## Ubisoft Connect 2015

Same mechanism, offsets and category numbers. Retail → Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md); *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0x10B7FEC (+0x5C) | 0x10B8044 (+0x5C) | UGameEngine vtable (Tick) | *map* |
| 0x592735 / 0x1000FB4 | 0x592CA9 / 0x1000FEC | GetLevelInfo / AEchelonLevelInfo vtable | *map* |
| 0x105094C / 0x1050B04 | 0x10509B4 / 0x1050B6C | warrior / undercover perception vtables | *map* |
| 0x4D8040 | 0x4D843F | Music slider (setting 7) → audio subsystem | *code*: `call GetEngine / mov eax,[eax+48h]` at the local delta |
| 0xF4A494 (+0xBC) | 0xF4A4D4 (+0xBC) | UDareAudioSubsystem vtable | *map* |
| 0x472103 | 0x4726A9 | SetCategoryVolume(category, dB) | *map* |
| 0x1005420 | 0x1009DA0 | 0.25 | *code*: the `mulss` in 0x4726A9 (a shared constant on Ubisoft) |
| 0xB59660 | 0xB59A60 | SetBusVolume(bus, dB) | *map* |
| 0xB84BC0 / 0xB843F0 | not mapped | bus-record store / callback | |
| 0x591FED | 0x592514 | mute(bool): categories 8, 0, 9, 4, 6 | *code*: pushes 8, 0, 9, 4, 6 to vt+0xBC |
| 0x592101 / 0x592204 | not mapped | the −96 / 0 callers | |
| 0xF29258 | 0xF29254 | ExitProcess import | *map* (import name) |
| 0xDBF137 / 0x446E9B | 0xDBF0A5 / 0x447783 | its two callers (CRT exit / game) | *code*: the only two `call [0xF29254]` |
