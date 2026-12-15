# Live settings and co-op settings sync (Conviction.Sync)

Source: `mods/Sync/`. Exe addresses are absolute VAs (base 0x400000), retail 1.04; Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end (also [ubi2015-addresses.md](ubi2015-addresses.md), [game-builds.md](game-builds.md)). RE scripts: `scripts/sync-re/`.

## Game facts used

| What | Where |
|---|---|
| **IsHost** | `0x7C0C25` = `movzx eax, byte [0x142DB26]; ret`. Written only by 0x7C3D1E (session create, = 1) and 0x7C4D18 (session leave, = 0). Read by the menu's `GetIsHost` handler (0xD7D3F7, string 0x11AE0B8, which calls `setIsHost`) when `[obj+0x2C4]` != 0, else 1. RequestLoadInitialCheckpoint (0x7975E7) puts IsHost() in sync event 0x0C's dword, so that dword is "sender is host", not a player index |
| Networked level | `[0x142DFC4]` != 0; on Ubisoft this becomes true inside a blocking load, too late to begin negotiation |
| Joined lobby/session | Ubisoft `[0x142EC18]`; found from agreeing create/join writers anchored to IsHost, not a guessed retail data offset. Negotiation remains active while either this flag or the networked-level flag is set. |
| SyncSim running | `g_SyncSim = [0x142DBA0]`, `[+0x7C] == 3` (0x7C0B5F) |
| Engine tick | UGameEngine vtable 0x10B7FEC slot +0x5C Ã¢â€ â€™ 0x79F0D9 (others chain it) |
| Socket imports | ws2_32 IAT: sendto 0xF29ADC, WSASendTo 0xF29AAC, recvfrom 0xF29AD8, WSARecvFrom 0xF29AB4. Game traffic is UDP 9103 |
| kernel32 GetPrivateProfile{String,Int,Section,SectionNames}A | Win11 SysWOW64: all start `8B FF 55 8B EC` with 5Ãƒâ€”CC padding before them, so they can be hot-patched |

## How the plugin works (protocol 2)

`Conviction.Sync.asi` coordinates live reloads and co-op compatibility. Both players need the current plugin and the same supported game build. The manager checks the protocol-2 export before hosting or joining its network.

