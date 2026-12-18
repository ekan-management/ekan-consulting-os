import builtins
import io
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

import convert
from manifest import TeamsytaError, enheter, klassa, lista, läs, main, uppdatera

SKRIPT = Path(__file__).resolve().parent.parent / "scripts" / "manifest.py"


@pytest.fixture
def miljö(tmp_path):
    """(källmapp, inläsning): källmappen finns, inläsningen skapas av skriptet."""
    källa = tmp_path / "underlag"
    källa.mkdir()
    return källa, tmp_path / "inläsning"


def skriv_pdf(make_pdf, sökväg, sidor):
    sökväg.parent.mkdir(parents=True, exist_ok=True)
    sökväg.write_bytes(make_pdf(sidor))
    return sökväg


def dok(inläsning, doc_id):
    return next(d for d in läs(inläsning)["dokument"] if d["id"] == doc_id)


def logg(inläsning):
    return (inläsning / "logg.md").read_text(encoding="utf-8")


A_SIDOR = ["Första sidan i dokument A med text", "Andra sidan i dokument A med text"]
B_SIDOR = ["Första sidan i dokument B med text"]


# --- omgångar ----------------------------------------------------------


def test_första_omgången(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)

    assert uppdatera(källa, inl, "2026-12-10", rot=källa.parent) == ["D01", "D02"]

    d1 = dok(inl, "D01")
    assert (d1["fil"], d1["omgång"], d1["datum"]) == ("underlag/a.pdf", 1, "2026-12-10")
    assert (d1["typ"], d1["roll"], d1["status"]) == (None, None, "aktiv")
    assert re.fullmatch(r"[0-9a-f]{64}", d1["sha256"])
    assert d1["enheter"] == [
        {"id": "D01-s001", "etikett": "sida 1", "har_text": True},
        {"id": "D01-s002", "etikett": "sida 2", "har_text": True},
    ]
    assert dok(inl, "D02")["omgång"] == 1
    md = (inl / "md" / "D01.md").read_text(encoding="utf-8")
    assert "<!-- enhet: D01-s001 | sida 1 -->" in md
    assert (inl / "md" / "D02.md").exists()
    assert "ny D01: underlag/a.pdf" in logg(inl)


def test_andra_omgången_läser_bara_nya(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)
    före = läs(inl)["dokument"]
    md_före = {n: (inl / "md" / n).stat().st_mtime_ns for n in ("D01.md", "D02.md")}

    skriv_pdf(make_pdf, källa / "c.pdf", ["Tredje dokumentet med lite text"])
    skriv_pdf(make_pdf, källa / "d.pdf", ["Fjärde dokumentet med lite text"])
    assert uppdatera(källa, inl, "2026-12-17", rot=källa.parent) == ["D03", "D04"]

    efter = läs(inl)["dokument"]
    assert efter[:2] == före  # D01 och D02 orörda
    # Alla nya i samma anrop får samma omgång, högsta befintliga + 1.
    assert [(d["omgång"], d["datum"]) for d in efter[2:]] == [(2, "2026-12-17")] * 2
    for n, mtid in md_före.items():
        assert (inl / "md" / n).stat().st_mtime_ns == mtid  # inte omskrivna

    assert uppdatera(källa, inl, "2026-12-18", rot=källa.parent) == []  # inget nytt, ingen ny omgång
    assert len(läs(inl)["dokument"]) == 4


def test_ändrad_fil_ersätter(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)

    skriv_pdf(make_pdf, källa / "a.pdf", ["Helt omskriven version av dokument A"])
    assert uppdatera(källa, inl, "2026-12-17", rot=källa.parent) == ["D03"]

    status = {d["id"]: d["status"] for d in läs(inl)["dokument"]}
    assert status == {"D01": "ersatt", "D02": "aktiv", "D03": "aktiv"}
    ny = dok(inl, "D03")
    assert (ny["fil"], ny["omgång"]) == ("underlag/a.pdf", 2)
    assert dok(inl, "D01")["fil"] == "underlag/a.pdf"  # den gamla versionen behåller sin post
    assert (inl / "md" / "D01.md").exists()  # och sina enheter, som ersatta
    assert "ersatt D01" in logg(inl) and "D03" in logg(inl)


def test_flyttad_fil_läses_inte_om(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)
    md_mtid = (inl / "md" / "D01.md").stat().st_mtime_ns

    (källa / "under").mkdir()
    (källa / "a.pdf").rename(källa / "under" / "a.pdf")
    assert uppdatera(källa, inl, "2026-12-17", rot=källa.parent) == []

    dokument = läs(inl)["dokument"]
    assert len(dokument) == 1
    assert dokument[0]["fil"] == "underlag/under/a.pdf"  # relativ, med snedstreck
    assert dokument[0]["status"] == "aktiv"
    assert (inl / "md" / "D01.md").stat().st_mtime_ns == md_mtid
    rad = next(r for r in logg(inl).splitlines() if "flyttad" in r)
    assert "D01" in rad and "a.pdf" in rad and "under/a.pdf" in rad


