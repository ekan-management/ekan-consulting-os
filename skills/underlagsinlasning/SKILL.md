---
name: underlagsinlasning
description: "Använd när ett startat Ekan-uppdrag har underlag som ska läsas in och konsulten behöver kunna stå för läsningen: hen säger 'läs in underlaget', 'ta del av underlaget', 'gå igenom underlaget', 'vi har fått underlag' eller 'nytt underlag har kommit', eller uppdraget startar med vunnet anbud, förfrågningsunderlag, rutiner, styrdokument, intervjuer eller utredningar i projektmappen. Använd INTE i anbudsfasen före tilldelning (kravmatris och anbud: ekan-kravmatris och ekan-anbudsskapare) eller för att skriva projektdirektiv (/ekan:projektdirektiv)."
---

# Inläsning av underlag

Läser ett uppdrags underlag så att konsulten kan stå för läsningen utan att läsa allt själv. Belägget är mekaniskt där det går: ett skript visar att varje läsenhet öppnats och att varje citat finns i källan. Styrande dokument läses av två oberoende läsare, och konsulten får skillnaderna och en kort stickprovslista. Tokens går till läsning och kontroll, aldrig till mer output.

Skälen bakom flödet står i `design.md`. Formaten står i `references/`.

## Grundregler

- **Ingen läsning före datagrinden.** Ingen agent, huvudsessionen inräknad, öppnar en fil i källmapparna innan konsulten bekräftat grinden i steg 2. Under `Ekan AB` (synkad Teamsyta) läses ingenting (CLAUDE.md 3.6).
- **Inget filtreras bort.** Allt läsarna hittar kommer med. Vikt är en markering. Kontrollens varningar visas för konsulten och döljs aldrig. Det som ingen läst (filer i format som inte stöds, oläsbara filer, sidor utan text) står alltid överst i `stickprov.md`.
- **Citat är ordagranna** och märks med enhetens etikett. Sidor utan text är otäckta, aldrig lästa.
- **Personnamn.** Läsarnas JSON har citaten ordagrant, med namn. I varje md-fil konsulten läser (`källor/`, `regelregister.md`, `jämförelse.md`, `matris.md`, `motsägelser-och-luckor.md`, `stickprov.md`) byts namnet i ett citat mot `[namn]` eller `[namn, roll]`. Resten av citatet står kvar och stället stryks aldrig. I röst, sammanfattning och tolkning står roller.
- **Läsarna körs på huvudmodellen:** general-purpose-subagenter utan `model`-parameter (CLAUDE.md 3.7).
- Källförankringen i CLAUDE.md 3.1 och skrivreglerna i avsnitt 2 gäller allt Claude skriver.
- Skillen föreslår, konsulten väljer: läge, kontrollpunkt, omläsning och raden i projekt-CLAUDE.md.

## Sökvägar och skript

| Namn | Vad |
|---|---|
| `<skill>` | Skillens basmapp, som visas när skillen laddas |
| `<rot>` | Projektmappen. Skickas alltid som `--rot`, och manifestet sparar sökvägar relativt den |
| `<källor>` | En eller flera källmappar under projektmappen, i Ekans struktur `40 Bakgrundsmaterial` och `50 Styrande dokument`. Aldrig projektmappen själv, som har CLAUDE.md, utkast och leveranser. Källmapparna står i `logg.md` från första grinden |
| `<inl>` | Inläsningsmappen: `40 Bakgrundsmaterial/inläsning/` om mappen `40 Bakgrundsmaterial` finns, annars `underlag/inläsning/` om `underlag/` finns, annars `inläsning/` i projektmappen |

Skripten anropas alltid med sin absoluta sökväg och Windows-sökvägar (`C:/...`). Inläsningsmappen står först, sedan källmapparna:

