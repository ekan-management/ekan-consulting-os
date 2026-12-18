"""Manifest, omgångar och klassning för inläsningen.

Manifestet (inläsning/manifest.json) håller reda på varje källdokument:
id, sökväg relativ projektroten, innehållets sha256, omgång, klassning,
status, läsenheter och md-filens sha256 (md_sha256), som check.py prövar. manifest.md är samma uppgifter som tabell och renderas
om efter varje ändring. logg.md får en rad per händelse. Konverteringen till
md görs av convert; manifestet mäter täckningen mot enhets-id:na därifrån.

Status: aktiv, ersatt (en ny version av filen har lästs in), saknas (filen
finns inte längre i källmapparna), oläsbar (filen gick inte att konvertera
eller gav inga läsenheter) och ej läst (formatet stöds inte; filen öppnas
inte, har inga enheter och kräver ingen läsare).

Användning:
    python scripts/manifest.py lista INLÄSNING KÄLLMAPP [KÄLLMAPP ...] --rot PROJEKTROT
    python scripts/manifest.py uppdatera INLÄSNING KÄLLMAPP [KÄLLMAPP ...] --rot PROJEKTROT [--datum ÅÅÅÅ-MM-DD]
    python scripts/manifest.py klassa INLÄSNING D01 --typ normerande --roll styrande

Källmapparna ska ligga under projektroten och får inte vara roten själv.
Inläsningsmappen läses aldrig som källa, också när den ligger i en källmapp.
lista öppnar ingen fil och är underlaget till datagrinden. Både lista och
uppdatera avbryter med exitkod 2 om roten, en källmapp eller någon fil i dem
ligger under en synkad Teamsyta (sökvägssegmentet "Ekan AB").
"""

import argparse
import hashlib
import io
import json
import os
import re
import stat
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import convert

TEAMSYTA = "Ekan AB"
TYPER = ("normerande", "beskrivande")
ROLLER = ("styrande", "bakgrund")


class TeamsytaError(Exception):
    """Källmappen, inläsningsmappen eller en fil ligger under en synkad Teamsyta."""


@dataclass
class Händelse:
    """En rad i loggen. typ styr vad kommandoraden visar."""

    typ: str  # ny, ersatt, flyttad, saknas, tillbaka, oläsbar, dublett, ej läst, återställd, klassad
    text: str


@dataclass
class Resultat:
    nya: list[str]  # id för nya dokument som går att läsa
    händelser: list[Händelse]


# --- Teamsyta och filsökning ---------------------------------------------


def _kontrollera_teamsyta(sökväg: Path) -> None:
    """Avbryter om sökvägen, eller dit den pekar, har segmentet "Ekan AB".

    Jämförelsen ignorerar skiftläge, eftersom Windows gör det. Kontrollen
    läser bara sökvägen och öppnar inget.
    """
    sökväg = Path(sökväg)
    for kandidat in (sökväg, sökväg.resolve()):
        if any(del_.casefold() == TEAMSYTA.casefold() for del_ in kandidat.parts):
            raise TeamsytaError(
                f"{sökväg} ligger i en synkad Teamsyta (sökvägssegmentet "
                f'"{TEAMSYTA}"). Ekan har inte riskbedömt att Claude läser där. '
                "Lägg en kopia av filerna i projektmappen och kör om."
            )


def _dold(post: os.DirEntry) -> bool:
    """Punktfiler, och på Windows filer med dolt-attributet."""
    if post.name.startswith("."):
        return True
    attribut = getattr(post.stat(follow_symlinks=False), "st_file_attributes", 0)
    return bool(attribut & stat.FILE_ATTRIBUTE_HIDDEN)


def _sortnyckel(rel: str) -> tuple[str, str]:
    return (rel.casefold(), rel)


def _som_lista(källmappar: Path | list[Path]) -> list[Path]:
    if isinstance(källmappar, (str, os.PathLike)):
        return [Path(källmappar)]
    return [Path(k) for k in källmappar]


def _normaliserad(sökväg: Path) -> str:
    return os.path.normcase(str(Path(sökväg).resolve()))


def _under(sökväg: Path, mapp: Path) -> bool:
    """Sant om sökväg är mapp eller ligger under den (efter resolve)."""
    try:
        Path(sökväg).resolve().relative_to(Path(mapp).resolve())
    except ValueError:
        return False
    return True