def test_borttagen_fil_saknas(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)

    (källa / "b.pdf").unlink()
    assert uppdatera(källa, inl, "2026-12-17", rot=källa.parent) == []
    assert dok(inl, "D01")["status"] == "aktiv"
    assert dok(inl, "D02")["status"] == "saknas"
    assert "saknas D02" in logg(inl)
    assert "saknas" in (inl / "manifest.md").read_text(encoding="utf-8")

    # Kommer samma fil tillbaka blir posten aktiv igen, utan ny post.
    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)
    assert uppdatera(källa, inl, "2026-12-24", rot=källa.parent) == []
    assert dok(inl, "D02")["status"] == "aktiv"
    assert len(läs(inl)["dokument"]) == 2


def test_samma_innehåll_på_ny_sökväg_utan_att_originalet_flyttats_är_dublett(
    miljö, make_pdf
):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)

    skriv_pdf(make_pdf, källa / "kopia.pdf", A_SIDOR)
    assert uppdatera(källa, inl, "2026-12-17", rot=källa.parent) == []
    assert [d["fil"] for d in läs(inl)["dokument"]] == ["underlag/a.pdf"]
    assert "dublett" in logg(inl) and "kopia.pdf" in logg(inl)


def test_två_lika_filer_i_samma_anrop_ger_en_post(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "b.pdf", A_SIDOR)
    assert uppdatera(källa, inl, "2026-12-10", rot=källa.parent) == ["D01"]
    assert len(läs(inl)["dokument"]) == 1


# --- oläsbara filer ------------------------------------------------------


def test_trasig_pdf_blir_oläsbar(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    (källa / "trasig.pdf").write_bytes(b"\x00\xffinte en pdf")

    assert uppdatera(källa, inl, "2026-12-10", rot=källa.parent) == ["D01"]  # inget att läsa i D02

    d = dok(inl, "D02")
    assert (d["fil"], d["status"], d["enheter"]) == ("underlag/trasig.pdf", "oläsbar", [])
    assert d["omgång"] == 1 and d["datum"] == "2026-12-10"
    assert re.fullmatch(r"[0-9a-f]{64}", d["sha256"])
    assert not (inl / "md" / "D02.md").exists()
    assert dok(inl, "D01")["status"] == "aktiv"  # övriga filer påverkas inte
    rad = next(r for r in logg(inl).splitlines() if "oläsbar" in r)
    assert "D02" in rad and "trasig.pdf" in rad and "PdfminerException" in rad
    assert "\n" not in rad
    assert re.search(r"\| D02 \| underlag/trasig\.pdf \| 1 \| – \| – \| oläsbar \| 0 \| 0 \|",
                     (inl / "manifest.md").read_text(encoding="utf-8"))

    # Oförändrad fil: ingen ny post vid nästa körning.
    assert uppdatera(källa, inl, "2026-12-17", rot=källa.parent) == []
    assert len(läs(inl)["dokument"]) == 2

    # En reparerad fil ersätter den oläsbara posten.
    skriv_pdf(make_pdf, källa / "trasig.pdf", ["Nu en hel pdf med lite text"])
    assert uppdatera(källa, inl, "2026-12-24", rot=källa.parent) == ["D03"]
    assert dok(inl, "D02")["status"] == "ersatt"
    assert dok(inl, "D03")["status"] == "aktiv"


def test_pptx_utan_bilder_blir_oläsbar(miljö):
    källa, inl = miljö
    from pptx import Presentation

    Presentation().save(källa / "tom.pptx")
    assert convert.to_units(källa / "tom.pptx") == []  # förutsättningen

    assert uppdatera(källa, inl, "2026-12-10", rot=källa.parent) == []
    d = dok(inl, "D01")
    assert (d["status"], d["enheter"]) == ("oläsbar", [])
    rad = next(r for r in logg(inl).splitlines() if "oläsbar" in r)
    assert "D01" in rad and "tom.pptx" in rad and "inga läsenheter" in rad
    assert not (inl / "md" / "D01.md").exists()


def test_okänt_format_som_ändå_kommit_in_blir_oläsbar(miljö, make_pdf, monkeypatch):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)

    def kasta(path):
        raise convert.UnsupportedFormat(f"Formatet stöds inte: {path.name}")

    monkeypatch.setattr(convert, "to_units", kasta)
    assert uppdatera(källa, inl, "2026-12-10", rot=källa.parent) == []
    assert dok(inl, "D01")["status"] == "oläsbar"
    assert "UnsupportedFormat" in logg(inl)


