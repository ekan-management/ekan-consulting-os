# Läsarformat

Varje läsare skriver en JSON-fil per dokument: `inläsning/läsare-{n}/{dokument_id}.json`, i UTF-8. `scripts/check.py` kontrollerar täckning och citat mot filen. Samma format står i prompten i `läsaruppdrag.md`. Ändras det ena ändras det andra.

## Schema

```json
{"dokument": "D01", "läsare": 1,
 "enheter": [{"enhet": "D01-s001", "ankare": "ordagrann fras om minst fyra ord", "fynd": ["D01-F1"]}],
 "fynd": [{"id": "D01-F1", "fråga": "A3", "vikt": "bär en leverans",
           "citat": [{"text": "…", "enhet": "D01-s001"}],
           "röst": "enhetens chef", "säkerhet": "uppskattning", "tolkning": null, "sammanfattning": "…"}],
 "regler": [{"id": "D01-R1", "citat": {"text": "…", "enhet": "D01-s002"}, "styr": "…"}],
 "avvikelser": [{"syfte": "S2", "text": "…", "citat": {"text": "…", "enhet": "D01-s004"}}]}
```

| Fält | Innehåll | Krav |
|---|---|---|
| `dokument` | Dokumentets id | Obligatoriskt. Samma som filnamnets id |
| `läsare` | 1 eller 2 | Fylls alltid i. Samma som mappen `läsare-{n}` |
| `enheter` | En rad per enhet med text: `enhet`, `ankare`, `fynd` | Obligatoriskt |
| `enheter[].fynd` | Id för de fynd och regler som har citat i enheten | Tom lista betyder "inget mot frågeramen". Ankaret krävs ändå |
| `fynd` | Svar på frågeramens frågor | Lista, får vara tom |
| `fynd[].id` | `D01-F1`, `D01-F2` … | Används aldrig om |
| `fynd[].fråga` | Frågans nummer, till exempel `A3`, eller `utanför ramen` | En fråga per fynd |
| `fynd[].vikt` | `bär en leverans`, `stöder` eller `perifert` | Exakt ett av värdena |
| `fynd[].citat` | Lista med `{"text", "enhet"}`, valfritt `tidsstämpel` | Minst ett citat |
| `fynd[].röst` | Vem som säger det, som roll. `⚠️ Tolkning` efter en roll som är utläst ur samtalet | Aldrig personnamn |
| `fynd[].säkerhet` | `förstahand`, `andrahand` eller `uppskattning` | Den svagaste som passar |
| `fynd[].tolkning` | `null` eller läsarens slutsats som källan inte drar | Visas som ⚠️ Tolkning |
| `fynd[].sammanfattning` | Vad källan säger, med källans styrka | Aldrig skärpt |
| `regler` | En post per regel i ett normerande dokument | Lista, får vara tom. Tom för beskrivande dokument |
| `regler[].id` | `D01-R1`, `D01-R2` … | Används aldrig om |
| `regler[].citat` | Ett objekt `{"text", "enhet"}`: regeln ordagrant | Obligatoriskt |
| `regler[].styr` | Vad regeln styr i uppdraget | |
| `avvikelser` | Svar på den stående frågan | Lista, får vara tom |
| `avvikelser[].syfte` | Raden i uppdraget som det är förstått, till exempel `S2`, eller `null` | |
| `avvikelser[].text` | Vad som skiljer | |
| `avvikelser[].citat` | Ett objekt `{"text", "enhet"}` | Obligatoriskt |

## Vad check.py prövar

- Varje enhet med text har en rad med ett ankare på minst fyra ord som finns i just den enheten och i ingen annan enhet i dokumentet. En enhet med färre än fyra ord ankras med hela sin text. Ett ankare som också finns i en annan enhet underkänns.
- `md/{dokument_id}.md` är den fil som `manifest.py` skrev: samma sha256 och samma enhets-id som i `manifest.json`. Har filen ändrats stoppar kontrollen med exitkod 2.
- En enhet vars hela text också finns i en annan enhet (identiska sidor, en avdelare som också står i innehållsförteckningen) går inte att skilja ut. Ankaret godtas, och enheten listas som ej särskiljbar.
- Varje citat finns i den angivna enheten. Blanksteg, radbrytningar, avstavning vid radslut och teckenkodning av å, ä, ö spelar ingen roll. Ett citat som finns i en annan enhet eller går över en enhetsgräns är en varning. Ett citat som inte finns alls, och en post utan citat, är fel.
- Filen är giltig JSON med formen ovan. En trasig fil listas och kontrollen fortsätter med nästa.
- Enheter utan text kan inte kontrolleras och listas som otäckta, aldrig som lästa.

