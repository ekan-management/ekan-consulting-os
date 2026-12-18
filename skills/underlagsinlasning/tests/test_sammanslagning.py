import json
from pathlib import Path

import sammanslagning as sl

FRÅGERAM = """# Frågeram: Prov

## Uppdraget som det är förstått

| Nr | Slag | Rad |
|---|---|---|
| S1 | mål | Leveranserna ska ge underlag för beslut |

## A. Bokning

| Nr | Fråga | Leverans | Syfte |
|---|---|---|---|
| A1 | Hur bokas resor i dag? | 1 | S1 |
| A2 | Vem följer upp? | 1 | S1 |
| A10 | En tionde fråga | 1 | S1 |
"""


def dok(did, typ="beskrivande", roll="styrande", status="aktiv", fil=None, datum="2026-12-15", sidor=3):
    return {
        "id": did, "fil": fil or f"40 Bakgrundsmaterial/{did}.pdf", "filtyp": ".pdf", "sha256": "x",
        "omgång": 1, "datum": datum, "typ": typ, "roll": roll, "status": status, "md_sha256": None,
        "enheter": [{"id": f"{did}-s{i:03d}", "etikett": f"sida {i}", "har_text": True} for i in range(1, sidor + 1)],
    }


def fynd(did, n, fråga, text, sida=1, vikt="stöder", säkerhet="förstahand", sammanfattning="Resor bokas.", röst="riktlinjen"):
    return {"id": f"{did}-F{n}", "fråga": fråga, "vikt": vikt, "citat": [{"text": text, "enhet": f"{did}-s{sida:03d}"}],
            "röst": röst, "säkerhet": säkerhet, "tolkning": None, "sammanfattning": sammanfattning}


def regel(did, n, text, sida=1, styr="Bokningen"):
    return {"id": f"{did}-R{n}", "citat": {"text": text, "enhet": f"{did}-s{sida:03d}"}, "styr": styr}


def läsarfil(did, läsare, fynd_=(), regler=(), avvikelser=()):
    return {"dokument": did, "läsare": läsare, "enheter": [], "fynd": list(fynd_), "regler": list(regler),
            "avvikelser": list(avvikelser)}


def bygg(tmp_path: Path, dokument, läsare: dict) -> Path:
    inl = tmp_path / "inläsning"
    inl.mkdir()
    (inl / "manifest.json").write_text(json.dumps({"dokument": dokument}, ensure_ascii=False), encoding="utf-8")
    (inl / "frågeram.md").write_text(FRÅGERAM, encoding="utf-8")
    for (n, did), data in läsare.items():
        mapp = inl / f"läsare-{n}"
        mapp.mkdir(exist_ok=True)
        (mapp / f"{did}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return inl


def avsnitt(text: str, nr: int) -> str:
    start = text.index(f"## {nr}. ")
    slut = text.find("\n## ", start + 1)
    return text[start: slut if slut != -1 else None]


def kör(inl: Path, *extra) -> int:
    return sl.main([str(inl), *extra])


def test_finare_uppdelning_av_samma_text_ger_ingen_rad(tmp_path):
    inl = bygg(tmp_path, [dok("D01")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Alla resor bokas via resebyrån enligt avtalet med leverantören")]),
        (2, "D01"): läsarfil("D01", 2, [fynd("D01", 1, "A1", "Alla resor bokas via resebyrån"),
                                        fynd("D01", 2, "A1", "enligt avtalet med leverantören")]),
    })
    assert kör(inl) == 0
    j = (inl / "jämförelse.md").read_text(encoding="utf-8")
    assert "Inga." in avsnitt(j, 3)
    k = next((inl / "källor").glob("D01-*.md")).read_text(encoding="utf-8")
    assert "Läsare 2 delar upp samma text i ett eget fynd." in k


def test_fynd_som_bara_en_läsare_har_ger_rad_i_grupp_3(tmp_path):
    inl = bygg(tmp_path, [dok("D01")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Alla resor bokas via resebyrån")]),
        (2, "D01"): läsarfil("D01", 2, [fynd("D01", 1, "A1", "Alla resor bokas via resebyrån"),
                                        fynd("D01", 2, "A2", "Ingen följer upp resorna i dag", sida=2)]),
    })
    assert kör(inl) == 0
    grupp3 = avsnitt((inl / "jämförelse.md").read_text(encoding="utf-8"), 3)
    assert "| D01 | A2 | Inget fynd i sida 2 |" in grupp3
    k = next((inl / "källor").glob("D01-*.md")).read_text(encoding="utf-8")
    assert "⚖️ Läsarna skiljer sig: bara läsare 2 har fyndet." in k


def test_olika_vikt_ger_grupp_2(tmp_path):
    inl = bygg(tmp_path, [dok("D01")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Alla resor bokas via resebyrån", vikt="bär en leverans")]),
        (2, "D01"): läsarfil("D01", 2, [fynd("D01", 1, "A1", "Alla resor bokas via resebyrån", vikt="stöder")]),
    })
    assert kör(inl) == 0
    j = (inl / "jämförelse.md").read_text(encoding="utf-8")
    assert "| D01 | A1 | bär en leverans:" in avsnitt(j, 2)
    assert "Inga." in avsnitt(j, 1)


def test_olika_tal_ger_kandidat_i_grupp_1_med_hänvisning(tmp_path):
    inl = bygg(tmp_path, [dok("D01")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Hälften bokas utanför", vikt="bär en leverans",
                                             sammanfattning="Hälften, 50 procent, bokas utanför.")]),
        (2, "D01"): läsarfil("D01", 2, [fynd("D01", 1, "A1", "Hälften bokas utanför", vikt="stöder",
                                             sammanfattning="40 procent bokas utanför.")]),
    })
    assert kör(inl) == 0
    j = (inl / "jämförelse.md").read_text(encoding="utf-8")
    grupp1 = avsnitt(j, 1)
    assert sl.KANDIDAT in grupp1 and "Står också i grupp 2." in grupp1
    assert "| D01 | A1 | bär en leverans:" in avsnitt(j, 2)
    assert "Huvudsessionen prövar dem" in j