@pytest.mark.parametrize(
    "modul, paket", [("pdfplumber", "pdfplumber"), ("docx", "python-docx")]
)
def test_saknat_bibliotek_avbryter_utan_att_spara(
    miljö, make_pdf, monkeypatch, capsys, modul, paket
):
    """En miljöbrist är inte ett fel i filen: ingen post, ingen sha256 som låser den."""
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)
    riktig = convert.to_units

    def saknar(path):
        if path.name == "b.pdf":  # a.pdf konverteras före felet
            raise ModuleNotFoundError(f"No module named '{modul}'", name=modul)
        return riktig(path)

    monkeypatch.setattr(convert, "to_units", saknar)
    with pytest.raises(ModuleNotFoundError):
        uppdatera(källa, inl, "2026-12-10", rot=källa.parent)
    assert not (inl / "manifest.json").exists()
    assert not (inl / "manifest.md").exists()
    assert not (inl / "logg.md").exists()

    assert main(["uppdatera", str(inl), str(källa), "--rot", str(källa.parent)]) == 1
    fel = capsys.readouterr().err
    assert fel.startswith("Fel:") and modul in fel and f"pip install {paket}" in fel

    # Efter att biblioteket installerats läses filerna in som vanligt.
    monkeypatch.setattr(convert, "to_units", riktig)
    assert uppdatera(källa, inl, "2026-12-10", rot=källa.parent) == ["D01", "D02"]


def test_saknat_bibliotek_lämnar_ett_befintligt_manifest_orört(
    miljö, make_pdf, monkeypatch
):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)
    manifest_före = (inl / "manifest.json").read_text(encoding="utf-8")
    logg_före = logg(inl)

    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)

    def saknar(path):
        raise ImportError("No module named 'pdfplumber'")

    monkeypatch.setattr(convert, "to_units", saknar)
    with pytest.raises(ImportError):
        uppdatera(källa, inl, "2026-12-17", rot=källa.parent)
    assert (inl / "manifest.json").read_text(encoding="utf-8") == manifest_före
    assert logg(inl) == logg_före


# --- vad som hoppas över --------------------------------------------------


def test_hoppar_över_lås_dolda_och_okända_filer(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "~$b.pdf", B_SIDOR)
    skriv_pdf(make_pdf, källa / ".dold.pdf", B_SIDOR)
    skriv_pdf(make_pdf, källa / ".dolt" / "c.pdf", B_SIDOR)
    (källa / "film.mp4").write_bytes(b"\x00\x01")

    assert lista(källa, inl, rot=källa.parent) == [källa / "a.pdf"]
    assert uppdatera(källa, inl, "2026-12-10", rot=källa.parent) == ["D01"]
    # Låsfiler och dolda filer registreras inte. film.mp4 registreras som ej läst.
    assert [(d["fil"], d["status"]) for d in läs(inl)["dokument"]] == [
        ("underlag/a.pdf", "aktiv"),
        ("underlag/film.mp4", "ej läst"),
    ]

    # Filer som inte kan läsas står i loggen, en gång.
    assert "ej läst D02: underlag/film.mp4" in logg(inl)
    uppdatera(källa, inl, "2026-12-17", rot=källa.parent)
    assert logg(inl).count("film.mp4") == 1
    assert "~$b.pdf" not in logg(inl) and ".dold.pdf" not in logg(inl)


# --- filer i format som inte läses (slutgranskningen A1) -------------------


