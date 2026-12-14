"""Filter quality check against real headlines collected 2026-12-14.

Run:  python -m pytest tests -q      or      python tests/test_classify.py  (prints a report)
Labels: incident = specific EV incident (main feed), no = should be filtered out,
micro = specific e-bike/scooter incident (separate micromobility list),
either / micro-either = borderline, not scored.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from evmon import classify  # noqa: E402

FIXTURE = os.environ.get("EVMON_FIXTURE", os.path.join(os.path.dirname(__file__), "real_headlines_2026-12.json"))


def evaluate():
    rows = json.load(open(FIXTURE, encoding="utf-8"))
    tp = fp = fn = tn = 0
    micro_ok = micro_total = 0
    misses = []
    for r in rows:
        a = classify.assess(r["title"], "", "", "", r["lang"])
        main = a.is_incident and a.category != "micromobility"
        exp = r["expected"]
        if exp == "micro":
            micro_total += 1
            if a.is_incident and a.category == "micromobility":
                micro_ok += 1
            else:
                misses.append(("micro missed", r["title"], a))
            if main:
                fp += 1
                misses.append(("micro leaked into main", r["title"], a))
            continue
        if exp in ("either", "micro-either"):
            continue
        if exp == "incident":
            if main:
                tp += 1
            else:
                fn += 1
                misses.append(("missed", r["title"], a))
        else:
            if main:
                fp += 1
                misses.append(("false positive", r["title"], a))
            else:
                tn += 1
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, micro_ok=micro_ok, micro_total=micro_total), misses


def test_filter_quality():
    m, misses = evaluate()
    precision = m["tp"] / max(1, m["tp"] + m["fp"])
    recall = m["tp"] / max(1, m["tp"] + m["fn"])
    assert precision >= 0.85, misses
    assert recall >= 0.85, misses
    assert m["micro_ok"] >= m["micro_total"] - 1, misses


def test_fields():
    a = classify.assess("Battery fire engulfs Tesla on I-280 in Daly City after crash, crews used "
                        "3,000 gallons of water over two hours; car reignited at tow yard", lang="en")
    assert a.is_incident and a.make == "Tesla"
    assert "post-crash fire" in a.incident_types
    assert any("water volume" in n for n in a.suppression_notes)
    assert any("reignition" in n for n in a.suppression_notes)
    assert a.country == "United States"


def test_brand_false_friend():
    a = classify.assess("Tesla brand loyalty crashes in new survey", lang="en")
    assert not a.is_incident


if __name__ == "__main__":
    m, misses = evaluate()
    p = m["tp"] / max(1, m["tp"] + m["fp"])
    r = m["tp"] / max(1, m["tp"] + m["fn"])
    print(f"main feed: TP {m['tp']} FP {m['fp']} FN {m['fn']} TN {m['tn']}  precision {p:.0%}  recall {r:.0%}")
    print(f"micromobility: {m['micro_ok']}/{m['micro_total']} routed correctly")
    for kind, title, a in misses:
        print(f"  {kind}: {title}\n      score={a.score} cat={a.category} reasons={a.reasons}")


def test_translation_failure_falls_back(tmp_path):
    from evmon import translate
    from evmon.store import Store

    class Boom:
        def __init__(self, *a, **k):
            pass

        def translate(self, text):
            raise RuntimeError("network blocked")

    old, translate.GoogleTranslator, translate._disabled = translate.GoogleTranslator, Boom, False
    try:
        st = Store(str(tmp_path / "t.sqlite"))
        out, ok = translate.to_english("Elektroauto brennt in Tiefgarage", "de", st)
        assert out == "Elektroauto brennt in Tiefgarage" and ok is False
        assert translate._disabled  # stops retrying for the rest of the run
    finally:
        translate.GoogleTranslator, translate._disabled = old, False


def test_dedup_merges_same_incident(tmp_path):
    from evmon.store import Store
    st = Store(str(tmp_path / "d.sqlite"))
    base = {"summary": "", "outlet": "", "source": "t", "lang": "en", "edition": "US",
            "source_country": ""}
    for i, t in enumerate(["Trapped Tesla Driver's 911 Call: 'It's On Fire. Help Please'",
                           "Trapped Tesla driver pleads for help in 911 call as vehicle burns",
                           "Tesla catches fire in Rockville parking garage"]):
        it = dict(base, title=t, url=f"https://example.org/{i}", published="2026-02-05T12:00:00+00:00")
        st.add_article(it, classify.assess(t, lang="en", edition_gl="US"), t, False)
    assert st.db.execute("select count(*) from incidents").fetchone()[0] == 2


def test_cross_language_merge():
    """The same event in several languages merges; different events stay apart."""
    from evmon import dedup
    fp = lambda t, mk="", md="", lang="en": dedup.fingerprint(t, mk, md, lang)
    de = fp("Tesla Cybercab: Polizei schildert Unfall in Miami", "Tesla", "", "de")
    zh = fp("道路碰撞實測！特斯拉 Cybercab 邁阿密上線僅三天，遭皮卡違規左轉撞擊", "Tesla", "", "zh")
    assert dedup.same_event(de, zh)
    ja = fp("炎上するテスラで14歳の息子と母親が死亡…遺族「車のドアが開かなかった」", "Tesla", "", "ja")
    ko = fp('"불타는 차에 갇혀 14세 아들까지 숨졌다"…합병 무산 테슬라, 설상가상 피소', "Tesla", "", "ko")
    assert dedup.same_event(ja, ko)
    india = fp("Five killed as electric car crashes into tree in Pilibhit, bursts into flames")
    assert not dedup.same_event(india, fp("“차량 돌연 가속 나무 충돌”… 테슬라 화재로 2명 사망", "Tesla", "", "ko"))
    nashville = fp("Tesla driver killed in head-on crash on Old Hickory Boulevard, Nashville", "Tesla")
    assert not dedup.same_event(nashville, ja)
    assert not dedup.same_event(fp("Mercedes-Benz sued over EV battery fire risk", "Mercedes-Benz"), ja)
