# Format: frågeram.md

Frågeramen säger vad läsarna ska besvara och i vilken ordning dokumenten läses. Frågorna härleds ur `syfte.md` och hänvisar till dess rader. Läsarna läser frågeramen men inte `syfte.md`, så ramen bär en kopia av syftets rader. Konsulten godkänner ramen innan läsningen börjar.

## Delar

1. **Huvud:** datum, status (`Utkast` eller `Godkänd av konsulten ÅÅÅÅ-MM-DD`) och vilken version av `syfte.md` ramen bygger på.
2. **Uppdraget som det är förstått:** syftets rader S1, S2 … ordagrant. Den stående frågan prövas mot dem.
3. **Läsordning:** steg, dokument och skäl. Beslutsramen läses först, så att inget föreslås som redan är avgjort.
4. **Frågor:** numrerade i grupper (A1, A2 …, B1 …). Varje fråga har en leverans och minst en rad i syftet. En fråga som bara gäller siffror säger att bara siffror som står i källan förs in.
5. **Dokument:** en rad per dokument i manifestet: id, fil, typ (`normerande` eller `beskrivande`), roll (`styrande` ger två läsare, `bakgrund` en) och skäl. Typ och roll förs in i manifestet med `manifest.py klassa`.
6. **Den stående frågan,** ordagrant: *Vad i dokumentet stämmer inte med hur uppdraget är förstått?*
7. **Kända talarroller:** per transkribering, de roller konsulten känner till. Roller som läsarna läser ut själva märks ⚠️ Tolkning i deras utdata.

## Ändringar

Ändras ramen sparas den gamla som `frågeram-ÅÅÅÅ-MM-DD.md`. Finns filen redan samma dag får kopian löpnummer: `frågeram-ÅÅÅÅ-MM-DD-2.md`, `-3` och så vidare. En ändrad fråga märks `(ändrad ÅÅÅÅ-MM-DD)`, en ny `(ny ÅÅÅÅ-MM-DD)`. En struken fråga står kvar överstruken med datum, så att numret inte används igen. Märkningen visar vilka frågor en omläsning gäller.

## Exempel

```markdown
# Frågeram: Översyn av resehanteringen

Datum: 2026-12-11 · Godkänd av konsulten 2026-12-11 · Bygger på syfte.md godkänd 2026-12-11

## Uppdraget som det är förstått

| Nr | Slag | Rad |
|---|---|---|
| S1 | mål | Leveranserna ska ge förvaltningsledningen underlag för att besluta om en ny process för bokning och uppföljning av tjänsteresor |
| S2 | mål | Nulägesbilden ska visa hur resor bokas i dag och var bokningen avviker från riktlinjen |
| S3 | mål | Förslaget ska gälla resor för både medarbetare och inhyrda konsulter |
| S4 | beslutat | Förvaltningsdirektören har beslutat att resebyrån behålls under avtalsperioden |
| S5 | utanför | Upphandling av en ny resebyrå ingår inte |
| S6 | olika | Projektdirektivet anger slutleverans i mars 2027, anbudet i februari 2027 |

## Läsordning

| Steg | Dokument | Skäl |
|---|---|---|
| 1. Beslutsram | D02, D01 | Avtalet och riktlinjen visar vad som är bundet. Inget föreslås som redan är avgjort |
| 2. Verksamhetens bild | D03 | Ekonomienhetens beskrivning av hur bokningen fungerar i dag |
| 3. Siffror | D04 | Den enda kvantitativa källan. Tolkas mot intervjun |

## A. Bokning i dag (leverans 1, nulägesbild)

| Nr | Fråga | Leverans | Syfte |
|---|---|---|---|
| A1 | Vilka bokningsvägar används i dag, och av vilka grupper? | 1 | S2, S3 |
| A2 | Hur stor del av resorna bokas utanför resebyrån? Bara siffror som står i källan | 1 | S2 |
| A3 | Hur följs resorna upp i dag, och av vem? | 1 | S1, S2 |

## B. Ramar och beslut (leverans 2, förslag till process)

| Nr | Fråga | Leverans | Syfte |
|---|---|---|---|
| B1 | Vad är beslutat om resehanteringen, av vem och när? | 2 | S4 |
| B2 | Vilka regler styr bokning och val av färdsätt? | 2 | S1 |
| B3 | Vilka omfattas av reglerna och av avtalet? | 2 | S3 |

## Dokument

| Id | Fil | Typ | Roll | Skäl |
|---|---|---|---|---|
| D01 | `50 Styrande dokument/riktlinje-resor.pdf` | normerande | bakgrund | Tre sidor med få regler, som också står i avtalet |
| D02 | `50 Styrande dokument/avtal-resebyrå.pdf` | normerande | styrande | Binder förvaltningen under avtalsperioden (S4) |
| D03 | `40 Bakgrundsmaterial/intervju-ekonomienheten.docx` | beskrivande | styrande | Den enda beskrivningen av hur bokningen fungerar i dag |
| D04 | `40 Bakgrundsmaterial/resor-2025.xlsx` | beskrivande | bakgrund | Siffror utan bedömning |

## Den stående frågan

*Vad i dokumentet stämmer inte med hur uppdraget är förstått?* Gäller alla dokument. Svaren hänvisar till raderna S1–S6.

## Kända talarroller

| Dokument | Talare | Roll | Grund |
|---|---|---|---|
| D03 | Talare 1 | Intervjuaren (Ekan) | Konsulten, 2026-12-11 |
| D03 | Talare 2 | Ekonomienhetens chef | Konsulten, 2026-12-11 |
```
