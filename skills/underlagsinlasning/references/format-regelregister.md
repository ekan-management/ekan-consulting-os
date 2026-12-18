# Format: regelregister.md

Ett register för hela inläsningen, i `inläsning/regelregister.md`. `scripts/sammanslagning.py` skriver det i steg 8, Jämförelse och sammanslagning, i SKILL.md ur läsarnas `regler` för de normerande dokumenten. Skriptet skriver om hela registret i varje omgång och behåller statuskolumnen. Senare arbete hänvisar till regelid, och vid leverans får varje regel en status.

## Regler

- En tabell per dokument, i manifestets ordning, under en rubrik med id, kort titel och fil.
- Kolumner: Id, Regel (ordagrant), Källa och sida, Vad den styr, Status.
- Id är läsarens: `D01-R1`. Har båda läsarna samma regel gäller läsare 1:s id. En regel som bara läsare 2 hittat får nästa lediga nummer efter läsare 1:s högsta, så att två regler aldrig delar id. Ett id används aldrig om.
- Regeln står ordagrant som i citatet. Ett lodstreck i regeltexten skrivs `\|` så att tabellen håller.
- Källa och sida är enhetens etikett ur manifestet: `D01, sida 2`.
- Skillnader mellan läsarna står under tabellen, märkta `⚖️ Läsarna skiljer sig:` med båda versionerna: olika avgränsning av samma regel, olika beskrivning av vad den styr, eller en regel som bara en läsare hittat.
- Status är tom när registret skrivs. Den fylls i senare med ett av värdena:
  - `tillämpad`
  - `medvetet frångången (beslut, datum)`
  - `ej relevant (skäl)`
- Regler från ett dokument med status `ersatt` står kvar. Rubriken får `Ersatt ÅÅÅÅ-MM-DD av D07.`

## Mall

```markdown
# Regelregister

Uppdaterat ÅÅÅÅ-MM-DD · [N] regler ur [N] normerande dokument

## [dokument_id] [Kort titel] (`[fil]`)

| Id | Regel (ordagrant) | Källa och sida | Vad den styr | Status |
|---|---|---|---|---|
| D01-R1 | … | D01, sida N | … | |

⚖️ Läsarna skiljer sig: [vad som skiljer]
- Läsare 1: …
- Läsare 2: …
```

## Exempel

```markdown
# Regelregister

Uppdaterat 2026-12-11 · 4 regler ur 2 normerande dokument

## D01 Riktlinje för resor i tjänsten (`50 Styrande dokument/riktlinje-resor.pdf`)

| Id | Regel (ordagrant) | Källa och sida | Vad den styr | Status |
|---|---|---|---|---|
| D01-R1 | Resor bokas alltid via förvaltningens resebyrå. | D01, sida 2 | Vilka bokningsvägar kartläggningen räknar som tillåtna | |
| D01-R2 | Tåg ska väljas före flyg när restiden är under fem timmar. | D01, sida 2 | Vilka resor som räknas som avvikelser i analysen av färdsätt | |
| D01-R3 | Riktlinjen ska följas upp årligen av ekonomienheten. | D01, sida 3 | Vem som äger uppföljningen i förslaget | |

## D02 Avtal med resebyrån (`50 Styrande dokument/avtal-resebyrå.pdf`)

| Id | Regel (ordagrant) | Källa och sida | Vad den styr | Status |
|---|---|---|---|---|
| D02-R1 | Beställaren ska boka samtliga flyg- och tågresor genom Leverantören under avtalstiden. | D02, sida 5 | Om förslaget kan tillåta bokning direkt hos flygbolag eller tågoperatör (S4) | |

⚖️ Läsarna skiljer sig: om vad D02-R1 styr.
- Läsare 1: Om förslaget kan tillåta bokning direkt hos flygbolag eller tågoperatör (S4).
- Läsare 2: Om hotell ingår i bokningskravet. Regeln nämner bara flyg och tåg.
```