```bash
python "<skill>/scripts/manifest.py" lista "<inl>" "<rot>/40 Bakgrundsmaterial" "<rot>/50 Styrande dokument" --rot "<rot>"
python "<skill>/scripts/manifest.py" uppdatera "<inl>" "<rot>/40 Bakgrundsmaterial" "<rot>/50 Styrande dokument" --rot "<rot>"
python "<skill>/scripts/manifest.py" klassa "<inl>" D01 --typ normerande --roll styrande
python "<skill>/scripts/check.py" "<inl>" --dokument D05 D06
python "<skill>/scripts/sammanslagning.py" "<inl>" --namn "<inl>/namn.json" --dokument D05 D06
```

Skripten läser aldrig inläsningsmappen som källa, också när den ligger i en källmapp. De avvisar projektmappen som källmapp. Ligger en sökväg under `Ekan AB` avbryter de med exitkod 2.

Skripten kräver Python 3.10 eller senare och fyra paket. Säger `manifest.py` att en modul saknas: be konsulten köra `pip install pdfplumber python-docx python-pptx openpyxl` och kör sedan om. Installera inte paketen utan konsultens ja.

## Flödet

| Steg | Ut | Konsulten |
|---|---|---|
| 1. Projekt och omgång | | |
| 2. Datagrind | `logg.md` | bekräftar |
| 3. Manifest | `md/`, `manifest.json`, `manifest.md` | |
| 4. Syfte | `syfte.md` | rättar och godkänner |
| 5. Frågeram och läge | `frågeram.md` | godkänner och väljer |
| 6. Läsning | `läsare-1/`, `läsare-2/` | justerar vid kontrollpunkten |
| 7. Kontroll | `kontroll.md` | |
| 8. Jämförelse och sammanslagning | `jämförelse.md`, `källor/`, `regelregister.md` | |
| 9. Korsläsning | `matris.md`, `motsägelser-och-luckor.md` | |
| 10. Stickprov | `stickprov.md` | |
| 11. Avslut | | säger ja eller nej till raden i projekt-CLAUDE.md |

### 1. Projekt och omgång

Är arbetskatalogen ett projekt under `~/consulting/projects/` gäller det, annars frågar du konsulten vilket projekt. Ligger projektmappen under `Ekan AB`: stanna, säg det och be konsulten lägga en kopia i en projektmapp.

Finns `<inl>/manifest.json` är det en ny omgång, och källmapparna står i `logg.md`. Annars är det första omgången: föreslå källmapparna, `40 Bakgrundsmaterial` och `50 Styrande dokument` när de finns, och låt konsulten bekräfta dem i grinden.

### 2. Datagrind

Kör `manifest.py lista`. Första avsnittet visar alla filer med format som stöds, också redan inlästa. Andra avsnittet, `Läses inte`, visar filer som ingen läsare kommer att läsa. Visa båda. I en ny omgång jämför du listan med fälten `fil` i `<inl>/manifest.json`, på sökväg och utan att öppna någon fil, och märker de nya. Säg att en redan inläst fil läses på nytt om innehållet har ändrats, så bekräftelsen gäller hela listan.

Fråga om filerna är granskade för hög säkerhetsnivå och känsliga personuppgifter. Tyder ett filnamn eller sammanhanget på sådana uppgifter, följ stoppregeln i CLAUDE.md 3.6: öppna inte filen, säg vad som tyder på det, hänvisa till anvisningen och föreslå en rensad kopia, en annan källa eller att konsulten själv tar ut det som behövs. `uppdatera` läser varje fil med format som stöds i källmapparna, så en sådan fil flyttas ut ur källmapparna före steg 3. Det räcker inte att konsulten säger nej till den.

Grinden och utkastet till syfte (steg 4) får gå i samma meddelande. Ingen subagent startas och ingen fil i källmapparna öppnas förrän konsulten bekräftat. Skriv bekräftelsen i `<inl>/logg.md` (skapa filen med rubriken `# Logg` om den saknas):

