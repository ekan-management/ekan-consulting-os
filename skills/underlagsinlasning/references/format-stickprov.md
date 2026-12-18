# Format: stickprov.md

Huvudsessionen skriver stickprovet i steg 10, Stickprov, i SKILL.md, över alla aktiva dokument. Överst står konsultens uppgift och sektionen Inte läst. Sedan kommer de 5–10 punkter som väger tyngst för syftet men är minst säkra. Konsulten ska kunna kontrollera varje punkt mot källan på några minuter. Läser hen stickprovet och jämförelsen ska hen kunna stå för läsningen utan att ha läst allt.

## Konsultens uppgift

Står först i filen, med samma ord varje gång (se mallen). Citaten är redan kontrollerade mot källan av ett skript, så konsulten letar inte efter dem. Hen prövar tolkningen: om läsarna förstått stället rätt, om det stämmer med hur det fungerar i praktiken och om urvalet missar något hen vet är viktigt. Hen svarar per punkt i chatten, och huvudsessionen för in svaren.

Provkörningen visade varför: alla citat var rätt lästa, men tre av åtta slutsatser om praktiken höll inte. Dokumenten visar inte vilket system som används, om det finns privata utförare eller hur en ersättning räknas upp. Det vet konsulten.

## Inte läst

Sektionen står alltid först och fylls ur `kontroll.md` från korsläsningen (steg 9), som gäller alla aktiva dokument. Den räknas inte in i de 5–10 punkterna, och ingen rad stryks för att hålla stickprovet kort. Konsulten ser här allt som ingen läsare har läst eller kunnat visa att den läst:

- **Filer som inte lästs:** filer i format som inte stöds (ej läst) och oläsbara dokument, med id och fil
- **Sidor utan text:** otäckta enheter grupperade per dokument, med fil och etiketter
- **Ej särskiljbara enheter:** per dokument, med den enhet de inte går att skilja från
- **Kvarstående fel:** varje fel i `kontroll.md`, med läsare, dokument och vad som är fel

Saknas en kategori skrivs den inte ut. Är alla tomma står raden `Inget: alla filer och enheter är lästa och kontrollen har inga fel.`

Raden **Utanför kontrollen** står alltid, också när kontrollen är ren. Den säger vad konverteringen inte läser i de filtyper som finns, enligt `manifest-utdata.md`, och nämner de dokument där det troligen finns sådant: en karta, ett organisationsschema, en processkarta eller en inklistrad tabell som bild. Kontrollen kan inte se det som aldrig blev text.

## Urval

En punkt kommer med när något som bär en leverans vilar på ett osäkert underlag:

- läsarna är oeniga (`jämförelse.md`)
- underlaget är andrahand eller uppskattning
- två regler motsäger varandra, eller en regel motsäger ett beslut i `syfte.md`
- en ⚠️ Tolkning bär slutsatsen
- en enhet som bär en leverans är otäckt, ej särskiljbar eller har ett kvarstående fel i `kontroll.md` (den står också under Inte läst)

En avvikelse från en rad i syftet kommer med bara när raden själv vilar på en osäker källa, eller när avvikelsen kommer från beställaren eller ett beslut. Att en deltagare läser uppdraget annorlunda gör inte en rad i beställningen osäker. Avvikelsen står då i `motsägelser-och-luckor.md` och inte i stickprovet. I provkörningen var en sådan punkt ett urvalsfel.

Punkterna ordnas efter vikt för syftet, tyngst först. Fler än tio kandidater: ta de tio tyngsta och skriv antalet övriga sist. Färre än fem: stickprovet blir kortare och fylls inte ut.

## Ny omgång

Konsultens svar skrivs under varje punkt som `**Konsultens svar ÅÅÅÅ-MM-DD:**`. I nästa omgång sparas det besvarade stickprovet som `stickprov-ÅÅÅÅ-MM-DD.md`, med det gamla stickprovets datum. Det nya stickprovet tar bara upp det som är nytt: punkter ur nya och omlästa dokument, nya motsägelser och frågor som konsultens svar har öppnat. Besvarade punkter tas inte upp igen. Raden under rubriken hänvisar till den sparade filen.

## Regler

- Varje punkt har rubriken, varför det är osäkert, citatet ordagrant, sidan, vad konsulten ska kontrollera och raden i syftet. Delen Bara du vet kommer med när punkten hänger på praktiken.
- Rubriken är påståendet med vanliga ord. Använder dokumentet en egen term, till exempel "prestationsersättning", förklaras den i punkten eller byts mot det den betyder.
- Sidan anges så att den går att slå upp i originalfilen: dokument-id, etikett och filnamn. Etiketten `sida N` är sidan i pdf-läsaren, som kan skilja sig från det tryckta sidnumret.
- Kontrollera är en konkret handling: vilket ställe konsulten ska läsa och vilken ja- eller nej-fråga hen ska svara på. Säg vad ett ja och ett nej betyder för leveransen.
- Bara du vet: hänger slutsatsen på hur det fungerar i dag (vilket system som används, vilka utförare som finns, hur ett belopp räknas fram), ställ det som en fråga till konsulten. Skriv det aldrig som läsarnas slutsats.