def test_fil_i_format_som_inte_stöds_registreras_som_ej_läst(miljö, make_pdf, monkeypatch):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    (källa / "protokoll.doc").write_bytes(b"\xd0\xcf\x11\xe0gammalt Word")
    (källa / "org.vsdx").write_bytes(b"PK\x03\x04")
    (källa / "README").write_bytes(b"utan filandelse i bytes")

    hashade = []
    riktig = __import__("manifest")._sha256

    def spåra(sökväg):
        hashade.append(Path(sökväg).name)
        return riktig(sökväg)

    monkeypatch.setattr("manifest._sha256", spåra)

    assert uppdatera(källa, inl, "2026-12-10", rot=källa.parent) == ["D01"]

    ej = [d for d in läs(inl)["dokument"] if d["status"] == "ej läst"]
    assert [(d["id"], d["fil"], d["filtyp"]) for d in ej] == [
        ("D02", "underlag/org.vsdx", ".vsdx"),
        ("D03", "underlag/protokoll.doc", ".doc"),
        ("D04", "underlag/README", ""),
    ]
    for d in ej:
        assert (d["enheter"], d["typ"], d["roll"], d["sha256"]) == ([], None, None, None)
        assert (d["omgång"], d["datum"]) == (1, "2026-12-10")
        assert not (inl / "md" / f"{d['id']}.md").exists()
    assert [n for n in hashade if not n.endswith(".md")] == ["a.pdf"]  # filer som inte läses öppnas inte
    assert "ej läst D03: underlag/protokoll.doc (formatet .doc stöds inte)" in logg(inl)
    assert "ej läst D04: underlag/README (formatet utan filändelse stöds inte)" in logg(inl)
    rad = next(r for r in (inl / "manifest.md").read_text(encoding="utf-8").splitlines()
               if r.startswith("| D03 "))
    assert "| ej läst | 0 | 0 |" in rad

    # Nästa omgång: ingen ny post och ingen ny loggrad.
    assert uppdatera(källa, inl, "2026-12-17", rot=källa.parent) == []
    assert len(läs(inl)["dokument"]) == 4
    assert logg(inl).count("protokoll.doc") == 1


def test_ej_läst_fil_som_försvinner_och_kommer_tillbaka(miljö):
    källa, inl = miljö
    (källa / "protokoll.doc").write_bytes(b"gammalt Word")
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)

    (källa / "protokoll.doc").unlink()
    uppdatera(källa, inl, "2026-12-17", rot=källa.parent)
    assert dok(inl, "D01")["status"] == "saknas"

    (källa / "protokoll.doc").write_bytes(b"gammalt Word")
    uppdatera(källa, inl, "2026-12-24", rot=källa.parent)
    assert dok(inl, "D01")["status"] == "ej läst"  # inte aktiv: filen är fortfarande oläst
    assert len(läs(inl)["dokument"]) == 1


@pytest.mark.skipif(sys.platform != "win32", reason="dolt-attributet finns på Windows")
def test_hoppar_över_filer_med_dolt_attribut(miljö, make_pdf):
    import ctypes

    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    dold = skriv_pdf(make_pdf, källa / "dold.pdf", B_SIDOR)
    assert ctypes.windll.kernel32.SetFileAttributesW(str(dold), 0x2)  # HIDDEN
    assert lista(källa, inl, rot=källa.parent) == [källa / "a.pdf"]


def test_inläsningsmappen_i_källmappen_läses_inte(tmp_path, make_pdf):
    källa = tmp_path / "underlag"
    inl = källa / "inläsning"
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)

    assert uppdatera(källa, inl, "2026-12-10", rot=källa.parent) == ["D01"]
    # md/D01.md, manifest.md och logg.md är .md-filer, som annars kan läsas.
    assert lista(källa, inl, rot=källa.parent) == [källa / "a.pdf"]
    assert uppdatera(källa, inl, "2026-12-17", rot=källa.parent) == []
    assert len(läs(inl)["dokument"]) == 1


def test_lista_ger_sorterade_filer_i_undermappar(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)
    skriv_pdf(make_pdf, källa / "under" / "c.pdf", ["Dokument C ligger i en undermapp"])
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    assert lista(källa, inl, rot=källa.parent) == [källa / "a.pdf", källa / "b.pdf", källa / "under" / "c.pdf"]
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)
    assert [d["fil"] for d in läs(inl)["dokument"]] == ["underlag/a.pdf", "underlag/b.pdf", "underlag/under/c.pdf"]


# --- datagrind: Teamsyta och ingen läsning i lista -------------------------


def test_teamsyta_stoppas(tmp_path):
    källa = tmp_path / "Ekan AB" / "Uppdrag"
    källa.mkdir(parents=True)
    with pytest.raises(TeamsytaError):
        lista(källa, tmp_path / "inläsning", rot=källa.parent)
    with pytest.raises(TeamsytaError):
        uppdatera(källa, tmp_path / "inläsning", "2026-12-10", rot=källa.parent)
    assert not (tmp_path / "inläsning").exists()  # inget skrevs


def test_teamsyta_som_undermapp_stoppas_utan_att_mappen_öppnas(tmp_path, make_pdf, monkeypatch):
    källa = tmp_path / "underlag"
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "ekan ab" / "hemlig.pdf", B_SIDOR)  # skiftläge spelar ingen roll

    öppnade = []
    riktig = os.scandir

    def spåra(sökväg="."):
        öppnade.append(str(sökväg))
        return riktig(sökväg)

    monkeypatch.setattr(os, "scandir", spåra)
    for anrop in (lambda: lista(källa, tmp_path / "inl", rot=källa.parent),
                  lambda: uppdatera(källa, tmp_path / "inl", "2026-12-10", rot=källa.parent)):
        with pytest.raises(TeamsytaError):
            anrop()
    assert not any("ekan ab" in s.lower() for s in öppnade)
    assert not (tmp_path / "inl").exists()