```markdown
- 2026-12-11: datagrind omgång 1: konsulten bekräftade 12 filer i C:/.../40 Bakgrundsmaterial och C:/.../50 Styrande dokument (rot C:/...), granskade för hög säkerhetsnivå och känsliga personuppgifter
```

### 3. Manifest

Kör `manifest.py uppdatera` med samma källmappar och rot som i grinden. Det konverterar nya och ändrade filer till `md/{id}.md` och skriver manifestet och en loggrad per händelse. `Nya dokument: D01, D02 …` är de dokument som ska läsas, och bara de går vidare till steg 5–8. Övriga rader och exitkoder står i `references/manifest-utdata.md`. Visa alla rader för konsulten: `oläsbar` och `ej läst` är filer som ingen har läst.

Säg en gång per körning vad konverteringen inte läser, för de filtyper som finns. Listan står i `references/manifest-utdata.md`: bland annat bilder i pdf och docx (organisationsscheman, processkartor, inklistrade tabeller), SmartArt och xlsx-formler utan sparat värde.

### 4. Syfte

Första omgången: spela tillbaka uppdraget enligt `references/format-syfte.md`, ur projekt-CLAUDE.md, projektdirektivet och det vunna anbudet. Ligger projektdirektivet eller anbudet bara i källmapparna väntar utkastet till efter grinden. Vänta på konsultens rättelser och spara den godkända versionen som `<inl>/syfte.md`.

Ny omgång: steget körs bara när konsulten ber om det. Ändras syftet sparas den gamla versionen som `syfte-ÅÅÅÅ-MM-DD.md`, och frågeramen skrivs om i steg 5, eftersom den bär syftets rader. Finns filen redan samma dag får kopian löpnummer: `syfte-ÅÅÅÅ-MM-DD-2.md`, `-3` och så vidare. Samma regel gäller kopior av frågeramen och arkiverade läsarfiler.

### 5. Frågeram och läge

Första omgången: härled frågorna ur `syfte.md` enligt `references/format-frågeram.md`. Ramen bär syftets rader S1, S2 … ordagrant, eftersom läsarna inte läser `syfte.md`. Dokumenttabellen har en rad per nytt dokument i manifestet, med typ och roll. Typ och roll sätts utifrån filnamnet och dokumentets första enhet i `md/{id}.md`. Huvudsessionen läser inte hela md-filerna för att klassa. Skälet i dokumenttabellen säger bara det som filnamnet och första enheten visar, och gissar inte vad dokumentet handlar om i övrigt. Läsarna prövar frågeramen mot dokumentet, och i provkörningen invände båda mot en sådan gissning. Är typ eller roll oklar, fråga konsulten. Ett protokoll från ett informerande möte är bakgrund, även när det rör en leverans.

Föreslå i samma meddelande hur många som läser. Säg det till konsulten med vanliga ord och antalet läsningar, aldrig som "läge A" eller "läge B", som bara är skillens namn:

- **Läge A, en läsare på allt,** under ungefär 5 dokument eller 50 enheter. Alla dokument får roll `bakgrund`, eftersom `check.py` kräver läsare 2 för dokument med roll `styrande`.
- **Läge B, två oberoende läsare på de styrande dokumenten** och en på bakgrunden, annars. Konsulten får se var de två skiljer sig. Till exempel: "8 styrande dokument läses av två läsare var och 6 bakgrundsdokument av en, 22 läsningar."
- **Kontrollpunkt efter beslutsramen** (steg 6) över ungefär 15 dokument: konsulten ser vad de första dokumenten ändrar innan resten läses.

Konsulten väljer läge och kontrollpunkt. När hen godkänt ramen: sätt status `Godkänd av konsulten ÅÅÅÅ-MM-DD`, kör `manifest.py klassa` för varje nytt dokument och skriv läget i `logg.md`.

Ny omgång: klassa bara de nya dokumenten och lägg till deras rader. Varje ändring i en godkänd ram sparar den gamla som `frågeram-ÅÅÅÅ-MM-DD.md`, med löpnummer som i steg 4 om filen redan finns. Ändras frågor eller syftets rader: märk ändringarna enligt formatet, lista vilka redan lästa dokument de berör och föreslå vilka som läses om. Konsulten väljer.

