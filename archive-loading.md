# Archive loading and page decompression (ConvictionFastLoad)

How map loads read the LEAD EPCK archives (`UMDS\<map>.umd`, `UMDS\<map>.ass`, `menu.umd`, `loc-*.umd`, ...) and where the time goes.

Addresses and counts are retail 1.04. Ubisoft Connect 2015 values are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end; see also [ubi2015-addresses.md](ubi2015-addresses.md) and [game-builds.md](game-builds.md).

## Archive pages

- Every EPCK archive is cut into **128 KB pages** (`block` = 0x20000). The page table (zlib when header flags & 0x80) gives each page a stored size and a codec flag: 0 = stored, 1 = zlib, 2 = **XMem LZX**. Header flags & 0x30 add two u32 CRC fields per page (the `.ass` packs have 0x20; the `.umd` files are 0x82).
- Measured on the retail install: **55,977 LZX pages, 3.15 GB stored → 7.31 GB decoded**. Only 2 zlib pages in total (both in `C01_MafiaClub.ass`), no stored pages, no E8-translation streams. The `Sparse.*.umd` files are not EPCK.
- The zlib code in the exe (two zlib 1.2.3 copies: Gear `ZLibCompression.cpp` inflate 0xB20430, GFx/Scaleform inflate 0xC6F480) plays no real part in map loads.
- One map = about 2,250 pages. C01_MafiaClub: `.umd` 35 MB → 136 MB, `.ass` 84 MB → 158 MB.

Page parser: `mods/FastLoad/tools/page_index.py`.

## Classes (RTTI, vtables)

| Class | vtable | Notes |
|---|---|---|
| FCompHelper | 0xF44048 | base |
| FZipHelper | 0xF44084 | slot 1 Compress 0x456D94 (deflate Z_FINISH), slot 2 Decompress 0x456E04 (inflateReset + inflate(Z_FINISH)); z_stream at +8 |
| FXCompressHelper | 0xF4406C | ctor 0x456E53(isCompressor): XMemCreate(De)CompressionContext(0, NULL, 0, &ctx), ctx at +8. Slot 1 Compress 0x456EAF, **slot 2 Decompress 0x456EDA** |
| FPackArchiveReader | 0xF44394 | page entries: array +0x3C, count +0x40; zip helper +0x7C, XCompress helper +0x80; underlying archive +0x70 |
| FPackArchiveWriter | 0xF442F8 / 0xF44304 | writes the `EPCK` header (0x45833C) |
| FArchivePrefetcher | 0xF4412C (+ FHelperThread 0xF441A4) | helper thread prefetching raw file bytes into a ring buffer; Serialize 0x4575C0 copies out of it |
| FMemArchiveReader / Writer | 0xF4426C / 0xF441DC | |

`Decompress(src, srcLen, dst, dstCap)` (thiscall, ret 0x10) returns the decoded size or 0. FXCompressHelper::Decompress = `XMemDecompress(ctx, dst, &size, src, srcLen)`.

## XMem

- `XMemCreateDecompressionContext(type, params, flags, &ctx)` = 0xD70930 (stdcall). FXCompressHelper passes NULL params, so the window is the default 128 KB.
- `XMemDecompress(ctx, dst, &dstSize, src, srcSize)` = **0xD7086D** (stdcall, ret 0x14). It checks `ctx+4 == 1` (decompressor), then calls 0xD70AC0. Prologue `55 8B EC 8B 55 08 8B 4A 04 49`.
- Its **only caller is 0x456EF3** (`E8` in FXCompressHelper::Decompress; preceded by `8D 45 14 50 FF 75 10 FF 71 08`). The other XMem contexts (0xA24173, 0xA26951) are separate.
- The XMem code only imports GetProcessHeap / HeapAlloc / HeapFree, so it runs outside the game: `mods/FastLoad/tests/bench.cpp` maps the exe at 0x400000 (reserved in a suspended child process) and calls it directly.
- Frame format: `FF <u16 BE out> <u16 BE in>` or `<u16 BE in>` (32768 out), then the LZX data for that frame. The LZX state carries across frames, but the bit reader restarts at each frame. LZX rules = CAB LZX as in the lzxd crate (24-bit block sizes, delta-coded tree lengths, aligned-offset blocks). Pages end with a few spare bytes after the last frame.
- Speed on a desktop PC (bench, one thread): **~250 MB/s overall** (~300 MB/s on `.umd`, ~200 MB/s on texture `.ass`). That is about **1.2 s of decoding per map** (C01: 445 + 798 ms).

## Page load path (FPackArchiveReader, around 0x4587A0..0x458967)

For page entry `esi` (+0 decoded buffer, +4 file offset, +8 stored size, +0xC compressed buffer, byte +0x10 codec flag):

1. Allocates the compressed buffer (0x456D46), seeks and reads it through archive +0x70 (Tell vf+0x34, Seek vf+0x48, Serialize vf+8). That archive is the prefetcher, so the file read itself is already done ahead by the helper thread.
2. If archive flags & 0x30, checks the page CRC (0x457163) and retries the read once.
3. Allocates the 128 KB page and decodes: **flag 0 = memcpy (0x4588D7)**, flag 1 = zip helper +0x7C, flag 2 = XCompress helper +0x80 via `call [eax+8]` at **0x45890D**.
4. Puts the page into the reader's page cache (+0x60: 0x8597CC / 0x457A2D) and trims it (0x457D9B).

So pages are decoded **one at a time, on demand, on the loading thread**. Decode time is on the critical path, and nothing decodes ahead.

