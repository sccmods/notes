# Large address aware exe

`Conviction_game.exe` is a 32-bit exe without the large-address-aware flag: FileHeader.Characteristics = **0x103** (RELOCS_STRIPPED | EXECUTABLE_IMAGE | 32BIT_MACHINE). It gets 2 GB of address space. Setting bit **0x20** gives it 4 GB on 64-bit Windows. Sections are plain (`.text .rdata .data .tls .rsrc`, not packed), so the flag is a 1-byte header change.

Windows reads the flag at process creation, so no ASI can turn it on at runtime: the exe file itself has to change. The game stays 32-bit; DLLs (Lead3DEngine, LeadD3DRender, every mod) do not need the flag.

## Patch (manager)

- Exe: `src\system\Conviction_game.exe`. Identify it as the mods do: FileHeader.TimeDateStamp `0x4BF6EA5E`, OptionalHeader.SizeOfImage `0x1121000` (retail 1.04; Ubisoft Connect 2015: see [Ubisoft Connect 2015](#ubisoft-connect-2015) below and [game-builds.md](game-builds.md)).
- `e_lfanew` = u32 at 0x3C; Characteristics = u16 at `e_lfanew + 0x16`; set 0x20.
- OptionalHeader.CheckSum (u32 at `e_lfanew + 0x58`): Windows ignores it for exes. Recompute it anyway (16-bit word sum skipping the field, folded, plus file length) so the header stays consistent.
- The file size, TimeDateStamp and SizeOfImage do not change, so every mod's exe check still passes.
- A game update or a file verify resets the flag: check it at each launch.

## Mod audit (2026-11-13)

Mods must work with and without the flag: addresses are unsigned, no top-bit flags, no "below 2 GB" checks.

- Fixed: SmartAI `ObjPtr` rejected pointers ≥ 0x80000000 (now `lpMaximumApplicationAddress`). Sights computed the HUD call rel32 with signed ints (now DWORD).
- Fine as is: the `InExe` / vtable-range checks (the exe always loads at 0x400000), `< 0x10000` null checks, unsigned `DWORD` address types, no signed jumps in inline asm, no `VirtualQuery` scans capped at 2 GB, INI ints parsed with `strtoul`.
- Not known: whether the engine itself (LEAD) is LAA-safe. To find out in game, force high allocations with the system-wide `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\AllocationPreference = 0x100000` (MEM_TOP_DOWN; needs a reboot; remove it after testing).

## Co-op

Addresses never reach the lockstep sim and already differ between PCs, so a patched and an unpatched peer can play together. Features that need the memory (upscaled textures) are gated on the flag locally; they are visual-only and need no sync.

## Ubisoft Connect 2015

- The same patch applies. Identify the exe by TimeDateStamp `0x55DC9376` and SizeOfImage `0x1122000` (16,778,856 bytes, see [game-builds.md](game-builds.md)). `e_lfanew` is **0x120**, so Characteristics is the u16 at 0x136, still 0x103 → 0x123. The CheckSum is at 0x178 (stock value 0x100ACE7).
- **The Ubisoft exe is Authenticode-signed** (`CN=Ubisoft Entertainment SA`, security directory at file offset 0xFFF000, 0x1668 bytes). Setting the flag breaks the signature: `Get-AuthenticodeSignature` goes from `Valid` to `HashMismatch` (checked on a copy with the flag set and the CheckSum recomputed). Windows still starts an exe with a broken signature unless a policy demands signed code, but anything that checks the signature sees a modified file. Ubisoft Connect's "Verify files" also restores the original, so check the flag at each launch, as for retail.
- The PE checksum and signature are not part of any mod's build check, so the mods still recognise the patched exe.