def _kontrollera_mappar(källmappar: list[Path], inläsning: Path, rot: Path) -> None:
    """Teamsyta först, sedan att mapparna finns och hänger ihop med projektroten.

    Projektroten får inte själv vara källmapp: den innehåller CLAUDE.md,
    utkast och leveranser, som inte är underlag. Varje källmapp ska ligga
    under roten, så att sökvägarna i manifestet blir stabila mellan omgångar,
    och ingen källmapp får ligga i inläsningsmappen.
    """
    for sökväg in (rot, Path(inläsning), *källmappar):
        _kontrollera_teamsyta(sökväg)
    if not källmappar:
        raise ValueError("Ange minst en källmapp.")
    if not rot.is_dir():
        raise FileNotFoundError(f"Projektroten finns inte: {rot}")
    for källa in källmappar:
        if _normaliserad(källa) == _normaliserad(rot):
            raise ValueError(
                f"Projektroten kan inte vara källmapp: {rot}. Den innehåller CLAUDE.md, "
                "utkast och leveranser. Ange underlagsmapparna, till exempel "
                '"40 Bakgrundsmaterial" och "50 Styrande dokument".'
            )
        if not _under(källa, rot):
            raise ValueError(f"Källmappen {källa} ligger inte under projektroten {rot}.")
        if _under(källa, inläsning):
            raise ValueError(f"Källmappen {källa} ligger i inläsningsmappen {inläsning}.")
        if not källa.is_dir():
            raise FileNotFoundError(f"Källmappen finns inte: {källa}")


def _sök(källmappar: Path | list[Path], inläsning: Path, rot: Path) -> tuple[list[str], list[str]]:
    """Går igenom källmapparna utan att öppna någon fil.

    Returnerar (läsbara, ej lästa): sökvägar relativa projektroten, med
    snedstreck, sorterade och utan dubbletter (källmappar som överlappar).
    Läsbara är filer med en filändelse i SUPPORTED. Hoppar över ~$-filer,
    dolda filer och mappar samt allt under inläsningsmappen. Varje post
    kontrolleras mot Teamsytan innan en mapp öppnas.
    """
    källmappar, rot = _som_lista(källmappar), Path(rot)
    _kontrollera_mappar(källmappar, inläsning, rot)

    spärrad = _normaliserad(inläsning)
    läsbara: set[str] = set()
    ej_lästa: set[str] = set()

    def gå(katalog: Path, rel_katalog: Path) -> None:
        with os.scandir(katalog) as öppen:
            poster = sorted(öppen, key=lambda p: p.name.casefold())
        for post in poster:
            sökväg = katalog / post.name
            _kontrollera_teamsyta(sökväg)  # före dolt-kontrollen: säkerhetsregeln går först
            if _dold(post) or post.name.startswith("~$"):
                continue
            if post.is_dir():
                if _normaliserad(sökväg) != spärrad:
                    gå(sökväg, rel_katalog / post.name)
            elif post.is_file():
                rel = (rel_katalog / post.name).as_posix()
                stöds = sökväg.suffix.lower() in convert.SUPPORTED
                (läsbara if stöds else ej_lästa).add(rel)

    for källa in källmappar:
        gå(källa, källa.resolve().relative_to(rot.resolve()))
    return sorted(läsbara, key=_sortnyckel), sorted(ej_lästa, key=_sortnyckel)


def lista(källmappar: Path | list[Path], inläsning: Path, *, rot: Path) -> list[Path]:
    """Filerna som skulle läsas, utan att öppna dem. Underlag till datagrinden.

    Listar alla filer med stödd filändelse under källmapparna, som sökvägar
    under rot. Vilka som är nya eller ändrade går inte att avgöra utan att
    läsa innehållet, så redan inlästa filer finns också med.
    """
    läsbara, _ = _sök(källmappar, inläsning, rot)
    return [Path(rot) / rel for rel in läsbara]


# --- manifest och logg ---------------------------------------------------


def läs(inläsning: Path) -> dict:
    """Manifestet som dict. Saknas manifest.json är det ett tomt manifest."""
    sökväg = Path(inläsning) / "manifest.json"
    if not sökväg.exists():
        return {"dokument": []}
    return json.loads(sökväg.read_text(encoding="utf-8"))


