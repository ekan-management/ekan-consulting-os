import io

import pdfplumber
import pytest
from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

from convert import SUPPORTED, UnsupportedFormat, Unit, has_text, to_units, write_md


# --- PDF ---------------------------------------------------------------


def test_pdf_en_enhet_per_sida(tmp_path, make_pdf):
    p = tmp_path / "a.pdf"
    p.write_bytes(make_pdf(["Första sidan om ersättning", "Andra sidan om avgifter"]))
    units = to_units(p)
    assert [u.suffix for u in units] == ["s001", "s002"]
    assert "ersättning" in units[0].text and units[1].etikett == "sida 2"


def test_pdf_sida_utan_text_markeras(tmp_path, make_pdf):
    p = tmp_path / "b.pdf"
    p.write_bytes(make_pdf(["Text på sidan ett som är lång nog", ""]))
    assert [u.har_text for u in to_units(p)] == [True, False]


def test_pdf_fixturen_ger_å_ä_ö_parenteser_och_flera_rader(make_pdf):
    # Kontroll av själva handskrivna PDF:en, inte av convert.
    data = make_pdf(["Åsa på Öland (äldre) \\ båt\nandra raden"])
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        text = pdf.pages[0].extract_text()
    assert text == "Åsa på Öland (äldre) \\ båt\nandra raden"


def test_versal_filändelse_stöds(tmp_path, make_pdf):
    p = tmp_path / "C.PDF"
    p.write_bytes(make_pdf(["Sida ett med tillräckligt mycket text"]))
    assert [u.suffix for u in to_units(p)] == ["s001"]


# --- PPTX --------------------------------------------------------------


def test_pptx_en_enhet_per_bild_med_anteckningar(tmp_path, make_pptx):
    p = make_pptx(
        [
            ("Bild ett om verksamhetens uppdrag", None),
            ("Bild två om måltider", "Talaranteckning om matning"),
        ]
    )
    units = to_units(p)
    assert [(u.suffix, u.etikett) for u in units] == [("b001", "bild 1"), ("b002", "bild 2")]
    assert "Talaranteckning om matning" in units[1].text
    assert "Bild två om måltider" in units[1].text
    # Anteckningen kommer efter bildens text.
    assert units[1].text.index("måltider") < units[1].text.index("matning")
    assert "Talaranteckning" not in units[0].text


def test_pptx_läser_tabeller_och_grupperade_former(tmp_path):
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    bild = prs.slides.add_slide(prs.slide_layouts[6])
    tabell = bild.shapes.add_table(2, 2, Inches(1), Inches(1), Inches(4), Inches(1)).table
    for r, rad in enumerate([["Nivå", "Timpris"], ["Senior", "1 200 kr"]]):
        for c, cell in enumerate(rad):
            tabell.cell(r, c).text = cell
    grupp = bild.shapes.add_group_shape()
    grupp.shapes.add_textbox(Inches(1), Inches(4), Inches(3), Inches(1)).text_frame.text = (
        "Text i grupp"
    )
    p = tmp_path / "t.pptx"
    prs.save(p)

    (enhet,) = to_units(p)
    assert "Nivå | Timpris" in enhet.text
    assert "Senior | 1 200 kr" in enhet.text
    assert "Text i grupp" in enhet.text


def test_pptx_sammanslagen_tabellcell_upprepas_inte(tmp_path):
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    bild = prs.slides.add_slide(prs.slide_layouts[6])
    tabell = bild.shapes.add_table(2, 3, Inches(1), Inches(1), Inches(6), Inches(1)).table
    tabell.cell(0, 0).text = "Kostnad"
    tabell.cell(0, 0).merge(tabell.cell(0, 1))
    tabell.cell(0, 2).text = "Pris"
    for c, text in enumerate(["a", "b", "c"]):
        tabell.cell(1, c).text = text
    p = tmp_path / "m.pptx"
    prs.save(p)
    (enhet,) = to_units(p)
    assert enhet.text.split("\n") == ["Kostnad | Pris", "a | b | c"]


# --- DOCX --------------------------------------------------------------


