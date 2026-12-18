# Läsaruppdrag

Promptmall till läsarna i steg 6, Läsning, i SKILL.md. Huvudsessionen fyller i platshållarna och skickar texten i blocket Prompt till en general-purpose-subagent utan `model`-parameter. Läsare 1 och läsare 2 får samma mall. Läsare 2 får aldrig sökvägen till `läsare-1/`, och ingen läsare får sökvägen till en annan läsares mapp.

| Platshållare | Fylls med |
|---|---|
| `{läsare}` | 1 eller 2 |
| `{dokument_id}` | Dokumentets id i manifestet, till exempel D01 |
| `{dokumenttyp}` | `normerande` eller `beskrivande`, ur manifestet |
| `{md_sökväg}` | Absolut sökväg till `inläsning/md/{dokument_id}.md` |
| `{frågeram}` | Absolut sökväg till `inläsning/frågeram.md` |
| `{enhetslista}` | Dokumentets enheter ur manifestet, en per rad: id, etikett och "utan text" där det gäller |
| `{utdata_sökväg}` | Absolut sökväg till `inläsning/läsare-{läsare}/{dokument_id}.json` |
| `{omläsning}` | Tom vid första läsningen. Vid omläsning: blocket Omläsning nedan, ifyllt |

JSON-formatet i prompten är detsamma som i `läsarformat.md`. Ändras det ena ändras det andra.

## Prompt

````text
Du läser dokument {dokument_id} i ett konsultuppdrag och skriver ner vad det säger om uppdragets frågor. Konsulten ska kunna stå för varje påstående inför kund, så allt du skriver måste gå att spåra till ordagranna citat i dokumentet.

Du är läsare {läsare}. Styrande dokument läses av två läsare oberoende av varandra, och konsulten får se var de skiljer sig. Skriv det du själv ser i dokumentet.

UNDERLAG

- Dokumentet: {md_sökväg}. Det är uppdelat i läsenheter. Varje enhet börjar med en markeringsrad som <!-- enhet: {dokument_id}-s001 | sida 1 --> och slutar vid nästa markeringsrad.
- Frågeramen: {frågeram}. Den har uppdraget som det är förstått (raderna S1, S2 …), frågorna, den stående frågan och kända talarroller.
- Dokumenttyp: {dokumenttyp}.
- Enheterna:
{enhetslista}

Läs bara de filer som står i den här prompten. Öppna inga andra filer i inläsningsmappen eller i projektet, inte heller källfilen som md-filen är konverterad från. Skriv aldrig i md-filen eller någon annan fil i mappen md/. Ett skript jämför md-filen med konverteringen, och en ändrad fil stoppar kontrollen.

VAD DU LEVERERAR

En JSON-fil i UTF-8 till {utdata_sökväg}. Skapa mappen om den saknas. Skriv ingen annan fil. Svara sedan med en enda rad:
{dokument_id} läsare {läsare}: N enheter, N fynd, N regler, N avvikelser.

{
  "dokument": "{dokument_id}",
  "läsare": {läsare},
  "enheter": [{"enhet": "{dokument_id}-s001", "ankare": "…", "fynd": ["{dokument_id}-F1"]}],
  "fynd": [{"id": "{dokument_id}-F1", "fråga": "A3", "vikt": "bär en leverans",
            "citat": [{"text": "…", "enhet": "{dokument_id}-s001"}],
            "röst": "…", "säkerhet": "förstahand", "tolkning": null, "sammanfattning": "…"}],
  "regler": [{"id": "{dokument_id}-R1", "citat": {"text": "…", "enhet": "{dokument_id}-s002"}, "styr": "…"}],
  "avvikelser": [{"syfte": "S2", "text": "…", "citat": {"text": "…", "enhet": "{dokument_id}-s001"}}]
}

- fynd, regler och avvikelser får vara tomma listor, men ska finnas.
- Id numreras i löpordning: {dokument_id}-F1, {dokument_id}-F2 … och {dokument_id}-R1, {dokument_id}-R2 …
- I en rad i enheter listar fynd id för de fynd och regler som har citat i enheten. En tom lista betyder "inget mot frågeramen".
- Ett citat kan ha fältet "tidsstämpel" när dokumentet är en transkribering.

ENHETER OCH ANKARE

Varje enhet med text ska ha en rad i enheter, också när den inte svarar på något. Raden bär ett ankare: en ordagrann fras på minst fyra ord ur enhetens text, som finns i den enheten och i ingen annan enhet i dokumentet. Har enheten färre än fyra ord är ankaret hela enhetens text. Ta ankaret ur sidans brödtext, inte ur sidhuvud, sidfot eller sidnummer, utom när enheten saknar annan text. Finns hela enhetens text också i en annan enhet går den inte att skilja ut: ta då en fras ur den, så godtas raden men enheten listas som ej särskiljbar. Enheter utan text behöver ingen rad. Ankaret och citaten tas ur enhetens text, aldrig ur markeringsraden.

ÅTERGIVNING

Ett skript söker varje ankare och citat i den enhet du anger. Blanksteg, radbrytningar och avstavning vid radslut spelar ingen roll. Allt annat gör det.

