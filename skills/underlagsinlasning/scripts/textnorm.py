"""Normalisering och sökning för citat- och ankarkontrollen.

Källtexten kommer ur PDF:er och Office-filer och har ofta annan normalform,
radbrytningar mitt i meningar och avstavade ord. Läsarnas citat är ordagranna
och skrivs som löpande text. Båda sidor normaliseras med samma funktion innan
de jämförs, så att ett riktigt citat hittas oavsett hur källan bröts.

Versaler ändras aldrig: "Brukare" och "brukare" är olika citat.
"""

import re
import unicodedata

# Specialtecken skrivs med Unicode-namn så att de syns i koden.
_MJUKT_BINDESTRECK = "\N{SOFT HYPHEN}"

# Tecken som byts mot ett enklare tecken, eller tas bort (None) innan
# avstavningen hanteras. » och « används som citattecken i bland annat danska
# och franska källor.
_TECKENBYTEN = str.maketrans(
    {
        # Typografiska citattecken blir raka.
        "\N{RIGHT DOUBLE QUOTATION MARK}": '"',
        "\N{LEFT DOUBLE QUOTATION MARK}": '"',
        "\N{DOUBLE LOW-9 QUOTATION MARK}": '"',
        "\N{LEFT-POINTING DOUBLE ANGLE QUOTATION MARK}": '"',
        "\N{RIGHT-POINTING DOUBLE ANGLE QUOTATION MARK}": '"',
        "\N{RIGHT SINGLE QUOTATION MARK}": "'",
        "\N{LEFT SINGLE QUOTATION MARK}": "'",
        # Unicode-bindestreck blir vanligt bindestreck.
        "\N{HYPHEN}": "-",
        "\N{NON-BREAKING HYPHEN}": "-",
        # Nollbreddstecken tas bort.
        "\N{ZERO WIDTH SPACE}": None,
        "\N{ZERO WIDTH NO-BREAK SPACE}": None,
        # Typografiska ligaturer (U+FB00–U+FB06) ur PDF:er blir sina bokstäver.
        # NFC delar inte upp dem. Långt s i U+FB05 blir vanligt s, eftersom en
        # läsare som skriver av ordet skriver "st".
        "\N{LATIN SMALL LIGATURE FF}": "ff",
        "\N{LATIN SMALL LIGATURE FI}": "fi",
        "\N{LATIN SMALL LIGATURE FL}": "fl",
        "\N{LATIN SMALL LIGATURE FFI}": "ffi",
        "\N{LATIN SMALL LIGATURE FFL}": "ffl",
        "\N{LATIN SMALL LIGATURE LONG S T}": "st",
        "\N{LATIN SMALL LIGATURE ST}": "st",
    }
)

# Bindestreck eller mjukt bindestreck följt av radbrytning (och valfria
# blanksteg) mellan två bokstäver. Det mjuka bindestrecket ingår här eftersom
# PDF-extraktion ofta lämnar det kvar precis före radbrytningen.
# [^\W\d_] är "bokstav" i Unicode, så å, ä och ö ingår.
_AVSTAVNING = re.compile(
    r"(?<=[^\W\d_])([-" + _MJUKT_BINDESTRECK + r"])[^\S\n]*\n\s*(?=[^\W\d_])"
)

_BLANKSTEG = re.compile(r"\s+")


def _normalisera(text: str, behåll_bindestreck: bool) -> str:
    """Gemensam normalisering för båda läsningarna av avstavning.

    Ett bindestreck vid radbrytning kan vara avstavning ("ersätt-\\nning" är
    ordet "ersättning") eller en del av ett sammansatt ord ("HR-\\nenheten" är
    "HR-enheten"). Utan ordlista går det inte att avgöra vilket, så
    behåll_bindestreck väljer läsning. Ett mjukt bindestreck är aldrig en del
    av ordet och tas bort i båda fallen.
    """
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_TECKENBYTEN)
    if behåll_bindestreck:
        text = _AVSTAVNING.sub(lambda m: "-" if m.group(1) == "-" else "", text)
    else:
        text = _AVSTAVNING.sub("", text)
    text = text.replace(_MJUKT_BINDESTRECK, "")
    return _BLANKSTEG.sub(" ", text).strip()


def normalize(text: str) -> str:
    """Returnerar text i en jämförbar form, med avstavning ihopslagen.

    Stegen: NFC, raka citattecken, Unicode-bindestreck till vanligt
    bindestreck, nollbreddstecken bort, ligaturer (ﬁ, ﬀ …) till bokstäver, avstavning vid radbrytning ihopslagen
    ("ersätt-\\nning" blir "ersättning"), kvarvarande mjuka bindestreck bort,
    alla blanksteg till ett mellanslag, strip.
    """
    return _normalisera(text, behåll_bindestreck=False)


def contains(haystack: str, needle: str) -> bool:
    """Sant om needle finns i haystack efter normalisering.

    Needle normaliseras med normalize. Haystack prövas i två läsningar av
    bindestreck vid radbrytning: avstavningen ihopslagen (som normalize, så
    "ersätt-\\nning" matchar "ersättning") och bindestrecket behållet med
    radbrytningen borttagen (så "HR-\\nenheten" matchar "HR-enheten"). Det
    räcker att needle finns i en av dem.

    En tom needle ger True, som Pythons "" in x. Den som anropar ansvarar för
    att avvisa tomma citat och ankare.
    """
    nål = normalize(needle)
    return nål in normalize(haystack) or nål in _normalisera(
        haystack, behåll_bindestreck=True
    )


def word_count(text: str) -> int:
    """Antal ord i normaliserad text, avstavade ord räknade som ett."""
    normaliserad = normalize(text)
    return len(normaliserad.split()) if normaliserad else 0