**Omläsning** gäller bara ändrad frågeram. För varje valt dokument och läsare: flytta `läsare-{n}/{id}.json` till `läsare-{n}/arkiv/{id}-{ÅÅÅÅ-MM-DD}.json` (löpnummer som i steg 4) och starta läsaren med blocket Omläsning i `references/läsaruppdrag.md` ifyllt. Skriv i `logg.md` vad som lästes om och varför.

### 6. Läsning

Starta en general-purpose-subagent per dokument och läsare, parallellt, med prompten i `references/läsaruppdrag.md` ifylld. Ingen `model`-parameter. Läsare 1 läser alla nya dokument, läsare 2 de med roll `styrande`. Läsare 2 får samma mall och aldrig sökvägen till `läsare-1/`. Ge varje agent ett namn i ASCII, till exempel `L1-D01` och `L2-D01`: namnet måste matcha `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$`, så inga å, ä, ö. Kontrollens fynd går tillbaka till samma agent i steg 7.

Med fler än några få läsare: skriv varje ifylld prompt till `<inl>/prompter/L{n}-{id}.txt` och ge agenten uppdraget att läsa filen och följa den. Prompterna skrivs då en gång till fil i stället för i huvudsessionens svar. Mappen läses aldrig som källa.

Slutar en läsares svarsrad med `Känsliga uppgifter i:` har läsaren läst känsliga personuppgifter. Stanna läsningen av det dokumentet: läsare 2 startas inte för det, och huvudsessionen öppnar inte md-filen eller läsarens JSON. Säg till konsulten vilket dokument och vilka enheter det gäller och hänvisa till avvikelsehanteringen (CLAUDE.md 3.6). Kör inte `check.py` förrän dokumentet är borttaget enligt följande, eftersom kontrollen skriver citatutdrag till `kontroll.md` och ber om ny konvertering när md-filen saknas. Efter konsultens ja, i den här ordningen:

1. Konsulten flyttar källfilen ut ur källmapparna, till en plats utanför `consulting/`. Ligger den kvar skapar `uppdatera` om md-filen ur den.
2. Kör `uppdatera`, så att dokumentet får status `saknas` och inte kontrolleras.
3. Ta bort `md/{id}.md` och läsarnas JSON för dokumentet.

Först därefter körs steg 7. Uppgifterna förs inte in i någon fil.

**Kontrollpunkten,** om konsulten valt den: läs först dokumenten i läsordningens första steg och kör steg 7 för dem med `--dokument`. Visa sedan kort vad de ändrade i bilden av uppdraget och läsarnas första svar på den stående frågan. Konsulten justerar frågeramen eller syftet (gammal version sparas med datum, omläsning enligt steg 5) innan resten läses.

### 7. Kontroll

Vänta tills alla läsare i steget har svarat. Kör sedan `check.py "<inl>"`. I en ny omgång lägger du till `--dokument` med omgångens nya och omlästa dokument.

| Exitkod | Betyder | Gör |
|---|---|---|
| 0 | Inga fel. Varningar kan finnas | Gå vidare |
| 1 | Fel hos läsarna | Skicka varje läsares fel ur `kontroll.md` till samma agent med SendMessage, en gång per dokument. SendMessage är ett uppskjutet verktyg: ladda det med ToolSearch (`select:SendMessage`) först. Läsaren skriver om sin JSON. Vänta på alla svar och kör kontrollen igen med samma urval. Det som kvarstår står i `kontroll.md`, och ingen ny runda görs |
| 2 | Kontrollen kunde inte göras. Ingen `kontroll.md` skrevs, och en gammal togs bort | Stanna och åtgärda orsaken i felet: manifest saknas (kör `uppdatera`), Teamsyta, okänt dokument-id, md-fil saknas eller har ändrats efter konverteringen. En ändrad md-fil betyder att någon skrivit i `md/`: säg det till konsulten, kör `uppdatera` (som skapar om filen) och läs om dokumentet. Gäller felet ett dokument som stoppats för känsliga uppgifter i steg 6: kör inte `uppdatera` förrän källfilen är flyttad ut ur källmapparna. Gå inte vidare till steg 8 |