## ConvictionFastLoad

- Redirects the rel32 of the call at 0x456EF3 to its own `XMemDecompress` (`src/lzx.h`): table-driven Huffman decoding (12-bit main table), 16-bit refills from a zero-padded copy of each frame, wide match copies. Any doubt (bad tree, odd frame, E8 stream, match crossing a block, ctx type ≠ 1) → the game's XMemDecompress.
- **Byte-identical to the game's decoder on all 55,977 retail pages** (bench). **1.2–1.4× faster** (C01: 1.24 s → 0.94 s), so it saves about 0.3 s per map load. Per symbol: 2.6 G symbols in the retail set, 67 % literals, average match 6.6 bytes. Short matches and 32-bit register pressure cap a single thread.
- Logs one line per load (pages, MB, decode ms) to `scripts\.log\ConvictionFastLoad.log`. `Enabled=0` times the game's decoder for comparison; `Verify=1` runs both and keeps the game's output on a difference.

## Bigger wins not built yet

- **Stored pages.** The reader memcpys flag-0 pages, so repacking the archives with stored pages removes all of the ~1.2 s of decoding per map. The cost is disk space (7.3 GB decoded vs 3.15 GB stored, about +4.2 GB) and about 2.5× more bytes read, which the prefetcher thread reads ahead anyway. The CRC check only runs when header flags & 0x30, so the rewritten `.ass` table can drop the CRC fields (clear 0x30) instead of computing the unknown CRC.
- **Parallel decode.** Decoding the next pages on worker threads needs their compressed bytes, which only the prefetcher ring buffer has, or an own file handle plus the reader's page table (+0x3C) at the page-load function. That would cut the 1.2 s to about 0.3 s on 4+ cores, but needs much more RE.

## Ubisoft Connect 2015

- Same page format, classes, slot layout and XMem code (the XMem block moved −0x350 as a whole).
- The Ubisoft install has **55,978 LZX pages, 3,147 MB stored → 7,314 MB decoded** (retail 55,977).
- `Conviction.umd` differs: `PC_CODE_455`, 139 pages, 18,203,416 bytes decoded. See [umd-ini-modding.md](umd-ini-modding.md).
- FastLoad's bench (`tests/bench.cpp` on the Ubisoft exe and archives) gives **byte-identical output on all 55,978 pages** (0 mismatches, 0 fallbacks). It is ×1.25 faster: 27.2 s → 21.8 s, 269 → 336 MB/s.

Retail → Ubisoft (*map* = in [ubi2015-addresses.md](ubi2015-addresses.md); *code* = read from the Ubisoft exe; builds: [game-builds.md](game-builds.md)):

| retail | Ubisoft | what | how |
|---|---|---|---|
| 0xF44048 | 0xF44080 | FCompHelper vtable | *code*: RTTI |
| 0xF44084 → 0x456D94 / 0x456E04 | 0xF440BC → 0x45758A / 0x4575FA | FZipHelper, slot 1 Compress / slot 2 Decompress | *code*: RTTI, slots |
| 0xF4406C → 0x456EAF / 0x456EDA | 0xF440A4 → 0x4576A5 / **0x4576D0** | FXCompressHelper, Compress / Decompress | *code*: RTTI, slots |
| 0x456E53 | 0x457649 | FXCompressHelper ctor | *code*: calls XMemCreateDecompressionContext at 0x45766F; same delta (+0x7F6) as its slots |
| 0xF44394 | 0xF443CC | FPackArchiveReader vtable | *code*: RTTI |
| 0xF442F8 / 0xF44304 | 0xF44330 / 0xF4433C | FPackArchiveWriter vtables | *code*: RTTI |
| 0x45833C | not mapped | EPCK header write | |
| 0xF4412C / 0xF441A4 | 0xF44164 / 0xF441DC | FArchivePrefetcher (+ its FHelperThread vtable) | *code*: RTTI |
| 0x4575C0 | 0x457DB2 | prefetcher Serialize (vf+8) | *code*: the vtable slot |
| 0xF4426C / 0xF441DC | 0xF442A4 / 0xF44214 | FMemArchiveReader / Writer | *code*: RTTI |
| 0xD70930 | **0xD705E0** | XMemCreateDecompressionContext | *code*: called from the ctor and the two other XMem users |
| 0xD7086D | **0xD7051D** | XMemDecompress (prologue `55 8B EC 8B 55 08 8B 4A 04 49`) | *map*; only caller 0x4576E9 |
| 0xD70AC0 | 0xD70770 | its decoder | *code*: same −0x350 |
| 0x456EF3 | 0x4576E9 | the only XMemDecompress call (FastLoad's site) | *map* |
| 0xA24173 / 0xA26951 | 0xA24853 / 0xA27001 | the other XMem contexts | *code*: the other two callers of 0xD705E0 |
| 0x4587A0..0x458967 | 0x458F2C..0x45912A | page-load path | *code*: the function holding the two sites below |
| 0x4588D7 | 0x45909A | flag 0 memcpy | *code*: `call 0xDB8D70` at the local delta (+0x7C3) |
| 0x45890D | 0x4590D0 | flag 2 `call [eax+8]` | *code* |
| 0x457A2D | 0x46001D | page cache | *map* (weak) |
| 0xB20430 / 0xC6F480 / 0x456D46 / 0x457163 / 0x8597CC / 0x457D9B | not mapped | zlib inflates, page alloc, CRC check, cache insert, trim | |
