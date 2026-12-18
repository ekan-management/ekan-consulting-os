# Design: underlagsinlasning

Skälen bakom skillens flöde. Hur skillen körs står i `SKILL.md`, formaten i `references/`.

## Syfte

När ett uppdrag tar emot mycket underlag vid uppstart (rutiner, styrdokument, intervjuer, utredningar, förfrågningsunderlag och anbud) läser Claude annars för slappt, för uppbrutet och utan förankring i uppdragets syfte:

- Claude väljer filer på namnet, läser långa filer i bitar och kan gå vidare efter första delen utan att det syns.
- Läsningen saknar en fråga att besvara, så sammanfattningen blir det som syntes, inte det som betyder något för uppdraget.
- Varje fil sammanfattas för sig. Ingen jämför kraven i ett dokument med löften eller regler i ett annat.

Det konsulten saknar är säkerhet. När både input och output är stora kan konsulten inte stå för att läsningen stämmer utan att läsa allt själv. Skillen ger belägg för att läsningen är fullständig och korrekt och pekar ut de få ställen där konsulten själv behöver kontrollera.

Grundsyn: i administration finns ingen verifierare motsvarande tester i kod, så extra tokens blir lätt mer text. Skillen lägger tokens på läsning och kontroll, aldrig på mer output. Där en mekanisk kontroll är möjlig (täckning, citat) gör ett skript den, inte modellen.

Skillen formaliserar arbetssätt som prövats för hand i Ekan-uppdrag: en frågeram ur leveranserna, källanteckningar med ordagranna citat och talarroller, ett regelregister för normerande underlag och oberoende granskare med samma frågor.

## Mål

1. Varje sida i underlaget är läst, och ett skript kan visa det.
2. Varje påstående i anteckningarna har ett ordagrant citat med sida, och ett skript kan visa att citatet finns i källan.
3. De dokument som styr uppdraget läses av två oberoende läsare. Där de är oeniga eller bara en hittat något ser konsulten det.
4. Normerande underlag blir ett regelregister som senare arbete hänvisar till och som får en status per regel vid leverans.
5. Konsulten får en kort stickprovslista: de 5–10 punkter som väger tyngst för syftet men är minst säkra. Läser konsulten jämförelsen och stickprovet ska hen kunna stå för läsningen utan att ha läst allt.

## Icke-mål

- Ingen kravmatris och inget anbud. Det gör `ekan-kravmatris` och `ekan-anbudsskapare`.
- Ingen slutsats eller rekommendation till kund. Skillen bygger analyslagret, inte kundleveransen.
- Ingen granskning av Claudes egen output mot syftet. `syfte.md` är skrivet så att en sådan granskning kan använda det som ankare.

## Anti-mål

Skillen har misslyckats även om den tekniskt fungerar om:

- Den filtrerar bort något innan konsulten sett det. Ingen domare rangordnar bort innehåll. Vikt syns som markering, inte som borttagning.
- Utdata blir så långa att konsulten måste läsa allt för att lita på dem.
- Den skärper källan: uppskattningar återges som fakta, en röst blir enhetens röst, andrahandsuppgifter blir förstahand.
- Den detaljstyr läsarna så att resultatet blir sämre. Läsarna får frågor, returformat och återgivningsregler, inte instruktioner om hur de ska läsa.

## Begränsningar

- **Datahantering (CLAUDE.md 3.6).** Läsningen är behandlingen. Ingen agent läser underlaget förrän konsulten bekräftat att det är granskat för hög säkerhetsnivå och känsliga personuppgifter. Skillen läser aldrig under `Ekan AB` (synkad Teamsyta).
- **Källförankring (3.1) och ordagrann återgivning (3.2).** Citat är ordagranna, även med fel i en transkribering.
- **Modellval (3.7).** Läsning med bedömning och jämförelse görs av huvudmodellen. Konvertering och skript kräver ingen modell.
- **Svenska tecken (2.1).** Allt innehåll skrivs med å, ä, ö.

## Upplägg: två oberoende läsare