def test_docx_delas_vid_rubrik(tmp_path, make_docx):
    p = make_docx(
        [
            ("Heading 1", "Rubrik 1"),
            ("Normal", "Första stycket"),
            ("Normal", "Andra stycket"),
            ("Heading 2", "Rubrik 2"),
            ("Normal", "Ett stycke till"),
        ]
    )
    units = to_units(p)
    assert [u.suffix for u in units] == ["a001", "a002"]
    assert [u.etikett for u in units] == ["avsnitt 1", "avsnitt 2"]
    assert "Första stycket" in units[0].text and "Andra stycket" in units[0].text
    assert units[0].text.startswith("Rubrik 1")
    assert "Ett stycke till" in units[1].text and "Första stycket" not in units[1].text


def test_docx_delas_efter_60_stycken(tmp_path, make_docx):
    p = make_docx([("Normal", f"Stycke nummer {i}") for i in range(130)])
    units = to_units(p)
    assert len(units) == 3
    assert [u.text.count("\n") + 1 for u in units] == [60, 60, 10]


def test_docx_lokaliserade_rubrikstilar_delar(tmp_path, make_docx):
    p = make_docx(
        [
            ("Rubrik 1", "Inledning"),
            ("Normal", "Text under inledningen"),
            ("Rubrik 1", "Bakgrund"),
            ("Normal", "Text under bakgrunden"),
        ]
    )
    assert len(to_units(p)) == 2


def test_docx_rubrik_direkt_efter_rubrik_ger_ingen_tom_enhet(tmp_path, make_docx):
    p = make_docx(
        [
            ("Heading 1", "Kapitel"),
            ("Heading 2", "Underkapitel"),
            ("Normal", "Text under underkapitlet"),
        ]
    )
    (enhet,) = to_units(p)
    assert "Kapitel" in enhet.text and "Text under underkapitlet" in enhet.text


def test_docx_text_före_första_rubriken_blir_egen_enhet(tmp_path, make_docx):
    p = make_docx(
        [
            ("Normal", "Förord utan rubrik"),
            ("Heading 1", "Kapitel ett"),
            ("Normal", "Kapitelstext"),
        ]
    )
    units = to_units(p)
    assert len(units) == 2 and units[0].text == "Förord utan rubrik"


def test_docx_tabeller_läses_i_dokumentordning_som_rader(tmp_path, make_docx):
    p = make_docx(
        [
            ("Normal", "Före tabellen"),
            ("tabell", [["Nivå", "Timpris"], ["Senior", "1 200 kr"]]),
            ("Normal", "Efter tabellen"),
        ]
    )
    (enhet,) = to_units(p)
    assert enhet.text.split("\n") == [
        "Före tabellen",
        "Nivå | Timpris",
        "Senior | 1 200 kr",
        "Efter tabellen",
    ]


def test_docx_sammanslagna_celler_upprepas_inte(tmp_path):
    from docx import Document

    doc = Document()
    tabell = doc.add_table(rows=2, cols=3)
    tabell.cell(0, 0).text = "Rubrikcell"
    tabell.cell(0, 0).merge(tabell.cell(0, 1))  # vågrät sammanslagning
    tabell.cell(0, 2).text = "C"
    tabell.cell(1, 0).text = "A"
    tabell.cell(1, 1).text = "B"
    tabell.cell(1, 2).text = "C2"
    p = tmp_path / "m.docx"
    doc.save(p)
    (enhet,) = to_units(p)
    assert enhet.text.split("\n") == ["Rubrikcell | C", "A | B | C2"]


def test_docx_lodrät_sammanslagning_ger_text_bara_på_första_raden(tmp_path):
    from docx import Document

    doc = Document()
    tabell = doc.add_table(rows=2, cols=2)
    tabell.cell(0, 0).text = "Nivå"
    tabell.cell(0, 0).merge(tabell.cell(1, 0))  # lodrät sammanslagning
    tabell.cell(0, 1).text = "Pris ett"
    tabell.cell(1, 1).text = "Pris två"
    p = tmp_path / "v.docx"
    doc.save(p)
    (enhet,) = to_units(p)
    assert enhet.text.split("\n") == ["Nivå | Pris ett", " | Pris två"]


def test_docx_tomma_stycken_räknas_inte(tmp_path, make_docx):
    p = make_docx([("Normal", ""), ("Normal", "Text"), ("Normal", "   ")])
    (enhet,) = to_units(p)
    assert enhet.text == "Text"


# docx med spårade ändringar, innehållskontroller och fält. python-docx ser inte
# text i w:ins, w:sdt och w:fldSimple, så XML:en byggs för hand.