def test_teamsyta_gäller_bara_hela_segment(tmp_path, make_pdf):
    källa = tmp_path / "Ekan ABC" / "underlag"
    skriv_pdf(make_pdf, källa / "Ekan AB offert" / "a.pdf", A_SIDOR)
    assert lista(källa, tmp_path / "inl", rot=källa.parent) == [källa / "Ekan AB offert" / "a.pdf"]


def test_lista_öppnar_inga_filer(miljö, make_pdf, monkeypatch):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "under" / "b.pdf", B_SIDOR)

    def kasta(*args, **kwargs):
        raise AssertionError("lista får inte konvertera")

    monkeypatch.setattr(convert, "to_units", kasta)

    # Inte heller öppna en fil under källmappen, till exempel för att räkna hash.
    riktig_open = builtins.open

    def spärr(fil, *args, **kwargs):
        if isinstance(fil, (str, os.PathLike)) and str(källa) in str(fil):
            raise AssertionError(f"lista öppnade {fil}")
        return riktig_open(fil, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", spärr)
    monkeypatch.setattr(io, "open", spärr)

    assert lista(källa, inl, rot=källa.parent) == [källa / "a.pdf", källa / "under" / "b.pdf"]
    assert not inl.exists()  # lista skriver inte heller


def test_källmappen_måste_finnas(tmp_path):
    with pytest.raises(FileNotFoundError):
        uppdatera(tmp_path / "saknas", tmp_path / "inl", "2026-12-10", rot=tmp_path)
    assert not (tmp_path / "inl").exists()  # en felskriven sökväg får inte göra allt till "saknas"


# --- klassning ---------------------------------------------------------


def test_klassa(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)

    klassa(inl, "D01", "normerande", "styrande")

    assert (dok(inl, "D01")["typ"], dok(inl, "D01")["roll"]) == ("normerande", "styrande")
    assert (dok(inl, "D02")["typ"], dok(inl, "D02")["roll"]) == (None, None)
    manifest_md = (inl / "manifest.md").read_text(encoding="utf-8")
    rad = next(r for r in manifest_md.splitlines() if r.startswith("| D01 "))
    assert "normerande" in rad and "styrande" in rad
    assert "klassad D01" in logg(inl)

    för = (inl / "manifest.json").read_text(encoding="utf-8")
    for anrop in (
        lambda: klassa(inl, "D01", "normerande", "bakgrundsmaterial"),
        lambda: klassa(inl, "D01", "formell", "styrande"),
        lambda: klassa(inl, "D99", "normerande", "styrande"),
    ):
        with pytest.raises(ValueError):
            anrop()
    assert (inl / "manifest.json").read_text(encoding="utf-8") == för  # inget ändrades


# --- enheter och läs -----------------------------------------------------


def test_enheter_läses_ur_md(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", ["Första raden\nandra raden med åäö", ""])
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)

    e = enheter(inl, "D01")
    assert list(e) == ["D01-s001", "D01-s002"]
    text = convert.to_units(källa / "a.pdf")[0].text
    assert e["D01-s001"] == (text, True)
    assert "åäö" in text
    assert e["D01-s002"] == ("", False)  # platshållaren [ingen text] blir ""


def test_enheter_ger_texten_oförändrad_också_med_tomma_rader_och_markeringslika_rader(
    miljö,
):
    källa, inl = miljö
    rader = [f"Rad {i} med tillräckligt mycket text" for i in range(1, 131)]
    rader[4] = ""
    rader[5] = "<!-- enhet: D09-s001 | en annan enhet -->"
    (källa / "t.txt").write_text("\n".join(rader), encoding="utf-8")
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)

    förväntat = convert.to_units(källa / "t.txt")
    e = enheter(inl, "D01")
    assert list(e) == [f"D01-{u.suffix}" for u in förväntat] and len(e) == 3
    for u in förväntat:
        assert e[f"D01-{u.suffix}"] == (u.text.strip(), True)


def test_enheter_tar_har_text_ur_manifestet(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)
    assert enheter(inl, "D01")["D01-s001"][1] is True

    m = läs(inl)
    m["dokument"][0]["enheter"][0]["har_text"] = False
    (inl / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    assert enheter(inl, "D01")["D01-s001"][1] is False


def test_enheter_för_oläsbart_och_okänt_dokument(miljö, make_pdf):
    källa, inl = miljö
    (källa / "trasig.pdf").write_bytes(b"\x00\xffinte en pdf")
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)
    assert enheter(inl, "D01") == {}
    with pytest.raises(ValueError):
        enheter(inl, "D07")


