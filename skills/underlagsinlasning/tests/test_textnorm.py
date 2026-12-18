import unicodedata

import pytest

from textnorm import contains, normalize, word_count

MJUKT_BINDESTRECK = "\N{SOFT HYPHEN}"


def test_nfd_matchar_nfc():
    assert contains("Förslag på ersättning", unicodedata.normalize("NFD", "på ersättning"))


def test_nfd_i_källtexten_matchar_nfc_i_citatet():
    # PDF:er ger ibland o + kombinerande trema i stället för ö.
    nfd_text = unicodedata.normalize("NFD", "Förslag på ersättning")
    assert nfd_text != "Förslag på ersättning"
    assert contains(nfd_text, "på ersättning")


def test_avstavning_vid_radbrytning():
    assert contains("timpris för ersätt-\nning till utförare", "ersättning till utförare")


def test_avstavning_med_blanksteg_efter_radbrytningen():
    assert normalize("ersätt-\n  ning") == "ersättning"


def test_avstavning_med_windowsradbrytning():
    assert normalize("ersätt-\r\nning") == "ersättning"


def test_sammansatt_ord_med_bindestreck_vid_radbrytning():
    # "HR-\nenheten" kan vara avstavning eller sammansättning. Citatet
    # "HR-enheten" ska hittas, och normalize slår fortfarande ihop avstavning.
    assert contains("chef på HR-\nenheten i dag", "HR-enheten")
    assert contains("chef på IT-\r\n  chefen", "IT-chefen")
    assert normalize("HR-\nenheten") == "HRenheten"


def test_avstavat_ord_matchar_fortfarande_med_variant_för_bindestreck():
    assert contains("timpris för ersätt-\nning", "ersättning")
    assert contains("timpris för ersätt-\nning", "timpris för ersättning")


def test_sammansatt_ord_hittas_inte_i_fel_text():
    assert not contains("chef på HR-\nenheten i dag", "HR-avdelningen")


def test_bindestreck_utan_radbrytning_bevaras():
    assert normalize("e-post och IT-chef") == "e-post och IT-chef"


def test_bindestreck_före_siffra_efter_radbrytning_bevaras():
    # Bara bokstav-bindestreck-radbrytning-bokstav slås ihop.
    assert normalize("bilaga A-\n2") == "bilaga A- 2"


def test_blanksteg_och_radbrytningar_kollapsar():
    assert contains("tre\n\n  veckomöten   per", "tre veckomöten per")


def test_hårt_blanksteg_kollapsar():
    assert normalize("tre\N{NO-BREAK SPACE}veckomöten") == "tre veckomöten"


def test_typografiska_citattecken():
    assert normalize("”jättedåligt”") == '"jättedåligt"'


@pytest.mark.parametrize(
    "tecken",
    [
        "\N{RIGHT DOUBLE QUOTATION MARK}",
        "\N{LEFT DOUBLE QUOTATION MARK}",
        "\N{DOUBLE LOW-9 QUOTATION MARK}",
        "\N{LEFT-POINTING DOUBLE ANGLE QUOTATION MARK}",
        "\N{RIGHT-POINTING DOUBLE ANGLE QUOTATION MARK}",
    ],
)
def test_alla_dubbla_citattecken_blir_raka(tecken):
    assert normalize(f"{tecken}x{tecken}") == '"x"'


@pytest.mark.parametrize(
    "tecken",
    ["\N{RIGHT SINGLE QUOTATION MARK}", "\N{LEFT SINGLE QUOTATION MARK}"],
)
def test_enkla_citattecken_blir_raka(tecken):
    assert normalize(f"it{tecken}s") == "it's"


def test_mjukt_bindestreck_tas_bort():
    assert normalize(f"ersätt{MJUKT_BINDESTRECK}ning") == "ersättning"


def test_mjukt_bindestreck_före_radbrytning_slås_ihop():
    # PDF-extraktion lämnar ofta det mjuka bindestrecket kvar före radbrytningen.
    assert normalize(f"ersätt{MJUKT_BINDESTRECK}\nning") == "ersättning"


def test_unicode_bindestreck_blir_vanligt_bindestreck():
    assert normalize("e\N{HYPHEN}post") == "e-post"


def test_olöstbart_bindestreck_blir_vanligt_bindestreck():
    assert normalize("e\N{NON-BREAKING HYPHEN}post") == "e-post"


def test_unicode_bindestreck_vid_radbrytning_slås_ihop():
    assert normalize("ersätt\N{HYPHEN}\nning") == "ersättning"


def test_nollbreddsmellanrum_tas_bort():
    assert normalize("ersätt\N{ZERO WIDTH SPACE}ning") == "ersättning"


def test_bom_tas_bort():
    assert normalize("\N{ZERO WIDTH NO-BREAK SPACE}ersättning") == "ersättning"


def test_versaler_bevaras():
    assert not contains("Brukare", "brukare")


def test_ordantal():
    assert word_count("  en  två\ntre ") == 3


def test_ordantal_tom_sträng():
    assert word_count("") == 0
    assert word_count("  \n ") == 0


def test_ordantal_efter_normalisering():
    # Avstavade ord räknas som ett ord.
    assert word_count("ersätt-\nning till utförare") == 3


def test_contains_hittar_inte_annan_text():
    assert not contains("tre veckomöten per månad", "fyra veckomöten")


# --- ligaturer (slutgranskningen B13) ------------------------------------


@pytest.mark.parametrize(
    "ligatur, bokstäver",
    [
        ("\ufb00", "ff"),
        ("\ufb01", "fi"),
        ("\ufb02", "fl"),
        ("\ufb03", "ffi"),
        ("\ufb04", "ffl"),
        ("\ufb05", "st"),
        ("\ufb06", "st"),
    ],
)
def test_ligaturer_blir_bokstäver(ligatur, bokstäver):
    assert normalize(f"a{ligatur}b") == f"a{bokstäver}b"


def test_citat_utan_ligatur_hittas_i_källa_med_ligatur():
    # PDF:er med typografiska ligaturer ger "ﬁnns" och "eﬀekt" i texten.
    källa = "Det \ufb01nns en e\ufb00ekt av \ufb02ödet"
    assert contains(källa, "Det finns en effekt av flödet")
    assert contains("Det finns en effekt", "Det \ufb01nns en e\ufb00ekt")
    assert word_count("\ufb01nns e\ufb00ekt") == 2