| | En läsare med kontroller | **Två läsare och jämförelse (valt)** | Läsare, domare, hierarkisk sammanfattning |
|---|---|---|---|
| Fångar | Fel återgivning, luckor i täckning | Detsamma plus fel vikt och missade saker | Det domaren tycker är viktigt |
| Kostnad | Lägst | 2–3 gånger en läsare på dokument som får två läsare | Högst |
| Varför inte | Ger inga belägg för vikten | | Domaren döljer det konsulten vill kontrollera, och sammanfattningar i flera led tappar ordalydelsen |

En läsare finns kvar som lätt läge för små underlag: samma flöde utan andra läsaren.

## Flödet i korthet

1. **Datagrind.** Skillen listar filerna och frågar om de är granskade. Ingen subagent startas före bekräftelsen.
2. **Syfte.** Claude spelar tillbaka hur den läser uppdraget i 5–8 rader med källa per rad, och konsulten rättar. En lista med frågor döljer tolkningen bakom dem, och läser Claude syftet fel blir all läsning fel.
3. **Frågeram.** Frågorna härleds ur syftet, grupperas per leverans och har en läsordning med beslutsramen först, så att inget föreslås som redan är avgjort. En stående fråga går till alla läsare: vad i dokumentet stämmer inte med hur uppdraget är förstått? Den fångar syftets blinda fläck, också fel i frågeramen själv.
4. **Konvertering och manifest.** Varje fil blir md med sidmarkering och delas i läsenheter med id. Manifestet är det täckningen mäts mot.
5. **Läsning.** Läsarna är subagenter. Läsare 2 ser aldrig läsare 1:s utdata. Varje enhet får en rad med ett ordagrant ankare, också när raden är "inget mot frågeramen". Ankaret är det billigaste beviset på läsning som ett skript kan pröva.
6. **Kontroll.** Ett skript prövar täckning och citat. Fel går tillbaka till läsaren en gång.
7. **Jämförelse och sammanslagning.** Ett skript matchar läsarna på täckning, eftersom de delar upp samma text olika fint. En jämförelse ett mot ett gav hundratals skenbara skillnader i provkörningen. Huvudsessionen prövar bara det skriptet inte kan avgöra: om två olika tal betyder att läsarna säger olika saker.
8. **Korsläsning.** Matris, motsägelser och luckor mellan källorna. Görs om över alla dokument i varje omgång, eftersom en ny källa kan motsäga en gammal.
9. **Stickprov.** Punkter som väger tungt men är osäkra, med en ja- eller nej-fråga per punkt. Det som bara konsulten vet (vilket system som används, om ett besked var preliminärt) ställs som en fråga till konsulten.

## Lärdomar från provkörningen

Skillen provkördes i två omgångar på ett avslutat uppdrag med offentliga kommunala dokument och ett känt facit.

- Alla citat och tolkningar av texten höll. Svagheten låg i slutsatser om praktiken som dokumenten inte visar. Stickprovet ställer därför sådant som frågor till konsulten.
- Läsarna invände med rätta mot frågeramens beskrivning av ett dokument. Skälet i dokumenttabellen bygger därför bara på filnamnet och första enheten.
- Ett protokoll från ett informerande möte bär besked, inte beslut. Läsaruppdraget säger att det ett protokoll återger är andrahand.

## Omgångar

Underlag kommer i omgångar. Bara nya och ändrade filer läses. En ändrad fil blir ett nytt dokument, och den gamla versionen märks som ersatt. En ändrad frågeram sparas med datum, och konsulten väljer vilka dokument som läses om. Korsläsning och stickprov görs om över alla dokument.

## Senare steg

**Omläsning mot en hypotes.** Det som ändrar ett förslag finns ofta redan i underlaget men väger lätt mot frågeramens nulägesfrågor. En senare version kan läsa de färdiga källanteckningarna mot en formulerad hypotes: vad talar emot, vad talar för.

**Status i regelregistret vid leverans** kan bli en kontroll i en granskning av output mot syftet.
