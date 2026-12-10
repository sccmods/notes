# Maps, modes, characters

Map packages are in `src\system\UMDS\<name>.umd`. Session index 0 holds the map name, and the game opens the matching file when the map loads.

## Story (SinglePlayer)

| File | Display name |
|---|---|
| 01_Market | Merchant's Street Market |
| 02_Museum | Kobin's Mansion |
| 03_Airfield | Price Airfield |
| 04_FB-Coste | Diwaniya, Iraq |
| 05_WashingtonMonument | Washington Monument |
| 06_WindowlessBuilding | White Box Laboratories |
| 07_LincolnMemorial | Lincoln Memorial |
| 08_ThirdEchelon_A / _B | Third Echelon HQ |
| 09_AbandonedReservoir_A / _B | Michigan Ave. Reservoir |
| 10_StreetsAndGarden_A / _B | Downtown District |
| 11_WhiteHouse_A / _B | White House |

## Co-op story (CoopStory)

| File | Display name |
|---|---|
| C01_MafiaClub | St. Petersburg Banya |
| C02_Embassy | Russian Embassy |
| C03_Bunker | Yastreb Complex |
| C04_ResearchBase / C05_Antonov | Mozdok Grounds |

## Deniable Ops / other maps (T-prefix)

| File | Display name |
|---|---|
| T01_LumberMill | |
| T03_PrintingPress | |
| T04_ThirdEchelon | Third Echelon HQ (unlockable; Deniable Ops spawners for Hunter, Face Off, Last Stand) |
| T05_Docks | San Francisco, CA (Insurgency Pack, T05-T08) |
| T06_Cemetery | New Orleans, LA |
| T07_Jail | Portland, ME |
| T08_SecretLabs | Salt Lake City, UT |

## Game modes (EGameMode, Session index 3)

0 SinglePlayer · 1 Hunter · 2 CoopStory · 3 LastStand · 4 FaceOff · 5 PureStealth ("Infiltration")

## Difficulty

`[GameInfo+0x68C]` or Session index 8: 0 Rookie, 1 Normal, 2 Realistic.

## Characters

`[PlayerInfo+0x101]`: 0 = Archer (US, `CHARM-COOP-scUSA.coop_AmericanSplinter`), 1 = Kestrel (RU, `CHARM-COOP-scRU.coop_RussianSplinter`). Sam's FaceFX class is `FaceFx_Archer.Archer` style; class names start at PlayerInfo+0x30 with stride 0x14.

## Ubisoft Connect 2015

The ConvictionRPC port byte-checks the `[PlayerInfo+0x101]` read on Ubisoft too. The class-name offset PlayerInfo+0x30 (stride 0x14) was not re-checked.

| | retail | Ubisoft |
|---|---|---|
| GetPlayerInfo `PlayerInfo* __thiscall(?, int primary)` | 0xD79BD1 | 0xD79886 |
| `mov al, [ecx+0x101]` (character byte read) | 0x4F14EA | 0x4F18DF |
| Session::GetInt / `g_pSession` | 0x845154 / `[0x142DFB8]` | 0x845338 / `[0x142F078]` |

Mods' addresses: [ubi2015-addresses.md](ubi2015-addresses.md); builds: [game-builds.md](game-builds.md).
