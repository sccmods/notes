# Game builds

Two PC builds of `Conviction_game.exe` are known. Every note in this repo was written against **retail 1.04**.
The copy sold today through **Ubisoft Connect** is a 2015 rebuild of the same code: the same functions,
struct layouts and vtable slots, but almost every address is different.

## The builds

| | retail 1.04 (disc, older stores) | Ubisoft Connect 2015 |
|---|---|---|
| `Conviction_game.exe` TimeDateStamp | `0x4BF6EA5E` | `0x55DC9376` |
| SizeOfImage | `0x1121000` | `0x1122000` |
| file size / md5 | not on hand | 16,778,856 bytes, `8d74230cdd5c2ef7f3f43695ee169cb8` |
| sections (VA / VirtualSize) | | `.text` 0x1000 / 0xB27285, `.rdata` 0xB29000 / 0x33B636, `.data` 0xE65000 / 0x242E3C, `.tls` 0x10A8000, `.rsrc` 0x10A9000 |
| `Lead3DEngine.dll` TimeDateStamp | `0x4C09786A` | `0x55DB6404` (370,280 bytes, md5 `7c7aba443c5bd85380067e14a5a80b6a`) |
| `LeadD3DRender.dll` TimeDateStamp | `0x4C097A39` | `0x55DB6413` (3,077,736 bytes, md5 `2cd018295f498ef569cf1b37177751f7`) |
| exe PE header | | e_lfanew 0x120, Characteristics 0x103, 5 sections |
| exe signature | | Authenticode-signed by Ubisoft (security directory 5,736 bytes at file offset 0xFFF000). Reported: an LAA patch (Characteristics \|= 0x20) turns the signature from Valid to HashMismatch |
| `Conviction.umd` | 4,031,069 bytes, md5 `1878DB71…`, tag PC_CODE_423, 140 pages, 18,307,541 bytes decoded (reported) | 4,030,771 bytes, md5 `b89d7bc8fe8734631454854e40f577d1`; reported: tag PC_CODE_455, 139 pages, 18,203,416 bytes decoded |