def test_läs_utan_manifest(tmp_path):
    assert läs(tmp_path / "inläsning") == {"dokument": []}
    assert not (tmp_path / "inläsning").exists()


def test_manifest_json_skrivs_som_utf8_utan_escape(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "Åsa ärende.pdf", A_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)

    rå = (inl / "manifest.json").read_text(encoding="utf-8")
    assert '"fil": "underlag/Åsa ärende.pdf"' in rå and '"omgång": 1' in rå
    assert "\\u" not in rå
    assert rå.startswith('{\n  "dokument": [\n    {\n      "id": "D01"')
    assert "Åsa ärende.pdf" in (inl / "manifest.md").read_text(encoding="utf-8")


# --- kommandoraden -------------------------------------------------------


def kör(*args):
    return subprocess.run(
        [sys.executable, str(SKRIPT), *map(str, args)],
        capture_output=True,
        encoding="utf-8",
    )


def test_cli_lista_skriver_en_sökväg_per_rad_och_antal(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "under" / "b.pdf", B_SIDOR)
    skriv_pdf(make_pdf, källa / "Åsa ärende.pdf", B_SIDOR)

    res = kör("lista", inl, källa, "--rot", källa.parent)
    assert res.returncode == 0, res.stderr
    assert res.stdout.splitlines() == [
        "underlag/a.pdf",
        "underlag/under/b.pdf",
        "underlag/Åsa ärende.pdf",
        "Antal filer: 3",
        "",
        "Läses inte, formatet stöds inte: 0",
    ]
    assert not inl.exists()


