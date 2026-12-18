# Manifestets utdata

Vad `manifest.py` skriver ut och vad Claude gör med det, i steg 2 och 3 i SKILL.md. Sökvägarna i utdata och i `manifest.json` är relativa projektroten (`--rot`), till exempel `40 Bakgrundsmaterial/avtal.pdf`.

## lista (steg 2, Datagrind)

Två avsnitt. Båda visas för konsulten i grinden.

```
40 Bakgrundsmaterial/avtal.pdf
50 Styrande dokument/riktlinje.docx
Antal filer: 2

Läses inte, formatet stöds inte: 1
40 Bakgrundsmaterial/organisation.vsdx
```

Det första avsnittet är filerna som läses. Det andra är filer som ingen läsare kommer att läsa. `lista` öppnar ingen fil.

## uppdatera (steg 3, Manifest)

Första raden är `Nya dokument: D01, D02 …` eller `Inga nya dokument.`. De nya dokumenten är de som ska läsas. Därefter en rad per händelse, som också skrivs i `logg.md`:

| Rad börjar med | Betyder | Gör |
|---|---|---|
| `oläsbar` | Filen gick inte att konvertera eller gav inga läsenheter | Visa för konsulten. Ingen har läst filen |
| `ej läst` | Formatet stöds inte (.doc, .xls, .msg, .rtf, bilder med flera). Filen öppnas inte | Visa för konsulten. Ingen har läst filen. Den står i `kontroll.md` och under Inte läst i stickprovet |
| `ersatt` | Filen har ändrats. Den nya versionen är ett nytt dokument | Visa. Den gamla versionens anteckningar ligger kvar, märkta som ersatta |
| `flyttad` | Samma innehåll på ny sökväg | Visa. Läses inte om |
| `dublett` | Samma innehåll som en fil som ligger kvar | Visa. Läses inte om |
| `saknas` | Filen finns inte längre i källmapparna | Visa |
| `tillbaka` | En saknad fil finns igen | Visa |
| `återställd` | En md-fil saknades eller hade ändrats och skapades om ur källfilen | Visa och säg till konsulten. Har en läsare skrivit i `md/`, läs om dokumentet med samma läsare |

Oläsbara och ej lästa filer läser konsulten själv eller lämnar i ett format som stöds, till exempel .docx i stället för .doc eller en pdf med textlager, som läses in i en ny omgång.

## Exitkoder

| Kod | Betyder | Gör |
|---|---|---|
| 0 | Klart | Gå vidare |
| 1 | `Fel: biblioteket … saknas`: inget sparades | Visa pip-kommandot ur felet, kör det efter konsultens ja och kör `uppdatera` igen |
| 1 | `Fel:` om mapparna: projektroten angiven som källmapp, källmapp utanför roten eller i inläsningsmappen, mapp som inte finns | Rätta anropet. Projektroten är aldrig källmapp |
| 2 | Teamsyta | Stanna (CLAUDE.md 3.6) |

## manifest.json

En post per fil: `id`, `fil` (relativ projektroten), `filtyp`, `sha256` (källfilens innehåll, `null` för ej lästa filer), `omgång`, `datum`, `typ`, `roll`, `status` (`aktiv`, `ersatt`, `saknas`, `oläsbar`, `ej läst`), `enheter` och `md_sha256`. `check.py` jämför `md/{id}.md` med `md_sha256` och med enheternas id. Stämmer de inte stoppar kontrollen med exitkod 2, och `uppdatera` skapar om md-filen ur källfilen.

## Vad konverteringen inte läser

Säg en gång per körning vad konverteringen inte läser, för de filtyper som finns:

- pdf: bilder (organisationsscheman, processkartor, inklistrade tabeller som bild). En sida utan textlager (skannad) blir otäckt, ingen OCR. En sida som nästan bara ger `(cid:NN)` räknas som sida utan text
- docx: bilder (organisationsscheman, processkartor, inklistrade tabeller), SmartArt, sidhuvud, sidfot, fotnoter, nästlade tabeller och formler (Office Math)
- pptx: diagram, bilder och SmartArt
- xlsx: formler utan sparat värde (filen är sparad utan att Excel räknat om, till exempel när ett skript skrivit den). Cellen blir tom