_W = nsdecls("w")
_MC = 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
_REV = 'w:id="1" w:author="Kund" w:date="2026-01-01T00:00:00Z"'


def _el(xml: str):
    return parse_xml(xml)


def _infogad(text: str):
    return _el(f"<w:ins {_W} {_REV}><w:r><w:t>{text}</w:t></w:r></w:ins>")


def _borttagen(text: str):
    return _el(f"<w:del {_W} {_REV}><w:r><w:delText>{text}</w:delText></w:r></w:del>")


def _kontroll_i_stycke(text: str):
    return _el(f"<w:sdt {_W}><w:sdtPr/><w:sdtContent><w:r><w:t>{text}</w:t></w:r></w:sdtContent></w:sdt>")


def _kontroll_runt(doc, *block):
    """Flyttar stycken och tabeller (som redan ligger sist i dokumentet) in i
    en innehållskontroll på kroppsnivå, som Word använder för försättsblad."""
    sdt = _el(f"<w:sdt {_W}><w:sdtPr/><w:sdtContent/></w:sdt>")
    innehåll = sdt[1]
    for b in block:
        innehåll.append(b._element)
    doc.element.body.insert(len(doc.element.body) - 1, sdt)  # före w:sectPr


def test_docx_läser_infogad_text_men_inte_borttagen(tmp_path):
    doc = Document()
    p = doc.add_paragraph("Vanlig text. ")
    p._p.append(_infogad("INFOGAD TEXT"))
    p._p.append(_borttagen("BORTTAGEN TEXT"))
    p._p.append(_el(f"<w:r {_W}><w:t xml:space=\"preserve\"> Slut.</w:t></w:r>"))
    # Flyttad text: källan är borttagen, målet finns kvar.
    p._p.append(_el(f"<w:moveFrom {_W} {_REV}><w:r><w:t> FLYTTAD BORT</w:t></w:r></w:moveFrom>"))
    p._p.append(_el(f"<w:moveTo {_W} {_REV}><w:r><w:t> FLYTTAD HIT</w:t></w:r></w:moveTo>"))
    sökväg = tmp_path / "ins.docx"
    doc.save(sökväg)
    (enhet,) = to_units(sökväg)
    assert enhet.text == "Vanlig text. INFOGAD TEXT Slut. FLYTTAD HIT"


def test_docx_läser_innehållskontroll_och_fält_i_stycket(tmp_path):
    doc = Document()
    p = doc.add_paragraph("Före ")
    p._p.append(_kontroll_i_stycke("TEXT I KONTROLL"))
    p._p.append(
        _el(f'<w:fldSimple {_W} w:instr=" DATE "><w:r><w:t> FÄLTTEXT</w:t></w:r></w:fldSimple>')
    )
    sökväg = tmp_path / "sdt.docx"
    doc.save(sökväg)
    (enhet,) = to_units(sökväg)
    assert enhet.text == "Före TEXT I KONTROLL FÄLTTEXT"


def test_docx_fältkoder_läses_inte_men_fältresultatet_läses(tmp_path):
    doc = Document()
    p = doc.add_paragraph()
    p._p.append(_el(f'<w:r {_W}><w:fldChar w:fldCharType="begin"/></w:r>'))
    p._p.append(_el(f"<w:r {_W}><w:instrText> TOC \\o 1-3 </w:instrText></w:r>"))
    p._p.append(_el(f'<w:r {_W}><w:fldChar w:fldCharType="separate"/></w:r>'))
    p._p.append(_el(f"<w:r {_W}><w:t>Innehåll sida 3</w:t></w:r>"))
    p._p.append(_el(f'<w:r {_W}><w:fldChar w:fldCharType="end"/></w:r>'))
    sökväg = tmp_path / "fält.docx"
    doc.save(sökväg)
    (enhet,) = to_units(sökväg)
    assert enhet.text == "Innehåll sida 3"