Varningarna (otäckta enheter, ej särskiljbara enheter, citat i fel enhet, oläsbara dokument, filer som inte läses) visar du för konsulten med antal och dokument. Otäckta enheter, oläsbara dokument och filer som inte läses har ingen läst. Konsulten läser dem själv eller lämnar dem i ett format som stöds, till exempel .docx i stället för .doc eller en pdf med textlager, som läses in i en ny omgång.

### 8. Jämförelse och sammanslagning

`sammanslagning.py` skriver ur läsarnas JSON `jämförelse.md`, en källanteckning per dokument i `källor/` och `regelregister.md`, enligt `references/format-jämförelse.md`, `format-källanteckning.md` och `format-regelregister.md`. Skriv aldrig jämförelsen för hand: läsarna delar upp samma text olika fint, och skriptet matchar på täckning.

1. **Namn.** Sök i läsarnas citat efter personnamn: för- och efternamn, ensamma förnamn, kontaktuppgifter och underskrifter. Skriv dem i `<inl>/namn.json` med ersättningen, ett ensamt förnamn som egen nyckel: `{"Anna Berg": "[namn, enhetschef]", "Anna": "[namn, enhetschef]"}`. Rollen tas ur dokumentet eller frågeramens talarroller, annars `[namn]`. Skriptet listar ord med stor bokstav mitt i en mening som inte står i filen. Pröva listan: lägg till namnen, och lägg övriga ord under `"_inte_namn": [...]` så att de inte listas igen. Kör om tills listan är tom.
2. **Kör skriptet.** Första omgången utan `--dokument`. I en ny omgång med `--dokument` och omgångens nya och omlästa dokument: då skrivs bara deras källanteckningar om, och det du lagt till i andra står kvar. Jämförelsen och regelregistret skrivs alltid om för alla, och statuskolumnen behålls. Ersatta dokument märks av skriptet. Exitkod 2: läs felet. Oftast saknas en läsarfil, och då är steg 7 inte klart.
3. **Pröva grupp 1.** Kandidaterna i grupp 1 är par med olika tal i sammanfattningarna. Läs båda och avgör om läsarna säger olika saker. Skriv bedömningen per nyckel i `<inl>/prövade-kandidater.json`, enligt formatet, och kör skriptet igen. Prövade kandidater kommer inte tillbaka i nästa omgång.
4. **Komplettera källanteckningarna** med det skriptet inte ser: datum i dokumentet, talarroller och transkriberingsfel.

### 9. Korsläsning

Görs om över alla aktiva dokument i varje omgång, eftersom en ny källa kan motsäga en gammal. Kör först `check.py "<inl>"` utan `--dokument`, så att `kontroll.md` gäller alla aktiva dokument inför stickprovet. Exitkod 1 här ger ingen ny runda till läsarna.

- `matris.md`: dokument mot frågor, en tabell per frågegrupp. Cellen hänvisar till fyndens id och vikt i källanteckningen, eller är tom när dokumentet inte svarar.
- `motsägelser-och-luckor.md`: motsägelser mellan källorna med båda citaten och etiketter, frågor som ingen källa besvarar eller som bara vilar på andrahand eller uppskattning, och svaren på den stående frågan samlade per rad i syftet.

### 10. Stickprov

Skriv `stickprov.md` enligt `references/format-stickprov.md`, över alla aktiva dokument. Överst står konsultens uppgift, med formatets ord. Sektionen **Inte läst** fylls alltid ur `kontroll.md` från steg 9: filer som inte lästs (ej läst, oläsbar), sidor utan text per dokument, ej särskiljbara enheter och kvarstående fel. Raden Utanför kontrollen står också när kontrollen är ren. Sektionen räknas inte in i de 5–10 punkterna och kortas aldrig.

