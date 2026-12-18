# Format: syfte.md

`syfte.md` är Claudes läsning av uppdraget, rättad och godkänd av konsulten innan frågeramen skrivs. Frågeramen härleds ur den, läsarna prövar dokumenten mot den genom den stående frågan, och skill 2 granskar output mot den. Därför har varje rad ett fast nummer, ett slag och en källa.

## Regler

- 5–8 rader. En rad är ett påstående.
- Slag: `mål` (vad leveranserna ska göra möjligt och för vem), `beslutat` (vad som redan är avgjort, av vem), `utanför` (vad uppdraget inte omfattar) och `olika` (var källorna säger olika). Varje slag finns med minst en gång, utom `olika` när källorna är eniga.
- Varje rad har en källa: dokument och sida, till exempel projekt-CLAUDE.md, projektdirektivet eller det vunna anbudet. En rättelse från konsulten har källan "konsulten" och datum. En rad utan källa märks `⚠️ EJ KÄLLBELAGT`.
- Sist 2–3 frågor där Claude är osäker på läsningen. De besvaras eller stryks innan konsulten godkänner.
- Överst datum och status: `Utkast` tills konsulten godkänt, sedan `Godkänd av konsulten ÅÅÅÅ-MM-DD`.
- Numren S1, S2 … används aldrig om. En struken rad står kvar överstruken med datum. Ändras syftet sparas den gamla versionen som `syfte-ÅÅÅÅ-MM-DD.md`, med löpnummer (`syfte-ÅÅÅÅ-MM-DD-2.md`) om filen redan finns samma dag.

## Mall

```markdown
# Syfte: [uppdragets namn]

Datum: ÅÅÅÅ-MM-DD · [Utkast | Godkänd av konsulten ÅÅÅÅ-MM-DD]

| Nr | Slag | Uppdraget som Claude läser det | Källa |
|---|---|---|---|
| S1 | mål | … | [dokument], s. N |

## Frågor där Claude är osäker

1. …
```

## Exempel

```markdown
# Syfte: Översyn av resehanteringen

Datum: 2026-12-10 · Godkänd av konsulten 2026-12-11

| Nr | Slag | Uppdraget som Claude läser det | Källa |
|---|---|---|---|
| S1 | mål | Leveranserna ska ge förvaltningsledningen underlag för att besluta om en ny process för bokning och uppföljning av tjänsteresor | Projektdirektiv, s. 2 |
| S2 | mål | Nulägesbilden ska visa hur resor bokas i dag och var bokningen avviker från riktlinjen | Projektdirektiv, s. 3 |
| S3 | mål | Förslaget ska gälla resor för både medarbetare och inhyrda konsulter | Anbud, s. 4 |
| S4 | beslutat | Förvaltningsdirektören har beslutat att resebyrån behålls under avtalsperioden | Startmöte 2026-11-20, anteckningar s. 1 |
| S5 | utanför | Upphandling av en ny resebyrå ingår inte | Projektdirektiv, s. 2 |
| S6 | olika | Projektdirektivet anger slutleverans i mars 2027, anbudet i februari 2027 | Projektdirektiv, s. 4; Anbud, s. 6 |

## Frågor där Claude är osäker

1. Ingår resor som bokas och betalas av inhyrda konsulter själva, eller bara resor som förvaltningen betalar (S3)?
2. Gäller beslutet om resebyrån (S4) också bokning av hotell, eller bara färdbiljetter?
```