def test_docx_öppnar_innehållskontroll_på_kroppsnivå(tmp_path):
    doc = Document()
    doc.add_paragraph("Före")
    rubrik = doc.add_paragraph("Försättsblad", style="Heading 1")
    stycke = doc.add_paragraph("TEXT I INNEHÅLLSKONTROLL")
    tabell = doc.add_table(rows=1, cols=2)
    tabell.cell(0, 0).text = "Nivå"
    tabell.cell(0, 1).text = "Pris"
    _kontroll_runt(doc, rubrik, stycke, tabell)
    doc.add_paragraph("Efter")
    sökväg = tmp_path / "kropp.docx"
    doc.save(sökväg)

    units = to_units(sökväg)
    # Rubriken i kontrollen delar avsnittet som om den låg i kroppen.
    assert [u.suffix for u in units] == ["a001", "a002"]
    assert units[0].text == "Före"
    assert units[1].text.split("\n") == [
        "Försättsblad",
        "TEXT I INNEHÅLLSKONTROLL",
        "Nivå | Pris",
        "Efter",
    ]


def test_docx_läser_infogad_text_i_tabellcell_men_inte_borttagen(tmp_path):
    doc = Document()
    tabell = doc.add_table(rows=1, cols=2)
    tabell.cell(0, 0).text = "Vanlig"
    cellstycke = tabell.cell(0, 1).paragraphs[0]
    cellstycke._p.append(_infogad("INFOGAD I CELL"))
    cellstycke._p.append(_borttagen("BORTTAGEN I CELL"))
    sökväg = tmp_path / "cell.docx"
    doc.save(sökväg)
    (enhet,) = to_units(sökväg)
    assert enhet.text == "Vanlig | INFOGAD I CELL"


def test_docx_textruta_ger_ingen_dubblett_av_reservinnehållet(tmp_path):
    # Word skriver textrutor som mc:AlternateContent med samma text i Choice
    # och Fallback. Förenklad XML.
    doc = Document()
    p = doc.add_paragraph("Brödtext")
    ruta = (
        "<w:txbxContent><w:p><w:r><w:t>RUTRAD ETT</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>RUTRAD TVÅ</w:t></w:r></w:p></w:txbxContent>"
    )
    p._p.append(
        _el(
            f'<w:r {_W} {_MC}><mc:AlternateContent><mc:Choice Requires="wps">{ruta}</mc:Choice>'
            f"<mc:Fallback>{ruta}</mc:Fallback></mc:AlternateContent></w:r>"
        )
    )
    sökväg = tmp_path / "ruta.docx"
    doc.save(sökväg)
    (enhet,) = to_units(sökväg)
    assert enhet.text.count("RUTRAD ETT") == 1
    # Stycken i rutan hålls isär med radbrytning.
    assert "RUTRAD ETT\nRUTRAD TVÅ" in enhet.text


def test_docx_tabb_och_radbrytning_i_stycke_bevaras(tmp_path):
    doc = Document()
    p = doc.add_paragraph()
    p.add_run("a\tb")
    p.add_run().add_break()
    p.add_run("c")
    sökväg = tmp_path / "tabb.docx"
    doc.save(sökväg)
    (enhet,) = to_units(sökväg)
    assert enhet.text == "a\tb\nc"


# --- XLSX --------------------------------------------------------------


def test_xlsx_en_enhet_per_flik(tmp_path, make_xlsx):
    p = make_xlsx(
        {
            "Taxor": [["Nivå", "Timpris"], ["Senior", 1200], ["Junior", 800.5]],
            "Nivåer": [["Senior", "Mer än fem års erfarenhet"]],
        }
    )
    units = to_units(p)
    assert [u.suffix for u in units] == ["f001", "f002"]
    assert [u.etikett for u in units] == ["flik Taxor", "flik Nivåer"]
    assert units[0].text.split("\n") == [
        "Nivå\tTimpris",
        "Senior\t1200",
        "Junior\t800.5",
    ]


def test_xlsx_delas_efter_200_rader_med_riktiga_radnummer(tmp_path, make_xlsx):
    rader = [[f"Rad {i}", i] for i in range(1, 451)]
    p = make_xlsx({"Data": rader})
    units = to_units(p)
    assert [u.suffix for u in units] == ["f001", "f002", "f003"]
    assert [u.etikett for u in units] == [
        "flik Data, rad 1–200",
        "flik Data, rad 201–400",
        "flik Data, rad 401–450",
    ]


def test_xlsx_hoppar_över_tomma_rader_men_behåller_radnummer(tmp_path, make_xlsx):
    p = make_xlsx({"Luckor": [["A", 1], [None, None], [None, None], ["B", 2]]})
    (enhet,) = to_units(p)
    assert enhet.text.split("\n") == ["A\t1", "B\t2"]