Vikt, säkerhet, röst och de andra fälten prövar skriptet inte. De jämförs mellan läsarna i steg 8, Jämförelse och sammanslagning, i SKILL.md.

## Exempel

Dokumentet D01 är en normerande riktlinje på tre sidor, läst som bakgrund. Så här ser `md/D01.md` ut:

```
<!-- enhet: D01-s001 | sida 1 -->
Riktlinje för resor i tjänsten
Exempelförvaltningen, beslutad av förvaltningsdirektören 2026-03-01
Riktlinjen gäller alla medarbetare som reser i tjänsten.
Sida 1 av 3

<!-- enhet: D01-s002 | sida 2 -->
3. Bokning
Resor bokas alltid via förvaltningens resebyrå.
Tåg ska väljas före flyg när restiden är under fem timmar.
Undantag beslutas av närmaste chef.
Sida 2 av 3

<!-- enhet: D01-s003 | sida 3 -->
4. Uppföljning
Enligt ekonomienheten bokas ungefär hälften av resorna
i dag utanför resebyrån.
Riktlinjen ska följas upp årligen av ekonomienheten.
Sida 3 av 3
```

Läsare 1 skriver `läsare-1/D01.json`:

```json
{
  "dokument": "D01",
  "läsare": 1,
  "enheter": [
    {"enhet": "D01-s001", "ankare": "Riktlinjen gäller alla medarbetare som reser i tjänsten", "fynd": ["D01-F1"]},
    {"enhet": "D01-s002", "ankare": "Undantag beslutas av närmaste chef", "fynd": ["D01-R1", "D01-R2"]},
    {"enhet": "D01-s003", "ankare": "Riktlinjen ska följas upp årligen", "fynd": ["D01-F2", "D01-R3"]}
  ],
  "fynd": [
    {
      "id": "D01-F1",
      "fråga": "B1",
      "vikt": "stöder",
      "citat": [{"text": "Exempelförvaltningen, beslutad av förvaltningsdirektören 2026-03-01", "enhet": "D01-s001"}],
      "röst": "riktlinjen",
      "säkerhet": "förstahand",
      "tolkning": null,
      "sammanfattning": "Förvaltningsdirektören beslutade riktlinjen den 1 mars 2026."
    },
    {
      "id": "D01-F2",
      "fråga": "A2",
      "vikt": "bär en leverans",
      "citat": [{"text": "Enligt ekonomienheten bokas ungefär hälften av resorna i dag utanför resebyrån.", "enhet": "D01-s003"}],
      "röst": "ekonomienheten, återgiven i riktlinjen",
      "säkerhet": "uppskattning",
      "tolkning": "Regeln om bokning via resebyrån (D01-R1) följs i ungefär hälften av resorna.",
      "sammanfattning": "Ekonomienheten uppskattar att ungefär hälften av resorna bokas utanför resebyrån."
    }
  ],
  "regler": [
    {"id": "D01-R1", "citat": {"text": "Resor bokas alltid via förvaltningens resebyrå.", "enhet": "D01-s002"}, "styr": "Vilka bokningsvägar kartläggningen räknar som tillåtna"},
    {"id": "D01-R2", "citat": {"text": "Tåg ska väljas före flyg när restiden är under fem timmar.", "enhet": "D01-s002"}, "styr": "Vilka resor som räknas som avvikelser i analysen av färdsätt"},
    {"id": "D01-R3", "citat": {"text": "Riktlinjen ska följas upp årligen av ekonomienheten.", "enhet": "D01-s003"}, "styr": "Vem som äger uppföljningen i förslaget"}
  ],
  "avvikelser": [
    {
      "syfte": "S3",
      "text": "Uppdraget utgår från att riktlinjen gäller inhyrda konsulter. Riktlinjen nämner bara medarbetare.",
      "citat": {"text": "Riktlinjen gäller alla medarbetare som reser i tjänsten.", "enhet": "D01-s001"}
    }
  ]
}
```

Att lägga märke till i exemplet:

- Ankarna är meningar ur brödtexten. Titeln hade dugt här eftersom den bara står på sida 1, men i många dokument upprepas den som sidhuvud och underkänns då. Sidfoten "Sida 1 av 3" tas inte som ankare: den visar inte att sidans text är läst.
- F2 är både andrahand och uppskattning. Den svagaste gäller: `uppskattning`. Sammanfattningen behåller "uppskattar" och "ungefär", och slutsatsen om regelefterlevnad står i `tolkning`.
- Citatet i F2 går över en radbrytning i md-filen. Det spelar ingen roll för kontrollen.
- Regler och fynd står båda i `enheter[].fynd` för den enhet där deras citat finns.
