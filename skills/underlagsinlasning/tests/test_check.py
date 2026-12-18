import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import check
import manifest
import textnorm
from check import Post, Rapport, kontrollera, main, skriv_rapport
from textnorm import contains

SKRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check.py"

D01_SIDOR = [
    "Ersättning till utföraren beräknas per utförd timme enligt taxan.",
    "Brukaren väljer utförare bland godkända leverantörer i kommunen.",
]
D02_SIDOR = ["Bakgrundsbeskrivning av verksamheten och dess uppdrag i kommunen."]


# --- hjälpfunktioner -----------------------------------------------------


@pytest.fixture
def bygg(tmp_path, make_pdf):
    """Fabrik: bygg(filer, roller=None) -> inläsning.

    filer är en dict från filnamn till sidtexter (lista) eller råa bytes.
    Id:na delas ut i filnamnens ordning: a.pdf blir D01, b.pdf blir D02.
    roller är en dict från id till "styrande" eller "bakgrund".
    """

    def fabrik(filer, roller=None):
        källa = tmp_path / "underlag"
        källa.mkdir()
        for namn, innehåll in filer.items():
            data = innehåll if isinstance(innehåll, bytes) else make_pdf(innehåll)
            (källa / namn).write_bytes(data)
        inl = tmp_path / "inläsning"
        manifest.uppdatera(källa, inl, "2026-12-10", rot=tmp_path)
        for doc_id, roll in (roller or {}).items():
            manifest.klassa(inl, doc_id, "normerande", roll)
        return inl

    return fabrik


def ankare_ur(text):
    """Högst de fem första orden, med källans egna blanksteg och radbrytningar."""
    return re.match(r"(\S+\s+){0,4}\S+", text).group(0)


def läsarfil(inl, n, doc_id):
    """En korrekt läsarfil byggd ur dokumentets enheter."""
    enh = manifest.enheter(inl, doc_id)
    rader = [
        {"enhet": id_, "ankare": ankare_ur(text), "fynd": []}
        for id_, (text, har_text) in enh.items()
        if har_text
    ]
    id_, (text, _) = next((i, e) for i, e in enh.items() if e[1])
    citat = {"text": text.strip(), "enhet": id_}
    return {
        "dokument": doc_id,
        "läsare": n,
        "enheter": rader,
        "fynd": [
            {
                "id": f"{doc_id}-F1",
                "fråga": "A1",
                "vikt": "stöder",
                "citat": [citat],
                "röst": "enhetens chef",
                "säkerhet": "förstahand",
                "tolkning": None,
                "sammanfattning": "Kort.",
            }
        ],
        "regler": [{"id": f"{doc_id}-R1", "citat": dict(citat), "styr": "Ersättningen."}],
        "avvikelser": [{"text": "Stämmer inte.", "citat": dict(citat)}],
    }