def test_samma_text_under_olika_frågor_ger_grupp_4(tmp_path):
    inl = bygg(tmp_path, [dok("D01")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Ekonomienheten följer upp bokningarna")]),
        (2, "D01"): läsarfil("D01", 2, [fynd("D01", 1, "A2", "Ekonomienheten följer upp bokningarna")]),
    })
    assert kör(inl) == 0
    grupp4 = avsnitt((inl / "jämförelse.md").read_text(encoding="utf-8"), 4)
    assert "| D01 | A1 / A2 |" in grupp4
    k = next((inl / "källor").glob("D01-*.md")).read_text(encoding="utf-8")
    assert "knyter samma ställe till olika frågor" in k
    assert "Svarar inte på\n\nA10" in k


def test_regler_får_id_samlas_per_dokument_och_behåller_status(tmp_path):
    inl = bygg(tmp_path, [dok("D01", typ="normerande")], {
        (1, "D01"): läsarfil("D01", 1, regler=[regel("D01", 1, "Alla flygresor bokas via resebyrån"),
                                               regel("D01", 2, "Hotell bokas av resenären själv", sida=2)]),
        (2, "D01"): läsarfil("D01", 2, regler=[regel("D01", 1, "Alla flygresor bokas via resebyrån"),
                                               regel("D01", 2, "Tågresor bokas i andra klass", sida=3)]),
    })
    (inl / "regelregister.md").write_text(
        "# Regelregister\n\n| Id | Regel (ordagrant) | Källa och sida | Vad den styr | Status |\n|---|---|---|---|---|\n"
        "| D01-R1 | Alla flygresor bokas via resebyrån | D01, sida 1 | Bokningen | tillämpad |\n", encoding="utf-8")
    assert kör(inl) == 0
    reg = (inl / "regelregister.md").read_text(encoding="utf-8")
    assert "| D01-R1 | Alla flygresor bokas via resebyrån | D01, sida 1 | Bokningen | tillämpad |" in reg
    assert "| D01-R3 | Tågresor bokas i andra klass | D01, sida 3 | Bokningen | |" in reg
    assert "bara läsare 2 har D01-R3 (läsare 2:s D01-R2)" in reg
    assert "3 regler ur 1 normerande" in reg
    grupp3 = avsnitt((inl / "jämförelse.md").read_text(encoding="utf-8"), 3)
    assert "| D01 | 1 regler | D01-R2 | – |" in grupp3
    assert "| D01 | 1 regler | – | D01-R3 |" in grupp3