I en ny omgång: spara det besvarade stickprovet som `stickprov-ÅÅÅÅ-MM-DD.md` och ta bara upp det som är nytt, enligt formatet.

Varje punkt säger påståendet med vanliga ord och ställer en ja- eller nej-fråga. Hänger en slutsats på hur det fungerar i praktiken, ställ den som en fråga till konsulten under Bara du vet. Dokumenten visar inte vilket system som används eller hur ett belopp räknas fram, och läsarna gissar fel där.

### 11. Avslut

Säg vad konsulten ska läsa: `stickprov.md`, `jämförelse.md` och `motsägelser-och-luckor.md`, med sökväg. Säg vad hen ska göra med stickprovet: pröva tolkningen per punkt mot originalet och svara i chatten. Citaten är redan kontrollerade. Ange vad kontrollen visade och vad hen måste läsa själv, som det står under Inte läst i `stickprov.md`.

När konsulten svarat: skriv svaret under varje punkt som `**Konsultens svar ÅÅÅÅ-MM-DD:**`. Var en tolkning fel, rätta fyndet i källanteckningen och märk det `Rättat efter konsultens svar ÅÅÅÅ-MM-DD`. Saknar urvalet något viktigt, fråga om dokumentet bör läsas om med en skärpt fråga. Skriv omgången i `logg.md`: datum, nya filer, ändringar i ramen och vad som lästes om.

Finns ett regelregister: föreslå en rad under källdokument i projekt-CLAUDE.md som pekar på `regelregister.md` och säger att senare arbete hänvisar till regel-id (`D01-R1`). Skriv raden bara efter konsultens ja, och följ `~/consulting/ramverk/projekt-claude-md.md`.

## Vanliga misstag

| Misstag | Rätt |
|---|---|
| Öppna en fil i källmapparna för att se vad den är, före grinden | Grinden bygger på filnamn och sammanhang. Läsningen är behandlingen |
| Konsulten säger nej till en känslig fil, men den ligger kvar i källmapparna | `uppdatera` läser varje fil med format som stöds. Filen flyttas ut först |
| Ange projektmappen som källmapp för att få med allt | Källmapparna är underlagsmapparna, till exempel `40 Bakgrundsmaterial` och `50 Styrande dokument`. Projektmappen är alltid `--rot` |
| Köra `check.py` medan läsare fortfarande arbetar | Vänta på alla svar. En läsarfil som inte är skriven blir ett fel |
| Ge läsare 2 sökvägen till `läsare-1/` "för jämförelse" | Jämförelsen görs i huvudsessionen i steg 8 |
| Skicka kontrollens fynd med blocket Omläsning, eller till en ny agent | Fynden går med SendMessage till den läsare som skrev filen. Omläsning gäller ändrad frågeram |
| Klassa ett dokument som `styrande` i läge A | Läge A ger roll `bakgrund` på alla dokument, annars saknas läsare 2 i kontrollen |
| Säga "läge A" eller "läge B" till konsulten | En läsare på allt, eller två oberoende läsare på de styrande dokumenten, med antalet läsningar |
| Skriva jämförelsen för hand och matcha fynden ett mot ett | Kör `sammanslagning.py`. Ett mot ett gav 104 KB skenbara skillnader i provkörningen |
| Skriva en slutsats om praktiken som läsarnas fynd i stickprovet | Ställ den som en fråga till konsulten under Bara du vet |
| Rätta ett stavfel eller transkriberingsfel i ett citat vid sammanslagningen | Citatet står som i läsarens JSON. Bara personnamn byts |
| Stryka perifera fynd eller varningar för att hålla filerna korta | Vikt är en markering. Korthet kommer av att jämförelsen bara listar skillnader |
