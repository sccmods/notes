# LAN co-op without Ubisoft (ConvictionLAN)

Source: `mods/LAN/`, installed as `scripts\ConvictionLAN.asi/.ini`. Addresses checked on retail 1.04. CPU cores and precise Sleep are in **System** `[CPU]`; D3DX determinism is **DesyncFix**.

Addresses are retail 1.04. Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end. Its socket import slots differ. See also [ubi2015-addresses.md](ubi2015-addresses.md) and [game-builds.md](game-builds.md).

Only what this PC receives changes; packets on the wire stay vanilla. Not a `server` mod: every key is `local`.

## What it does

| Part | Site | Behaviour |
|---|---|---|
| Config host | push imm32 at 0xC1382D+1, 0xC13916+1 (`"gconnect.ubi.com"` 0x11780F8) | → `"127.0.0.1"`: no DNS lookup; the Host header says 127.0.0.1 too |
| Config server | exe IAT connect 0xF29AC0 | TCP port 3074 → 127.0.0.1:ephemeral. Thread started on the first such connect (≤ 5 s ready wait, else WSAECONNREFUSED), own WSAStartup, module pinned. 200 + the retail XML, 3 s timeouts, TCP_NODELAY. WSAGetLastError preserved |
| bind | exe IAT 0xF29A70 | UDP 46000 / 9103: SO_RCVBUF = RecvBufferKB (start-up only: a bound socket's buffer isn't undone). 46000 on INADDR_ANY: bind address override (below); on failure the game's own bind |
| closesocket | exe IAT 0xF29AF4 | forget tracked 46000 sockets |
| Broadcast | call at 0xE88CB1 (broadcastMessage) | 255.255.255.255 → each up adapter's directed broadcast (deduplicated, /31 and /32 skipped), unless the socket is bound to one address. Adapter list refreshed on a thread, at most every 5 s. All sends fail → original destination |
| Receive | call at 0xE88C1D (LAN receive's recvfrom) | records the source per thread; same socket + source + payload within 250 ms → buffer zeroed (only in all-adapters mode) |
| Receive bracket | call at 0xBFC9AC → 0xBFC553 | the per-thread source is only used while this one datagram is handled |
| Host address | call at 0xBFB8C6 → LANSessionInfo deserialize 0xBF9FE2 (only caller, inside 0xBFB7D0, vtable 0x116D4F4) | after `true`: every IP in the list (count info+0x10, data info+0x14, 8-byte {ip, u16 port}) = datagram source; ports kept. Count 0 or > 32 left alone |
| Crash fix | 0xB4ED7E (6 bytes → jmp) | DSoundSource init: `[esi+0Ch] = 0` before the device calls |
| Crash fix | 0xBC42DA (5 bytes → jmp) | `[edi+24h] == 0` → `*[esp+20h] = 0`, return 0 via the function's epilogue. Each hit is logged |
| AgoraLog | Os::Log 0xC1239A entry (5-byte trampoline), level getter 0xC1244F → `xor eax,eax; ret` | every Agora log line into ConvictionLAN.log |

Our call-site hooks call through the exe IAT at call time, so Conviction.Sync's sendto hook still sees the traffic.

**Bind address**, first hit wins (re-evaluated at each 46000 bind, i.e. each time the LAN menu opens): `BindIP` (`any` = never bind) → env `SCC_BIND_IP` → first line of `my_ip.txt` next to the exe → a ZeroTier, then Radmin, then Hamachi adapter that is up → none (every adapter + per-adapter broadcast). An address that isn't on an up adapter of this PC is logged and skipped (stale my_ip.txt). Tailscale / WireGuard are not preferred: they carry no broadcast.

**Stepping aside.** At load: Fusion Fix's ASI in `scripts\` or the exe folder, or a `systemdetection.dll` that isn't the game's (timestamp ≠ 0x4BABAC36) and imports ws2_32/wsock32 or holds the `FusionFix` marker → no network hooks, log line names the fix. At run time (checked every 2 s in the hooks): Fusion's module loaded, or one of the exe's recvfrom / sendto / connect / bind / WSARecvFrom slots points into systemdetection.dll → every hook passes through from then on. The crash fixes stay (anchored). System `[CPU]` leaves affinity to either fix and Sleep to scc-lan-fix.

## Design notes

- Config: both a host-name swap, so there is no DNS lookup, and the connect redirect, for the lazy start and the ephemeral port.
- Fusion with `[LAN] FixLAN=0` still counts as active: current Fusion has no such key, and the manager writes `FixLAN=0` when it installs scc-lan-fix, so the value can be stale.
- 0xBFC439 is called at 0xBFC844 only; 0xBFC858 calls 0xBFC28A. The bracket wraps the whole receive (0xBFC553).
- Bind override only for 46000. my_ip.txt is read at each bind, not once.
- 0xBC42DA also clears `*[esp+20h]` (as the sibling paths do).
- Affinity default: 4 cores.

## Test checklist (two PCs)

Logs: `scripts\.log\ConvictionLAN.log`, `ConvictionSystem.log`, `Conviction.Sync.log`.

1. **Offline LAN menu.** Network cable out (or Ubisoft domains blocked). Open LAN. Log: `Config host: ... no DNS lookup`, `connect 127.0.0.1:3074 -> 127.0.0.1:<port>`, `Config server: GET /MatchMakingConfig.aspx... -> 200 OK`. The menu opens.
2. **Ours ↔ ours, one home network.** Host creates, guest sees it and joins, play a checkpoint. Log: `LAN broadcast ... sent to N adapter(s)`, `Session reply from <host LAN IP> ... -> all <host LAN IP>`.
3. **Extra adapters.** On the host enable a VirtualBox / Hyper-V / VPN adapter. The guest still joins (the reply's first address is the virtual one; the log shows it replaced).
4. **ZeroTier.** Both on the manager's ZeroTier network, BindIP empty. Log: `Auto: ZeroTier adapter ...` or `(my_ip.txt)`, `UDP 46000 bound to 10.x...`. Join and play.
5. **Stale my_ip.txt.** Leave the ZeroTier network, keep my_ip.txt. Log: `my_ip.txt=... is not an address of this PC; ignored`; LAN on the home network still works.
6. **Mixed: guest ours, host scc-lan-fix** (vanilla systemdetection.dll replaced on the host only). Guest sees and joins. Then swap roles (host ours, guest scc-lan-fix).
7. **Mixed: one side vanilla + Fusion Fix.** Both directions.
8. **Coexistence.** On one PC install scc-lan-fix (or Fusion) next to ours. Log: `scc-lan-fix found (...)` / `Fusion Fix found`, `networking off`; LAN still works through that fix, no double rewrite.
9. **Crash fixes.** No microphone / capture device: enter and leave the LAN lobby several times. Log if hit: `Null state pointer at 0xBC42DA caught`.
10. **Lockstep.** Full mission in co-op, one Intel + one AMD PC, System Cores=4 on one and All on the other (affinity mismatch is meant to be safe). No desync (DesyncFix MathHash equal).
11. **AgoraLog=1** once: the log fills with `Agora <level> <function>:<line>` lines; game still runs.

## Open questions

- 0xBC42A0 return value: 0 or mirror the `== 1` path?
- The deserializer also reads one more address (address block +0x14 = info+0x1C). Logged as `extra`; is it used to connect?
- Is the 46000 socket non-blocking? Duplicates are zeroed rather than skipped; is an all-zero buffer ignored?
- Do two PCs that share both a LAN and ZeroTier pick one consistently? Each reply is rewritten to its own source, so either works.

## Ubisoft Connect 2015

Same LAN code, ports and structures. The Ubisoft install's `systemdetection.dll` is the game's own: timestamp 0x4BABAC36, 300,160 bytes, exports GetHardwareInstance @1 / GetScoreInstance @2, no ws2_32 import. So the "stepping aside" test behaves the same. Its bytes were not compared with retail's (no retail copy here).

**The ws2_32 import table was reordered.** bind 0xF29A70, WSASendTo 0xF29AAC and WSARecvFrom 0xF29AB4 kept their slots. connect moved 0xF29AC0 → 0xF29AD0, and **0xF29AC0 is sendto on Ubisoft**. recvfrom moved 0xF29AD8 → 0xF29ABC, sendto 0xF29ADC → 0xF29AC0, closesocket 0xF29AF4 → 0xF29AE8. Patch IAT slots per build, or find them by import name.

Retail → Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md), where LAN's own byte checks pass; *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0xC1382D / 0xC13916 | 0xC13A42 / 0xC13B2B | `push "gconnect.ubi.com"` | *map* |
| 0x11780F8 | 0x1178248 | `"gconnect.ubi.com"` | *map* |
| 0xF29AC0 | 0xF29AD0 | connect IAT | *map* (import name) |
| 0xF29A70 | 0xF29A70 | bind IAT | *map* |
| 0xF29AF4 | 0xF29AE8 | closesocket IAT | *map* |
| 0xE88CB1 | 0xE87F71 | broadcastMessage's sendto call | *map* |
| 0xE88C1D | 0xE87EDD | LAN receive's recvfrom call | *map* |
| 0xBFC9AC → 0xBFC553 | 0xBFCC3B → 0xBFC7E2 | receive bracket call | *map* (weak there) |
| 0xBFB8C6 → 0xBF9FE2 | 0xBFBBF4 → 0xBFA21C | LANSessionInfo deserialize call | *map* |
| 0xBFB7D0 | 0xBFBAFE | its caller | *code*: function start; LANMessageSessionReply vtable slot +0xC |
| 0x116D4F4 | 0x116D604 | LANMessageSessionReply vtable | *code*: RTTI `.?AVLANMessageSessionReply@Agora@Os@@` |
| 0xB4ED7E | 0xB4F29E | DSoundSource init crash fix | *map* |
| 0xBC42DA | 0xBC491A | `[edi+24h] == 0` crash fix | *map* |
| 0xBC42A0 | 0xBC48E0 | its function | *code*: function start, same delta |
| 0xC1239A / 0xC1244F | 0xC1259D / 0xC12652 | Os::Log entry / level getter | *map* |
| 0xBFC844 → 0xBFC439 | 0xBFCADA → 0xBFC6C8 | session-reply handler, first call | *code*: anchor (2 matches) + 7 |
| 0xBFC858 → 0xBFC28A | 0xBFCAEE → 0xBFC519 | second call | *code*: same; also a different target, as noted above |