def test_personnamn_byts_i_utdata_men_inte_i_läsarnas_json(tmp_path):
    inl = bygg(tmp_path, [dok("D01", roll="bakgrund")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Anna Berg bokar alla resor själv")]),
    })
    namn = tmp_path / "namn.json"
    namn.write_text(json.dumps({"Anna Berg": "[namn, enhetschef]"}, ensure_ascii=False), encoding="utf-8")
    assert kör(inl, "--namn", str(namn)) == 0
    k = next((inl / "källor").glob("D01-*.md")).read_text(encoding="utf-8")
    assert "Anna Berg" not in k and "[namn, enhetschef] bokar" in k
    assert "Personnamn är ersatta" in k
    assert "Anna Berg" in (inl / "läsare-1" / "D01.json").read_text(encoding="utf-8")


def test_dokument_med_en_läsare_jämförs_inte(tmp_path):
    inl = bygg(tmp_path, [dok("D01", roll="bakgrund")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Alla resor bokas via resebyrån")]),
    })
    assert kör(inl) == 0
    j = (inl / "jämförelse.md").read_text(encoding="utf-8")
    assert "En läsare, ingår inte: D01" in j
    assert "⚖️" not in next((inl / "källor").glob("D01-*.md")).read_text(encoding="utf-8")


def test_saknad_läsarfil_ger_exit_2_och_inga_filer(tmp_path, capsys):
    inl = bygg(tmp_path, [dok("D01")], {(1, "D01"): läsarfil("D01", 1)})
    assert kör(inl) == 2
    assert not (inl / "jämförelse.md").exists()
    assert "saknas" in capsys.readouterr().err


def test_dokument_begränsar_vilka_källanteckningar_som_skrivs_om(tmp_path):
    inl = bygg(tmp_path, [dok("D01", roll="bakgrund"), dok("D02", roll="bakgrund")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Alla resor bokas via resebyrån")]),
        (1, "D02"): läsarfil("D02", 1, [fynd("D02", 1, "A1", "Hotell bokas av resenären")]),
    })
    (inl / "källor").mkdir()
    egen = inl / "källor" / "D02-d02.md"
    egen.write_text("# D02\n\nTalarroller tillagda av huvudsessionen\n", encoding="utf-8")
    assert kör(inl, "--dokument", "D01") == 0
    assert "tillagda av huvudsessionen" in egen.read_text(encoding="utf-8")
    assert (inl / "källor" / "D01-d01.md").exists()


def test_ersatt_dokument_behåller_regler_och_märks(tmp_path):
    fil = "50 Styrande dokument/riktlinje.pdf"
    inl = bygg(tmp_path, [dok("D01", typ="normerande", roll="bakgrund", status="ersatt", fil=fil),
                          dok("D02", typ="normerande", roll="bakgrund", fil=fil, datum="2026-12-16")], {
        (1, "D01"): läsarfil("D01", 1, regler=[regel("D01", 1, "Flyg bokas via resebyrån")]),
        (1, "D02"): läsarfil("D02", 1, regler=[regel("D02", 1, "Flyg och tåg bokas via resebyrån")]),
    })
    (inl / "källor").mkdir()
    (inl / "källor" / "D01-riktlinje.md").write_text("# riktlinje\n\nKälla: …\n", encoding="utf-8")
    assert kör(inl) == 0
    reg = (inl / "regelregister.md").read_text(encoding="utf-8")
    assert "Ersatt 2026-12-16 av D02." in reg and "| D01-R1 |" in reg and "| D02-R1 |" in reg
    assert "Ersatt 2026-12-16 av D02." in (inl / "källor" / "D01-riktlinje.md").read_text(encoding="utf-8")
    d02 = next((inl / "källor").glob("D02-*.md")).read_text(encoding="utf-8")
    assert "Relation: ersätter D01" in d02