## Mall

```markdown
# Stickprov

ÅÅÅÅ-MM-DD · [N] punkter ur [N] dokument

Din uppgift: citaten är redan kontrollerade mot källan. Pröva tolkningen. Läs stället i originalet för varje punkt och svara på frågan under Kontrollera, och under Bara du vet där den finns. Svara per punkt i chatten, till exempel "1 ok, 3 fel: …". Säg också om något viktigt saknas i urvalet.

## Inte läst

Ur `kontroll.md` ÅÅÅÅ-MM-DD. Ingen läsare har läst det här. Läs det själv eller lämna det i ett format som stöds.

- **Filer som inte lästs:** [id] `[fil]` ([ej läst: formatet .doc stöds inte | oläsbar]) · …
- **Sidor utan text:** [id] `[fil]`: [etikett], [etikett] · …
- **Ej särskiljbara enheter:** [id] `[fil]`: [etikett] (samma text som [etikett]) · …
- **Kvarstående fel:** [id] läsare [n]: [felet] · …

Utanför kontrollen: konverteringen läser inte [bilder, SmartArt, …]. [Dokument där det troligen finns sådant, med id och vad det är.]

## Punkter

### 1. [Påståendet med vanliga ord]

- **Varför osäkert:** …
- **Citat:** "…"
- **Sida:** [dokument_id], [etikett], `[fil]`
- **Kontrollera:** läs [ställe]. [Ja- eller nej-fråga.] Ja betyder [följd], nej betyder [följd].
- **Bara du vet:** [fråga om praktiken, när punkten hänger på den]
- **Syfte:** S[n]
```

## Exempel

Avkortat till tre punkter.

```markdown
# Stickprov

2026-12-11 · 3 punkter ur 4 dokument

Din uppgift: citaten är redan kontrollerade mot källan. Pröva tolkningen. Läs stället i originalet för varje punkt och svara på frågan under Kontrollera, och under Bara du vet där den finns. Svara per punkt i chatten, till exempel "1 ok, 3 fel: …". Säg också om något viktigt saknas i urvalet.

## Inte läst

Ur `kontroll.md` 2026-12-11. Ingen läsare har läst det här. Läs det själv eller lämna det i ett format som stöds.

- **Filer som inte lästs:** D05 `40 Bakgrundsmaterial/resepolicy-2019.doc` (ej läst: formatet .doc stöds inte)
- **Sidor utan text:** D02 `50 Styrande dokument/avtal-resebyrå.pdf`: sida 11, sida 12 (bilaga med underskrifter)

Utanför kontrollen: konverteringen läser inte bilder. Riktlinjen D01 har en processkarta på sida 2 som ingen läsare har sett.

## Punkter

### 1. Ungefär hälften av resorna bokas utanför resebyrån

- **Varför osäkert:** bär nulägesbilden i leverans 1, men båda källorna är uppskattningar och riktlinjen återger ekonomienheten. Läsarna gav olika vikt.
- **Citat:** "Vi har ingen samlad bild, men jag skulle tro att ungefär hälften bokar själva"
- **Sida:** D03, avsnitt 3, `40 Bakgrundsmaterial/intervju-ekonomienheten.docx`
- **Kontrollera:** läs avsnitt 3. Talar chefen om alla resor? Ja betyder att uppskattningen bär nulägesbilden tills D04 ger en räknad andel, nej betyder att andelen bara gäller flyg.
- **Bara du vet:** finns det en bokningsväg som varken chefen eller resor-2025.xlsx (D04) fångar?
- **Syfte:** S2

### 2. Avtalet kräver bokning via resebyrån av alla flyg- och tågresor

- **Varför osäkert:** läsarna är oeniga om vad regeln styr. Den avgör om förslaget får tillåta direktbokning.
- **Citat:** "Beställaren ska boka samtliga flyg- och tågresor genom Leverantören under avtalstiden."
- **Sida:** D02, sida 5, `50 Styrande dokument/avtal-resebyrå.pdf`
- **Kontrollera:** läs sida 5 och avtalets bilagor. Gäller kravet bara flyg och tåg? Ja betyder att förslaget får tillåta direktbokning av hotell, nej betyder att all bokning går via resebyrån.
- **Syfte:** S4

### 3. Konsulternas resor syns inte för förvaltningen före fakturan

- **Varför osäkert:** en enda källa, och det motsäger S3 som säger att förslaget ska gälla konsulter.
- **Citat:** "det ser vi först på fakturan från konsultbolaget"
- **Sida:** D03, avsnitt 2, `40 Bakgrundsmaterial/intervju-ekonomienheten.docx`
- **Kontrollera:** läs avsnitt 2. Säger chefen att förvaltningen saknar uppgift om konsulternas resor före fakturan? Ja betyder att S3 kräver en ny rapportering från konsultbolagen.
- **Bara du vet:** ska konsulternas resor ingå i förslaget, eller ligga utanför? Frågan går annars till beställaren.
- **Syfte:** S3
```