def _skriv(sökväg: Path, text: str) -> None:
    with open(sökväg, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _manifest_md(manifest: dict) -> str:
    rader = [
        "# Manifest",
        "",
        "Skapas av manifest.py. Ändra inte för hand.",
        "",
        "| Id | Fil | Omgång | Typ | Roll | Status | Enheter | Utan text |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for d in manifest["dokument"]:
        utan_text = sum(1 for e in d["enheter"] if not e["har_text"])
        fil = d["fil"].replace("|", "\\|")
        rader.append(
            f"| {d['id']} | {fil} | {d['omgång']} | {d['typ'] or '–'} | "
            f"{d['roll'] or '–'} | {d['status']} | {len(d['enheter'])} | {utan_text} |"
        )
    return "\n".join(rader) + "\n"


def _spara(inläsning: Path, manifest: dict) -> None:
    """Skriver manifest.json (via en temporärfil) och renderar om manifest.md."""
    mapp = Path(inläsning)
    mapp.mkdir(parents=True, exist_ok=True)
    tmp = mapp / "manifest.json.tmp"
    _skriv(tmp, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, mapp / "manifest.json")
    _skriv(mapp / "manifest.md", _manifest_md(manifest))


def _logga(inläsning: Path, datum: str, händelser: list[Händelse]) -> None:
    """Lägger till en rad per händelse sist i logg.md."""
    if not händelser:
        return
    sökväg = Path(inläsning) / "logg.md"
    nuvarande = sökväg.read_text(encoding="utf-8") if sökväg.exists() else "# Logg\n\n"
    if not nuvarande.endswith("\n"):
        nuvarande += "\n"
    rader = "".join(f"- {datum}: {h.text}\n" for h in händelser)
    _skriv(sökväg, nuvarande + rader)


def _sha256(sökväg: Path) -> str:
    h = hashlib.sha256()
    with open(sökväg, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _orsak(fel: Exception) -> str:
    """Felet på en rad, så att en loggrad förblir en rad."""
    text = " ".join(str(fel).split())
    if len(text) > 200:
        text = text[:200] + "..."
    return f"{type(fel).__name__}: {text}" if text else type(fel).__name__


# --- uppdatera -----------------------------------------------------------


def _uppdatera(källmappar: Path | list[Path], inläsning: Path, datum: str, rot: Path) -> Resultat:
    rot, mapp = Path(rot), Path(inläsning)
    läsbara, ej_lästa = _sök(källmappar, mapp, rot)
    manifest = läs(mapp)
    dokument = manifest["dokument"]

    # Allt hashas innan något ändras. En fil som inte går att läsa avbryter
    # körningen med manifestet orört, i stället för att bli en halv post.
    sha = {rel: _sha256(rot / rel) for rel in läsbara}

    nästa_omgång = max((d["omgång"] for d in dokument), default=0) + 1
    nästa_nr = max((int(d["id"][1:]) for d in dokument), default=0) + 1
    kvar = set(läsbara)
    finns = kvar | set(ej_lästa)
    händelser: list[Händelse] = []
    nya: list[str] = []

    def händelse(typ: str, text: str) -> None:
        händelser.append(Händelse(typ, text))

    def skriv_md(post: dict, enheter_: list) -> None:
        """Skriver md/{id}.md och sparar enheterna och md-filens sha256 i posten."""
        doc_id = post["id"]
        sökväg = mapp / "md" / f"{doc_id}.md"
        convert.write_md(doc_id, enheter_, sökväg)
        post["enheter"] = [
            {"id": f"{doc_id}-{u.suffix}", "etikett": u.etikett, "har_text": u.har_text}
            for u in enheter_
        ]
        post["md_sha256"] = _sha256(sökväg)

    def ny_post(rel: str, innehåll: str, ersätter: dict | None) -> None:
        nonlocal nästa_nr
        doc_id = f"D{nästa_nr:02d}"
        nästa_nr += 1
        post = {
            "id": doc_id,
            "fil": rel,
            "filtyp": Path(rel).suffix.lower(),
            "sha256": innehåll,
            "omgång": nästa_omgång,
            "datum": datum,
            "typ": None,
            "roll": None,
            "status": "aktiv",
            "enheter": [],
            "md_sha256": None,
        }
        if ersätter is not None:
            ersätter["status"] = "ersatt"
            händelse("ersatt", f"ersatt {ersätter['id']}: {rel} har ändrats, ny version är {doc_id}")
        try:
            enheter_ = convert.to_units(rot / rel)
            if not enheter_:
                raise ValueError("filen gav inga läsenheter (till exempel en presentation utan bilder)")
        except ImportError:
            # Ett bibliotek som saknas är en miljöbrist, inte ett fel i filen.
            # Körningen avbryts före _spara, så att filen inte blir en
            # oläsbar post vars oförändrade sha256 hindrar ett nytt försök.
            raise
        except Exception as fel:  # en fil som inte går att läsa ska synas, inte stoppa körningen
            post["status"] = "oläsbar"
            händelse("oläsbar", f"oläsbar {doc_id}: {rel}: {_orsak(fel)}")
        else:
            skriv_md(post, enheter_)
            nya.append(doc_id)
            antal = len(enheter_)
            händelse("ny", f"ny {doc_id}: {rel} (omgång {nästa_omgång}, {antal} enheter)")
        dokument.append(post)

    # Dokument som inte är ersatta, per sökväg, och de vars fil har försvunnit.
    aktuella = {d["fil"]: d for d in dokument if d["status"] != "ersatt"}
    försvunna = [d for d in aktuella.values() if d["fil"] not in finns]

    for rel in läsbara:
        d = aktuella.get(rel)
        if d is not None:
            if d["sha256"] != sha[rel]:
                ny_post(rel, sha[rel], ersätter=d)
            elif d["status"] == "saknas":
                d["status"] = "aktiv"
                händelse("tillbaka", f"tillbaka {d['id']}: {rel} finns i källmapparna igen")
            continue

        # Ny sökväg. Samma innehåll som en försvunnen fil är en flytt.
        flyttad = next((x for x in försvunna if x["sha256"] == sha[rel]), None)
        if flyttad is not None:
            försvunna.remove(flyttad)
            gammal, flyttad["fil"] = flyttad["fil"], rel
            if flyttad["status"] == "saknas":
                flyttad["status"] = "aktiv"
            händelse(
                "flyttad",
                f"flyttad {flyttad['id']}: {gammal} -> {rel} (innehållet oförändrat, läses inte om)",
            )
            continue

        # Samma innehåll som en fil som ligger kvar är en kopia, inte ett nytt dokument.
        lika = next(
            (
                x
                for x in dokument
                if x["status"] != "ersatt" and x["sha256"] == sha[rel] and x["fil"] in kvar
            ),
            None,
        )
        if lika is not None:
            händelse(
                "dublett",
                f"dublett: {rel} har samma innehåll som {lika['id']} ({lika['fil']}) "
                "och läses inte om",
            )
            continue

        ny_post(rel, sha[rel], ersätter=None)

    # Filer i format som inte stöds får en post med status "ej läst", så att
    # kontrollen och stickprovet visar dem. De öppnas inte (ingen sha256),
    # har inga enheter och kräver ingen läsare. Posten skapas en gång.
    for rel in ej_lästa:
        d = aktuella.get(rel)
        if d is not None:
            if d["status"] == "saknas":
                d["status"] = "ej läst"
                händelse("tillbaka", f"tillbaka {d['id']}: {rel} finns i källmapparna igen")
            continue
        doc_id = f"D{nästa_nr:02d}"
        nästa_nr += 1
        filtyp = Path(rel).suffix.lower()
        dokument.append({
            "id": doc_id,
            "fil": rel,
            "filtyp": filtyp,
            "sha256": None,
            "omgång": nästa_omgång,
            "datum": datum,
            "typ": None,
            "roll": None,
            "status": "ej läst",
            "enheter": [],
        })
        händelse("ej läst", f"ej läst {doc_id}: {rel} (formatet {filtyp or 'utan filändelse'} stöds inte)")

    for d in försvunna:
        if d["status"] in ("aktiv", "ej läst"):
            d["status"] = "saknas"
            händelse("saknas", f"saknas {d['id']}: {d['fil']} finns inte längre i källmapparna")

    # En md-fil som saknas eller har ändrats efter konverteringen skapas om
    # ur den oförändrade källfilen, så att kontrollen mäter mot källan och
    # inte mot något en läsare skrivit. Det syns i loggen och på kommandoraden.
    for d in dokument:
        if d["status"] != "aktiv" or d["fil"] not in kvar or d["sha256"] != sha[d["fil"]]:
            continue
        md = mapp / "md" / f"{d['id']}.md"
        if md.is_file() and d.get("md_sha256") == _sha256(md):
            continue
        try:
            enheter_ = convert.to_units(rot / d["fil"])
            if not enheter_:
                raise ValueError("filen gav inga läsenheter")
        except ImportError:
            raise
        except Exception as fel:
            händelse("återställd", f"återställd {d['id']}: md/{d['id']}.md kunde inte skapas om: {_orsak(fel)}")
            continue
        skriv_md(d, enheter_)
        händelse(
            "återställd",
            f"återställd {d['id']}: md/{d['id']}.md saknades eller hade ändrats och "
            f"skapades om ur {d['fil']}",
        )

    _spara(mapp, manifest)
    _logga(mapp, datum, händelser)
    return Resultat(nya, händelser)


def uppdatera(källmappar: Path | list[Path], inläsning: Path, datum: str, *, rot: Path) -> list[str]:
    """Läser in nya och ändrade filer och returnerar id för de nya dokument som går att läsa.

    Sökvägarna sparas relativa projektroten rot, så att de är desamma i
    varje omgång oavsett vilka källmappar som anges. Ny sökväg ger nytt id
    (D01, D02, ...) i sorterad ordning, och alla nya i samma anrop får omgång = högsta befintliga + 1. Samma sökväg med ny
    sha256 ersätter det gamla dokumentet. Samma sha256 på ny sökväg är en
    flytt: ingen ny post, fil-fältet uppdateras. En fil som saknas blir
    "saknas". En fil som inte går att konvertera får en post med status
    "oläsbar", utan enheter, och ingår inte i returvärdet. Ett bibliotek som
    saknas (ImportError) avbryter hela körningen utan att något sparas, så att
    en miljöbrist inte låser filerna som oläsbara.
    """
    return _uppdatera(källmappar, inläsning, datum, rot).nya


# --- klassning och uppslag -----------------------------------------------


def klassa(inläsning: Path, doc_id: str, typ: str, roll: str) -> None:
    """Sätter typ (normerande, beskrivande) och roll (styrande, bakgrund)."""
    if typ not in TYPER:
        raise ValueError(f"Ogiltig typ {typ!r}. Giltiga värden: {', '.join(TYPER)}.")
    if roll not in ROLLER:
        raise ValueError(f"Ogiltig roll {roll!r}. Giltiga värden: {', '.join(ROLLER)}.")
    manifest = läs(inläsning)
    post = next((d for d in manifest["dokument"] if d["id"] == doc_id), None)
    if post is None:
        raise ValueError(f"Okänt dokument-id: {doc_id}")
    post["typ"], post["roll"] = typ, roll
    _spara(inläsning, manifest)
    _logga(
        inläsning,
        date.today().isoformat(),
        [Händelse("klassad", f"klassad {doc_id}: {typ}, {roll}")],
    )


_MARKERING = re.compile(r"^<!-- enhet: (\S+) \| .* -->$")


def enheter(inläsning: Path, doc_id: str) -> dict[str, tuple[str, bool]]:
    """Enhets-id -> (text, har_text) för ett dokument, läst ur md/{doc_id}.md.

    Texten delas vid markeringsraderna som convert.write_md skriver, och
    platshållaren "[ingen text]" blir "". har_text kommer ur manifest.json
    (en enhet som manifestet inte känner räknas om med convert.has_text).
    Ett oläsbart dokument har ingen md-fil och ger en tom dict.
    """
    post = next((d for d in läs(inläsning)["dokument"] if d["id"] == doc_id), None)
    if post is None:
        raise ValueError(f"Okänt dokument-id: {doc_id}")
    har_text = {e["id"]: e["har_text"] for e in post["enheter"]}
    sökväg = Path(inläsning) / "md" / f"{doc_id}.md"
    if not post["enheter"] and not sökväg.exists():
        return {}

    resultat: dict[str, tuple[str, bool]] = {}
    nuvarande: str | None = None
    rader: list[str] = []

    def avsluta() -> None:
        if nuvarande is None:
            return
        text = "\n".join(rader).strip()
        if text == convert.INGEN_TEXT:
            text = ""
        resultat[nuvarande] = (text, har_text.get(nuvarande, convert.has_text(text)))

    # split("\n"), inte splitlines(): texten kan innehålla tecken som splitlines delar vid.
    for rad in sökväg.read_text(encoding="utf-8").split("\n"):
        träff = _MARKERING.match(rad)
        if träff and träff.group(1).startswith(f"{doc_id}-"):
            avsluta()
            nuvarande, rader = träff.group(1), []
        elif nuvarande is not None:
            rader.append(rad)
    avsluta()
    return resultat


# --- kommandorad ---------------------------------------------------------


def _datum(värde: str) -> str:
    try:
        return date.fromisoformat(värde).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"datum ska vara ÅÅÅÅ-MM-DD, fick {värde!r}") from None


def _argument() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="manifest.py", description="Manifest, omgångar och klassning för inläsningen."
    )
    sub = p.add_subparsers(dest="kommando", required=True)

    def mappar(s: argparse.ArgumentParser) -> None:
        s.add_argument("inläsning", type=Path, help="inläsningsmappen")
        s.add_argument("källmappar", type=Path, nargs="+", metavar="källmapp",
                       help="en eller flera källmappar under projektroten")
        s.add_argument("--rot", type=Path, required=True,
                       help="projektroten; sökvägarna i manifestet sparas relativa den")

    s = sub.add_parser("lista", help="listar filer som skulle läsas, utan att öppna dem")
    mappar(s)

    s = sub.add_parser("uppdatera", help="läser in nya och ändrade filer")
    mappar(s)
    s.add_argument("--datum", type=_datum, default=None, help="ÅÅÅÅ-MM-DD, standard dagens datum")

    s = sub.add_parser("klassa", help="sätter typ och roll på ett dokument")
    s.add_argument("inläsning", type=Path)
    s.add_argument("doc_id")
    s.add_argument("--typ", required=True, help="normerande eller beskrivande")
    s.add_argument("--roll", required=True, help="styrande eller bakgrund")
    return p


# Importnamn som skiljer sig från pip-paketets namn.
_PIP_PAKET = {"docx": "python-docx", "pptx": "python-pptx"}


def main(argv: list[str] | None = None) -> int:
    args = _argument().parse_args(argv)
    try:
        if args.kommando == "lista":
            läsbara, ej_lästa = _sök(args.källmappar, args.inläsning, args.rot)
            for rel in läsbara:
                print(rel)
            print(f"Antal filer: {len(läsbara)}")
            print()
            print(f"Läses inte, formatet stöds inte: {len(ej_lästa)}")
            for rel in ej_lästa:
                print(rel)
        elif args.kommando == "uppdatera":
            datum = args.datum or date.today().isoformat()
            res = _uppdatera(args.källmappar, args.inläsning, datum, args.rot)
            print(f"Nya dokument: {', '.join(res.nya)}" if res.nya else "Inga nya dokument.")
            for h in res.händelser:
                if h.typ not in ("ny", "klassad"):
                    print(h.text)
        else:
            klassa(args.inläsning, args.doc_id, args.typ, args.roll)
            print(f"Klassade {args.doc_id}: {args.typ}, {args.roll}")
    except TeamsytaError as fel:
        print(f"Stopp: {fel}", file=sys.stderr)
        return 2
    except ImportError as fel:
        modul = fel.name or str(fel)
        paket = _PIP_PAKET.get(modul.split(".")[0], modul)
        print(
            f"Fel: biblioteket {modul} saknas, så filerna kunde inte läsas och "
            f"inget sparades. Installera det med: pip install {paket}",
            file=sys.stderr,
        )
        return 1
    except (OSError, ValueError) as fel:
        print(f"Fel: {fel}", file=sys.stderr)
        return 1
    return 0


def _utf8_utdata() -> None:
    """All utdata som UTF-8, som scripts/read_office.py, så å, ä, ö klarar en pipe."""
    if hasattr(sys.stdout, "buffer"):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "buffer"):
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


if __name__ == "__main__":
    _utf8_utdata()
    sys.exit(main())
