# File formats

What is known about the game's packages and assets (from static parsing of the retail files).

The facts are from retail 1.04. Ubisoft Connect 2015 notes are in [Ubisoft Connect 2015](#ubisoft-connect-2015) at the end; see also [game-builds.md](game-builds.md).

## Packages

- Unreal Engine 2.5 derivative (LEAD): package version **100**, licensee **89**.
- FName references: 19-bit name index + 13-bit number.
- Map packages: `UMDS\<map>.umd` (e.g. the Banya level is `C01_MafiaClub.umd`).
- UModel `-game=scconv` only partly supports these packages.

## Meshes

- Vertex stride **40 bytes**, float XYZ position at offset 0.
- Skinned vertices: 4 joint indices (bytes) at offset 12, 4 weights (bytes) at offset 16; the weights sum to 255.
- Coordinate conversion to a Y-up, metre system: `(x, y, z)_unreal → (-Y, Z, -X) / 100`.

## Skeletons

- 173-joint character skeletons. Bone records are **Bone-v6**, stored **big-endian**.

## Textures

- Colour maps are BC1 (DXT1). Runtime texture handling: [textures.md](textures.md).

## UI / localisation

- `.ass` (localisation and menus): EPCK v2, flag 0x82 (vs 0xA2), XOR 0xB7. Use `scripts/rpc-re/epck.py`.
- `.gfx`: Scaleform; it references external `.dds` files.
- Videos: `data\Videos\*.bik`, 1040×576.

## Scene-node / renderer properties seen in level data

`bScreenCull`, `ScreenCullRadiusScale`, `CameraFadeMode`, `AnimLOD`, `DrawScale`, `DrawScale3D`, `bHidden`. The renderer's GeomNode bounds are at +0xC0 (centre) and +0xD0 (extents); see [lead3d-renderer.md](lead3d-renderer.md).

## Ubisoft Connect 2015

No exe address in this note. The archive formats are the same on the Ubisoft install, but `Conviction.umd` is a different build of the archive.

- **`Conviction.umd`:** tag `PC_CODE_455`; the Ubisoft exe holds that string at 0xF3C300. Retail's tag is `PC_CODE_423`. Reported: 139 pages, 18,203,416 bytes decoded (retail 140 / 18,307,541). Size and md5 are in [game-builds.md](game-builds.md); layout and decoder in [umd-ini-modding.md](umd-ini-modding.md).
- **EPCK archives:** same page format and codecs. The install has 55,978 LZX pages; retail has 55,977 ([archive-loading.md](archive-loading.md)).
- **LeadD3DRender:** the Ubisoft DLL is the same code at the same RVAs ([lead3d-renderer.md](lead3d-renderer.md)), so the GeomNode offsets above are expected to hold. They were not re-checked separately.
- Package version / licensee, mesh, skeleton and texture layouts were not re-checked on the Ubisoft files.
