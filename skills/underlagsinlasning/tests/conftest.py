import sys
from pathlib import Path

import pytest

# Skripten importerar varandra som toppnivåmoduler (import textnorm),
# så scripts/ läggs först i sökvägen.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def _pdf_sträng(text: str) -> bytes:
    """Kodar text som PDF-sträng: cp1252 (= WinAnsiEncoding, samma som latin-1
    för å, ä, ö) med parenteser och snedstreck escapade."""
    data = text.encode("cp1252")
    data = data.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
    return b"(" + data + b")"


def _bygg_pdf(pages: list[str]) -> bytes:
    """Handskriven minimal PDF: katalog, sidträd, ett Helvetica-typsnitt med
    /WinAnsiEncoding och en innehållsström per sida. En tom sträng ger en sida
    utan text. Radbrytning i en sidtext ("\\n") ger flera textrader."""
    objekt: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids ["
        + b" ".join(b"%d 0 R" % (4 + 2 * i) for i in range(len(pages)))
        + b"] /Count %d >>" % len(pages),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica"
        b" /Encoding /WinAnsiEncoding >>",
    ]
    for i, sida in enumerate(pages):
        sidnr, strömnr = 4 + 2 * i, 5 + 2 * i
        objekt.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842]"
            b" /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % strömnr
        )
        if sida == "":
            ström = b""
        else:
            rader = [b"BT", b"/F1 12 Tf", b"14 TL", b"72 770 Td"]
            for j, rad in enumerate(sida.split("\n")):
                if j:
                    rader.append(b"T*")
                rader.append(_pdf_sträng(rad) + b" Tj")
            rader.append(b"ET")
            ström = b"\n".join(rader)
        objekt.append(
            b"<< /Length %d >>\nstream\n" % len(ström) + ström + b"\nendstream"
        )
        assert len(objekt) == strömnr  # objektnumren stämmer med Kids/Contents

    pdf = bytearray(b"%PDF-1.4\n")
    offset = []
    for nr, innehåll in enumerate(objekt, start=1):
        offset.append(len(pdf))
        pdf += b"%d 0 obj\n" % nr + innehåll + b"\nendobj\n"
    xref = len(pdf)
    pdf += b"xref\n0 %d\n" % (len(objekt) + 1)
    pdf += b"0000000000 65535 f \n"
    for o in offset:
        pdf += b"%010d 00000 n \n" % o
    pdf += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objekt) + 1)
    pdf += b"startxref\n%d\n%%%%EOF\n" % xref
    return bytes(pdf)


@pytest.fixture
def make_pdf():
    """Fabrik: make_pdf(pages: list[str]) -> bytes."""
    return _bygg_pdf


@pytest.fixture
def make_docx(tmp_path):
    """Fabrik: make_docx(items, name="a.docx") -> Path.

    items är en lista med (stil, text). Stilen är ett stilnamn, till exempel
    "Normal", "Heading 1" eller "Rubrik 1" (saknad stil skapas). Ett objekt
    med stilen "tabell" har en lista rader (lista med celltexter) i stället
    för text och blir en tabell på den platsen i dokumentet.
    """
    from docx import Document
    from docx.enum.style import WD_STYLE_TYPE

    def fabrik(items, name="a.docx"):
        doc = Document()
        for stil, innehåll in items:
            if stil == "tabell":
                rader = innehåll
                tabell = doc.add_table(rows=len(rader), cols=len(rader[0]))
                for r, rad in enumerate(rader):
                    for c, cell in enumerate(rad):
                        tabell.cell(r, c).text = cell
                continue
            try:
                doc.styles[stil]
            except KeyError:
                doc.styles.add_style(stil, WD_STYLE_TYPE.PARAGRAPH)
            doc.add_paragraph(innehåll, style=stil)
        sökväg = tmp_path / name
        doc.save(sökväg)
        return sökväg

    return fabrik


@pytest.fixture
def make_pptx(tmp_path):
    """Fabrik: make_pptx(slides, name="a.pptx") -> Path.

    slides är en lista med (bildtext, anteckningstext eller None).
    """
    from pptx import Presentation
    from pptx.util import Inches

    def fabrik(slides, name="a.pptx"):
        prs = Presentation()
        tom = prs.slide_layouts[6]  # Blank
        for text, anteckning in slides:
            bild = prs.slides.add_slide(tom)
            ruta = bild.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(2))
            ruta.text_frame.text = text
            if anteckning is not None:
                bild.notes_slide.notes_text_frame.text = anteckning
        sökväg = tmp_path / name
        prs.save(sökväg)
        return sökväg

    return fabrik


@pytest.fixture
def make_xlsx(tmp_path):
    """Fabrik: make_xlsx(sheets, name="a.xlsx") -> Path.

    sheets är en dict från fliknamn till en lista rader (lista med cellvärden).
    """
    from openpyxl import Workbook

    def fabrik(sheets, name="a.xlsx"):
        wb = Workbook()
        wb.remove(wb.active)
        for fliknamn, rader in sheets.items():
            ws = wb.create_sheet(fliknamn)
            for rad in rader:
                ws.append(rad)
        sökväg = tmp_path / name
        wb.save(sökväg)
        return sökväg

    return fabrik