def test_kontrollfel_räknas_per_dokument(tmp_path):
    inl = bygg(tmp_path, [dok("D01", roll="bakgrund")], {(1, "D01"): läsarfil("D01", 1)})
    (inl / "kontroll.md").write_text(
        "## Citat som inte finns i källan (fel)\n\n| D01 | läsare 1 | D01-F1 |\n| D01 | läsare 1 | D01-F2 |\n\n"
        "## Citat i fel enhet (varning)\n\n| D01 | läsare 1 | D01-F3 |\n", encoding="utf-8")
    assert kör(inl) == 0
    k = next((inl / "källor").glob("D01-*.md")).read_text(encoding="utf-8")
    assert "Kontroll: 2 poster kvar i kontroll.md" in k


def test_läs_frågor_tar_bara_frågetabellerna_i_ramens_ordning():
    assert list(sl.läs_frågor(FRÅGERAM)) == ["A1", "A2", "A10"]


def test_lika_godtar_avstavning_och_delmängd():
    assert sl.lika("schablon-\ntiden gäller", "Schablontiden gäller alla insatser")
    assert not sl.lika("Hotell bokas av resenären", "Tåg bokas i andra klass")


def _kandidatfall(tmp_path):
    return bygg(tmp_path, [dok("D01")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Hälften bokas utanför", vikt="bär en leverans",
                                             sammanfattning="Hälften, 50 procent, bokas utanför.")]),
        (2, "D01"): läsarfil("D01", 2, [fynd("D01", 1, "A1", "Hälften bokas utanför", vikt="stöder",
                                             sammanfattning="40 procent bokas utanför.")]),
    })


def _nyckel(inl):
    import re
    return re.search(r"K-[0-9a-f]{8}", (inl / "jämförelse.md").read_text(encoding="utf-8")).group(0)


def test_prövad_kandidat_utan_oenighet_kommer_inte_tillbaka(tmp_path):
    inl = _kandidatfall(tmp_path)
    assert kör(inl) == 0
    k = _nyckel(inl)
    (inl / sl.PRÖVADE).write_text(json.dumps({k: "ingen oenighet"}), encoding="utf-8")
    assert kör(inl) == 0
    j = (inl / "jämförelse.md").read_text(encoding="utf-8")
    assert "Inga." in avsnitt(j, 1) and "Oenighet i sak: 0" in j
    assert "| D01 | A1 | bär en leverans:" in avsnitt(j, 2)
    assert "1 kandidater till grupp 1 är prövade tidigare" in j


def test_prövad_oenighet_står_i_grupp_1_och_inte_i_grupp_2(tmp_path):
    inl = _kandidatfall(tmp_path)
    assert kör(inl) == 0
    k = _nyckel(inl)
    (inl / sl.PRÖVADE).write_text(json.dumps({k: "oenighet"}), encoding="utf-8")
    assert kör(inl) == 0
    j = (inl / "jämförelse.md").read_text(encoding="utf-8")
    assert f"(prövad, {k})" in avsnitt(j, 1) and sl.KANDIDAT not in avsnitt(j, 1)
    assert "Inga." in avsnitt(j, 2)


def test_trasig_prövadefil_ger_exit_2(tmp_path):
    inl = _kandidatfall(tmp_path)
    (inl / sl.PRÖVADE).write_text(json.dumps({"K-00000000": "kanske"}), encoding="utf-8")
    assert kör(inl) == 2


def test_ensamt_förnamn_listas_tills_det_är_prövat(tmp_path, capsys):
    inl = bygg(tmp_path, [dok("D01", roll="bakgrund")], {
        (1, "D01"): läsarfil("D01", 1, [fynd("D01", 1, "A1", "Ärendet gick till Lisa och sedan till Visma")]),
    })
    namn = tmp_path / "namn.json"
    namn.write_text(json.dumps({"Anna Berg": "[namn]"}), encoding="utf-8")
    assert kör(inl, "--namn", str(namn)) == 0
    ut = capsys.readouterr().out
    assert "Lisa (D01)" in ut and "Visma (D01)" in ut
    namn.write_text(json.dumps({"Lisa": "[namn]", "_inte_namn": ["Visma"]}), encoding="utf-8")
    assert kör(inl, "--namn", str(namn)) == 0
    ut = capsys.readouterr().out
    assert "Lisa" not in ut and "Visma" not in ut
    k = next((inl / "källor").glob("D01-*.md")).read_text(encoding="utf-8")
    assert "Lisa" not in k
