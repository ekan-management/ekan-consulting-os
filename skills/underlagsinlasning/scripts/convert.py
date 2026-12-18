"""Konvertering av källfiler till läsenheter.

Varje fil delas i numrerade enheter som en läsare kan öppna och kvittera
var för sig: en sida (pdf), en bild (pptx), ett avsnitt (docx), en flik
(xlsx) eller 60 rader (txt, vtt, md). to_units delar, write_md skriver
enheterna till markdown med en markeringsrad per enhet. Manifestet mäter
täckningen mot de enhets-id som markeringsraderna ger.

Biblioteken för pdf, docx, pptx och xlsx importeras först när formatet
läses, så att en import av convert (till exempel för SUPPORTED) inte kräver
alla fyra.
"""

import re
from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path

SUPPORTED = {".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".vtt", ".md"}

# Enhetsstorlekar (beslutade i uppgift 2).
RADER_PER_TEXTENHET = 60
STYCKEN_PER_AVSNITT = 60
RADER_PER_FLIKENHET = 200

# En enhet har text när den har minst så här många tecken som inte är blanksteg.
MIN_TECKEN_MED_TEXT = 20

# Platshållare i md-filen för en enhet utan text.
INGEN_TEXT = "[ingen text]"


class UnsupportedFormat(Exception):
    """Filändelsen finns inte i SUPPORTED."""


@dataclass
class Unit:
    """En läsenhet. suffix är till exempel "s003" och etikett "sida 3"."""

    suffix: str
    etikett: str
    text: str
    har_text: bool


# pdfplumber skriver (cid:NN) för tecken som typsnittet inte kan avkoda.
_CID_KOD = re.compile(r"\(cid:\d+\)")


def has_text(text: str) -> bool:
    """Sant om texten har minst 20 tecken som inte är blanksteg, cid-koder oräknade.

    En sida som nästan bara består av (cid:NN) har ingen text som går att läsa
    eller citera och blir otäckt. Enhetens text behåller koderna. Samma regel
    används när manifestet läser tillbaka enheterna ur md-filen.
    """
    return len(re.sub(r"\s+", "", _CID_KOD.sub("", text))) >= MIN_TECKEN_MED_TEXT


def _enhet(suffix: str, etikett: str, text: str) -> Unit:
    return Unit(suffix=suffix, etikett=etikett, text=text, har_text=has_text(text))


def _en_rad(text: str) -> str:
    """Slår ihop all inre radbrytning och alla blanksteg till ett mellanslag."""
    return " ".join(text.split())


# --- pdf -----------------------------------------------------------------


def _pdf_enheter(path: Path) -> list[Unit]:
    import pdfplumber

    enheter = []
    with pdfplumber.open(path) as pdf:
        for nr, sida in enumerate(pdf.pages, start=1):
            try:
                text = sida.extract_text() or ""
            except Exception:
                # En sida som inte går att tolka blir en enhet utan text, så
                # att den rapporteras som otäckt i stället för att stoppa
                # hela filen.
                text = ""
            enheter.append(_enhet(f"s{nr:03d}", f"sida {nr}", text))
    return enheter


# --- pptx ----------------------------------------------------------------


def _pptx_former(former, delar: list[str]) -> None:
    """Samlar text ur textramar och tabeller, i grupper också."""
    from pptx.shapes.group import GroupShape

    for form in former:
        if isinstance(form, GroupShape):
            _pptx_former(form.shapes, delar)
        elif getattr(form, "has_table", False) and form.has_table:
            for rad in form.table.rows:
                # Hoppar över celler som en vågrät sammanslagning täcker.
                celler = [_en_rad(c.text) for c in rad.cells if not c._tc.hMerge]
                if any(celler):
                    delar.append(" | ".join(celler))
        elif form.has_text_frame:
            # <a:br> blir lodrät tabb i python-pptx.
            text = form.text_frame.text.replace("\v", "\n").strip()
            if text:
                delar.append(text)


def _pptx_enheter(path: Path) -> list[Unit]:
    from pptx import Presentation

    enheter = []
    for nr, bild in enumerate(Presentation(str(path)).slides, start=1):
        delar: list[str] = []
        _pptx_former(bild.shapes, delar)
        text = "\n".join(delar)
        if bild.has_notes_slide and bild.notes_slide.notes_text_frame is not None:
            anteckning = bild.notes_slide.notes_text_frame.text.replace("\v", "\n").strip()
            if anteckning:
                # Talaranteckningar kommer efter bildens egen text.
                text = f"{text}\n\n{anteckning}" if text else anteckning
        enheter.append(_enhet(f"b{nr:03d}", f"bild {nr}", text))
    return enheter


# --- docx ----------------------------------------------------------------

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"

# Text under de här elementen finns inte i dokumentet: borttagen eller flyttad
# bort text i spårade ändringar, och reservinnehållet i mc:AlternateContent
# (Word skriver samma textruta både i Choice och i Fallback).
_UTANFÖR_TEXTEN = {_W + "del", _W + "moveFrom", _MC + "Fallback"}


def _styckestext(p) -> str:
    """All text under ett w:p i dokumentordning.

    python-docx läser bara runs som ligger direkt under stycket eller i en
    hyperlänk. Här läses alla runs, så att text i spårade infogningar
    (w:ins), innehållskontroller (w:sdt) och enkla fält (w:fldSimple) kommer
    med. Fältkoder (w:instrText) är inte text och läses inte. Ett stycke i en
    textruta hålls isär från omgivningen med radbrytning.
    """
    delar = []
    föregående = p
    for run in p.iter(_W + "r"):
        if any(a.tag in _UTANFÖR_TEXTEN for a in run.iterancestors()):
            continue
        eget = next(run.iterancestors(_W + "p"))
        if eget is not föregående:
            delar.append("\n")
        föregående = eget
        delar.append(run.text)
    return "".join(delar)


def _block(förälder):
    """Stycken (w:p) och tabeller (w:tbl) under förälder i dokumentordning.

    En innehållskontroll (w:sdt, till exempel ett försättsblad eller en
    innehållsförteckning) öppnas, så att dess stycken och tabeller behandlas
    som om de låg direkt i kroppen.
    """
    for barn in förälder:
        if barn.tag in (_W + "p", _W + "tbl"):
            yield barn
        elif barn.tag == _W + "sdt":
            innehåll = barn.find(_W + "sdtContent")
            if innehåll is not None:
                yield from _block(innehåll)


def _celltext(tc) -> str:
    """Cellens text: dess stycken (kapslade tabeller läses inte), på en rad."""
    return _en_rad(" ".join(_styckestext(p) for p in _block(tc) if p.tag == _W + "p"))


def _är_rubrik(stycke) -> bool:
    """Rubrikstilar heter Heading n, eller Rubrik n i lokaliserade filer."""
    stil = stycke.style
    namn = (stil.name or "") if stil is not None else ""
    return namn.lower().startswith(("heading", "rubrik"))


def _docx_tabellrader(tabell) -> list[str]:
    """Varje tabellrad som en rad med ' | ' mellan cellerna."""
    sedda = set()
    rader = []
    for rad in tabell.rows:
        celler = []
        föregående = None
        for cell in rad.cells:
            tc = cell._tc
            if tc is föregående:
                continue  # vågrät sammanslagning upprepar samma cell
            föregående = tc
            if tc in sedda:
                celler.append("")  # lodrät sammanslagning: bara första raden har text
            else:
                sedda.add(tc)
                celler.append(_celltext(tc))
        if any(celler):
            rader.append(" | ".join(celler))
    return rader


def _docx_enheter(path: Path) -> list[Unit]:
    """Delar vid rubrikstil och efter högst 60 stycken.

    Ett stycke är ett icke-tomt stycke eller en tabellrad. Text i spårade
    infogningar, innehållskontroller och fält läses, borttagen text läses
    inte (se _styckestext och _block). En rubrik inleder
    ett nytt avsnitt först när det pågående har brödtext, så att en rubrik
    direkt under en rubrik hamnar i samma avsnitt och inga avsnitt består av
    bara rubriker.
    """
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    enheter: list[Unit] = []
    rader: list[str] = []
    har_brödtext = False

    def avsluta() -> None:
        nonlocal rader, har_brödtext
        nr = len(enheter) + 1
        enheter.append(_enhet(f"a{nr:03d}", f"avsnitt {nr}", "\n".join(rader)))
        rader, har_brödtext = [], False

    doc = Document(str(path))
    for element in _block(doc.element.body):
        if element.tag == _W + "p":
            text = _styckestext(element).strip()
            poster = [(text, _är_rubrik(Paragraph(element, doc)))] if text else []
        else:
            poster = [(rad, False) for rad in _docx_tabellrader(Table(element, doc))]
        for text, rubrik in poster:
            if (rubrik and har_brödtext) or len(rader) >= STYCKEN_PER_AVSNITT:
                avsluta()
            rader.append(text)
            if not rubrik:
                har_brödtext = True

    if rader or not enheter:
        avsluta()
    return enheter


# --- xlsx ----------------------------------------------------------------


def _cellvärde(värde) -> str:
    if värde is None:
        return ""
    if isinstance(värde, float) and värde.is_integer():
        värde = int(värde)  # 1500.0 visas som 1500
    if isinstance(värde, datetime):
        värde = (
            värde.date().isoformat()
            if värde.time() == time(0)
            else värde.isoformat(sep=" ")
        )
    return _en_rad(str(värde))


def _xlsx_enheter(path: Path) -> list[Unit]:
    from openpyxl import load_workbook

    enheter: list[Unit] = []
    # data_only ger det värde Excel senast beräknade för en formel.
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        for flik in wb.worksheets:
            # Filens egen måttangivelse kan vara fel (A1) och kapar annars raderna.
            flik.reset_dimensions()
            rader: list[tuple[int, str]] = []  # (radnummer i fliken, rad)
            for radnr, värden in enumerate(
                flik.iter_rows(min_row=1, min_col=1, values_only=True), start=1
            ):
                celler = [_cellvärde(v) for v in värden]
                while celler and celler[-1] == "":
                    celler.pop()
                if celler:
                    rader.append((radnr, "\t".join(celler)))

            delar = [
                rader[i : i + RADER_PER_FLIKENHET]
                for i in range(0, len(rader), RADER_PER_FLIKENHET)
            ] or [[]]
            for del_ in delar:
                nr = len(enheter) + 1
                etikett = f"flik {flik.title}"
                if len(delar) > 1:
                    etikett += f", rad {del_[0][0]}–{del_[-1][0]}"
                text = "\n".join(rad for _, rad in del_)
                enheter.append(_enhet(f"f{nr:03d}", etikett, text))
    finally:
        wb.close()
    return enheter


# --- txt, vtt, md ----------------------------------------------------------


def _läs_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        # UTF-16 med BOM (Anteckningar, äldre transkriberingsverktyg). Kodeken
        # utf-16 läser byteordningen ur BOM:en och tar bort den.
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")  # -sig tar bort en eventuell BOM
    except UnicodeDecodeError:
        # Äldre Windows-filer. Fem byte saknar tecken i cp1252 och blir ersättningstecken.
        return data.decode("cp1252", errors="replace")


def _text_enheter(path: Path) -> list[Unit]:
    rader = re.split(r"\r\n|\r|\n", _läs_text(path))
    if rader[-1] == "":
        rader.pop()  # avslutande radbrytning är ingen egen rad
    if not rader:
        return [_enhet("r001", "rad 1–1", "")]  # tom fil
    enheter = []
    for start in range(0, len(rader), RADER_PER_TEXTENHET):
        del_ = rader[start : start + RADER_PER_TEXTENHET]
        nr = len(enheter) + 1
        etikett = f"rad {start + 1}–{start + len(del_)}"
        enheter.append(_enhet(f"r{nr:03d}", etikett, "\n".join(del_)))
    return enheter


# --- gränssnitt --------------------------------------------------------------

_LÄSARE = {
    ".pdf": _pdf_enheter,
    ".docx": _docx_enheter,
    ".pptx": _pptx_enheter,
    ".xlsx": _xlsx_enheter,
    ".txt": _text_enheter,
    ".vtt": _text_enheter,
    ".md": _text_enheter,
}


def to_units(path: Path) -> list[Unit]:
    """Delar en fil i läsenheter. Okänd filändelse ger UnsupportedFormat."""
    path = Path(path)
    ändelse = path.suffix.lower()
    if ändelse not in SUPPORTED:
        format_ = ändelse or "(ingen filändelse)"
        raise UnsupportedFormat(f"Formatet {format_} stöds inte: {path.name}")
    return _LÄSARE[ändelse](path)


def write_md(doc_id: str, units: list[Unit], target: Path) -> None:
    """Skriver enheterna till md.

    Varje enhet får markeringsraden `<!-- enhet: {doc_id}-{suffix} | {etikett} -->`,
    sin text och en tom rad. En enhet utan text får raden `[ingen text]`.
    Filen skrivs som UTF-8 med LF som radslut.
    """
    delar = []
    for u in units:
        # "-->" i ett fliknamn skulle avsluta kommentaren i förtid.
        etikett = _en_rad(u.etikett.replace("-->", "->"))
        text = u.text.replace("\r\n", "\n").replace("\r", "\n").strip()
        delar.append(f"<!-- enhet: {doc_id}-{u.suffix} | {etikett} -->\n{text or INGEN_TEXT}\n\n")
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(delar))