def test_xlsx_tom_flik_blir_enhet_utan_text(tmp_path, make_xlsx):
    p = make_xlsx({"Tom": [], "Full": [["Något med tillräckligt mycket text"]]})
    units = to_units(p)
    assert [(u.etikett, u.har_text) for u in units] == [
        ("flik Tom", False),
        ("flik Full", True),
    ]


def test_xlsx_felaktig_måttangivelse_kapar_inte_raderna(tmp_path, make_xlsx):
    import re
    import zipfile

    ok = make_xlsx({"Fel": [[f"Rad {i}", i] for i in range(1, 6)]}, name="ok.xlsx")
    fel = tmp_path / "fel.xlsx"
    with zipfile.ZipFile(ok) as src, zipfile.ZipFile(fel, "w") as ut:
        for namn in src.namelist():
            data = src.read(namn)
            if namn == "xl/worksheets/sheet1.xml":
                # Vissa program skriver en måttangivelse som bara täcker A1.
                data = re.sub(rb'<dimension ref="[^"]*"\s*/>', b'<dimension ref="A1"/>', data)
            ut.writestr(namn, data)
    (enhet,) = to_units(fel)
    assert enhet.text.count("\n") == 4


def test_xlsx_flik_utan_rubrik_i_första_raden_behåller_kolumner(tmp_path, make_xlsx):
    p = make_xlsx({"K": [[None, "B1"], ["A2", None, "C2"]]})
    (enhet,) = to_units(p)
    assert enhet.text.split("\n") == ["\tB1", "A2\t\tC2"]


# --- txt, vtt, md --------------------------------------------------------


