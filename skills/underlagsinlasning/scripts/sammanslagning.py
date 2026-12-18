"""Steg 8, mekanisk del: slår ihop läsarnas JSON till jämförelse.md, källanteckningar och regelregister.md.

Användning:
    python sammanslagning.py INLÄSNING [--namn NAMN.json] [--dokument D05 D06]

Läsarna delar upp samma text olika fint. Därför matchas på täckning: ett fynd eller
en regel räknas som sedd av båda när den andra läsaren citerar samma text, i ett fynd
eller i en regel. Två citat är samma text när det ena innehåller det andra eller när
de delar minst 60 procent av orden.

- Fynd med samma fråga och samma text paras. Olika vikt ger grupp 2 och olika säkerhet
  grupp 4 i jämförelsen. Olika tal i sammanfattningarna ger dessutom en kandidat i grupp 1,
  som huvudsessionen prövar: skriptet kan inte avgöra om läsarna säger olika saker.
- Samma text under olika frågor ger grupp 4.
- Fynd som ingen text hos den andra läsaren täcker står i grupp 3, ett per rad.
  Regler som bara en läsare har samlas på en rad per dokument och läsare.

--namn pekar på en JSON-fil med personnamn och ersättning, till exempel
{"Anna Berg": "[namn, enhetschef]", "Anna": "[namn, enhetschef]", "_inte_namn": ["Visma"]}.
Namnen byts i allt skriptet skriver. Läsarnas JSON ändras inte. Skriptet listar ord med stor
bokstav mitt i en mening som varken är ett namn eller står under _inte_namn, så att ett
förnamn som saknas syns innan konsulten läser filerna.

Kandidaterna i grupp 1 får en nyckel (K-1a2b3c4d). Huvudsessionen skriver sin bedömning i
prövade-kandidater.json i inläsningsmappen: {"K-1a2b3c4d": "ingen oenighet"} eller
"oenighet". Prövade kandidater kommer inte tillbaka i nästa omgång: "ingen oenighet" stryks
ur grupp 1, "oenighet" står kvar utan märkning och stryks ur grupp 2 eller 4.

--dokument begränsar vilka källanteckningar som skrivs om, så att det huvudsessionen
lagt till i andra anteckningar står kvar. Jämförelsen och regelregistret skrivs alltid
om för alla dokument. Statuskolumnen i regelregistret behålls.

Exitkod 0: filerna är skrivna. 2: sammanslagningen kunde inte göras (manifest, frågeram
eller läsarfil saknas eller är trasig, Teamsyta). Inga filer skrivs då.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import manifest

LIKHET = 0.6
VIKTER = ("bär en leverans", "stöder", "perifert")
RUBRIKER = {
    1: "Oenighet i sak",
    2: "Olika vikt",
    3: "Bara en läsare",
    4: "Olika säkerhet eller fråga",
}
KANDIDAT = "⚠️ Kandidat, pröva."
PRÖVADE = "prövade-kandidater.json"
INTE_NAMN = "_inte_namn"


class Stopp(Exception):
    """Sammanslagningen kan inte göras. Meddelandet visas för användaren."""


# ---------------------------------------------------------------- jämförelse av text


def normalisera(text: str) -> str:
    """Gemener, avstavning vid radslut fogad, skiljetecken bort, ett blanksteg mellan orden."""
    t = re.sub(r"-[ \t]*\r?\n\s*", "", text.lower())
    t = re.sub(r"[^\w ]", " ", t)
    return " ".join(t.split())


def lika(a: str, b: str) -> bool:
    a, b = normalisera(a), normalisera(b)
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    ma, mb = set(a.split()), set(b.split())
    return len(ma & mb) / len(ma | mb) >= LIKHET


def citatlista(post: dict) -> list[dict]:
    c = post["citat"]
    return c if isinstance(c, list) else [c]


def överlapp(p1: dict, p2: dict) -> bool:
    return any(lika(a["text"], b["text"]) for a in citatlista(p1) for b in citatlista(p2))


def täckt(post: dict, andra: list[dict]) -> bool:
    return any(överlapp(post, x) for x in andra)


def tal(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[,.]\d+)?", text.replace(" ", "")))


def para(l1: list, l2: list, villkor) -> tuple[list, list, list]:
    """Girig parning i läsarnas ordning. Ger (par, bara i l1, bara i l2)."""
    par, kvar = [], list(l2)
    bara1 = []
    for a in l1:
        träff = next((b for b in kvar if villkor(a, b)), None)
        if träff is None:
            bara1.append(a)
        else:
            par.append((a, träff))
            kvar.remove(träff)
    return par, bara1, kvar


# ---------------------------------------------------------------- inläsning


def läs_json(sökväg: Path):
    try:
        return json.loads(sökväg.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Stopp(f"{sökväg} saknas.") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as fel:
        raise Stopp(f"{sökväg} kunde inte läsas ({fel}).") from None


def läs_frågor(text: str) -> dict[str, str]:
    """Frågorna ur frågeramens tabeller med rubriken | Nr | Fråga |, i ramens ordning."""
    frågor: dict[str, str] = {}
    i_tabell = False
    for rad in text.splitlines():
        if rad.startswith("| Nr | Fråga"):
            i_tabell = True
            continue
        if not rad.startswith("|"):
            i_tabell = False
            continue
        if i_tabell:
            celler = [c.strip() for c in rad.strip().strip("|").split("|")]
            if len(celler) >= 2 and re.fullmatch(r"[A-ZÅÄÖ]\d+", celler[0]):
                frågor[celler[0]] = celler[1]
    return frågor


def läs_namn(sökväg: Path | None) -> tuple[list[tuple[str, str]], set[str]]:
    """Namn och ersättning, längsta först, och de ord som prövats och inte är namn (nyckeln _inte_namn)."""
    if sökväg is None:
        return [], set()
    data = läs_json(sökväg)
    fel = f'{sökväg} ska vara ett JSON-objekt med namn och ersättning, till exempel {{"Anna Berg": "[namn, enhetschef]", "_inte_namn": ["Visma"]}}.'
    if not isinstance(data, dict):
        raise Stopp(fel)
    inte_namn = data.pop(INTE_NAMN, [])
    if not isinstance(inte_namn, list) or not all(isinstance(x, str) for x in inte_namn):
        raise Stopp(fel)
    if not all(isinstance(k, str) and isinstance(v, str) and k.strip() for k, v in data.items()):
        raise Stopp(fel)
    return sorted(data.items(), key=lambda p: -len(p[0])), set(inte_namn)


def läs_kontrollfel(inl: Path) -> Counter | None:
    """Antal rader per dokument-id i kontroll.md:s felavsnitt. None när filen saknas."""
    sökväg = inl / "kontroll.md"
    if not sökväg.exists():
        return None
    antal: Counter = Counter()
    i_fel = False
    for rad in sökväg.read_text(encoding="utf-8").splitlines():
        if rad.startswith("## "):
            i_fel = rad.rstrip().endswith("(fel)")
            continue
        if i_fel:
            for did in set(re.findall(r"\bD\d+\b", rad)):
                antal[did] += 1
    return antal


def läs_status(sökväg: Path) -> dict[str, str]:
    """Statuskolumnen i ett befintligt regelregister, per regel-id."""
    if not sökväg.exists():
        return {}
    status = {}
    for rad in sökväg.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| (D\d+-R\d+) \|", rad)
        if m:
            sista = rad.rstrip().rstrip("|").rsplit(" | ", 1)[-1].strip()
            if sista.endswith("|"):
                sista = ""
            status[m.group(1)] = sista
    return status


# ---------------------------------------------------------------- utskrift


@dataclass
class Skrivare:
    namn: list[tuple[str, str]]
    etikett: dict[str, str]
    bytta: set[str] = field(default_factory=set)

    def avid(self, text) -> str:
        t = str(text)
        for namn, ersättning in self.namn:
            if namn in t:
                t = t.replace(namn, ersättning)
                self.bytta.add(namn)
        return t

    def rad(self, text) -> str:
        return " ".join(self.avid(text).split())

    def cell(self, text) -> str:
        return self.rad(text).replace("|", "\\|")

    def citat(self, c: dict) -> str:
        delar = [self.etikett.get(c["enhet"], c["enhet"])]
        if c.get("tidsstämpel"):
            delar.append(c["tidsstämpel"])
        return f'"{self.rad(c["text"])}" ({", ".join(delar)})'


def slug(fil: str) -> str:
    s = Path(fil).stem.lower()
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"[^\w]+", "-", s).strip("-")
    return s[:50].rstrip("-")


# ---------------------------------------------------------------- sammanslagning


@dataclass
class Resultat:
    jämförelse: dict[int, list[tuple]] = field(default_factory=lambda: {1: [], 2: [], 3: [], 4: []})
    jämförda: list[str] = field(default_factory=list)
    en_läsare: list[str] = field(default_factory=list)
    regelavsnitt: list[str] = field(default_factory=list)
    antal_regler: int = 0
    normerande: int = 0
    källanteckningar: dict[Path, str] = field(default_factory=dict)
    ersatta: list[Path] = field(default_factory=list)
    prövade_bort: int = 0
    möjliga_namn: dict[str, set[str]] = field(default_factory=dict)


def kandidatnyckel(did: str, a: dict, b: dict) -> str:
    """Stabil nyckel för en kandidat i grupp 1: dokument, fråga och båda läsarnas första citat."""
    underlag = "|".join([did, a["fråga"], normalisera(citatlista(a)[0]["text"]), normalisera(citatlista(b)[0]["text"])])
    return "K-" + hashlib.sha1(underlag.encode("utf-8")).hexdigest()[:8]


def läs_prövade(inl: Path) -> dict[str, str]:
    """Huvudsessionens bedömningar av kandidater: {"K-1a2b3c4d": "ingen oenighet" | "oenighet"}."""
    sökväg = inl / PRÖVADE
    if not sökväg.exists():
        return {}
    data = läs_json(sökväg)
    if not isinstance(data, dict) or not all(v in ("ingen oenighet", "oenighet") for v in data.values()):
        raise Stopp(f'{sökväg} ska vara ett JSON-objekt med kandidatnyckel och "ingen oenighet" eller "oenighet".')
    return data


ORD_MITT_I_MENING = re.compile(r"(?<=[a-zåäöé,] )([A-ZÅÄÖ][a-zåäöé]{2,})\b")


def samla_möjliga_namn(läsarfil: dict, did: str, kända: set[str], ut: dict[str, set[str]]) -> None:
    """Ord med stor bokstav mitt i en mening i läsarens citat, som inte redan är prövade i namn.json."""
    texter = [c["text"] for f in läsarfil["fynd"] for c in citatlista(f)]
    texter += [x["citat"]["text"] for x in läsarfil["regler"]] + [x["citat"]["text"] for x in läsarfil["avvikelser"]]
    for t in texter:
        for ord_ in ORD_MITT_I_MENING.findall(t):
            if ord_ not in kända:
                ut.setdefault(ord_, set()).add(did)


def _fråga_nyckel(frågor: dict[str, str]):
    ordning = {q: i for i, q in enumerate(frågor)}

    def nyckel(fråga: str):
        return (fråga == "utanför ramen", ordning.get(fråga, len(ordning)), fråga)

    return nyckel


def slå_ihop(inl: Path, namn: list[tuple[str, str]], dokument: set[str] | None = None,
             inte_namn: set[str] | None = None) -> Resultat:
    manifest._kontrollera_teamsyta(inl)
    m = läs_json(inl / "manifest.json")
    alla = m["dokument"]
    sökväg_ram = inl / "frågeram.md"
    if not sökväg_ram.exists():
        raise Stopp(f"{sökväg_ram} saknas.")
    frågor = läs_frågor(sökväg_ram.read_text(encoding="utf-8"))
    nyckel = _fråga_nyckel(frågor)
    kontrollfel = läs_kontrollfel(inl)
    prövade = läs_prövade(inl)
    kända_ord = set(inte_namn or ()) | {o for n, _ in namn for o in n.split()}
    etikett = {e["id"]: e["etikett"] for d in alla for e in d["enheter"]}
    s = Skrivare(namn, etikett)
    r = Resultat()

    aktiva = [d for d in alla if d["status"] == "aktiv"]
    if dokument:
        okända = sorted(dokument - {d["id"] for d in aktiva})
        if okända:
            raise Stopp(f"Inget aktivt dokument med id {', '.join(okända)} i manifestet.")
    ny_version = {d["fil"]: d for d in aktiva}
    ersatta = [d for d in alla if d["status"] == "ersatt"]

    def läsare(n: int, did: str, krävs: bool):
        p = inl / f"läsare-{n}" / f"{did}.json"
        if not p.exists() and not krävs:
            return None
        return läs_json(p)

    for d in [x for x in alla if x["status"] in ("aktiv", "ersatt")]:
        did = d["id"]
        aktiv = d["status"] == "aktiv"
        r1 = läsare(1, did, krävs=aktiv)
        if r1 is None:
            continue
        r2 = läsare(2, did, krävs=aktiv and d.get("roll") == "styrande")
        två = r2 is not None
        if aktiv:
            (r.jämförda if två else r.en_läsare).append(did)
            for läsarfil in (r1, r2) if två else (r1,):
                samla_möjliga_namn(läsarfil, did, kända_ord, r.möjliga_namn)
        f1, f2 = r1["fynd"], (r2["fynd"] if två else [])
        g1, g2 = r1["regler"], (r2["regler"] if två else [])
        a1, a2 = r1["avvikelser"], (r2["avvikelser"] if två else [])
        regelposter1 = [{"citat": x["citat"]} for x in g1]
        regelposter2 = [{"citat": x["citat"]} for x in g2]
        jämf = r.jämförelse if aktiv else {1: [], 2: [], 3: [], 4: []}

        # Fynd: samma fråga och samma text, sedan samma text under annan fråga.
        fpar, fb1, fb2 = para(f1, f2, lambda a, b: a["fråga"] == b["fråga"] and överlapp(a, b))
        olika_fråga = []
        for a in list(fb1):
            b = next((x for x in fb2 if överlapp(a, x)), None)
            if b is not None:
                olika_fråga.append((a, b))
                fb1.remove(a)
                fb2.remove(b)
        täckta1 = [a for a in fb1 if två and täckt(a, f2 + regelposter2)]
        täckta2 = [b for b in fb2 if täckt(b, f1 + regelposter1)]
        egna1 = [a for a in fb1 if a not in täckta1]
        egna2 = [b for b in fb2 if b not in täckta2]

        def ref(f: dict) -> str:
            return s.cell(s.citat(citatlista(f)[0]))

        for a, b in fpar:
            följd = f"Källanteckning {did}, {a['fråga']}"
            annars = None
            if a["vikt"] != b["vikt"]:
                annars = (2, f"{a['vikt']}: {ref(a)}", f"{b['vikt']}: {ref(b)}")
            elif a["säkerhet"] != b["säkerhet"]:
                annars = (4, f"{s.cell(a['röst'])}, {a['säkerhet']}: {ref(a)}", f"{s.cell(b['röst'])}, {b['säkerhet']}: {ref(b)}")
            if tal(a["sammanfattning"]) != tal(b["sammanfattning"]):
                k = kandidatnyckel(did, a, b)
                bedömning = prövade.get(k)
                rad1 = (did, a["fråga"], f"{s.cell(a['sammanfattning'])} {ref(a)}", f"{s.cell(b['sammanfattning'])} {ref(b)}")
                if bedömning == "oenighet":
                    jämf[1].append(rad1 + (f"{följd} (prövad, {k})",))
                    continue  # ett fynd står i den första grupp som passar
                if bedömning == "ingen oenighet":
                    if aktiv:
                        r.prövade_bort += 1
                else:
                    hänvisning = f"Står också i grupp {annars[0]}." if annars else "Ingen annan skillnad."
                    jämf[1].append(rad1 + (f"{KANDIDAT} {k}. {hänvisning} {följd}",))
            if annars:
                jämf[annars[0]].append((did, a["fråga"], annars[1], annars[2], följd))
        for a, b in olika_fråga:
            jämf[4].append((did, f"{a['fråga']} / {b['fråga']}",
                            f"Fråga {a['fråga']}: {s.cell(a['sammanfattning'])} {ref(a)}",
                            f"Fråga {b['fråga']}: {s.cell(b['sammanfattning'])} {ref(b)}",
                            f"Källanteckning {did}, {a['fråga']} och {b['fråga']}"))
        if två:
            for a in egna1:
                jämf[3].append((did, a["fråga"], f"{s.cell(a['sammanfattning'])} {ref(a)}",
                                f"Inget fynd i {etikett[citatlista(a)[0]['enhet']]}", f"Källanteckning {did}, {a['fråga']}"))
            for b in egna2:
                jämf[3].append((did, b["fråga"], f"Inget fynd i {etikett[citatlista(b)[0]['enhet']]}",
                                f"{s.cell(b['sammanfattning'])} {ref(b)}", f"Källanteckning {did}, {b['fråga']}"))

        # Avvikelser
        apar, ab1, ab2 = para(a1, a2, överlapp)
        if två:
            ab1 = [a for a in ab1 if not täckt(a, a2 + f2 + regelposter2)]
            ab2 = [b for b in ab2 if not täckt(b, a1 + f1 + regelposter1)]
            for a in ab1:
                jämf[3].append((did, f"avvikelse {a.get('syfte') or '–'}", f"{s.cell(a['text'])} {s.cell(s.citat(a['citat']))}",
                                "Ingen avvikelse på samma ställe", f"Källanteckning {did}, Stämmer inte"))
            for b in ab2:
                jämf[3].append((did, f"avvikelse {b.get('syfte') or '–'}", "Ingen avvikelse på samma ställe",
                                f"{s.cell(b['text'])} {s.cell(s.citat(b['citat']))}", f"Källanteckning {did}, Stämmer inte"))

        # Regler
        regel_id: list[str] = []
        if d.get("typ") == "normerande":
            r.normerande += 1
            def samma_regel(a, b):
                return lika(a["citat"]["text"], b["citat"]["text"])
            rpar, rb1, rb2 = para(g1, g2, samma_regel)
            rb2 = [b for b in rb2 if not any(samma_regel(b, a) for a in g1)]
            rb1_egna = [a for a in rb1 if not any(samma_regel(a, b) for b in g2)]
            högsta = max((int(x["id"].rsplit("-R", 1)[1]) for x in g1), default=0)
            nytt_id = {}
            for b in rb2:
                högsta += 1
                nytt_id[id(b)] = f"{did}-R{högsta}"
            rader = [(x["id"], x) for x in g1] + [(nytt_id[id(b)], b) for b in rb2]
            regel_id = [i for i, _ in rader]
            r.antal_regler += len(rader)
            skillnader = []
            for a, b in rpar:
                if normalisera(a["citat"]["text"]) != normalisera(b["citat"]["text"]):
                    skillnader.append(f"⚖️ Läsarna skiljer sig: om avgränsningen av {a['id']}.\n"
                                      f"- Läsare 1: {s.citat(a['citat'])}\n- Läsare 2: {s.citat(b['citat'])}")
            bara = {1: [], 2: []}
            if två:
                for a in rb1_egna:
                    skillnader.append(f"⚖️ Läsarna skiljer sig: bara läsare 1 har {a['id']}.")
                    if not täckt({"citat": a["citat"]}, f2):
                        bara[1].append(a["id"])
                for b in rb2:
                    skillnader.append(f"⚖️ Läsarna skiljer sig: bara läsare 2 har {nytt_id[id(b)]} (läsare 2:s {b['id']}).")
                    if not täckt({"citat": b["citat"]}, f1):
                        bara[2].append(nytt_id[id(b)])
            for n in (1, 2):
                if bara[n]:
                    lista = ", ".join(bara[n])
                    jämf[3].append((did, f"{len(bara[n])} regler", lista if n == 1 else "–", lista if n == 2 else "–",
                                    f"Regelregistret, ⚖️ under {did}"))
            rubrik = f"## {did} {Path(d['fil']).stem} (`{d['fil']}`)"
            if not aktiv:
                nyare = ny_version.get(d["fil"])
                rubrik += f"\n\nErsatt {nyare['datum']} av {nyare['id']}." if nyare else "\n\nErsatt."
            avsnitt = [rubrik, "", "| Id | Regel (ordagrant) | Källa och sida | Vad den styr | Status |", "|---|---|---|---|---|"]
            avsnitt += [f"| {i} | {s.cell(x['citat']['text'])} | {did}, {etikett[x['citat']['enhet']]} | {s.cell(x['styr'])} | {{status:{i}}} |"
                        for i, x in rader]
            avsnitt.append("")
            avsnitt += [x + "\n" for x in skillnader]
            r.regelavsnitt.append("\n".join(avsnitt))

        if not aktiv:
            ny = ny_version.get(d["fil"])
            befintlig = sorted((inl / "källor").glob(f"{did}-*.md")) if (inl / "källor").exists() else []
            for p in befintlig:
                text = p.read_text(encoding="utf-8")
                if "\nErsatt " not in text and ny is not None:
                    rader_ = text.split("\n", 1)
                    r.källanteckningar[p] = f"{rader_[0]}\n\nErsatt {ny['datum']} av {ny['id']}.\n" + (rader_[1] if len(rader_) > 1 else "")
            continue
        if dokument and did not in dokument:
            continue

        # Källanteckning
        före = set(s.bytta)
        s.bytta = set()
        utan = sum(1 for e in d["enheter"] if not e["har_text"])
        if kontrollfel is None:
            kontroll = "kontroll.md saknas"
        elif kontrollfel[did]:
            kontroll = f"{kontrollfel[did]} poster kvar i kontroll.md"
        else:
            kontroll = "inga fel"
        föregångare = [x["id"] for x in ersatta if x["fil"] == d["fil"]]
        ut = [f"# {Path(d['fil']).stem}", "",
              f"Källa: `{d['fil']}` · {did} · {d.get('typ') or '–'} · {d.get('roll') or '–'} · {len(d['enheter'])} enheter, varav {utan} utan text",
              f"Läst av: läsare 1{' och 2' if två else ''} · omgång {d['omgång']}, {d['datum']} · Kontroll: {kontroll}",
              f"Relation: {'ersätter ' + ', '.join(föregångare) if föregångare else '–'}", "",
              "## Läsnyckel och flaggor", "",
              f"- Citat märks ({d['enheter'][0]['etikett'].split()[0]} N)." if d["enheter"] else "- Citat märks med etikett."]
        namnrad_index = len(ut)
        ut += ["", "## Svar", ""]

        def fyndblock(f: dict, rubrik: bool) -> list[str]:
            b = []
            if rubrik:
                b += [f"### {f['fråga']} {frågor.get(f['fråga'], '')}".rstrip(), ""]
            b.append(f"**{f['vikt']}** · {s.rad(f['röst'])} · {f['säkerhet']}")
            b.append(s.rad(f["sammanfattning"]))
            b += [f"> {s.citat(c)}" for c in citatlista(f)]
            if f.get("tolkning"):
                b += ["", f"⚠️ Tolkning: {s.rad(f['tolkning'])}"]
            return b

        poster = ([("par", a, b) for a, b in fpar] + [("egen", a, None) for a in egna1] + [("egen", None, b) for b in egna2]
                  + [("täckt", a, None) for a in täckta1] + [("täckt", None, b) for b in täckta2]
                  + [("fråga", a, b) for a, b in olika_fråga])
        poster.sort(key=lambda p: nyckel((p[1] or p[2])["fråga"]))
        besvarade: set[str] = set()
        utanför: list[str] = []
        senaste_rubrik = None
        for slag, a, b in poster:
            f = a or b
            besvarade.add(f["fråga"])
            if slag == "fråga":
                besvarade.add(b["fråga"])
            ny_rubrik = f["fråga"] != "utanför ramen" and f["fråga"] != senaste_rubrik
            blk = fyndblock(f, rubrik=ny_rubrik)
            if ny_rubrik:
                senaste_rubrik = f["fråga"]
            if slag == "par":
                if a["vikt"] != b["vikt"]:
                    blk += ["", f"⚖️ Läsarna skiljer sig: om vikten. Läsare 1: {a['vikt']}. Läsare 2: {b['vikt']}."]
                if a["säkerhet"] != b["säkerhet"]:
                    blk += ["", f"⚖️ Läsarna skiljer sig: om säkerheten. Läsare 1: {a['säkerhet']}. Läsare 2: {b['säkerhet']}."]
                if normalisera(a["röst"]) != normalisera(b["röst"]):
                    blk += ["", f"Läsare 2 anger rösten som: {s.rad(b['röst'])}."]
                if normalisera(a["sammanfattning"]) != normalisera(b["sammanfattning"]):
                    blk += ["", f"Läsare 2: {s.rad(b['sammanfattning'])}"]
            elif slag == "egen" and två:
                blk += ["", f"⚖️ Läsarna skiljer sig: bara läsare {1 if a else 2} har fyndet."]
            elif slag == "täckt":
                blk += ["", f"Läsare {1 if a else 2} delar upp samma text i ett eget fynd."]
            elif slag == "fråga":
                blk += ["", "⚖️ Läsarna skiljer sig: läsarna knyter samma ställe till olika frågor.",
                        f"- Läsare 1: {a['fråga']}, {s.rad(a['sammanfattning'])}",
                        f"- Läsare 2: {b['fråga']}, {s.rad(b['sammanfattning'])}"]
            blk.append("")
            (utanför if f["fråga"] == "utanför ramen" else ut).extend(blk)
        ut += ["## Svarar inte på", "", ", ".join(q for q in frågor if q not in besvarade) or "–", "",
               "## Utanför ramen men viktigt", ""] + (utanför or ["–", ""])
        ut += ["## Stämmer inte med hur uppdraget är förstått", ""]
        avv = [(a, "") for a, _ in apar] + [(a, " (bara läsare 1)" if två else "") for a in ab1] + [(b, " (bara läsare 2)") for b in ab2]
        ut += [f"- {a.get('syfte') or 'Ingen rad'}{märke}: {s.rad(a['text'])} > {s.citat(a['citat'])}" for a, märke in avv] or ["–"]
        if d.get("typ") == "normerande":
            ut += ["", "## Regler", "",
                   f"{len(regel_id)} regler i `regelregister.md`: {regel_id[0]} till {regel_id[-1]}." if regel_id else "Inga regler."]
        if s.bytta:
            ut.insert(namnrad_index, "- Personnamn är ersatta med [namn, roll] i citaten. Läsarnas JSON har namnen ordagrant.")
        s.bytta |= före
        r.källanteckningar[inl / "källor" / f"{did}-{slug(d['fil'])}.md"] = "\n".join(ut) + "\n"

    return r


def skriv(inl: Path, r: Resultat, idag: str) -> list[Path]:
    skrivna = []
    for p, text in r.källanteckningar.items():
        p.parent.mkdir(exist_ok=True)
        p.write_text(text, encoding="utf-8")
        skrivna.append(p)

    if r.regelavsnitt:
        sökväg = inl / "regelregister.md"
        status = läs_status(sökväg)
        text = (f"# Regelregister\n\nUppdaterat {idag} · {r.antal_regler} regler ur {r.normerande} normerande dokument\n\n"
                + "\n".join(r.regelavsnitt))
        text = re.sub(r"\{status:(D\d+-R\d+)\}", lambda m: status.get(m.group(1), ""), text)
        text = text.replace(" |  |\n", " | |\n")
        sökväg.write_text(text, encoding="utf-8")
        skrivna.append(sökväg)

    j = ["# Jämförelse mellan läsarna", "",
         f"{idag} · Jämförda: {', '.join(r.jämförda) or '–'} · "
         + " · ".join(f"{RUBRIKER[k]}: {len(v)}" for k, v in r.jämförelse.items()),
         f"En läsare, ingår inte: {', '.join(r.en_läsare) or '–'}", ""]
    oprövade = sum(1 for rad in r.jämförelse[1] if KANDIDAT in rad[-1])
    if oprövade:
        j += [f"Grupp 1 har {oprövade} kandidater märkta {KANDIDAT} Huvudsessionen prövar dem och skriver bedömningen i `{PRÖVADE}` innan konsulten läser filen.", ""]
    if r.prövade_bort:
        j += [f"{r.prövade_bort} kandidater till grupp 1 är prövade tidigare och var ingen oenighet (`{PRÖVADE}`).", ""]
    for k in (1, 2, 3, 4):
        j += [f"## {k}. {RUBRIKER[k]}", ""]
        if r.jämförelse[k]:
            j += ["| Dokument | Fråga | Läsare 1 | Läsare 2 | Följd |", "|---|---|---|---|---|"]
            j += [f"| {' | '.join(rad)} |" for rad in r.jämförelse[k]]
        else:
            j.append("Inga.")
        j.append("")
    sökväg = inl / "jämförelse.md"
    sökväg.write_text("\n".join(j), encoding="utf-8")
    skrivna.append(sökväg)
    return skrivna


def _argument() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Steg 8: slår ihop läsarnas JSON till jämförelse, källanteckningar och regelregister.")
    p.add_argument("inläsning", type=Path, help="Inläsningsmappen med manifest.json, frågeram.md och läsare-1/, läsare-2/")
    p.add_argument("--namn", type=Path, help="JSON-fil med personnamn och ersättning")
    p.add_argument("--dokument", nargs="+", help="Skriv bara om dessa dokuments källanteckningar")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _argument().parse_args(argv)
    try:
        namn, inte_namn = läs_namn(args.namn)
        r = slå_ihop(args.inläsning, namn, set(args.dokument) if args.dokument else None, inte_namn)
        skrivna = skriv(args.inläsning, r, date.today().isoformat())
    except manifest.TeamsytaError as fel:
        print(f"Stopp: {fel}", file=sys.stderr)
        return 2
    except Stopp as fel:
        print(f"Fel: {fel} Ingen fil skrevs.", file=sys.stderr)
        return 2
    except (KeyError, TypeError, ValueError, IndexError) as fel:
        print(f"Fel: manifestet eller en läsarfil saknar ett fält eller har fel format ({type(fel).__name__}: {fel}). "
              "Kör check.py först. Ingen fil skrevs.", file=sys.stderr)
        return 2
    antal = {RUBRIKER[k]: len(v) for k, v in r.jämförelse.items()}
    oprövade = sum(1 for rad in r.jämförelse[1] if KANDIDAT in rad[-1])
    print("Jämförelse: " + ", ".join(f"{k} {v}" for k, v in antal.items())
          + (f" ({oprövade} kandidater i grupp 1 ska prövas)" if oprövade else ""))
    if r.möjliga_namn:
        print("Ord med stor bokstav mitt i en mening som inte står i namn.json. Pröva om något är ett personnamn: "
              + ", ".join(f"{o} ({', '.join(sorted(d))})" for o, d in sorted(r.möjliga_namn.items())))
    print(f"Regler: {r.antal_regler} ur {r.normerande} normerande dokument")
    print(f"Skrivna filer: {len(skrivna)}")
    return 0


def _utf8_utdata() -> None:
    for ström in (sys.stdout, sys.stderr):
        if hasattr(ström, "reconfigure"):
            ström.reconfigure(encoding="utf-8", errors="replace")


if __name__ == "__main__":
    _utf8_utdata()
    sys.exit(main())