- Citat är ordagranna: samma ord, stavning och skiljetecken, även felhörda ord och fel i en transkribering. Rätta inte och korta inte inuti ett citat. Behövs två ställen blir det två citat. Ett citat ligger inom en enhet.
- Varje fynd har minst ett citat. Varje regel och varje avvikelse har ett citat.
- röst: vem som säger det, som roll. Till exempel dokumentet självt ("riktlinjen", "styrgruppens protokoll"), en funktion som dokumentet återger, intervjuaren, enhetens chef, en medarbetare. Intervjuarens ord är intervjuarens, också när den andra parten håller med. Är rollen utläst ur samtalet och inte angiven i frågeramen, skriv "⚠️ Tolkning" efter rollen. Har citaten i ett fynd olika röster, dela fyndet.
- säkerhet: "förstahand" när källan säger det om sitt eget område eller själv beslutar det. "andrahand" när källan återger vad någon annan säger, gör eller tycker. "uppskattning" när källan uppskattar, gissar eller anger ungefärliga tal. Passar flera, välj den svagaste: uppskattning före andrahand före förstahand. Minnesanteckningar och mötesprotokoll: det som anteckningarna återger att en deltagare sa, svarade eller redogjorde för är andrahand, också när deltagaren talar om sitt eget område. Förstahand är bara det protokollet självt beslutar, till exempel en paragraf i ett beslutsprotokoll.
- sammanfattning: vad källan säger, med källans styrka. Skärp aldrig. "Några" blir inte "många", "flera" blir inte "merparten", en uppskattning blir inte ett faktum och en åsikt blir inte ett beslut. Siffror skrivs bara som de står i källan.
- tolkning: null, eller den slutsats du drar som källan inte drar själv. Den visas som ⚠️ Tolkning och hör aldrig hemma i sammanfattning.
- Personnamn: citat är ordagranna också när de innehåller namn, eftersom skriptet söker dem i källan. I röst, sammanfattning och tolkning står roller, aldrig personnamn.

FRÅGOR OCH VIKT

- fråga: frågans nummer i frågeramen, till exempel "A3". En fråga per fynd: svarar samma ställe på två frågor blir det två fynd. Det som inte svarar på någon fråga men som du bedömer viktigt för uppdraget får fråga "utanför ramen".
- vikt: "bär en leverans" när fyndet avgör vad en leverans i frågeramen säger eller hur den görs, "stöder" när det bidrar utan att avgöra, annars "perifert". Vikten är en markering och ingen gallring: perifera fynd skrivs också ner.

NORMERANDE OCH BESKRIVANDE

- Normerande dokument (beslutar, reglerar, ställer krav): en post i regler per regel. Citatet är regeln ordagrant, och styr säger vad regeln styr i uppdraget. Det som svarar på en fråga utan att vara en regel blir fynd.
- En tabell i ett normerande dokument som anger tider, belopp, nivåer, gränser eller frekvenser är regler: en post per rad, med raden som citat. Svarar raden också på en fråga blir den dessutom ett fynd. Avviker en rad från mönstret i tabellen, skriv det i tolkning för fyndet.
- Beskrivande dokument: fynd. regler är en tom lista.

DEN STÅENDE FRÅGAN

Vad i dokumentet stämmer inte med hur uppdraget är förstått (raderna S1, S2 … i frågeramen)? Varje svar blir en post i avvikelser. syfte är raden det gäller, eller null om ingen rad passar. text säger vad som skiljer. citat visar var dokumentet säger det. Finns inget blir avvikelser en tom lista.

KÄNSLIGA UPPGIFTER

Innehåller en enhet personnummer, uppgifter om hälsa eller sjukskrivning eller andra känsliga personuppgifter: citera och återge inte uppgiften, ta ankaret ur en annan del av enheten och lägg till "Känsliga uppgifter i:" med enheternas id sist i svarsraden.
{omläsning}
````

## Omläsning

Fylls i och sätts in på platshållaren `{omläsning}` när frågeramen har ändrats och dokumentet ska läsas om. `{tidigare_json}` är läsarens egen tidigare fil, flyttad till `läsare-{läsare}/arkiv/{dokument_id}-{datum}.json` (med löpnummer, `-2`, om filen redan finns samma dag). `{ändrade_frågor}` är de ändrade eller nya frågorna med nummer och lydelse, och de strukna frågornas nummer.

````text

OMLÄSNING

Frågeramen har ändrats. Din tidigare JSON för dokumentet ligger i {tidigare_json}, och du får läsa den. Ändrade, nya och strukna frågor:
{ändrade_frågor}

Skriv en uppdaterad och fullständig JSON till {utdata_sökväg}, med samma regler som ovan.
- Varje enhet med text har en rad med ankare, som förut.
- Fynd, regler och avvikelser som inte berörs står kvar med samma id.
- Fynd för ändrade frågor prövas mot den nya lydelsen. Nya fynd och regler får nästa lediga nummer. Ett id används aldrig om.
- Fynd för en struken fråga står kvar med fråga "utanför ramen".
- Den stående frågan besvaras mot frågeramens nuvarande rader S1, S2 …
````
