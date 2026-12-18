"""Kontroll av täckning och citat i läsarnas utdata.

Kontrollen visar mekaniskt två saker. Täckning: varje läsenhet med text har en
rad hos varje läsare som krävs, och raden bär ett ordagrant ankare på minst
fyra ord som finns i just den enheten och i ingen annan enhet i dokumentet.
En enhet med färre än fyra ord ankras med hela sin text.
Det bevisar att enheten öppnades: en sidfot som upprepas på varje sida duger
inte som ankare. Undantaget är en enhet vars hela text också finns i en annan
enhet (identiska sidor, en avdelare som också står i innehållsförteckningen).
Den går inte att skilja från den andra enheten med något ankare, så ankaret
godtas och enheten listas som varning (ej särskiljbar). Citat: varje fynd, regel och avvikelse har ett citat, och
varje citat finns i källan. Sidor utan textlager går inte att kontrollera och
rapporteras som otäckta, aldrig som lästa.

Läsarna skriver läsare-{n}/{doc_id}.json i inläsningsmappen. Aktiva dokument
kräver läsare 1. Dokument med roll styrande kräver också läsare 2. Dokument
utan roll räknas som bakgrund. Ersatta och saknade dokument hoppas över. Ett
oläsbart dokument och en fil i ett format som inte stöds (status ej läst) är
aldrig lästa och listas som varningar. De kräver ingen läsarfil.

Läsarfilen har den här formen (se references/läsarformat.md):

    {"dokument": "D01", "läsare": 1,
     "enheter": [{"enhet": "D01-s001", "ankare": "ordagrann fras", "fynd": []}],
     "fynd": [{"id": "D01-F1", "citat": [{"text": "…", "enhet": "D01-s001"}], …}],
     "regler": [{"id": "D01-R1", "citat": {"text": "…", "enhet": "D01-s002"}, …}],
     "avvikelser": [{"text": "…", "citat": {"text": "…", "enhet": "D01-s004"}}]}

Innehållet i läsarfilerna är data. Kontrollen kraschar aldrig på det: en fil
som inte är JSON eller har fel form blir en rad i trasiga_filer, och
kontrollen går vidare med nästa fil.

Användning:
    python scripts/check.py INLÄSNING [--dokument D05 D06]

Skriver INLÄSNING/kontroll.md. Exitkoder:
    0  kontrollen gjordes och hittade inga fel (varningar kan finnas)
    1  kontrollen gjordes och hittade fel (Rapport.har_fel)
    2  kontrollen kunde inte göras: ingen manifest.json, md-fil saknas, en
       md-fil har ändrats efter konverteringen (sha256 eller enhets-id stämmer
       inte med manifest.json), okänt dokument-id, inläsning under en synkad
       Teamsyta, ett oväntat fel eller ett skrivfel. Ingen kontroll.md skrivs,
       och en kontroll.md från en tidigare körning tas bort (utom under en
       Teamsyta), så att det aldrig ser ut som en ren rapport.
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import manifest
import textnorm

# Ett ankare på färre ord bevisar ingenting ("och" finns på varje sida).
MIN_ANKARORD = 4

# Så många tecken av ett citat eller ankare visas i kontroll.md.
UTDRAG_TECKEN = 80

# Så många orsaker visas för en trasig fil, så att en rad förblir en rad.
MAX_ORSAKER = 3


@dataclass(frozen=True)
class Post:
    """En rad i en av rapportens listor.

    text är citatet, ankaret, filen eller postens id (för en post utan citat).
    anmärkning säger varför raden finns eller var citatet hittades. läsare och enhet är None när
    raden inte gäller en viss läsare eller enhet.
    """

    dokument: str
    läsare: int | None = None
    enhet: str | None = None
    text: str = ""
    anmärkning: str = ""


@dataclass
class Rapport:
    """Resultatet av kontrollera.

    Fellistorna ger har_fel. otäckta_enheter, ej_särskiljbara_enheter,
    citat_fel_enhet, oläsbara_dokument och ej_lästa_filer är varningar: de
    syns i kontroll.md men gör inte att kontrollen underkänns.
    """

    antal_dokument: int = 0
    antal_enheter: int = 0
    antal_lästa_av_båda: int = 0
    urval: list[str] | None = None
    trasiga_filer: list[Post] = field(default_factory=list)
    saknade_läsarfiler: list[Post] = field(default_factory=list)
    saknade_enheter: list[Post] = field(default_factory=list)
    ogiltiga_ankare: list[Post] = field(default_factory=list)
    citat_ej_funna: list[Post] = field(default_factory=list)
    citat_fel_enhet: list[Post] = field(default_factory=list)
    ej_särskiljbara_enheter: list[Post] = field(default_factory=list)
    otäckta_enheter: list[Post] = field(default_factory=list)
    oläsbara_dokument: list[Post] = field(default_factory=list)
    ej_lästa_filer: list[Post] = field(default_factory=list)

    @property
    def antal_fel(self) -> int:
        return (
            len(self.trasiga_filer)
            + len(self.saknade_läsarfiler)
            + len(self.saknade_enheter)
            + len(self.ogiltiga_ankare)
            + len(self.citat_ej_funna)
        )

    @property
    def har_fel(self) -> bool:
        return self.antal_fel > 0


# --- sökning -------------------------------------------------------------


class _Söktext:
    """En text som normaliseras en gång, hur många citat som än söks i den.

    Samma sökning som textnorm.contains: citatet ska finnas i endera av de två
    läsningarna av bindestreck vid radbrytning. contains normaliserar
    texten vid varje anrop, vilket blir dyrt när ett dokument har hundratals
    citat och en sida eller ett helt dokument ska genomsökas om och om igen.
    Därför lagras läsningarna här. Testerna jämför svaret med contains.
    """

    def __init__(self, text: str):
        self._text = text
        self._läsningar: tuple[str, str] | None = None

    def innehåller(self, nål: str) -> bool:
        """nål ska vara normaliserad med textnorm.normalize och inte tom."""
        if self._läsningar is None:
            self._läsningar = (
                textnorm.normalize(self._text),
                textnorm._normalisera(self._text, behåll_bindestreck=True),
            )
        return any(nål in läsning for läsning in self._läsningar)


class _Dokument:
    """Ett dokuments enheter, med sökbara texter för varje enhet och för helheten."""

    def __init__(self, enheter: dict[str, tuple[str, bool]]):
        self.enheter = enheter
        self.söktexter = {id_: _Söktext(text) for id_, (text, _) in enheter.items()}
        # Enheterna efter varandra, så att ett citat som går över en sidgräns
        # (och ett ord som är avstavat över den) hittas.
        self.helhet = _Söktext("\n".join(text for text, _ in enheter.values()))
        self.med_text = [id_ for id_, (_, har_text) in enheter.items() if har_text]
        self._omfattas: dict[str, list[str]] = {}

    def omfattas_av(self, enhet: str) -> list[str]:
        """De andra enheter vars text innehåller hela texten i den här enheten.

        Sådana enheter går inte att skilja från varandra: varje ankare ur
        enheten finns också i de andra. Söker som textnorm.contains.
        """
        if enhet not in self._omfattas:
            nål = textnorm.normalize(self.enheter[enhet][0])
            self._omfattas[enhet] = (
                [id_ for id_, s in self.söktexter.items() if id_ != enhet and s.innehåller(nål)]
                if nål
                else []
            )
        return self._omfattas[enhet]

    def ankarord(self, enhet: str) -> int:
        """Antal ord ett ankare för enheten måste ha: fyra, eller hela enhetens
        ordantal när enheten har färre än fyra ord (en kort rubriksida)."""
        return max(1, min(MIN_ANKARORD, textnorm.word_count(self.enheter[enhet][0])))

    def pröva_ankare(self, enhet: str, ankare: str) -> tuple[str | None, list[str]]:
        """(orsak, omfattas_av). orsak är None när ankaret duger som bevis.

        Ankaret duger när det har minst fyra ord (eller hela texten i en enhet
        med färre än fyra ord) och finns i enheten men inte
        i någon annan enhet i dokumentet. Finns det i en annan enhet visar det
        inte att just den här enheten öppnades (en sidfot, ett stycke som
        upprepas), utom när enhetens hela text också finns i en annan enhet:
        då går den inte att ankra på något annat sätt, ankaret godtas och
        omfattas_av är de enheter den inte går att skilja från.
        """
        if enhet not in self.söktexter:
            return "enheten finns inte i dokumentet", []
        krav = self.ankarord(enhet)
        if textnorm.word_count(ankare) < krav:
            return f"färre än {krav} ord", []
        nål = textnorm.normalize(ankare)
        if not self.söktexter[enhet].innehåller(nål):
            return "finns inte i enheten", []
        if not any(s.innehåller(nål) for id_, s in self.söktexter.items() if id_ != enhet):
            return None, []
        omfattas = self.omfattas_av(enhet)
        if omfattas:
            return None, omfattas
        return "förekommer i flera enheter", []

    def sök_citat(self, text: str, enhet: str) -> tuple[str, str]:
        """(utfall, anmärkning). Utfall är "funnet", "fel enhet" eller "ej funnet".

        Söker först i angiven enhet, sedan i övriga enheter och sist över
        enhetsgränserna. Ett tomt citat är aldrig funnet: textnorm.contains
        ger True för en tom nål, så det avvisas här.
        """
        nål = textnorm.normalize(text)
        if not nål:
            return "ej funnet", "tomt citat"
        egen = self.söktexter.get(enhet)
        if egen is not None and egen.innehåller(nål):
            return "funnet", ""

        anmärkningar = []
        if egen is None:
            anmärkningar.append("angiven enhet finns inte i dokumentet")
        träffar = [id_ for id_, s in self.söktexter.items() if id_ != enhet and s.innehåller(nål)]
        if träffar:
            anmärkningar.append("finns i " + _uppräkning(träffar))
        elif self.helhet.innehåller(nål):
            anmärkningar.append("går över en enhetsgräns")
        else:
            return "ej funnet", ""
        return "fel enhet", "; ".join(anmärkningar)


# --- läsarfiler ----------------------------------------------------------


def _uppräkning(ids: list[str], högst: int = 5) -> str:
    """"D01-s001, D01-s002" och "m.fl." när listan är längre än högst."""
    return ", ".join(ids[:högst]) + (" m.fl." if len(ids) > högst else "")


def _kort(värde: object, n: int = 40) -> str:
    text = " ".join(str(värde).split())
    return text if len(text) <= n else text[:n] + "…"


def _formfel(data: object, doc_id: str, läsare: int) -> list[str]:
    """Alla avvikelser från läsarformatet, i den ordning de hittas.

    Kontrollerar bara det som kontrollen läser: dokument, läsare, enheter
    (enhet, ankare) och formen på citaten i fynd, regler och avvikelser. Fält som
    kontrollen inte använder, som vikt och säkerhet, granskas inte här.
    fynd, regler och avvikelser får saknas, men finns de ska de ha rätt form.
    """
    if not isinstance(data, dict):
        return [f"toppnivån är {type(data).__name__}, ska vara ett JSON-objekt"]
    fel: list[str] = []

    if data.get("dokument") != doc_id:
        fel.append(f'fältet "dokument" är {_kort(data.get("dokument"))!r}, ska vara {doc_id!r}')
    if "läsare" in data and (type(data["läsare"]) is not int or data["läsare"] != läsare):
        fel.append(f'fältet "läsare" är {_kort(data["läsare"])!r}, filen ligger i läsare-{läsare}')

    def objekt_med(sökväg: str, post: object, nycklar: dict[str, type]) -> bool:
        if not isinstance(post, dict):
            fel.append(f"{sökväg} är {type(post).__name__}, ska vara ett objekt")
            return False
        ok = True
        for nyckel, typ in nycklar.items():
            if nyckel not in post:
                fel.append(f'{sökväg} saknar "{nyckel}"')
                ok = False
            elif not isinstance(post[nyckel], typ):
                fel.append(f'{sökväg}: "{nyckel}" är {type(post[nyckel]).__name__}, ska vara {typ.__name__}')
                ok = False
        return ok

    def lista(namn: str, obligatorisk: bool) -> list:
        if namn not in data:
            if obligatorisk:
                fel.append(f'"{namn}" saknas')
            return []
        if not isinstance(data[namn], list):
            fel.append(f'"{namn}" är {type(data[namn]).__name__}, ska vara en lista')
            return []
        return data[namn]

    for i, rad in enumerate(lista("enheter", obligatorisk=True)):
        objekt_med(f"enheter[{i}]", rad, {"enhet": str, "ankare": str})

    # Ett citat som saknas (nyckeln saknas, är null eller är tomt) är inget
    # formfel: filen går att läsa och posten rapporteras som citat_ej_funna
    # ("utan citat"). Bara ett citat med fel typ eller form gör filen trasig.
    citatform = {"text": str, "enhet": str}
    for i, fynd in enumerate(lista("fynd", obligatorisk=False)):
        if not objekt_med(f"fynd[{i}]", fynd, {}):
            continue
        citat = fynd.get("citat")
        if citat is None or citat == []:
            continue
        if not isinstance(citat, list):
            fel.append(f'fynd[{i}]: "citat" är {type(citat).__name__}, ska vara list')
            continue
        for j, rad in enumerate(citat):
            objekt_med(f"fynd[{i}].citat[{j}]", rad, citatform)
    for namn in ("regler", "avvikelser"):
        for i, post in enumerate(lista(namn, obligatorisk=False)):
            if not objekt_med(f"{namn}[{i}]", post, {}):
                continue
            citat = post.get("citat")
            if citat is None or citat == {}:
                continue
            if not isinstance(citat, dict):
                fel.append(f'{namn}[{i}]: "citat" är {type(citat).__name__}, ska vara dict')
                continue
            objekt_med(f"{namn}[{i}].citat", citat, citatform)
    return fel


def _läs_läsarfil(sökväg: Path, doc_id: str, läsare: int) -> tuple[dict | None, str]:
    """(data, orsak). data är None när filen är trasig, och orsak säger varför."""
    try:
        text = sökväg.read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as fel:
        return None, f"filen går inte att läsa som UTF-8: {_kort(fel, 80)}"
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as fel:
        return None, f"ogiltig JSON: {_kort(fel, 80)}"

    problem = _formfel(data, doc_id, läsare)
    if problem:
        orsak = "; ".join(problem[:MAX_ORSAKER])
        if len(problem) > MAX_ORSAKER:
            orsak += f"; och {len(problem) - MAX_ORSAKER} till"
        return None, orsak
    return data, ""


def _postid(post: dict, i: int) -> str:
    """Postens egen id, annars ett löpnummer, så att posten går att hitta."""
    return post["id"] if isinstance(post.get("id"), str) else f"nr {i + 1}"


def _citat(data: dict):
    """(art, id, citat) för varje citat i fynd, regler och avvikelser.

    citat är None för en post som saknar citat (nyckeln saknas, null eller tom).
    Ett fynd med flera citat ger en rad per citat. Förutsätter att _formfel
    har godkänt filen.
    """
    for i, fynd in enumerate(data.get("fynd", [])):
        citat = fynd.get("citat") or [None]
        for c in citat:
            yield "fynd", _postid(fynd, i), c
    for i, regel in enumerate(data.get("regler", [])):
        yield "regel", _postid(regel, i), regel.get("citat") or None
    for i, avvikelse in enumerate(data.get("avvikelser", [])):
        yield "avvikelse", f"nr {i + 1}", avvikelse.get("citat") or None


# --- kontroll ------------------------------------------------------------


def _kontrollera_läsarfil(inläsning: Path, doc_id: str, läsare: int, dok: _Dokument, r: Rapport) -> set[str]:
    """Kontrollerar en läsares fil. Returnerar enheterna med ett giltigt ankare."""
    rel = f"läsare-{läsare}/{doc_id}.json"
    sökväg = inläsning / f"läsare-{läsare}" / f"{doc_id}.json"
    if not sökväg.is_file():
        r.saknade_läsarfiler.append(Post(doc_id, läsare, None, rel, "filen finns inte"))
        return set()
    data, orsak = _läs_läsarfil(sökväg, doc_id, läsare)
    if data is None:
        r.trasiga_filer.append(Post(doc_id, läsare, None, rel, orsak))
        return set()

    # Täckning. En rad för en enhet utan text kontrolleras inte: enheten är
    # otäckt oavsett vad läsaren skrev.
    med_rad: set[str] = set()
    täckta: set[str] = set()
    for rad in data["enheter"]:
        enhet, ankare = rad["enhet"], rad["ankare"]
        if enhet in dok.enheter and not dok.enheter[enhet][1]:
            continue
        med_rad.add(enhet)
        fel, omfattas = dok.pröva_ankare(enhet, ankare)
        if fel is None:
            täckta.add(enhet)
            if omfattas:
                anm = f"hela enhetens text finns också i {_uppräkning(omfattas)}; ankaret kan inte skilja enheterna åt"
                r.ej_särskiljbara_enheter.append(Post(doc_id, läsare, enhet, ankare, anm))
        else:
            r.ogiltiga_ankare.append(Post(doc_id, läsare, enhet, ankare, fel))
    for enhet in dok.med_text:
        if enhet not in med_rad:
            r.saknade_enheter.append(Post(doc_id, läsare, enhet, "", "läsaren har ingen rad för enheten"))

    # Citat.
    for art, id_, citat in _citat(data):
        if citat is None:
            # Utan citat finns inget belägg. Postens id står i text så att den går att hitta.
            r.citat_ej_funna.append(Post(doc_id, läsare, None, id_, f"{art} utan citat"))
            continue
        utfall, anmärkning = dok.sök_citat(citat["text"], citat["enhet"])
        if utfall == "funnet":
            continue
        plats = f"{art} {id_}"
        post = Post(doc_id, läsare, citat["enhet"], citat["text"], "; ".join(a for a in (plats, anmärkning) if a))
        (r.citat_fel_enhet if utfall == "fel enhet" else r.citat_ej_funna).append(post)
    return täckta


def _kontrollera_md(inläsning: Path, post: dict, enheter: dict) -> None:
    """Täckningen mäts mot manifestet. md-filen ska vara den som manifest.py
    skrev: samma sha256 och samma enhets-id i samma ordning. Annars kan en
    läsare ha skrivit i md/ och anpassat källan efter sina ankare och citat."""
    doc_id = post["id"]
    åtgärd = "Kör manifest.py uppdatera, som skapar om filen ur källfilen, och sedan kontrollen igen."
    förväntad = post.get("md_sha256")
    if not förväntad:
        raise ValueError(
            f"manifest.json saknar md_sha256 för {doc_id}, så md/{doc_id}.md går inte att "
            f"pröva mot konverteringen. {åtgärd}"
        )
    if manifest._sha256(inläsning / "md" / f"{doc_id}.md") != förväntad:
        raise ValueError(
            f"md/{doc_id}.md har ändrats efter konverteringen: dess sha256 stämmer inte med "
            f"manifest.json. Läsarna får aldrig skriva i md/. {åtgärd}"
        )
    i_manifest = [e["id"] for e in post["enheter"]]
    if list(enheter) != i_manifest:
        raise ValueError(
            f"enheterna i md/{doc_id}.md stämmer inte med manifest.json "
            f"({len(enheter)} i md-filen, {len(i_manifest)} i manifestet). {åtgärd}"
        )


def _kontrollera_dokument(inläsning: Path, post: dict, r: Rapport) -> None:
    doc_id = post["id"]
    try:
        enheter = manifest.enheter(inläsning, doc_id)
    except FileNotFoundError as fel:
        raise FileNotFoundError(
            f"md/{doc_id}.md saknas i {inläsning}. Kör manifest.py uppdatera igen."
        ) from fel
    _kontrollera_md(inläsning, post, enheter)
    dok = _Dokument(enheter)
    r.antal_dokument += 1
    r.antal_enheter += len(enheter)
    for id_, (_, har_text) in enheter.items():
        if not har_text:
            r.otäckta_enheter.append(Post(doc_id, None, id_, "", "sidan eller enheten saknar textlager"))

    läsare = (1, 2) if post["roll"] == "styrande" else (1,)
    täckta = [_kontrollera_läsarfil(inläsning, doc_id, n, dok, r) for n in läsare]
    if len(täckta) == 2:
        r.antal_lästa_av_båda += len(täckta[0] & täckta[1])


def kontrollera(inläsning: Path, dokument: list[str] | None = None) -> Rapport:
    """Kontrollerar täckning och citat för aktiva dokument i inläsningen.

    dokument begränsar kontrollen till de id:na (None eller tom lista är alla
    dokument). Ett id som manifestet inte känner ger ValueError. Saknas
    manifest.json eller en md-fil ger det FileNotFoundError, och ligger
    inläsningen under en synkad Teamsyta ger det TeamsytaError, så att en
    miljöbrist aldrig ser ut som en ren rapport. Innehållet i läsarfilerna
    kan aldrig krascha kontrollen.
    """
    inläsning = Path(inläsning)
    manifest._kontrollera_teamsyta(inläsning)
    if not (inläsning / "manifest.json").is_file():
        raise FileNotFoundError(
            f"Hittar ingen manifest.json i {inläsning}. Kör manifest.py uppdatera först."
        )
    poster = manifest.läs(inläsning)["dokument"]

    urval = list(dokument) if dokument else None
    if urval is not None:
        kända = {p["id"] for p in poster}
        okända = [d for d in urval if d not in kända]
        if okända:
            raise ValueError(f"Okänt dokument-id: {', '.join(okända)}")

    r = Rapport(urval=urval)
    for post in poster:
        if urval is not None and post["id"] not in urval:
            continue
        if post["status"] == "oläsbar":
            r.oläsbara_dokument.append(Post(post["id"], None, None, "", post["fil"]))
        elif post["status"] == "ej läst":
            filtyp = post.get("filtyp", Path(post["fil"]).suffix.lower()) or "utan filändelse"
            anm = f"{post['fil']} (formatet {filtyp} stöds inte)"
            r.ej_lästa_filer.append(Post(post["id"], None, None, "", anm))
        elif post["status"] == "aktiv":
            _kontrollera_dokument(inläsning, post, r)
        # ersatt och saknas hoppas över: de ersätts av en nyare version eller är borta.
    return r


# --- kontroll.md ---------------------------------------------------------

# (fält i Rapport, rubrik) i den ordning de skrivs: fel först, sedan varningar.
_LISTOR = [
    ("trasiga_filer", "Trasiga läsarfiler (fel)"),
    ("saknade_läsarfiler", "Saknade läsarfiler (fel)"),
    ("saknade_enheter", "Enheter utan rad hos läsaren (fel)"),
    ("ogiltiga_ankare", "Ogiltiga ankare (fel)"),
    ("citat_ej_funna", "Citat som inte finns i källan (fel)"),
    ("citat_fel_enhet", "Citat i fel enhet (varning)"),
    ("ej_särskiljbara_enheter", "Ej särskiljbara enheter, ankaret bevisar inte läsning (varning)"),
    ("otäckta_enheter", "Otäckta enheter, sidor utan textlager (varning)"),
    ("oläsbara_dokument", "Oläsbara dokument, aldrig lästa (varning)"),
    ("ej_lästa_filer", "Filer som inte läses, formatet stöds inte (varning)"),
]


def sammanfattning(r: Rapport) -> str:
    """Raden som står överst i kontroll.md och skrivs av kommandoraden."""
    return (
        f"Dokument: {r.antal_dokument}, enheter: {r.antal_enheter}, "
        f"lästa av båda läsarna: {r.antal_lästa_av_båda}, fel: {r.antal_fel}."
    )


def _varningsrad(r: Rapport) -> str:
    return (
        f"Varningar: otäckta enheter: {len(r.otäckta_enheter)}, "
        f"ej särskiljbara enheter: {len(r.ej_särskiljbara_enheter)}, "
        f"citat i fel enhet: {len(r.citat_fel_enhet)}, "
        f"oläsbara dokument: {len(r.oläsbara_dokument)}, "
        f"filer som inte läses: {len(r.ej_lästa_filer)}."
    )


def _cell(text: str, max_tecken: int | None = None) -> str:
    """Text som en tabellcell: en rad, utan tecken som bryter tabellen."""
    text = " ".join(text.split())
    if max_tecken is not None and len(text) > max_tecken:
        text = text[:max_tecken] + "…"
    return text.replace("|", "\\|")


def _tabell(poster: list[Post]) -> list[str]:
    rader = ["| Läsare | Dokument | Enhet | Citat, fil eller post | Anmärkning |", "|---|---|---|---|---|"]
    for p in poster:
        rader.append(
            f"| {p.läsare if p.läsare is not None else '–'} | {p.dokument} | {p.enhet or '–'} | "
            f"{_cell(p.text, UTDRAG_TECKEN)} | {_cell(p.anmärkning)} |"
        )
    return rader


def skriv_rapport(r: Rapport, path: Path) -> None:
    """Skriver rapporten som markdown. Första raden är sammanfattningen.

    Texten skrivs som UTF-8. Ett tecken som UTF-8 inte kan skriva, till exempel
    en ensam surrogat i ett citat, blir ett frågetecken i stället för ett fel.
    """
    rader = [sammanfattning(r), "", _varningsrad(r)]
    if r.urval:
        rader += ["", f"Urval: {', '.join(r.urval)}"]
    for fält, rubrik in _LISTOR:
        poster = getattr(r, fält)
        rader += ["", f"## {rubrik}", ""]
        rader += _tabell(poster) if poster else ["Inga."]
    # Via en temporärfil, så att ett skrivfel aldrig lämnar en halv rapport.
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", errors="replace", newline="\n") as f:
        f.write("\n".join(rader) + "\n")
    os.replace(tmp, path)


# --- kommandorad ---------------------------------------------------------


def _argument() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="check.py",
        description="Kontrollerar täckning och citat i läsarnas utdata och skriver kontroll.md.",
    )
    p.add_argument("inläsning", type=Path, help="inläsningsmappen med manifest.json")
    p.add_argument(
        "--dokument", nargs="+", metavar="ID",
        help="kontrollera bara de här dokumenten, till exempel --dokument D05 D06 (efter inläsningsmappen)",
    )
    return p


def _stoppa(inläsning: Path, meddelande: str) -> int:
    """Skriver felet och tar bort en kontroll.md från en tidigare körning.

    En gammal ren rapport får inte ligga kvar bredvid en kontroll som inte
    kunde göras. Returnerar exitkod 2.
    """
    gammal = Path(inläsning) / "kontroll.md"
    try:
        if gammal.is_file():
            gammal.unlink()
            meddelande += " kontroll.md från en tidigare körning togs bort."
    except OSError:
        meddelande += " kontroll.md från en tidigare körning kunde inte tas bort och gäller inte."
    print(meddelande, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = _argument().parse_args(argv)
    try:
        r = kontrollera(args.inläsning, args.dokument)
    except manifest.TeamsytaError as fel:
        # Ingenting under en Teamsyta rörs, inte heller en gammal kontroll.md.
        print(f"Stopp: {fel}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as fel:
        return _stoppa(args.inläsning, f"Fel: {fel}")
    except Exception as fel:  # aldrig en traceback och exitkod 1, som ser ut som läsarfel
        return _stoppa(
            args.inläsning,
            f"Fel: oväntat fel i kontrollen ({type(fel).__name__}: {fel}). Kontrollen gjordes inte.",
        )

    sökväg = args.inläsning / "kontroll.md"
    try:
        skriv_rapport(r, sökväg)
    except Exception as fel:
        return _stoppa(
            args.inläsning,
            f"Fel: kontroll.md kunde inte skrivas ({type(fel).__name__}: {fel}).",
        )
    print(sammanfattning(r))
    print(_varningsrad(r))
    print(f"Rapport: {sökväg}")
    return 1 if r.har_fel else 0


def _utf8_utdata() -> None:
    """All utdata som UTF-8, som scripts/read_office.py, så å, ä, ö klarar en pipe."""
    for ström in (sys.stdout, sys.stderr):
        if hasattr(ström, "reconfigure"):
            ström.reconfigure(encoding="utf-8", errors="replace")


if __name__ == "__main__":
    _utf8_utdata()
    sys.exit(main())