def skriv_läsarfil(inl, n, doc_id, data):
    mapp = inl / f"läsare-{n}"
    mapp.mkdir(exist_ok=True)
    (mapp / f"{doc_id}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def skriv_råtext(inl, n, doc_id, innehåll):
    mapp = inl / f"läsare-{n}"
    mapp.mkdir(exist_ok=True)
    data = innehåll if isinstance(innehåll, bytes) else innehåll.encode("utf-8")
    (mapp / f"{doc_id}.json").write_bytes(data)


def skriv_alla(inl):
    """Korrekta läsarfiler för alla aktiva dokument: läsare 2 bara för styrande."""
    for d in manifest.läs(inl)["dokument"]:
        if d["status"] != "aktiv":
            continue
        for n in (1, 2) if d["roll"] == "styrande" else (1,):
            skriv_läsarfil(inl, n, d["id"], läsarfil(inl, n, d["id"]))


def ändra(inl, n, doc_id, redigera):
    """Läser den korrekta läsarfilen, låter redigera ändra den och skriver tillbaka."""
    data = läsarfil(inl, n, doc_id)
    redigera(data)
    skriv_läsarfil(inl, n, doc_id, data)


def nycklar(poster):
    return [(p.dokument, p.läsare, p.enhet) for p in poster]


@pytest.fixture
def inläsning_ok(bygg):
    """D01 styrande med två sidor, D02 utan roll med en sida. Alla läsarfiler på plats."""
    inl = bygg({"a.pdf": D01_SIDOR, "b.pdf": D02_SIDOR}, {"D01": "styrande"})
    skriv_alla(inl)
    return inl


# --- kraven i uppgiften --------------------------------------------------


def test_allt_rätt_ger_inga_fel(inläsning_ok):
    r = kontrollera(inläsning_ok)

    assert not r.har_fel
    assert r.antal_fel == 0
    assert (r.antal_dokument, r.antal_enheter, r.antal_lästa_av_båda) == (2, 3, 2)
    for lista in (
        r.trasiga_filer, r.saknade_läsarfiler, r.saknade_enheter, r.ogiltiga_ankare,
        r.citat_ej_funna, r.citat_fel_enhet, r.otäckta_enheter, r.oläsbara_dokument,
        r.ej_särskiljbara_enheter, r.ej_lästa_filer,
    ):
        assert lista == []


def test_saknad_läsare_2_för_styrande(inläsning_ok):
    (inläsning_ok / "läsare-2" / "D01.json").unlink()

    r = kontrollera(inläsning_ok)

    assert nycklar(r.saknade_läsarfiler) == [("D01", 2, None)]
    assert r.har_fel
    assert r.antal_lästa_av_båda == 0


@pytest.mark.parametrize("roll", [None, "bakgrund"])
def test_bakgrund_kräver_bara_läsare_1(bygg, roll):
    inl = bygg({"a.pdf": D02_SIDOR}, {"D01": roll} if roll else {})
    skriv_läsarfil(inl, 1, "D01", läsarfil(inl, 1, "D01"))
    assert not (inl / "läsare-2").exists()

    r = kontrollera(inl)

    assert not r.har_fel
    assert r.saknade_läsarfiler == []
    assert r.antal_lästa_av_båda == 0  # ingen andra läsare, så ingen enhet är läst av båda


def test_saknad_läsare_1_för_bakgrund(bygg):
    inl = bygg({"a.pdf": D02_SIDOR})

    r = kontrollera(inl)

    assert nycklar(r.saknade_läsarfiler) == [("D01", 1, None)]
    assert r.har_fel


def test_saknad_enhet(inläsning_ok):
    ändra(inläsning_ok, 1, "D01",
          lambda d: d.update(enheter=[e for e in d["enheter"] if e["enhet"] != "D01-s002"]))

    r = kontrollera(inläsning_ok)

    assert nycklar(r.saknade_enheter) == [("D01", 1, "D01-s002")]
    assert r.har_fel
    assert r.antal_lästa_av_båda == 1  # bara s001 är läst av båda


@pytest.mark.parametrize("ankare", ["Brukaren väljer utförare", "", "   ", "och"])
def test_ankare_med_för_få_ord_underkänns(inläsning_ok, ankare):
    # "Brukaren väljer utförare" finns i enheten men är bara tre ord.
    def sätt(d):
        for e in d["enheter"]:
            if e["enhet"] == "D01-s002":
                e["ankare"] = ankare

    ändra(inläsning_ok, 1, "D01", sätt)

    r = kontrollera(inläsning_ok)

    assert nycklar(r.ogiltiga_ankare) == [("D01", 1, "D01-s002")]
    assert r.ogiltiga_ankare[0].text == ankare
    assert "färre än 4 ord" in r.ogiltiga_ankare[0].anmärkning
    assert r.har_fel
    assert r.saknade_enheter == []  # raden finns, ankaret duger bara inte
    assert r.antal_lästa_av_båda == 1


def test_ankare_med_fyra_ord_godtas(inläsning_ok):
    ändra(inläsning_ok, 1, "D01",
          lambda d: d["enheter"][1].update(ankare="Brukaren väljer utförare bland"))

    assert not kontrollera(inläsning_ok).har_fel


KORT_SIDA = "Organisationsöversyn Förvaltningsledningen"  # två ord, över 20 tecken


def test_enhet_med_färre_än_fyra_ord_ankras_med_hela_texten(bygg):
    inl = bygg({"a.pdf": [D01_SIDOR[0], KORT_SIDA]})
    assert manifest.enheter(inl, "D01")["D01-s002"] == (KORT_SIDA, True)  # förutsättningen
    ändra(inl, 1, "D01", lambda d: d["enheter"][1].update(ankare=KORT_SIDA))

    r = kontrollera(inl)

    assert r.ogiltiga_ankare == [] and not r.har_fel
    assert r.ej_särskiljbara_enheter == []


def test_kort_enhet_kräver_ändå_hela_texten(bygg):
    inl = bygg({"a.pdf": [D01_SIDOR[0], KORT_SIDA]})
    ändra(inl, 1, "D01", lambda d: d["enheter"][1].update(ankare="Organisationsöversyn"))

    r = kontrollera(inl)

    assert nycklar(r.ogiltiga_ankare) == [("D01", 1, "D01-s002")]
    assert "färre än 2 ord" in r.ogiltiga_ankare[0].anmärkning


def test_kort_enhet_som_upprepas_är_ej_särskiljbar(bygg):
    inl = bygg({"a.pdf": [KORT_SIDA, D01_SIDOR[0], KORT_SIDA]})
    def sätt(d):
        d["enheter"][0]["ankare"] = KORT_SIDA
        d["enheter"][2]["ankare"] = KORT_SIDA
    ändra(inl, 1, "D01", sätt)

    r = kontrollera(inl)

    assert not r.har_fel
    assert nycklar(r.ej_särskiljbara_enheter) == [("D01", 1, "D01-s001"), ("D01", 1, "D01-s003")]


def test_ankare_från_annan_enhet_underkänns(inläsning_ok):
    def sätt(d):
        d["enheter"][1]["ankare"] = ankare_ur(D01_SIDOR[0])  # s001:s ankare på s002

    ändra(inläsning_ok, 2, "D01", sätt)

    r = kontrollera(inläsning_ok)

    assert nycklar(r.ogiltiga_ankare) == [("D01", 2, "D01-s002")]
    assert "finns inte i enheten" in r.ogiltiga_ankare[0].anmärkning
    assert r.har_fel


def test_ankare_för_okänd_enhet_underkänns(inläsning_ok):
    ändra(inläsning_ok, 1, "D01",
          lambda d: d["enheter"].append({"enhet": "D01-s099", "ankare": ankare_ur(D01_SIDOR[0]), "fynd": []}))

    r = kontrollera(inläsning_ok)

    assert nycklar(r.ogiltiga_ankare) == [("D01", 1, "D01-s099")]
    assert "finns inte i dokumentet" in r.ogiltiga_ankare[0].anmärkning


def test_dubbel_rad_för_samma_enhet_granskas_var_för_sig(inläsning_ok):
    def sätt(d):
        d["enheter"].append({"enhet": "D01-s001", "ankare": "påhittad fras som saknas helt", "fynd": []})

    ändra(inläsning_ok, 1, "D01", sätt)

    r = kontrollera(inläsning_ok)

    assert nycklar(r.ogiltiga_ankare) == [("D01", 1, "D01-s001")]
    assert r.saknade_enheter == []


FOT = "Exempelstads kommun socialnämnden riktlinjer 2025"
SIDOR_MED_SIDFOT = [
    f"Första sidan om ersättning till utförare.\n{FOT}",
    f"Andra sidan om valfrihet för brukaren.\n{FOT}",
    f"Tredje sidan om uppföljning av avtalen.\n{FOT}",
]


def test_ankare_som_finns_i_flera_enheter_underkänns(bygg):
    # En sidfot på varje sida bevisar inte att just sida 2 öppnades.
    inl = bygg({"a.pdf": SIDOR_MED_SIDFOT}, {"D01": "styrande"})
    skriv_alla(inl)
    assert not kontrollera(inl).har_fel  # sidornas egna ankare är unika

    ändra(inl, 1, "D01", lambda d: d["enheter"][1].update(ankare=FOT))

    r = kontrollera(inl)

    assert nycklar(r.ogiltiga_ankare) == [("D01", 1, "D01-s002")]
    assert r.ogiltiga_ankare[0].text == FOT
    assert r.ogiltiga_ankare[0].anmärkning == "förekommer i flera enheter"
    assert r.har_fel
    assert r.antal_lästa_av_båda == 2  # s001 och s003 är fortfarande lästa av båda
    # Sidan har eget innehåll, så den är särskiljbar och sidfoten duger inte som ankare.
    assert r.ej_särskiljbara_enheter == []


def test_ankare_unikt_för_sin_enhet_godtas_även_om_sidfoten_ingår_i_enheten(bygg):
    inl = bygg({"a.pdf": SIDOR_MED_SIDFOT}, {"D01": "styrande"})
    skriv_alla(inl)

    # Ankaret är sidans egen rad, inte sidfoten.
    ändra(inl, 1, "D01", lambda d: d["enheter"][1].update(ankare="Andra sidan om valfrihet för brukaren."))

    r = kontrollera(inl)

    assert r.ogiltiga_ankare == []
    assert not r.har_fel


def test_ankare_som_upprepas_i_två_enheter_men_inte_i_alla_underkänns(bygg):
    # Sida 1 och 2 delar ett stycke, sida 3 har eget. Varje sidas första rad är unik.
    inl = bygg({"a.pdf": [f"Unik text {i} bara för sida {i}.\nSamma stycke på två sidor här." if i < 3 else
                          f"Helt annan text på sida {i} med eget innehåll." for i in (1, 2, 3)]},
               {"D01": "styrande"})
    skriv_alla(inl)
    ändra(inl, 2, "D01", lambda d: d["enheter"][0].update(ankare="Samma stycke på två sidor här."))

    r = kontrollera(inl)

    assert nycklar(r.ogiltiga_ankare) == [("D01", 2, "D01-s001")]
    assert r.ogiltiga_ankare[0].anmärkning == "förekommer i flera enheter"
    assert r.ej_särskiljbara_enheter == []  # sidan har eget innehåll, så den ska ankras med det


# --- enheter som inte går att särskilja ----------------------------------

NOTIS = "Denna sida har avsiktligt lämnats blank."


def test_identiska_sidor_godtas_och_listas_som_ej_särskiljbara(bygg):
    inl = bygg({"a.pdf": [NOTIS, NOTIS, "Vanlig sida med eget innehåll om ersättning."]},
               {"D01": "styrande"})
    skriv_alla(inl)

    r = kontrollera(inl)

    assert not r.har_fel
    assert r.ogiltiga_ankare == []
    assert r.antal_lästa_av_båda == 3  # båda tomsidorna räknas som lästa
    assert [(p.läsare, p.enhet) for p in r.ej_särskiljbara_enheter] == [
        (1, "D01-s001"), (1, "D01-s002"), (2, "D01-s001"), (2, "D01-s002"),
    ]
    första, andra = r.ej_särskiljbara_enheter[0], r.ej_särskiljbara_enheter[1]
    assert (första.dokument, första.text) == ("D01", ankare_ur(NOTIS))
    assert "D01-s002" in första.anmärkning and "D01-s001" not in första.anmärkning
    assert "D01-s001" in andra.anmärkning and "D01-s002" not in andra.anmärkning

    skriv_rapport(r, inl / "kontroll.md")
    md = (inl / "kontroll.md").read_text(encoding="utf-8")
    assert "## Ej särskiljbara enheter" in md
    assert "ej särskiljbara enheter: 4" in md


def test_avdelarsida_vars_text_finns_i_innehållsförteckningen_godtas_och_listas(bygg):
    sidor = [
        "Innehåll\nDel 1 Inledning\nDel 2 Ersättning och taxor\nDel 3 Uppföljning",
        "Del 2 Ersättning och taxor",
        "Här börjar del två med regler om ersättning till utförare.",
    ]
    inl = bygg({"a.pdf": sidor}, {"D01": "styrande"})
    skriv_alla(inl)

    r = kontrollera(inl)

    assert not r.har_fel
    assert r.ogiltiga_ankare == []
    assert r.antal_lästa_av_båda == 3
    # Bara avdelaren listas. Innehållsförteckningen och sidan med eget innehåll
    # har fraser som ingen annan enhet har.
    assert [(p.läsare, p.enhet) for p in r.ej_särskiljbara_enheter] == [(1, "D01-s002"), (2, "D01-s002")]
    assert "D01-s001" in r.ej_särskiljbara_enheter[0].anmärkning
    assert "D01-s003" not in r.ej_särskiljbara_enheter[0].anmärkning


def test_enhet_vars_text_ingår_i_en_annan_men_har_egen_text_ankras_med_den(bygg):
    sidor = [
        "Innehåll\nDel 1 Inledning\nDel 2 Ersättning och taxor\nDel 3 Uppföljning",
        "Del 2 Ersättning och taxor",
        "Här börjar del två med regler om ersättning till utförare.",
    ]
    inl = bygg({"a.pdf": sidor}, {"D01": "styrande"})
    skriv_alla(inl)
    # Innehållsförteckningen ankras med en fras som också finns på avdelaren: underkänns.
    ändra(inl, 1, "D01", lambda d: d["enheter"][0].update(ankare="Del 2 Ersättning och taxor"))

    r = kontrollera(inl)

    assert nycklar(r.ogiltiga_ankare) == [("D01", 1, "D01-s001")]
    assert r.ogiltiga_ankare[0].anmärkning == "förekommer i flera enheter"
    assert (1, "D01-s001") not in [(p.läsare, p.enhet) for p in r.ej_särskiljbara_enheter]


def test_ej_särskiljbar_enhet_kräver_fortfarande_ett_ankare_ur_enheten(bygg):
    inl = bygg({"a.pdf": [NOTIS, NOTIS]}, {"D01": "styrande"})
    skriv_alla(inl)
    ändra(inl, 1, "D01", lambda d: d["enheter"][0].update(ankare="Påhittad fras på fem ord"))
    ändra(inl, 2, "D01", lambda d: d["enheter"].pop(1))

    r = kontrollera(inl)

    assert nycklar(r.ogiltiga_ankare) == [("D01", 1, "D01-s001")]
    assert r.ogiltiga_ankare[0].anmärkning == "finns inte i enheten"
    assert nycklar(r.saknade_enheter) == [("D01", 2, "D01-s002")]
    assert r.har_fel
    # Läsare 1:s s002 och läsare 2:s s001 har giltiga ankare och listas, men inte de som underkändes.
    assert [(p.läsare, p.enhet) for p in r.ej_särskiljbara_enheter] == [(1, "D01-s002"), (2, "D01-s001")]


def test_ej_särskiljbara_enheter_räknas_inte_som_fel(bygg):
    inl = bygg({"a.pdf": [NOTIS, NOTIS]})  # bakgrund: bara läsare 1
    skriv_alla(inl)

    r = kontrollera(inl)

    assert len(r.ej_särskiljbara_enheter) == 2
    assert not r.har_fel and r.antal_fel == 0


_UTAN_CITAT = {
    "fynd saknar citat": ("fynd", lambda d: d["fynd"][0].pop("citat")),
    "fynd med tom citatlista": ("fynd", lambda d: d["fynd"][0].update(citat=[])),
    "fynd med citat None": ("fynd", lambda d: d["fynd"][0].update(citat=None)),
    "regel saknar citat": ("regel", lambda d: d["regler"][0].pop("citat")),
    "regel med tomt citat": ("regel", lambda d: d["regler"][0].update(citat={})),
    "regel med citat None": ("regel", lambda d: d["regler"][0].update(citat=None)),
    "avvikelse saknar citat": ("avvikelse", lambda d: d["avvikelser"][0].pop("citat")),
    "avvikelse med tomt citat": ("avvikelse", lambda d: d["avvikelser"][0].update(citat={})),
    "avvikelse med citat None": ("avvikelse", lambda d: d["avvikelser"][0].update(citat=None)),
}


@pytest.mark.parametrize("art, redigera", _UTAN_CITAT.values(), ids=_UTAN_CITAT.keys())
def test_post_utan_citat_är_ett_fel(inläsning_ok, art, redigera):
    ändra(inläsning_ok, 1, "D01", redigera)

    r = kontrollera(inläsning_ok)

    assert r.trasiga_filer == []  # filen går att läsa, själva posten saknar belägg
    assert len(r.citat_ej_funna) == 1
    post = r.citat_ej_funna[0]
    assert (post.dokument, post.läsare, post.enhet) == ("D01", 1, None)
    assert post.anmärkning == f"{art} utan citat"
    assert post.text in {"D01-F1", "D01-R1", "nr 1"}  # postens id, så att den går att hitta
    assert r.har_fel
    skriv_rapport(r, inläsning_ok / "kontroll.md")
    assert f"{art} utan citat" in (inläsning_ok / "kontroll.md").read_text(encoding="utf-8")


def test_post_utan_id_får_löpnummer_i_rapporten(inläsning_ok):
    def sätt(d):
        d["fynd"].append({"fråga": "A2", "citat": []})
        d["fynd"][0].pop("id")

    ändra(inläsning_ok, 1, "D01", sätt)

    r = kontrollera(inläsning_ok)

    assert [(p.text, p.anmärkning) for p in r.citat_ej_funna] == [("nr 2", "fynd utan citat")]


def test_fynd_med_ett_riktigt_citat_och_ett_utan_ger_ett_fel_per_fynd(inläsning_ok):
    def sätt(d):
        d["fynd"].append({"id": "D01-F2", "fråga": "A2", "citat": []})

    ändra(inläsning_ok, 1, "D01", sätt)

    r = kontrollera(inläsning_ok)

    assert [(p.text, p.anmärkning) for p in r.citat_ej_funna] == [("D01-F2", "fynd utan citat")]


@pytest.mark.parametrize("var", ["fynd", "regler", "avvikelser"])
def test_påhittat_citat(inläsning_ok, var):
    def sätt(d):
        post = d[var][0]
        citat = post["citat"][0] if var == "fynd" else post["citat"]
        citat["text"] = "Ersättningen ska höjas med tio procent varje år."

    ändra(inläsning_ok, 1, "D01", sätt)

    r = kontrollera(inläsning_ok)

    assert nycklar(r.citat_ej_funna) == [("D01", 1, "D01-s001")]
    assert r.citat_ej_funna[0].text == "Ersättningen ska höjas med tio procent varje år."
    assert r.har_fel
    assert r.citat_fel_enhet == []


def test_citat_i_fel_enhet_är_varning(inläsning_ok):
    def sätt(d):  # citatet är ur s002 men anges i s001
        d["fynd"][0]["citat"] = [{"text": " ".join(D01_SIDOR[1].split()), "enhet": "D01-s001"}]

    ändra(inläsning_ok, 1, "D01", sätt)

    r = kontrollera(inläsning_ok)

    assert nycklar(r.citat_fel_enhet) == [("D01", 1, "D01-s001")]
    assert "D01-s002" in r.citat_fel_enhet[0].anmärkning
    assert r.citat_ej_funna == []
    assert not r.har_fel


def test_citat_för_okänd_enhet_men_som_finns_i_dokumentet_är_varning(inläsning_ok):
    def sätt(d):
        d["fynd"][0]["citat"] = [{"text": " ".join(D01_SIDOR[1].split()), "enhet": "D01-s077"}]

    ändra(inläsning_ok, 1, "D01", sätt)

    r = kontrollera(inläsning_ok)

    assert nycklar(r.citat_fel_enhet) == [("D01", 1, "D01-s077")]
    assert "angiven enhet finns inte i dokumentet" in r.citat_fel_enhet[0].anmärkning
    assert not r.har_fel


def test_citat_som_går_över_en_sidgräns_är_varning(bygg):
    inl = bygg({"a.pdf": ["Ersättningen beräknas per utförd", "timme enligt taxan i kommunen."]},
               {"D01": "styrande"})
    skriv_alla(inl)

    def sätt(d):
        d["fynd"][0]["citat"] = [{"text": "per utförd timme enligt taxan", "enhet": "D01-s001"}]

    for n in (1, 2):
        ändra(inl, n, "D01", sätt)

    r = kontrollera(inl)

    assert len(r.citat_fel_enhet) == 2
    assert "enhetsgräns" in r.citat_fel_enhet[0].anmärkning
    assert not r.har_fel


def test_tom_sida_är_otäckt(bygg):
    inl = bygg({"a.pdf": [D01_SIDOR[0], ""]}, {"D01": "styrande"})
    skriv_alla(inl)

    r = kontrollera(inl)

    assert nycklar(r.otäckta_enheter) == [("D01", None, "D01-s002")]
    assert not r.har_fel  # varning, inte fel
    assert r.saknade_enheter == []  # läsarna behöver inte ge en rad för en tom sida
    assert (r.antal_enheter, r.antal_lästa_av_båda) == (2, 1)


def test_ankare_på_tom_sida_räknas_inte_som_läst(bygg):
    inl = bygg({"a.pdf": [D01_SIDOR[0], ""]}, {"D01": "styrande"})
    skriv_alla(inl)
    ändra(inl, 1, "D01",
          lambda d: d["enheter"].append({"enhet": "D01-s002", "ankare": "påhittat ankare på tom sida", "fynd": []}))

    r = kontrollera(inl)

    assert nycklar(r.otäckta_enheter) == [("D01", None, "D01-s002")]
    assert r.ogiltiga_ankare == []
    assert r.antal_lästa_av_båda == 1


def test_trasig_json_kraschar_inte(inläsning_ok):
    skriv_råtext(inläsning_ok, 1, "D01", "{ej json")
    ändra(inläsning_ok, 1, "D02",
          lambda d: d["enheter"][0].update(ankare="ankare som inte finns någonstans här"))

    r = kontrollera(inläsning_ok)

    assert nycklar(r.trasiga_filer) == [("D01", 1, None)]
    assert r.trasiga_filer[0].text == "läsare-1/D01.json"
    assert r.trasiga_filer[0].anmärkning  # en orsak
    assert r.har_fel
    # Kontrollen fortsatte med nästa fil.
    assert nycklar(r.ogiltiga_ankare) == [("D02", 1, "D02-s001")]
    assert r.saknade_enheter == []  # trasig fil ger ingen följdfelsflod


def test_dokumentfilter(inläsning_ok):
    (inläsning_ok / "läsare-1" / "D01.json").unlink()
    (inläsning_ok / "läsare-1" / "D02.json").unlink()

    r = kontrollera(inläsning_ok, ["D02"])

    assert nycklar(r.saknade_läsarfiler) == [("D02", 1, None)]
    assert (r.antal_dokument, r.antal_enheter) == (1, 1)
    assert r.urval == ["D02"]
    assert len(kontrollera(inläsning_ok).saknade_läsarfiler) == 2
    assert len(kontrollera(inläsning_ok, ["D01", "D02"]).saknade_läsarfiler) == 2


def test_dokumentfilter_med_okänt_id(inläsning_ok):
    with pytest.raises(ValueError, match="D09"):
        kontrollera(inläsning_ok, ["D02", "D09"])


def test_cli_exitkod(inläsning_ok):
    def kör(*args):
        return subprocess.run(
            [sys.executable, str(SKRIPT), str(inläsning_ok), *args],
            capture_output=True, encoding="utf-8",
        )

    ok = kör()
    assert ok.returncode == 0, ok.stderr
    assert (inläsning_ok / "kontroll.md").exists()
    assert "fel: 0" in ok.stdout
    assert "kontroll.md" in ok.stdout

    (inläsning_ok / "läsare-1" / "D01.json").unlink()
    (inläsning_ok / "kontroll.md").unlink()
    fel = kör()
    assert fel.returncode == 1
    assert (inläsning_ok / "kontroll.md").exists()
    assert "fel: 1" in fel.stdout
    assert "Saknade läsarfiler" in (inläsning_ok / "kontroll.md").read_text(encoding="utf-8")

    # Filtret räcker för att hoppa över det trasiga dokumentet.
    urval = kör("--dokument", "D02")
    assert urval.returncode == 0
    assert "Urval: D02" in (inläsning_ok / "kontroll.md").read_text(encoding="utf-8")


def test_cli_stdout_är_utf8_även_när_koden_inte_är_det(inläsning_ok):
    import os

    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    res = subprocess.run(
        [sys.executable, str(SKRIPT), str(inläsning_ok)], capture_output=True, env=env
    )
    stdout = res.stdout.decode("utf-8")  # kraschar om utdata inte är UTF-8
    assert "lästa av båda läsarna" in stdout


# --- beslut från kontrollanten ------------------------------------------


def test_oläsbart_dokument_listas_som_varning(bygg):
    inl = bygg({"a.pdf": D01_SIDOR, "b.pdf": D02_SIDOR, "c.pdf": "det här är ingen pdf".encode("utf-8")},
               {"D01": "styrande"})
    assert manifest.läs(inl)["dokument"][2]["status"] == "oläsbar"
    skriv_alla(inl)

    r = kontrollera(inl)

    assert [(p.dokument, p.anmärkning) for p in r.oläsbara_dokument] == [("D03", "underlag/c.pdf")]
    assert not r.har_fel  # varning: dokumentet är aldrig läst, men det räknas inte som fel
    assert r.antal_dokument == 2  # oläsbara räknas inte som kontrollerade

    skriv_rapport(r, inl / "kontroll.md")
    md = (inl / "kontroll.md").read_text(encoding="utf-8")
    assert "## Oläsbara dokument" in md
    assert "D03" in md and "c.pdf" in md


def test_fil_i_format_som_inte_stöds_listas_som_varning_utan_läsarkrav(bygg):
    inl = bygg({"a.pdf": D01_SIDOR, "protokoll.doc": b"gammalt Word", "z.png": b"\x89PNG"})
    skriv_alla(inl)
    assert [d["status"] for d in manifest.läs(inl)["dokument"]] == ["aktiv", "ej läst", "ej läst"]

    r = kontrollera(inl)

    assert [(p.dokument, p.anmärkning) for p in r.ej_lästa_filer] == [
        ("D02", "underlag/protokoll.doc (formatet .doc stöds inte)"),
        ("D03", "underlag/z.png (formatet .png stöds inte)"),
    ]
    assert not r.har_fel and r.saknade_läsarfiler == []  # ingen läsare krävs
    assert r.antal_dokument == 1
    assert "filer som inte läses: 2" in check._varningsrad(r)

    skriv_rapport(r, inl / "kontroll.md")
    md = (inl / "kontroll.md").read_text(encoding="utf-8")
    assert "## Filer som inte läses, formatet stöds inte (varning)" in md
    assert "protokoll.doc" in md and "z.png" in md

    assert kontrollera(inl, ["D01"]).ej_lästa_filer == []  # urvalet gäller också här


def test_ersatta_och_saknade_dokument_hoppas_över(bygg, make_pdf):
    inl = bygg({"a.pdf": D01_SIDOR, "b.pdf": D02_SIDOR}, {"D01": "styrande"})
    skriv_alla(inl)
    källa = inl.parent / "underlag"
    (källa / "a.pdf").write_bytes(make_pdf(["Ny version av dokumentet med helt annan text än förut."]))
    (källa / "b.pdf").unlink()
    manifest.uppdatera(källa, inl, "2026-12-17", rot=källa.parent)
    status = {d["id"]: d["status"] for d in manifest.läs(inl)["dokument"]}
    assert status == {"D01": "ersatt", "D02": "saknas", "D03": "aktiv"}

    r = kontrollera(inl)

    assert r.antal_dokument == 1
    assert nycklar(r.saknade_läsarfiler) == [("D03", 1, None)]  # bara det aktiva dokumentet
    assert r.oläsbara_dokument == []
    skriv_rapport(r, inl / "kontroll.md")
    md = (inl / "kontroll.md").read_text(encoding="utf-8")
    assert "D01" not in md and "D02" not in md


@pytest.mark.parametrize("text", ["", "   ", "\n\t "])
def test_tomt_citat_är_inte_funnet(inläsning_ok, text):
    ändra(inläsning_ok, 1, "D01",
          lambda d: d["fynd"][0].update(citat=[{"text": text, "enhet": "D01-s001"}]))

    r = kontrollera(inläsning_ok)

    assert nycklar(r.citat_ej_funna) == [("D01", 1, "D01-s001")]
    assert "tomt citat" in r.citat_ej_funna[0].anmärkning
    assert r.har_fel


def test_dokumentfält_som_inte_stämmer_med_filnamnet(inläsning_ok):
    # Läsare 2 har skrivit läsare 1:s fil till fel plats, eller läst fel dokument.
    skriv_läsarfil(inläsning_ok, 1, "D01", läsarfil(inläsning_ok, 1, "D02"))

    r = kontrollera(inläsning_ok)

    assert nycklar(r.trasiga_filer) == [("D01", 1, None)]
    assert '"dokument"' in r.trasiga_filer[0].anmärkning
    assert "D02" in r.trasiga_filer[0].anmärkning


def test_läsarfält_som_inte_stämmer_med_mappen(inläsning_ok):
    skriv_läsarfil(inläsning_ok, 2, "D01", läsarfil(inläsning_ok, 1, "D01"))  # läsare 1:s fil i läsare-2

    r = kontrollera(inläsning_ok)

    assert nycklar(r.trasiga_filer) == [("D01", 2, None)]
    assert '"läsare"' in r.trasiga_filer[0].anmärkning


def _sätt_bort_enhet(d):
    d["enheter"][0].pop("enhet")


_FELAKTIGA_STRUKTURER = {
    "enheter är inte en lista": lambda d: d.update(enheter="D01-s001"),
    "enheter saknas": lambda d: d.pop("enheter"),
    "enheter är None": lambda d: d.update(enheter=None),
    "rad utan enhet": _sätt_bort_enhet,
    "rad utan ankare": lambda d: d["enheter"][0].pop("ankare"),
    "rad är en sträng": lambda d: d.update(enheter=["D01-s001"]),
    "rad är None": lambda d: d.update(enheter=[None]),
    "ankare är ett tal": lambda d: d["enheter"][0].update(ankare=5),
    "enhet är None": lambda d: d["enheter"][0].update(enhet=None),
    "enhet är en lista": lambda d: d["enheter"][0].update(enhet=["D01-s001"]),
    "fynd är en dict": lambda d: d.update(fynd={"id": "x"}),
    "fynd är en sträng": lambda d: d.update(fynd="inga"),
    "fynd med citat som sträng": lambda d: d["fynd"][0].update(citat="text"),
    "fynd med citat som objekt": lambda d: d["fynd"][0].update(citat={"text": "x", "enhet": "D01-s001"}),
    "fynd med citat utan enhet": lambda d: d["fynd"][0].update(citat=[{"text": "x"}]),
    "fynd med citat utan text": lambda d: d["fynd"][0].update(citat=[{"enhet": "D01-s001"}]),
    "citattext är ett tal": lambda d: d["fynd"][0].update(citat=[{"text": 5, "enhet": "D01-s001"}]),
    "citatrad är None": lambda d: d["fynd"][0].update(citat=[None]),
    "fynd är None i listan": lambda d: d.update(fynd=[None]),
    "regel med citat som lista": lambda d: d["regler"][0].update(citat=[{"text": "x", "enhet": "D01-s001"}]),
    "regel med tomt citat som lista": lambda d: d["regler"][0].update(citat=[]),
    "regel med citat som sträng": lambda d: d["regler"][0].update(citat="text"),
    "regel med citat utan enhet": lambda d: d["regler"][0].update(citat={"text": "x"}),
    "regler är en sträng": lambda d: d.update(regler="inga"),
    "avvikelse är en sträng": lambda d: d.update(avvikelser=["text"]),
    "avvikelse med citat som sträng": lambda d: d["avvikelser"][0].update(citat="text"),
    "avvikelser är None": lambda d: d.update(avvikelser=None),
    "dokument är None": lambda d: d.update(dokument=None),
    "dokument saknas": lambda d: d.pop("dokument"),
    "dokument är ett tal": lambda d: d.update(dokument=1),
    "läsare är en sträng": lambda d: d.update(läsare="1"),
    "läsare är True": lambda d: d.update(läsare=True),
}


@pytest.mark.parametrize("redigera", _FELAKTIGA_STRUKTURER.values(), ids=_FELAKTIGA_STRUKTURER.keys())
def test_fel_struktur_är_en_trasig_fil_och_kontrollen_fortsätter(inläsning_ok, redigera):
    ändra(inläsning_ok, 1, "D01", redigera)

    r = kontrollera(inläsning_ok)

    assert nycklar(r.trasiga_filer) == [("D01", 1, None)]
    assert r.trasiga_filer[0].anmärkning
    assert r.har_fel
    # Övriga filer kontrolleras och är riktiga.
    assert (r.saknade_läsarfiler, r.saknade_enheter, r.ogiltiga_ankare, r.citat_ej_funna) == ([], [], [], [])
    assert r.antal_dokument == 2
    skriv_rapport(r, inläsning_ok / "kontroll.md")  # rapporten går att skriva


@pytest.mark.parametrize(
    "innehåll",
    ["[]", "null", "42", '"text"', "true", "", "   ", "{", "{ej json", "{}", "[" * 100_000,
     b"\xff\xfe\x00\x01", b"\x80abc"],
    ids=lambda v: repr(v)[:20],
)
def test_oläsbart_eller_fel_slags_json_är_en_trasig_fil(inläsning_ok, innehåll):
    skriv_råtext(inläsning_ok, 2, "D01", innehåll)

    r = kontrollera(inläsning_ok)

    assert nycklar(r.trasiga_filer) == [("D01", 2, None)]
    assert r.trasiga_filer[0].anmärkning
    assert r.ogiltiga_ankare == [] and r.citat_ej_funna == []


def test_json_med_byte_order_mark_läses(inläsning_ok):
    data = json.dumps(läsarfil(inläsning_ok, 1, "D01"), ensure_ascii=False)
    skriv_råtext(inläsning_ok, 1, "D01", "﻿" + data)

    assert not kontrollera(inläsning_ok).har_fel


def test_många_fel_i_en_fil_ger_en_rad_med_högst_några_orsaker(inläsning_ok):
    ändra(inläsning_ok, 1, "D01", lambda d: d.update(enheter=[None] * 500))

    r = kontrollera(inläsning_ok)

    assert len(r.trasiga_filer) == 1
    assert len(r.trasiga_filer[0].anmärkning) < 400


def test_citat_med_avstavning_och_annan_normalform_hittas(bygg):
    inl = bygg({"a.pdf": ["Ersätt-\nning till utföraren beräknas per timme enligt taxan."]},
               {"D01": "styrande"})
    assert "Ersätt-\nning" in manifest.enheter(inl, "D01")["D01-s001"][0]
    skriv_alla(inl)

    def sätt(d):
        d["enheter"][0]["ankare"] = "Ersättning till utföraren beräknas per"
        # Dekomponerat ö (o + kombinerande trema) i ett ord som källan har förkomponerat.
        d["fynd"][0]["citat"] = [{"text": "utföraren beräknas per timme", "enhet": "D01-s001"}]
        d["regler"][0]["citat"] = {"text": "Ersättning till   utföraren", "enhet": "D01-s001"}
        d["avvikelser"][0]["citat"] = {"text": "Ersätt-\nning till utföraren", "enhet": "D01-s001"}

    for n in (1, 2):
        ändra(inl, n, "D01", sätt)

    r = kontrollera(inl)

    assert not r.har_fel, r
    assert r.citat_fel_enhet == []


def test_citat_med_bindestreck_i_sammansatt_ord_vid_radbrytning_hittas(bygg):
    inl = bygg({"a.pdf": ["Frågor skickas till HR-\nenheten som svarar inom en vecka."]},
               {"D01": "styrande"})
    skriv_alla(inl)

    def sätt(d):
        d["fynd"][0]["citat"] = [{"text": "skickas till HR-enheten som svarar", "enhet": "D01-s001"}]

    for n in (1, 2):
        ändra(inl, n, "D01", sätt)

    assert not kontrollera(inl).har_fel


@pytest.mark.parametrize(
    "text, nål",
    [
        ("Ersätt-\nning enligt taxan", "Ersättning enligt"),
        ("Frågor till HR-\nenheten idag", "HR-enheten idag"),
        ("Frågor till HR-\nenheten idag", "HR enheten"),
        ("Brukaren  väljer\n\nutförare", "Brukaren väljer utförare"),
        ("brukaren väljer", "Brukaren väljer"),
        ("tecken­radbrytning här", "teckenradbrytning här"),
    ],
)
def test_cachad_sökning_ger_samma_svar_som_textnorm_contains(text, nål):
    assert check._Söktext(text).innehåller(textnorm.normalize(nål)) == contains(text, nål)


def test_varje_enhet_normaliseras_en_gång(bygg, monkeypatch):
    sidor = [f"Sida nummer {i} med unik text om ersättning och taxor." for i in range(1, 41)]
    inl = bygg({"a.pdf": sidor}, {"D01": "styrande"})
    skriv_alla(inl)

    def sätt(d):
        # 60 citat som inte finns: varje sådant söks i alla enheter och i hela dokumentet.
        d["fynd"][0]["citat"] = [{"text": f"påhittat citat nummer {i} som saknas", "enhet": "D01-s001"}
                                 for i in range(60)]

    for n in (1, 2):
        ändra(inl, n, "D01", sätt)

    # Läsningen med bindestrecket kvar görs bara på sökta texter (sidorna och
    # hela dokumentet), aldrig på citat och ankare. Den räknas.
    anrop = []
    original = textnorm._normalisera

    def spion(text, behåll_bindestreck):
        if behåll_bindestreck:
            anrop.append(len(text))
        return original(text, behåll_bindestreck)

    monkeypatch.setattr(textnorm, "_normalisera", spion)

    r = kontrollera(inl)

    assert len(r.citat_ej_funna) == 120
    # 40 sidor och hela dokumentet, en gång var per dokument, inte per citat
    # eller per läsare. Utan cache blir det tusentals.
    assert len(anrop) == 41


# --- kontroll.md ---------------------------------------------------------


def _rapport_med_allt():
    return Rapport(
        antal_dokument=3, antal_enheter=9, antal_lästa_av_båda=4,
        trasiga_filer=[Post("D01", 1, None, "läsare-1/D01.json", "ogiltig JSON: Expecting value")],
        saknade_läsarfiler=[Post("D01", 2, None, "läsare-2/D01.json", "filen finns inte")],
        saknade_enheter=[Post("D02", 1, "D02-s003", "", "raden saknas")],
        ogiltiga_ankare=[Post("D02", 2, "D02-s001", "och", "färre än 4 ord")],
        citat_ej_funna=[Post("D02", 1, "D02-s002", "Å" + "abcdefghij" * 20, "fynd D02-F1")],
        citat_fel_enhet=[Post("D02", 1, "D02-s002", "Ett citat", "finns i D02-s003")],
        otäckta_enheter=[Post("D02", None, "D02-s004", "", "saknar textlager")],
        ej_särskiljbara_enheter=[
            Post("D02", 1, "D02-s005", "Denna sida har avsiktligt", "hela enhetens text finns också i D02-s006")
        ],
        oläsbara_dokument=[Post("D04", None, None, "", "scan.pdf")],
        ej_lästa_filer=[Post("D05", None, None, "", "underlag/protokoll.doc (formatet .doc stöds inte)")],
    )


def test_kontroll_md_har_sammanfattning_överst_och_en_rubrik_per_lista(tmp_path):
    r = _rapport_med_allt()
    skriv_rapport(r, tmp_path / "kontroll.md")
    rader = (tmp_path / "kontroll.md").read_text(encoding="utf-8").split("\n")

    assert rader[0] == "Dokument: 3, enheter: 9, lästa av båda läsarna: 4, fel: 5."
    rubriker = [rad for rad in rader if rad.startswith("## ")]
    assert rubriker == [
        "## Trasiga läsarfiler (fel)",
        "## Saknade läsarfiler (fel)",
        "## Enheter utan rad hos läsaren (fel)",
        "## Ogiltiga ankare (fel)",
        "## Citat som inte finns i källan (fel)",
        "## Citat i fel enhet (varning)",
        "## Ej särskiljbara enheter, ankaret bevisar inte läsning (varning)",
        "## Otäckta enheter, sidor utan textlager (varning)",
        "## Oläsbara dokument, aldrig lästa (varning)",
        "## Filer som inte läses, formatet stöds inte (varning)",
    ]


def test_kontroll_md_citat_klipps_vid_80_tecken_och_blir_en_rad(tmp_path):
    r = Rapport(citat_ej_funna=[
        Post("D02", 1, "D02-s002", "Å" + "abcdefghij" * 20, "fynd D02-F1"),
        Post("D02", 2, "D02-s002", "rad ett\nrad två | med streck", ""),
    ])
    skriv_rapport(r, tmp_path / "kontroll.md")
    md = (tmp_path / "kontroll.md").read_text(encoding="utf-8")

    assert "Å" + "abcdefghij" * 7 + "abcdefghi…" in md
    assert "abcdefghij" * 9 not in md
    assert "rad ett rad två \\| med streck" in md
    assert "| 1 | D02 | D02-s002 |" in md and "fynd D02-F1" in md


def test_kontroll_md_tomma_listor_och_svenska_tecken(tmp_path):
    skriv_rapport(Rapport(), tmp_path / "kontroll.md")
    md = (tmp_path / "kontroll.md").read_text(encoding="utf-8")

    assert md.count("Inga.") == 10
    assert ("Varningar: otäckta enheter: 0, ej särskiljbara enheter: 0, citat i fel enhet: 0, "
            "oläsbara dokument: 0, filer som inte läses: 0.") in md
    assert "Ã" not in md  # ingen dubbelkodning


def test_kontroll_md_visar_urval(tmp_path):
    skriv_rapport(Rapport(urval=["D05", "D06"]), tmp_path / "kontroll.md")

    assert "Urval: D05, D06" in (tmp_path / "kontroll.md").read_text(encoding="utf-8")


def test_lösa_surrogater_i_ett_citat_stoppar_inte_rapporten(inläsning_ok):
    # JSON-escapen \ud800 ger en ensam surrogat som UTF-8 inte kan skriva.
    data = json.dumps(läsarfil(inläsning_ok, 1, "D01"), ensure_ascii=False)
    data = data.replace("Ersättning till utföraren beräknas per utförd timme enligt taxan.",
                        "Ersättning \\ud800 taxan")
    skriv_råtext(inläsning_ok, 1, "D01", data)

    r = kontrollera(inläsning_ok)
    skriv_rapport(r, inläsning_ok / "kontroll.md")

    assert r.citat_ej_funna
    assert (inläsning_ok / "kontroll.md").read_text(encoding="utf-8").startswith("Dokument: 2")


# --- gränssnittet runt kontrollen ---------------------------------------


def test_har_fel_räknar_bara_fellistorna():
    assert not Rapport().har_fel
    for fält in ("citat_fel_enhet", "otäckta_enheter", "oläsbara_dokument", "ej_särskiljbara_enheter",
                 "ej_lästa_filer"):
        assert not Rapport(**{fält: [Post("D01")]}).har_fel
    for fält in ("trasiga_filer", "saknade_läsarfiler", "saknade_enheter", "ogiltiga_ankare", "citat_ej_funna"):
        assert Rapport(**{fält: [Post("D01")]}).har_fel


def test_listor_delas_inte_mellan_rapporter():
    a, b = Rapport(), Rapport()
    a.trasiga_filer.append(Post("D01"))
    assert b.trasiga_filer == []


def test_inläsning_under_teamsyta_stoppas(tmp_path, capsys):
    mapp = tmp_path / "Ekan AB" / "inläsning"

    with pytest.raises(manifest.TeamsytaError):
        kontrollera(mapp)

    assert main([str(mapp)]) == 2
    assert "Teamsyta" in capsys.readouterr().err


def test_saknad_manifest_stoppar_i_stället_för_att_ge_ren_rapport(tmp_path, capsys):
    tom = tmp_path / "inläsning"
    tom.mkdir()

    with pytest.raises(FileNotFoundError, match="manifest.json"):
        kontrollera(tom)

    assert main([str(tom)]) == 2
    assert "manifest.json" in capsys.readouterr().err
    assert not (tom / "kontroll.md").exists()


def test_saknad_md_fil_stoppar(inläsning_ok, capsys):
    (inläsning_ok / "md" / "D01.md").unlink()

    with pytest.raises(FileNotFoundError, match="D01.md"):
        kontrollera(inläsning_ok)

    assert main([str(inläsning_ok)]) == 2


def test_main_skriver_sammanfattning_och_sökväg(inläsning_ok, capsys):
    kod = main([str(inläsning_ok)])

    ut = capsys.readouterr().out.split("\n")
    assert kod == 0
    assert ut[0] == "Dokument: 2, enheter: 3, lästa av båda läsarna: 2, fel: 0."
    assert str(inläsning_ok / "kontroll.md") in ut[-2]


def test_main_okänt_dokument_ger_exitkod_2(inläsning_ok, capsys):
    assert main([str(inläsning_ok), "--dokument", "D09"]) == 2
    assert "D09" in capsys.readouterr().err


# --- md-filen får inte ändras i smyg (slutgranskningen A2) ------------------


def test_ändrad_md_fil_stoppar_kontrollen(inläsning_ok, capsys):
    md = inläsning_ok / "md" / "D01.md"
    md.write_text(md.read_text(encoding="utf-8") + "Inskjuten mening som läsaren skrev.\n", encoding="utf-8")

    with pytest.raises(ValueError, match="md/D01.md har ändrats"):
        kontrollera(inläsning_ok)

    assert main([str(inläsning_ok)]) == 2
    fel = capsys.readouterr().err
    assert fel.startswith("Fel:") and "md/D01.md" in fel and "uppdatera" in fel
    assert not (inläsning_ok / "kontroll.md").exists()


def test_enhets_id_som_skiljer_sig_från_manifestet_stoppar(inläsning_ok, capsys):
    # md-filen och dess hash stämmer, men manifestet har en enhet för lite.
    m = manifest.läs(inläsning_ok)
    m["dokument"][0]["enheter"].pop()
    (inläsning_ok / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError, match="enheterna i md/D01.md stämmer inte med manifest.json"):
        kontrollera(inläsning_ok)
    assert main([str(inläsning_ok)]) == 2


def test_md_med_insmugen_enhet_och_uppdaterad_hash_stoppar(inläsning_ok):
    import hashlib

    md = inläsning_ok / "md" / "D01.md"
    md.write_text(md.read_text(encoding="utf-8") + "<!-- enhet: D01-s003 | sida 3 -->\nPåhittad sida med text.\n\n",
                  encoding="utf-8")
    m = manifest.läs(inläsning_ok)
    m["dokument"][0]["md_sha256"] = hashlib.sha256(md.read_bytes()).hexdigest()
    (inläsning_ok / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError, match="stämmer inte med manifest.json"):
        kontrollera(inläsning_ok)


def test_manifest_utan_md_sha256_stoppar(inläsning_ok):
    m = manifest.läs(inläsning_ok)
    del m["dokument"][0]["md_sha256"]
    (inläsning_ok / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError, match="md_sha256"):
        kontrollera(inläsning_ok)
    assert main([str(inläsning_ok)]) == 2


def test_kontrollen_går_igen_efter_att_uppdatera_skapat_om_md(inläsning_ok):
    md = inläsning_ok / "md" / "D01.md"
    md.write_text(md.read_text(encoding="utf-8").replace("Brukaren", "Kunden"), encoding="utf-8")
    källa = inläsning_ok.parent / "underlag"
    manifest.uppdatera(källa, inläsning_ok, "2026-12-17", rot=källa.parent)

    assert not kontrollera(inläsning_ok).har_fel


# --- oväntade fel i main (slutgranskningen B10) -----------------------------


def test_oväntat_undantag_ger_exitkod_2_utan_traceback(inläsning_ok, capsys, monkeypatch):
    def kasta(*args, **kwargs):
        raise RuntimeError("något helt oväntat")

    monkeypatch.setattr(check, "kontrollera", kasta)

    assert main([str(inläsning_ok)]) == 2
    fel = capsys.readouterr().err
    assert fel.startswith("Fel:") and "oväntat fel" in fel and "RuntimeError" in fel
    assert "Traceback" not in fel


def test_skrivfel_för_kontroll_md_ger_exitkod_2(inläsning_ok, capsys, monkeypatch):
    def kasta(r, path):
        raise PermissionError(13, "Åtkomst nekad", str(path))

    monkeypatch.setattr(check, "skriv_rapport", kasta)

    assert main([str(inläsning_ok)]) == 2
    fel = capsys.readouterr().err
    assert fel.startswith("Fel:") and "kontroll.md kunde inte skrivas" in fel


def test_gammal_kontroll_md_tas_bort_när_kontrollen_inte_kan_göras(inläsning_ok, capsys):
    assert main([str(inläsning_ok)]) == 0
    assert (inläsning_ok / "kontroll.md").exists()
    md = inläsning_ok / "md" / "D01.md"
    md.write_text(md.read_text(encoding="utf-8") + "Tillägg.\n", encoding="utf-8")

    assert main([str(inläsning_ok)]) == 2
    assert not (inläsning_ok / "kontroll.md").exists()  # en gammal ren rapport får inte ligga kvar
    assert "kontroll.md från en tidigare körning togs bort" in capsys.readouterr().err


def test_cli_oväntat_fel_i_underprocess_ger_exitkod_2(inläsning_ok):
    # manifest.json som inte är JSON gav tidigare en traceback och exitkod 1.
    (inläsning_ok / "manifest.json").write_text("{inte json", encoding="utf-8")
    res = subprocess.run([sys.executable, str(SKRIPT), str(inläsning_ok)], capture_output=True, encoding="utf-8")
    assert res.returncode == 2
    assert "Traceback" not in res.stderr and res.stderr.startswith("Fel:")
