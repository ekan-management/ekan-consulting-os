# Format: källanteckning

En källanteckning per dokument i `inläsning/källor/`, med filnamnet `{dokument_id}-{kort-titel}.md`. `scripts/sammanslagning.py` skriver den i steg 8, Jämförelse och sammanslagning, i SKILL.md genom att slå ihop läsarnas JSON. Huvudsessionen lägger sedan till det skriptet inte ser: datum i dokumentet, talarroller och transkriberingsfel. Skriptet skriver bara om anteckningarna för dokumenten i `--dokument`, så tilläggen i andra anteckningar står kvar. Där läsarna är eniga står en version. Där de skiljer sig står båda, märkta `⚖️ Läsarna skiljer sig:`. Inget tas bort: ett fynd som bara en läsare har kommer med och märks.

## Regler

- Citat återges ordagranna ur läsarnas JSON, med undantaget för personnamn nedan, och märks med enhetens etikett ur manifestet, för transkriberingar också tidsstämpel och talare: `(sida 3)`, `(avsnitt 2, 00:14:05, Talare 2)`.
- Varje fynd visar vikt, röst och säkerhet på en rad före sammanfattningen. Läsarens tolkning står på egen rad som `⚠️ Tolkning:`, aldrig i sammanfattningen.
- Personnamn förs inte in (CLAUDE.md 3.6). I röst, sammanfattning och tolkning står rollen. I ett citat byts bara namnet mot `[namn]`, eller `[namn, roll]` när rollen är känd. Hakparentesen visar ersättningen. Resten av citatet står som i läsarens JSON, och stället stryks aldrig.
- Svaren ordnas efter frågeramens nummer. Frågor som dokumentet inte besvarar listas under Svarar inte på.
- Normerande dokument: reglerna står i `regelregister.md`, och anteckningen hänvisar dit med regelid. Fynd och avvikelser står i anteckningen som för ett beskrivande dokument.
- Ett dokument med status `ersatt` behåller sin anteckning. Överst står `Ersatt ÅÅÅÅ-MM-DD av D07.`
- Dokument med en läsare (bakgrund) har inga ⚖️-markeringar.
- Har den ena läsaren delat upp samma text i fler fynd står de extra fynden med raden `Läsare N delar upp samma text i ett eget fynd.` De är inga skillnader och står inte i jämförelsen.

## Mall

```markdown
# [Kort titel]

Källa: `[fil]` · [dokument_id] · [typ] · [roll] · [datum i dokumentet] · [N enheter, varav N utan text]
Läst av: läsare 1 [och 2] · omgång N, ÅÅÅÅ-MM-DD · Kontroll: [inga fel | N poster kvar i kontroll.md]
Relation: [ersätter D0x | version av | –]

## Läsnyckel och flaggor

- Citat märks (etikett[, tidsstämpel, talare]).
- [Talarroller: tabell med talare, roll och grund. Roller som läsarna läst ut märks ⚠️ Tolkning]
- [Personnamn: att de är ersatta med [namn] i citaten. Känsliga uppgifter: vad som påträffades och att det inte förts in]
- [Transkriberingsfel: citaten är ordagranna, felen ingår]
- [Enheter som är otäckta eller ej särskiljbara enligt kontroll.md]

## Svar

### [Nr] [Frågan i kort form]

**[vikt]** · [röst] · [säkerhet]
[Sammanfattning]
> "[Citat]" ([etikett])

⚠️ Tolkning: [läsarens slutsats]

⚖️ Läsarna skiljer sig: [vad som skiljer]
- Läsare 1: [version] > "[citat]" ([etikett])
- Läsare 2: [version] > "[citat]" ([etikett])

## Svarar inte på

[Frågenummer]

## Utanför ramen men viktigt

## Stämmer inte med hur uppdraget är förstått

- [S-rad]: [vad som skiljer] > "[citat]" ([etikett])

## Regler

[Bara normerande dokument: hänvisning till regelregister.md med regelid]
```

## Exempel

```markdown
# Intervju med ekonomienheten

Källa: `40 Bakgrundsmaterial/intervju-ekonomienheten.docx` · D03 · beskrivande · styrande · 2026-11-27 · 4 enheter, varav 0 utan text
Läst av: läsare 1 och 2 · omgång 1, 2026-12-11 · Kontroll: inga fel
Relation: –

## Läsnyckel och flaggor

- Citat märks (avsnitt N).
- Talare 1 är intervjuaren och Talare 2 ekonomienhetens chef, enligt frågeramen.
- Intervjun nämner två medarbetare vid namn. I citaten står [namn] eller [namn, roll] i stället för namnen. Läsarnas JSON har namnen ordagrant.

## Svar

### A1 Bokningsvägar i dag

**bär en leverans** · ekonomienhetens chef · förstahand
Resor bokas via resebyrån, direkt hos flygbolag och tågoperatör, och för konsulter av konsultföretagen själva.
> "en del bokar via resebyrån, en del går direkt till SJ eller flygbolaget" (avsnitt 2)
> "konsulterna bokar ju genom sina egna bolag" (avsnitt 2)

⚖️ Läsarna skiljer sig: om säkerheten för citatet om konsulterna.
- Läsare 1: förstahand.
- Läsare 2: andrahand.

### A2 Andel utanför resebyrån

**bär en leverans** · ekonomienhetens chef · uppskattning
Ekonomienhetens chef tror att ungefär hälften bokar själva och säger att det saknas en samlad bild.
> "Vi har ingen samlad bild, men jag skulle tro att ungefär hälften bokar själva" (avsnitt 3)

⚖️ Läsarna skiljer sig: om vikten.
- Läsare 1: bär en leverans.
- Läsare 2: stöder.

### A3 Uppföljning i dag

**stöder** · intervjuaren · andrahand
Intervjuaren säger att ingen följer upp resorna. Ekonomienhetens chef svarar inte på påståendet.
> "så det är ingen som följer upp det i dag, alltså" (avsnitt 4)

⚖️ Läsarna skiljer sig: bara läsare 2 har fyndet.
- Läsare 1: inget fynd i avsnitt 4.
- Läsare 2: fyndet ovan.

## Svarar inte på

B1, B2

## Utanför ramen men viktigt

**perifert** · ekonomienhetens chef · förstahand
Reseräkningarna hanteras i lönesystemet, och en lönehandläggare attesterar dem.
> "reseräkningarna går ju i lönesystemet, inte i resebyråns portal" (avsnitt 3)
> "[namn, lönehandläggare] attesterar dem innan de går vidare" (avsnitt 3)

## Stämmer inte med hur uppdraget är förstått

- S3: Konsulternas resor bokas och betalas av konsultföretagen. Förvaltningen ser dem inte förrän fakturan kommer. > "det ser vi först på fakturan från konsultbolaget" (avsnitt 2)
```