def test_cli_lista_visar_filer_som_inte_läses_i_eget_avsnitt(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    (källa / "protokoll.doc").write_bytes(b"gammalt Word")
    (källa / "under" / "bild.png").parent.mkdir()
    (källa / "under" / "bild.png").write_bytes(b"\x89PNG")

    res = kör("lista", inl, källa, "--rot", källa.parent)
    assert res.returncode == 0, res.stderr
    assert res.stdout.splitlines() == [
        "underlag/a.pdf",
        "Antal filer: 1",
        "",
        "Läses inte, formatet stöds inte: 2",
        "underlag/protokoll.doc",
        "underlag/under/bild.png",
    ]
    assert not inl.exists()


# --- flera källmappar och projektrot (slutgranskningen A6) ----------------


@pytest.fixture
def projekt(tmp_path):
    """(rot, k40, k50): projektmapp med Ekans två underlagsmappar."""
    rot = tmp_path / "projekt"
    k40, k50 = rot / "40 Bakgrundsmaterial", rot / "50 Styrande dokument"
    k40.mkdir(parents=True)
    k50.mkdir()
    (rot / "CLAUDE.md").write_text("# Projekt\n", encoding="utf-8")
    return rot, k40, k50


def test_flera_källmappar_sparas_relativt_projektroten(projekt, make_pdf):
    rot, k40, k50 = projekt
    skriv_pdf(make_pdf, k40 / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, k50 / "under" / "b.pdf", B_SIDOR)
    inl = k40 / "inläsning"

    assert lista([k40, k50], inl, rot=rot) == [k40 / "a.pdf", k50 / "under" / "b.pdf"]
    assert uppdatera([k40, k50], inl, "2026-12-10", rot=rot) == ["D01", "D02"]
    assert [d["fil"] for d in läs(inl)["dokument"]] == [
        "40 Bakgrundsmaterial/a.pdf",
        "50 Styrande dokument/under/b.pdf",
    ]
    # CLAUDE.md i roten och inläsningens egna md-filer läses aldrig.
    assert "CLAUDE.md" not in (inl / "manifest.json").read_text(encoding="utf-8")

    # Stabilt mellan omgångar, också när mapparna ges i annan ordning.
    assert uppdatera([k50, k40], inl, "2026-12-17", rot=rot) == []
    assert len(läs(inl)["dokument"]) == 2
    assert "flyttad" not in logg(inl)


def test_överlappande_källmappar_ger_en_post_per_fil(projekt, make_pdf):
    rot, k40, _ = projekt
    skriv_pdf(make_pdf, k40 / "under" / "a.pdf", A_SIDOR)
    inl = rot / "inläsning"
    assert uppdatera([k40, k40 / "under", k40], inl, "2026-12-10", rot=rot) == ["D01"]
    assert len(läs(inl)["dokument"]) == 1


def test_projektroten_som_källmapp_avvisas(projekt, make_pdf):
    rot, k40, _ = projekt
    skriv_pdf(make_pdf, k40 / "a.pdf", A_SIDOR)
    inl = rot / "inläsning"
    for anrop in (lambda: lista([rot], inl, rot=rot),
                  lambda: uppdatera([k40, rot], inl, "2026-12-10", rot=rot)):
        with pytest.raises(ValueError, match="Projektroten"):
            anrop()
    assert not inl.exists()


def test_källmapp_utanför_projektroten_avvisas(projekt, tmp_path, make_pdf):
    rot, _, _ = projekt
    annan = tmp_path / "annat"
    skriv_pdf(make_pdf, annan / "a.pdf", A_SIDOR)
    with pytest.raises(ValueError, match="ligger inte under projektroten"):
        uppdatera([annan], rot / "inläsning", "2026-12-10", rot=rot)
    assert not (rot / "inläsning").exists()


def test_källmapp_i_inläsningsmappen_avvisas(projekt):
    rot, k40, _ = projekt
    inl = k40 / "inläsning"
    (inl / "md").mkdir(parents=True)
    with pytest.raises(ValueError, match="inläsningsmappen"):
        lista([inl / "md"], inl, rot=rot)


def test_teamsyta_i_en_av_källmapparna_eller_roten_stoppas(tmp_path, make_pdf):
    rot = tmp_path / "projekt"
    k40 = rot / "40 Bakgrundsmaterial"
    teams = rot / "Ekan AB" / "Uppdrag"
    skriv_pdf(make_pdf, k40 / "a.pdf", A_SIDOR)
    teams.mkdir(parents=True)
    with pytest.raises(TeamsytaError):
        uppdatera([k40, teams], rot / "inläsning", "2026-12-10", rot=rot)
    assert not (rot / "inläsning").exists()

    teamsrot = tmp_path / "Ekan AB" / "projekt"
    (teamsrot / "40").mkdir(parents=True)
    with pytest.raises(TeamsytaError):
        lista([teamsrot / "40"], tmp_path / "inl", rot=teamsrot)


def test_cli_flera_källmappar_och_rot(projekt, make_pdf):
    rot, k40, k50 = projekt
    skriv_pdf(make_pdf, k40 / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, k50 / "b.pdf", B_SIDOR)
    inl = k40 / "inläsning"

    res = kör("lista", inl, k40, k50, "--rot", rot)
    assert res.returncode == 0, res.stderr
    assert res.stdout.splitlines()[:3] == [
        "40 Bakgrundsmaterial/a.pdf",
        "50 Styrande dokument/b.pdf",
        "Antal filer: 2",
    ]

    res = kör("uppdatera", inl, k40, k50, "--rot", rot, "--datum", "2026-12-10")
    assert res.returncode == 0, res.stderr
    assert res.stdout.splitlines()[0] == "Nya dokument: D01, D02"

    res = kör("uppdatera", inl, k40, "--rot", rot, "--datum", "2026-12-17")
    assert "saknas D02: 50 Styrande dokument/b.pdf" in res.stdout  # bara 40 angavs

    res = kör("uppdatera", inl, rot, "--rot", rot)
    assert res.returncode == 1
    assert "Fel:" in res.stderr and "Projektroten" in res.stderr

    res = kör("uppdatera", inl, k40)  # --rot saknas
    assert res.returncode == 2 and "--rot" in res.stderr


def test_cli_uppdatera_och_klassa(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    skriv_pdf(make_pdf, källa / "b.pdf", B_SIDOR)
    (källa / "trasig.pdf").write_bytes(b"\x00\xffinte en pdf")
    (källa / "film.mp4").write_bytes(b"\x00")

    res = kör("uppdatera", inl, källa, "--rot", källa.parent, "--datum", "2026-12-10")
    assert res.returncode == 0, res.stderr
    rader = res.stdout.splitlines()
    assert rader[0] == "Nya dokument: D01, D02"
    assert any(r.startswith("oläsbar D03: underlag/trasig.pdf") for r in rader)
    assert any(r.startswith("ej läst D04: underlag/film.mp4") for r in rader)
    assert dok(inl, "D01")["datum"] == "2026-12-10"

    (källa / "b.pdf").unlink()
    res = kör("uppdatera", inl, källa, "--rot", källa.parent, "--datum", "2026-12-17")
    assert res.stdout.splitlines()[0] == "Inga nya dokument."
    assert "saknas D02" in res.stdout

    res = kör("klassa", inl, "D01", "--typ", "normerande", "--roll", "styrande")
    assert res.returncode == 0, res.stderr
    assert (dok(inl, "D01")["typ"], dok(inl, "D01")["roll"]) == ("normerande", "styrande")

    res = kör("klassa", inl, "D01", "--typ", "normerande", "--roll", "bakgrundsmaterial")
    assert res.returncode == 1
    assert "Fel:" in res.stderr and "bakgrund" in res.stderr


def test_cli_uppdatera_flytt_visas(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    kör("uppdatera", inl, källa, "--rot", källa.parent, "--datum", "2026-12-10")
    (källa / "under").mkdir()
    (källa / "a.pdf").rename(källa / "under" / "a.pdf")
    res = kör("uppdatera", inl, källa, "--rot", källa.parent)
    assert "flyttad D01: underlag/a.pdf -> underlag/under/a.pdf" in res.stdout


def test_cli_datum_utan_flagga_är_dagens(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    före = date.today().isoformat()
    res = kör("uppdatera", inl, källa, "--rot", källa.parent)
    efter = date.today().isoformat()
    assert res.returncode == 0, res.stderr
    assert dok(inl, "D01")["datum"] in {före, efter}


def test_cli_utan_pdfplumber_ger_exitkod_1_och_sparar_inget(miljö, make_pdf):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    # None i sys.modules gör att import pdfplumber misslyckas som om det saknades.
    kod = (
        "import sys; sys.modules['pdfplumber'] = None; "
        f"sys.path.insert(0, {str(SKRIPT.parent)!r}); import manifest; "
        "manifest._utf8_utdata(); sys.exit(manifest.main(sys.argv[1:]))"  # som __main__
    )
    res = subprocess.run(
        [sys.executable, "-c", kod, "uppdatera", str(inl), str(källa), "--rot", str(källa.parent)],
        capture_output=True,
        encoding="utf-8",
    )
    assert res.returncode == 1
    assert res.stdout == ""
    assert "Fel:" in res.stderr and "pip install pdfplumber" in res.stderr
    assert not (inl / "manifest.json").exists()


def test_cli_teamsyta_ger_exitkod_2_och_svenskt_meddelande(tmp_path):
    källa = tmp_path / "Ekan AB" / "Uppdrag"
    källa.mkdir(parents=True)
    for kommando in ("lista", "uppdatera"):
        res = kör(kommando, tmp_path / "inläsning", källa, "--rot", källa.parent)
        assert res.returncode == 2
        assert res.stdout == ""
        assert "Teamsyta" in res.stderr and "Ekan AB" in res.stderr
        assert "projektmappen" in res.stderr


def test_cli_saknad_källmapp_ger_exitkod_1(tmp_path):
    res = kör("uppdatera", tmp_path / "inl", tmp_path / "saknas", "--rot", tmp_path)
    assert res.returncode == 1
    assert "Fel:" in res.stderr and "Källmappen" in res.stderr


def test_cli_ogiltigt_datum(miljö):
    källa, inl = miljö
    res = kör("uppdatera", inl, källa, "--rot", källa.parent, "--datum", "10 december")
    assert res.returncode == 2
    assert "ÅÅÅÅ-MM-DD" in res.stderr


# --- md-filens hash (slutgranskningen A2) ----------------------------------


def test_md_filens_sha256_sparas_i_manifestet(miljö, make_pdf):
    import hashlib

    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    (källa / "trasig.pdf").write_bytes(b"\x00\xffinte en pdf")
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)

    förväntad = hashlib.sha256((inl / "md" / "D01.md").read_bytes()).hexdigest()
    assert dok(inl, "D01")["md_sha256"] == förväntad
    assert dok(inl, "D02")["md_sha256"] is None  # oläsbar: ingen md-fil


@pytest.mark.parametrize("skada", ["ändra", "ta bort"])
def test_uppdatera_skapar_om_ändrad_eller_saknad_md_ur_källan(miljö, make_pdf, skada):
    källa, inl = miljö
    skriv_pdf(make_pdf, källa / "a.pdf", A_SIDOR)
    uppdatera(källa, inl, "2026-12-10", rot=källa.parent)
    md = inl / "md" / "D01.md"
    original = md.read_bytes()
    if skada == "ändra":
        md.write_text(md.read_text(encoding="utf-8").replace("Första", "Sista"), encoding="utf-8")
    else:
        md.unlink()

    assert uppdatera(källa, inl, "2026-12-17", rot=källa.parent) == []
    assert md.read_bytes() == original
    assert len(läs(inl)["dokument"]) == 1
    rad = next(r for r in logg(inl).splitlines() if "återställd" in r)
    assert "D01" in rad and "md/D01.md" in rad