def test_txt_60_rader(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("\n".join(f"Rad {i}" for i in range(1, 62)), encoding="utf-8")
    units = to_units(p)
    assert [u.suffix for u in units] == ["r001", "r002"]
    assert [u.etikett for u in units] == ["rad 1–60", "rad 61–61"]
    assert units[1].text == "Rad 61"


def test_txt_avslutande_radbrytning_ger_ingen_extra_rad(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("\n".join(f"Rad {i}" for i in range(1, 61)) + "\n", encoding="utf-8")
    assert len(to_units(p)) == 1


def test_vtt_och_md_stöds(tmp_path):
    v = tmp_path / "a.vtt"
    v.write_text("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nHej alla\n", encoding="utf-8")
    m = tmp_path / "a.md"
    m.write_text("# Rubrik\n\nBrödtext\n", encoding="utf-8")
    assert to_units(v)[0].suffix == "r001" and "Hej alla" in to_units(v)[0].text
    assert to_units(m)[0].suffix == "r001" and "Brödtext" in to_units(m)[0].text


def test_txt_faller_tillbaka_på_cp1252(tmp_path):
    p = tmp_path / "gammal.txt"
    p.write_bytes("Ersättning för måltider på Öland".encode("cp1252"))
    assert to_units(p)[0].text == "Ersättning för måltider på Öland"


def test_txt_utf8_med_bom_tappar_bom(tmp_path):
    p = tmp_path / "bom.vtt"
    p.write_bytes("﻿WEBVTT\n".encode("utf-8"))
    assert to_units(p)[0].text == "WEBVTT"


@pytest.mark.parametrize("kodning", ["utf-16-le", "utf-16-be"])
@pytest.mark.parametrize("ändelse", [".txt", ".vtt", ".md"])
def test_text_med_utf16_bom_läses_som_utf16(tmp_path, kodning, ändelse):
    # Anteckningar och äldre transkriberingsverktyg sparar ibland UTF-16 med BOM.
    text = "Ersättning för måltider på Öland\nAndra raden"
    bom = "﻿".encode(kodning)
    p = tmp_path / f"t{ändelse}"
    p.write_bytes(bom + text.encode(kodning))
    units = to_units(p)
    assert units[0].text == text
    assert units[0].etikett == "rad 1–2"


def test_has_text_räknar_inte_cid_koder():
    # pdfplumber ger (cid:NN) för tecken som typsnittet inte kan avkoda.
    assert has_text("(cid:12)(cid:3)(cid:45) (cid:67)(cid:89)") is False
    assert has_text("(cid:1)" * 40 + " Sida 3") is False  # nästan bara cid-koder
    assert has_text("(cid:1) Ersättning per utförd timme") is True


def test_pdf_sida_med_bara_cid_koder_är_utan_text(tmp_path, make_pdf):
    p = tmp_path / "cid.pdf"
    p.write_bytes(make_pdf(["(cid:12)(cid:3)(cid:45)(cid:67)(cid:89)(cid:4)", "Riktig text på sidan två här"]))
    units = to_units(p)
    assert "(cid:12)" in units[0].text  # texten behålls i enheten
    assert [u.har_text for u in units] == [False, True]


def test_tom_txt_blir_en_enhet_utan_text(tmp_path):
    p = tmp_path / "tom.txt"
    p.write_bytes(b"")
    units = to_units(p)
    assert [(u.suffix, u.har_text) for u in units] == [("r001", False)]


# --- format och har_text -------------------------------------------------


def test_okänt_format(tmp_path):
    p = tmp_path / "x.png"
    p.write_bytes(b"\x89PNG")
    with pytest.raises(UnsupportedFormat):
        to_units(p)


def test_supported_är_exakt_de_sju_formaten():
    assert SUPPORTED == {".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".vtt", ".md"}


def test_har_text_gränsen_är_tjugo_tecken_utan_blanksteg():
    assert has_text("a" * 20) is True
    assert has_text("a" * 19) is False
    assert has_text("a b\n\t " * 7 + "abcdef") is True  # 14 + 6 = 20 tecken
    assert has_text("") is False
    assert has_text("   \n\t ") is False


def test_unit_är_en_dataclass_med_fyra_fält():
    u = Unit(suffix="s001", etikett="sida 1", text="x", har_text=False)
    assert (u.suffix, u.etikett, u.text, u.har_text) == ("s001", "sida 1", "x", False)


# --- write_md ------------------------------------------------------------


def test_write_md_markerar_enheter(tmp_path, make_pdf):
    p = tmp_path / "a.pdf"
    p.write_bytes(make_pdf(["Sida ett med tillräckligt mycket text"]))
    write_md("D01", to_units(p), tmp_path / "D01.md")
    assert "<!-- enhet: D01-s001 | sida 1 -->" in (tmp_path / "D01.md").read_text(
        encoding="utf-8"
    )


def test_write_md_exakt_format_text_följd_av_tom_rad(tmp_path):
    units = [
        Unit("s001", "sida 1", "Första sidan om ersättning", True),
        Unit("s002", "sida 2", "", False),
        Unit("s003", "sida 3", "Sida 3", False),
    ]
    mål = tmp_path / "md" / "D07.md"  # mappen skapas
    write_md("D07", units, mål)
    assert mål.read_bytes().decode("utf-8") == (
        "<!-- enhet: D07-s001 | sida 1 -->\n"
        "Första sidan om ersättning\n"
        "\n"
        "<!-- enhet: D07-s002 | sida 2 -->\n"
        "[ingen text]\n"
        "\n"
        "<!-- enhet: D07-s003 | sida 3 -->\n"
        "Sida 3\n"
        "\n"
    )


def test_write_md_skriver_utf8_med_radslut_lf(tmp_path):
    mål = tmp_path / "x.md"
    write_md("D01", [Unit("r001", "rad 1–60", "Åsa på Öland\nnästa rad", True)], mål)
    rå = mål.read_bytes()
    assert b"\r" not in rå
    assert "rad 1–60".encode("utf-8") in rå and "Åsa på Öland".encode("utf-8") in rå


def test_write_md_skyddar_markeringsraden_mot_fliknamn_med_kommentarslut(tmp_path):
    mål = tmp_path / "x.md"
    write_md("D01", [Unit("f001", "flik a-->b", "text", False)], mål)
    markering = mål.read_text(encoding="utf-8").split("\n")[0]
    assert markering.count("-->") == 1 and markering.endswith("-->")


def test_write_md_av_riktig_docx_går_att_läsa_tillbaka(tmp_path, make_docx):
    p = make_docx([("Heading 1", "Inledning"), ("Normal", "Text om ersättning")])
    write_md("D02", to_units(p), tmp_path / "D02.md")
    md = (tmp_path / "D02.md").read_text(encoding="utf-8")
    assert "<!-- enhet: D02-a001 | avsnitt 1 -->" in md
    assert "Text om ersättning" in md
