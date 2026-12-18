# Format: jämförelse.md

`scripts/sammanslagning.py` ställer läsarna mot varandra i steg 8, Jämförelse och sammanslagning, i SKILL.md, per dokument och fråga, för de dokument som har två läsare. Huvudsessionen prövar sedan kandidaterna i grupp 1. `jämförelse.md` listar bara skillnaderna. Där läsarna är eniga står inget. Konsulten läser filen, så den hålls till det som skiljer.

## Matchning

Läsarna delar upp samma text olika fint: den ena gör ett fynd av ett stycke, den andra tre. Matchas fynden ett mot ett blir varje extra fynd en rad under Bara en läsare, och i provkörningen blev filen 104 KB. Skriptet matchar därför på täckning: ett fynd, en regel eller en avvikelse räknas som sedd av båda när den andra läsaren citerar samma text i ett fynd eller en regel. Två citat är samma text när det ena innehåller det andra eller när de delar minst 60 procent av orden. Med täckning blev samma jämförelse 17 KB, utan att något fynd föll bort ur källanteckningarna.

## Regler

- Fyra grupper, i den här ordningen:
  1. **Oenighet i sak:** läsarna säger olika saker om samma ställe eller samma fråga.
  2. **Olika vikt:** samma fynd, olika vikt.
  3. **Bara en läsare:** ett fynd, en regel eller en avvikelse som ingen text hos den andra läsaren täcker.
  4. **Olika säkerhet eller fråga:** samma fynd med olika säkerhet, eller samma text knuten till olika frågor.
- Ett fynd som skiljer sig på flera sätt står i den första grupp som passar.
- Grupp 1 går inte att avgöra mekaniskt. Skriptet skriver kandidater: par vars sammanfattningar har olika tal. Kandidaten märks `⚠️ Kandidat, pröva.` med en nyckel, till exempel `K-1a2b3c4d`, och står också i sin vanliga grupp. Huvudsessionen läser båda citaten och sammanfattningarna och skriver bedömningen i `prövade-kandidater.json` i inläsningsmappen: `{"K-1a2b3c4d": "ingen oenighet"}` eller `"oenighet"`. Sedan körs skriptet igen. En kandidat utan oenighet stryks ur grupp 1. En oenighet står kvar utan märkning och stryks ur grupp 2 eller 4. Skriptet räknar antalen. Bedömningen följer med till nästa omgång, så en prövad kandidat kommer inte tillbaka. I provkörningen var ingen av 12 kandidater en oenighet.
- Regler som bara en läsare har samlas på en rad per dokument och läsare, med regelid. Varje regel står med ⚖️ under dokumentets tabell i regelregistret.
- Röst jämförs inte i jämförelsen, eftersom läsarna formulerar den fritt. Skiljer den sig står läsare 2:s röst i källanteckningen.
- Kolumnen Fråga har frågans nummer, för en regel regelid.
- Varje rad har båda läsarnas citat med etikett. Har en läsare inget fynd står vad läsaren skrev för samma enhet, till exempel "inget fynd i avsnitt 4".
- Kolumnen Följd säger var skillnaden står i källanteckningen eller regelregistret. Den bedömer inte vem som har rätt.
- Överst: vilka dokument som jämförts, antal skillnader per grupp, och vilka dokument som bara har en läsare och därför inte ingår.

## Mall

```markdown
# Jämförelse mellan läsarna

ÅÅÅÅ-MM-DD · Jämförda: [dokument_id, …] · Oenighet i sak: N · Olika vikt: N · Bara en läsare: N · Olika säkerhet eller fråga: N
En läsare, ingår inte: [dokument_id, …]

## 1. Oenighet i sak

| Dokument | Fråga | Läsare 1 | Läsare 2 | Följd |
|---|---|---|---|---|
| D0x | A1 | [version] "[citat]" ([etikett]) | [version] "[citat]" ([etikett]) | [källanteckning eller regelregister] |

## 2. Olika vikt
## 3. Bara en läsare
## 4. Olika säkerhet eller fråga
```

Saknar en grupp rader står `Inga.` under rubriken.

## Exempel

```markdown
# Jämförelse mellan läsarna

2026-12-11 · Jämförda: D02, D03 · Oenighet i sak: 1 · Olika vikt: 1 · Bara en läsare: 2 · Olika säkerhet eller fråga: 1
En läsare, ingår inte: D01, D04

## 1. Oenighet i sak

| Dokument | Fråga | Läsare 1 | Läsare 2 | Följd |
|---|---|---|---|---|
| D02 | D02-R1 | Regeln styr bokningsvägen: "Beställaren ska boka samtliga flyg- och tågresor genom Leverantören under avtalstiden." (sida 5) | Regeln styr om hotell ingår: "Beställaren ska boka samtliga flyg- och tågresor genom Leverantören under avtalstiden." (sida 5) | Regelregistret, D02-R1 |

## 2. Olika vikt

| Dokument | Fråga | Läsare 1 | Läsare 2 | Följd |
|---|---|---|---|---|
| D03 | A2 | bär en leverans: "jag skulle tro att ungefär hälften bokar själva" (avsnitt 3) | stöder: "jag skulle tro att ungefär hälften bokar själva" (avsnitt 3) | Källanteckning D03, A2 |

## 3. Bara en läsare

| Dokument | Fråga | Läsare 1 | Läsare 2 | Följd |
|---|---|---|---|---|
| D03 | A3 | Inget fynd i avsnitt 4 | Ingen följer upp i dag: "så det är ingen som följer upp det i dag, alltså" (avsnitt 4) | Källanteckning D03, A3 |
| D02 | 2 regler | D02-R4, D02-R7 | – | Regelregistret, ⚖️ under D02 |

## 4. Olika säkerhet eller fråga

| Dokument | Fråga | Läsare 1 | Läsare 2 | Följd |
|---|---|---|---|---|
| D03 | A1 | ekonomienhetens chef, förstahand: "konsulterna bokar ju genom sina egna bolag" (avsnitt 2) | ekonomienhetens chef, andrahand: "konsulterna bokar ju genom sina egna bolag" (avsnitt 2) | Källanteckning D03, A1 |
```