Other DLLs in the Ubisoft `system\` folder (TimeDateStamp, size): `Lead3DOffline.dll` 0x55DB6409 (988,776),
`LeadD3DXenonR.dll` 0x55DB63A9 (99,944), `LeadD3DRenderR.dll` 0x4C69A11D (4,138,112), `binkw32.dll`
0x4B599F06 (181,384), `gdf.dll` 0x4C002279 (5,870,720), `gpudatabase.dll` 0x4BAA4720 (16,000),
`systemdetection.dll` **0x4BABAC36** (300,160; reported to be the same file as retail's, not checked).

**UMD.** Reported by the porting agents (decoder in [umd-ini-modding.md](umd-ini-modding.md)): the decompressed
payload is the tag, a compact file count, then per file u32 hash, name, path, compact size; plain files are
stored in directory order from 0x60000, XOR 0xB7; packages are listed with their full size but stored
elsewhere. SmartAI's 203 tuning targets and its rules test give the same result on the Ubisoft INIs.
`animations\movemgr.bin` has the same size (4,977,011) and all 16 McIF ranges NonLethal patches, so
NonLethal's `segregate_table.h` serves both builds.

**Steam** (app 33220; not verified, no Steam copy on hand): SteamDB lists "Ubisoft Launcher" as a technology
and a "Ubisoft Connect PC Client Content" depot, and a Ubisoft account is required. WidescreenFixesPack
issue #2398 reports the Steam exe as 17,133,568 bytes, 7 sections, dated 2010-06-04 (the date of retail
LeadD3DRender 0x4C097A39) with the patch 1.02 notes, so it may be the retail code inside a SteamStub
wrapper. Unconfirmed: the mods treat it as unknown and turn themselves off.

Both exes have image base 0x400000, no relocations, no ASLR. Both Lead DLLs prefer 0x10000000;
Lead3DEngine gets it, LeadD3DRender is relocated (its addresses are RVAs).

Ubisoft Connect install: `C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\games\Splinter Cell Conviction\src\system\`
(registry `HKLM\SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs\2\InstallDir`). Other builds (Steam,
other patches) are unknown: mods must turn themselves off there.

Ubisoft Connect (reported, not checked here): product id 2, launch URL `uplay://launch/2/0`; saves in
`<launcher>\savegames\<account>\2`; settings INI in `C:\ProgramData\Ubisoft\Conviction\` (absent on this
machine). The exe's Ubisoft-only code (SaveCheckpoint's extra
byte, the FastLoad XMem site): [exe-addresses.md](exe-addresses.md#ubisoft-only-code).

## The address map

[ubi2015-addresses.md](ubi2015-addresses.md) (and the full [ubi2015-addresses.tsv](ubi2015-addresses.tsv)) lists
every retail → Ubisoft exe address the 46 mods use (Guard uses none), each checked against the Ubisoft
exe, with how. Regenerate after any mod change:

```
py -I scripts\port\addrmap.py      (mods = ..\mods, hub = .., exe = %SCC_GAME_EXE% or the Ubisoft install)
```

1206 rows on 2026-11-21: 1149 strong, 57 weak (38 functions where only "a function starts here" can be
checked, 12 call sites to them, 5 patch sites with non-unique bytes, the 2 HUD-marker range bounds), 0
conflicts, no exe-range literal left unpaired. Vtables, globals, imports and core functions are also in
[exe-addresses.md](exe-addresses.md#ubisoft-connect-2015).

## How the builds differ

- **Code moves by a different amount per function.** Notes AOBs are found in the Ubisoft exe at deltas
  from +0x65 to +0x800, one at −0x711E. Inside one function the delta is (nearly) constant, so sites of
  the same function share it; neighbouring functions often do too, but never assume it.
- **Everything absolute inside an instruction differs**: globals, vtables, string addresses, IAT slots,
  `call`/`jmp` rel32 targets. Example, GetEngine: retail `0x792C63 cmp [0x13A2178],0 / mov eax,[0x13A2370]`,
  Ubisoft `0x792ECC cmp [0x13A3238],0 / mov eax,[0x13A342C]` (code +0x269, the two globals +0x10C0 and
  +0x10BC). Read globals out of the matched instruction; never add a delta.
- **Measured over the address map** (verified rows): code deltas are −0x350..+0x8FC for 1018 of 1046
  code rows. The rest are small helpers the linker placed elsewhere, where the delta means nothing:
  IdListHas 0x4C9EE6 → 0x47296D, TArray::AddItem 0x87D941 → 0x7F9EE3, TArray::RemoveItem 0x824DB6 →
  0x547B5B, the hit-list free 0x6CAD65 → 0x498ECE, signal dispatch 0x593B45 → 0x63BAAE; also the
  LAN socket code −0xD40 and a few +0xAD0..+0xBEB blocks. The narrow and wide FString(const char*) /
  (const wchar_t*) ctors swapped order (retail W 0x40C356 < A 0x40C571; Ubisoft A 0x40C7B3 < W 0x40CA79).
- `.data` globals (44): +0x10C0 for 24, +0x10A0 (6: GError, GFileManager, frame counter, Havok
  gravity, ...), +0x10BC (6, the linear-load group 0x13A3404 / 0x13A3410), +0x10C8 (5, pad tables), one
  each +0x1080 (boot video), +0x1100, +0xF40. Vtables (53): +0x38 (18), +0x68 (12), +0x58 (7), +0x40 (4),
  +0x228 (CFlashMenuPreGameManager, the main HUD, FlashHudHunter; the Flash HUD glyph slots Splitscreen
  hooks are +0x228 too), −0x28 (UWindowsClient / UWindowsViewport). Strings: mostly +0x228 / +0x38 /
  +0x58. The HUD marker code NoMarkExecute checks (0xD96000..0xD99000) moved by −0x15F as a block.
- **Imports were reordered**: 4 of the 14 slots the mods use are unchanged (WS2_32 bind / WSASendTo /
  WSARecvFrom, KERNEL32 Sleep 0xF2932C; `l3d::GetOptions` 0xF2959C from the notes too), the others
  moved by −0x1C..+0x10;
  e.g. retail 0xF29B18 X3DAudioCalculate is X3DAudioInitialize's slot on Ubisoft (its own is 0xF29B1C),
  CoCreateInstance 0xF29C0C → 0xF29C10, ExitProcess 0xF29258 → 0xF29254, recvfrom / sendto 0xF29AD8 /
  0xF29ADC → 0xF29ABC / 0xF29AC0. Look IAT slots up by import name.
- **Look-alike functions**: short retail patterns can match a second, similar function on Ubisoft
  (reported by the porting agents): StaticFindObject 0x44EAE1 vs 0x44EB44 (one more argument),
  Session::GetInt 0x845338 vs 0x84535C (other return type), GetLevelInfo 0x592CA9 vs 0x7FBDD5,
  GetCurrentBlackBox 0x5511D7 vs 0x5511F3 (takes an argument, calls slot +0x1BC); GConfig is stored at
  both 0x44333E and 0x445E0C (two config inits). Extend such patterns.
- Struct field offsets, vtable slot offsets and RTTI class names are unchanged so far (same source).
  Flag any that differ. (None found in any of the 46 ports.)
- **[NetZ]** (reported): the Ubisoft exe only has the strings for `DefaultLobbyMap` and five `Sync*`
  keys (read at 0x7C3BDC..0x7C3CA9); `EnablePackageCRC`, `MaxBufferedSteps`, `EnableCheckSum` etc. have
  no string there. SyncSim fields are the same (+0x70, +0x7C, +0x90, RNG +0xC0 / index +0x9C0 / mag01
  +0x9C4, 0x9CC bytes), as are the station CPU byte +0x434 and all six NetInputSync data sets.
- DesyncFix's generated tables: 323 x87 windows on both builds (331 / 332 trig instructions counted),
  none at the retail address; all 376 Ubisoft rows (windows, 23 CRT dispatchers, 3 large-argument exits,
  `__use_sse2_mathfcns` 0x14A6DFC) are checked byte for byte by the address map. Reported whole-exe count:
  112 fcos / 747 fldcw on Ubisoft vs the notes' retail 111 / 746 (maybe the counting method).
- **Mods that hook the same call**: SoundMask redirects all 68 calls to Broadcast (0x586684), so a mod
  that checks one of those calls' bytes must wildcard the rel32 (Whistle's camera-whistle check did not:
  a retail bug too, fixed in Whistle 38666fd).
- **The Lead DLLs look unchanged at the RVAs the mods use**, although both were rebuilt (2015-08-24,
  the exe 2015-08-25). In the harness baseline, the retail RVAs' byte checks pass on the Ubisoft DLLs:
  Bloom (4 LeadD3DRender sites), DarkAmbient (3, plus Lead3DEngine+0x155E), Sonar (16), ShadowGlow
  (3, remap delta 0), MaxQuality's `g_ScreenCullScale` RVA. The porting agents report all 66
  renderer / engine sites the mods check matching at the retail RVAs, absolute operands included
  (`g_ScreenCullScale` +0x2E5750, Sonar's string RVAs; Lead3DEngine +0x155E, +0x2792E, +0x127F1 (the
  DeniableOps texture patch), GeomNode vtable RVA +0x3F75C, the export RVAs), the same 795 embedded
  shaders (599 ps, 196 vs) at the same file offsets (highest ps constant c182; DarkAmbient's pstest:
  341 patched, 0 rejected) and unchanged `l3d::Options` offsets (+0x117 / +0x118 / +0x11C / +0x1CC /
  +0x1D0 / +0x1D4 / +0x214 / +0x218 / +0x21C). Not proven for RVAs no mod checks: keep the byte checks,
  and map an RVA with remap.py `--base 0` when one fails.
- Imports from d3dx10_41.dll (reported): the Ubisoft exe imports 17 of DesyncFix's 19 math helpers plus
  `D3DXCpuOptimizations`; Lead3DEngine imports 6. The CRT code moves by a constant per block (+0x70,
  −0xA0, −0x120).
- The CorpseHits mod already finds its exe sites by pattern scan and installs on the Ubisoft exe
  (e.g. 0x8C7605 → 0x8C7D4F, 0x53CFEF → 0x53D71E, 0x586590 → 0x586ACC).

## In the mods: `scc.h`

`common\scc.h` (hub repo, branch `ubi2015`):

| | |
|---|---|
| `scc::GameBuild()` | `BUILD_RETAIL` / `BUILD_UBI2015` / `BUILD_UNKNOWN`, from the PE header at 0x400000 (TimeDateStamp + SizeOfImage), cached |
| `scc::VA(retail, ubi)` | the running build's exe address; 0 = not mapped for this build / unknown build |
| `scc::RenderBuild(HMODULE)` | same for a LeadD3DRender module (TimeDateStamp only) |
| `scc::RVA(HMODULE, retail, ubi)` | LeadD3DRender RVA for the module's build, 0 if none |
| `scc::BuildName(int)` | "retail 1.04" / "Ubisoft Connect 2015" / "unknown", for logs |
| `scc::CheckBytes(va, "hex ??")` | still the last word before any patch |

A value that could not be mapped is 0: that feature logs "not available on <BuildName>" and stays off.
Retail behaviour must not change. A mod that compared the timestamp itself now uses `GameBuild()`.

## Porting a mod (method)

1. Inventory every hard-coded exe address / renderer RVA: sites, function starts, globals, vtables,
   slots, strings, IAT entries, call targets embedded in byte patterns, addresses built by arithmetic.
2. Find each in the Ubisoft exe from the retail bytes the mod checks (its sig tables / `CheckBytes`
   strings) and the notes AOBs, with rel32 operands and absolute addresses wildcarded. A pattern must
   match **exactly once**; extend it from the neighbouring bytes otherwise.
   Use [scripts/port/remap.py](scripts/port/remap.py) (below).
3. Cross-check: same delta for sites in one function; a function start is a real start (prologue,
   call xrefs); capstone shows the same instruction shape (registers, struct offsets).
   Globals / vtables / strings: read them from the matched instruction in the Ubisoft exe. RTTI: map
   vtables by class name (`scripts/nokill-re/vtmap.py -c <Class>`); confirm slots.
4. Code both values (`scc::VA` / `scc::RVA`, or a second column in the site table), log the build once.
5. Verify statically (the mod's own byte checks at the Ubisoft addresses, against the Ubisoft exe),
   build, run the mod's offline tests with the Ubisoft exe, then the offline harness
   (hub repo `harness\run.bat <Mod>`: maps the real exe + Lead DLLs, loads the ASI, prints its log).
   "Built, statically checked, not run in game" is the ceiling without playing.

## Scripts and the exe path

The RE scripts read the exe from **`SCC_GAME_EXE`** and default to the old retail path
(`C:\Games\Splinter Cell Conviction\src\system\Conviction_game.exe`):
`scripts/*/pe.py` (and everything importing it: `vtmap.py`, `checksigs.py`, `sigcheck.py`, ...),
`inflate-re/xref.py`, `rpc-re/xref.py`, `tazer-re/{bytes,checksigs,rtti}.py`, `emissive-re/census.py`
(LeadD3DRender next to the exe). Caches (`starts.pkl`, `vtmap.pkl`) get a `-<TimeDateStamp>` suffix
for any exe other than retail, so the builds never share one. Caveat (reported): `pe.py`'s
`containing()` treats stray data dwords and E8 bytes as function starts, which gives bogus "functions"
such as 0x732573 and 0x4CBEC5 on the Ubisoft exe; confirm a start by its prologue and callers.

```
set SCC_GAME_EXE=C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher\games\Splinter Cell Conviction\src\system\Conviction_game.exe
py -I scripts\nokill-re\vtmap.py -c AEPawn
```

### remap.py

`scripts/port/remap.py`: retail address + retail hex (`??` = any) → hit in the target build.

```
py -I scripts\port\remap.py 0x792C63="83 3D ?? ?? ?? ?? 00 75 09 A1"
py -I scripts\port\remap.py --src mods\Bloom\src\ConvictionBloom.cpp     every {0xVA, "hex"} and CheckBytes(0xVA, "hex")
py -I scripts\port\remap.py -f sites.txt --csv                           lines "0xVA hex"
py -I scripts\port\remap.py --exe ...\LeadD3DRender.dll --base 0 0x24E5F="..."   RVAs
```

Per input: `unique` (new address, delta, first instructions disassembled), `ambiguous` (up to 8 hits,
nearest the median delta of the unique ones first: extend the pattern), `none`. A `|` in the pattern
marks where the address is when the pattern starts earlier. With no exact hit it retries with rel32
operands and retail-range dwords wildcarded and says `RELAXED`: check those bytes by hand.
Exit code 0 only when every input is unique.