1. **Inventory:** installed server ASIs are hashed with full SHA-256. A shared registry in `common/coop-mods.inc` keeps known gameplay mods visible even when their INI is missing and keeps known client/solo mods out of compatibility checks. `local`, `solo` and key-binding settings are personal. A shared master switch at zero removes the inactive effect from the offer. The manager's short setup code follows these same classification rules.
2. **Discovery:** the game's unicast IPv4 UDP traffic on port 9103 learns peer addresses (up to 16). Protocol-2 HELLOs use a separate UDP port (default 9113) and include a startup nonce, game build, offered/applied digest, readiness, restart and lobby-preflight capability flags. Older protocols, peers without lobby preflight and different builds cannot acknowledge compatibility. Only recent native game traffic extends peer membership; HELLOs alone cannot keep departed lobbies alive.
3. **Manifest:** the host sends its active gameplay inventory, binary hashes, complete shared key/value settings and a SHA-256 digest of gameplay files under `scripts/Loose`. Art/menu/font/video files remain local. Only hashes and settings travel; no executable or loose-file contents are transferred.
4. **Apply:** by default the guest inherits shared settings through overlays in `scripts/.sync`; original INIs remain intact. The complete manifest is validated before applying anything. Missing/extra active gameplay mods, different binaries, unsafe values, missing keys, malformed records and loose-file mismatches refuse compatibility. The effective *running* setup must match before acknowledgement. Failed reloads or unapplied startup-only keys cannot produce a successful ACK. Automatic inheritance switched off on either side requires a manual match instead.
5. **Restart:** restart-only host values may be saved in `HostSettings.txt`. The guest must restart and rejoin before it can confirm compatibility. Missing mods must be installed from the manager's trusted release catalog. Nothing is installed automatically from a peer.
6. **Transport barrier:** after the game sets its networked-session flag, intercepted unicast game `sendto`/`WSASendTo` calls return `WSAEWOULDBLOCK` until both running setups are confirmed. No overlapped completion is fabricated for an unqueued operation. Discovery/broadcast, other ports and the sync socket continue normally. This is a send barrier, not a lobby UI veto or an authentication mechanism. The game only sees silence, so a mismatch at level start shows up as "connection lost" or "the other player aborted" a little later. The barrier therefore logs the first held-back datagram of a session (`CO-OP BLOCKED: ... Reason: <verdict>`) from the socket thread, using a copy of the game thread's last verdict (the game thread is stuck in the level load then). Each new verdict during a session is logged too (`Co-op check (host|guest): ...`), and a session that ends with datagrams held back logs their count.
7. **Freeze and leave:** settings lock in the joined native lobby, before the game enters its blocking networked level load. The host can negotiate changes before the first verified match; after that, agreed values stay fixed across checkpoints/map changes. Sync HELLO packet loss alone does not interrupt a verified match. A peer restart/protocol change invalidates readiness and requires reconnecting. Leaving clears the lock and saved host overrides and reloads personal values; startup-only personal values can still require a restart.
8. **Live changes/status:** the existing debounced game-thread watcher calls `ConvictionReload` and checks its return value. `scripts/.sync/Status.txt` adds `CompatReady`, a bounded single-line `Compatibility` reason, `RestoreRestart`, `Blocked` (gameplay traffic held back now) and `LastBlock` (why the last session's traffic was held back; cleared when the next session starts) alongside `Pid`, `Live`, `Sync`, `Role`, `Match`, `Locked`, `PeerRestart`, `HostSettings` and `Restart`. The manager only trusts status from a running game PID and shows compatibility problems in its co-op panel and live settings page; `LastBlock` shows as LAST CO-OP MATCH there once the player is back in solo. COPY LOGS includes Status.txt even after the game has closed.

## Hardening against the other player

- Accept packets only from addresses learned from actual game traffic; DATA must follow a same-build, same-nonce protocol-2 host HELLO.
- Validate chunk counts/lengths and assembled digest before parsing; total size at most 256 KiB, 64 mods, 4096 keys per mod, 64-character names and 4096-character values.
- Require one loose-file record, unique safe mod names and unique section/key records. Reject control characters, traversal names, unknown records and shortened hashes.
- Only local shared INI keys may be overridden, using local spellings. Switches/choices/ranges are checked; a value that would need clamping is rejected by the compatibility path. The lower-level overlay tests still exercise defensive clamping independently.
- Overlay write/reload failures cannot be acknowledged. Writes use temporary files and atomic replacement; personal INIs are not replaced.
- Code is never received from a peer. Public catalog access supports anonymous downloads, with optional credentials only for GitHub's API.
- These checks prevent accidental incompatibility; the UDP protocol does not authenticate a malicious co-op partner.

## ConvictionReload contract

```cpp
extern "C" __declspec(dllexport) int __cdecl ConvictionReload();  // re-read INI, apply what can change; returns 1
```

Called on the game thread, repeatedly: by the live-settings watcher whenever the mod's INI changes, and by the sync when the effective shared values change. Every mod has it except DesyncFix (math patches at load), FastLoad (archive decoder), ConvictionINI (override files are read once at load) and Conviction.Sync itself (all its keys are `restart`). Keys a reload can't apply are marked `restart`; `Log` keys are `restart` everywhere (the log is opened at start-up).

Startup-only keys marked `restart`:
- Cheats God/Invisible
- Checkpoints Unvisited
- CorpseHits Enabled
- DeniableOpsNPCs Enabled / ParseExtraBarkFamilies / BuildAllModeTextures
- NoMarkExecute WatchdogMs
- NonLethal SegregateAnimations (MoveMgr.bin is read once)
- Sights PelletSpread (WeaponTuning.ini is read at startup)
- SmartAI [Senses] [Search] [Combat] [Tactics] [Reactions] (the AI INIs are read about 1.3 s after start)
- MaxQuality [Limits] (pools, corpse limits, CitizenSimDistance)
- Sights ReticleX/ReticleY/HideReticle, BaseFOV/AimZoom/ScopeFOV/SplitscreenFOVMultiplier
- Windowed StartMode, RPC ClientId
- LAN Enabled / ConfigServer / BindIP / RecvBufferKB / CrashFixes / AgoraLog (read at start-up)
- Conviction.Sync: every key

## Tests

The compatibility matrix also covers missing/extra mods, binary/build/protocol mismatch, duplicate/injected manifests, gameplay loose-file mismatch, failed reload return values, manual matching, rejected partial acknowledgements and the transport send decision.

`mods/Sync/test/sync_test.cpp` uses host and guest copies of the installed INIs. It checks:
- a test mod of its own (ConvictionSyncTest), so other mods' INI edits can't break it
- the guest reads the host's synced values and keeps its own local and solo ones
- a restart-only key that differs from the guest's start-up value is reported (and flagged for the host)
- the session lock takes the host's values, ignores the guest's own edits, and gives them back at the session end
- the lock snapshot is the last reload's value, not a newer file value; the host offer keeps its start-up restart values
- host values for keys the guest's INI doesn't have are refused (the guest keeps its default)
- both blobs end with the same digest
- a local edit made while pinned shows up at once
- freeze and unfreeze
- the saved restart-only values come back after a restart

Run it with `mods\Sync\test\run.bat` after `build.bat` (it copies `out\scripts\*.asi` and the repo's INIs into host/guest folders under `out\obj\Sync-tests`). It passes, including native lobby flag resolution, session cleanup, old-peer expiry, lobby capability checks and host-alone live edits.

## Runtime validation and limits

On 2026-12-02 the Ubisoft Connect 2015 game ran in an isolated desktop copy and a Windows Sandbox copy, with distinct save accounts. System, LAN, Sync, No Connect, Windowed, Desync Fix and Guard were present on both. Both players negotiated matching settings in the lobby and loaded St Petersburg Banya / Canal Entrance. Actual movement was observed on both players. Returning from the mission to the same lobby preserved the settings lock, and leaving restored personal settings and removed saved host overrides. The story lobby was recreated and both players reconnected with matching settings, without restarting either process. A quiet lobby stayed compatible for over a minute with only recent native game traffic extending peer membership.

The native networked-level flag becomes true during a blocking game-thread LoadMap wait. Starting negotiation only from the Tick hook after that flag caused a deadlock: the send barrier waited for an acknowledgement that Tick could not produce during the load. The lobby flag starts preflight earlier. The resolver found exactly one agreeing create/join writer in the installed Ubisoft exe. Retail signature matching has fixture coverage but has not been checked against a retail executable.

The initial VM's broken advertised address list and a fresh VM's startup fault were confounded by missing legacy audio COM registration. The same startup fault occurred without Sync. Registering the guest's x86 XAudio 2.4 runtime fixed startup and restored the normal two-address lobby reply; the subsequent reproducible loading timeout was the Sync lifecycle issue described above.

Offline fixtures additionally cover missing mods, restart-only inheritance, malformed manifests and transport decisions. Full missions, WAN/ZeroTier transport, cross-vendor hardware and another game release remain untested. These limits must remain distinct from the completed local gameplay check. Both PCs need inbound UDP 9113 (or the same configured sync port). A game started without Sync outside the manager cannot enforce compatibility itself.

## Ubisoft Connect 2015

Same session, SyncSim and sync-event layout. **The ws2_32 import slots moved.** On Ubisoft, sendto is 0xF29AC0, which is *connect* in retail. A hook keyed on retail slot numbers would wrap the wrong import. Retail Ã¢â€ â€™ Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md); *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0x142DFC4 | 0x142F084 | networked session flag | *map* |
| 0x142DBA0 / 0x7C0B5F | 0x142EC60 / 0x7C0FD1 | g_SyncSim / IsSyncSimRunning | *map* |
| 0x10B7FEC (+0x5C) Ã¢â€ â€™ 0x79F0D9 | 0x10B8044 (+0x5C) Ã¢â€ â€™ 0x79F601 | UGameEngine::Tick | *map* |
| 0xF29ADC / 0xF29AAC | 0xF29AC0 / 0xF29AAC | sendto / WSASendTo IAT | *map* (import names) |
| 0xF29AD8 / 0xF29AB4 | 0xF29ABC / 0xF29AB4 | recvfrom / WSARecvFrom IAT | *map* (import names) |
| 0x7C0C25 / 0x142DB26 | 0x7C1097 / 0x142EBE6 | IsHost / its byte | *map* |
| 0x7C3D1E / 0x7C4D18 | 0x7C42B3 / 0x7C5235 | session create (= 1) / leave (= 0) | *code*: the only two writes of 0x142EBE6 |
| 0xD7D3F7 | 0xD7D0AB | menu `GetIsHost` handler | *code*: `push "GetIsHost"` in the Flash command handler 0xD7BF9F |
| 0x11AE0B8 | 0x11AE2E0 | `"GetIsHost"` | *code*: string |
| 0x7975E7 | 0x79786D | RequestLoadInitialCheckpoint's IsHost() for event 0x0C | *code*: `call 0x7C1097`, stored into the event buffer |
