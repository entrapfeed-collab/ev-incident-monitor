"""Language-neutral matching of incident reports.

The first-pass de-duplication in store.py compares headline words, which only works
when two outlets write in the same language. This module turns every report into a
"fingerprint" of language-neutral facts (make, model, place, death toll, fire, crash,
lawsuit, child victim, tree, truck ...) using multilingual term lists, then merges
incidents whose fingerprints describe the same event within a few days.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

# concept -> multilingual substrings (matched on lower-cased text)
CONCEPTS = {
    "fire": ["fire", "blaze", "flame", "burn", "brand", "brannt", "brennt", "feu", "incendi",
             "fuego", "fogo", "terbakar", "kebakaran", "yandı", "yangın", "alev", "火災", "炎上",
             "起火", "着火", "燃", "화재", "불타", "불이", "불길", "cháy", "ไฟไหม้"],
    "crash": ["crash", "collision", "collide", "slam", "hits ", "hitting", "smash", "wreck",
              "unfall", "kollision", "zusammenst", "choque", "choca", "accident", "tabrak",
              "kecelakaan", "çarp", "kaza", "衝突", "撞", "事故", "충돌", "사고", "va chạm", "tai nạn"],
    "death": ["killed", "kills", "dead", "dies", "death", "fatal", "getötet", " tot ", " tote",
              "starb", "mort", "tués", "muert", "fallec", "tewas", "meninggal", "öldü",
              "hayatını kaybet", "死亡", "死去", "身亡", "숨져", "숨진", "숨졌", "사망", "chết"],
    "injury": ["injur", "hurt", "verletzt", "blessé", "herid", "luka", "yaralı", "負傷", "受傷",
               "受伤", "부상", "hospital", "医院", "醫院", "病院", "병원"],
    "lawsuit": ["lawsuit", " sue", "sued", " suit", "klage", "verklagt", "procès", "plainte",
                "demanda", "gugat", "dava aç", "提訴", "訴訟", "诉讼", "起訴", "起诉", "소송", "피소"],
    "door": ["door", "tür", "porte", "puerta", "pintu", "kapı", "ドア", "車門", "车门", "차 문",
             "문 안", "문이"],
    "autopilot": ["autopilot", "fsd", "self-driving", "オートパイロット", "自動運転", "運転支援",
                  "오토파일럿", "자율주행", "辅助驾驶", "輔助駕駛"],
    "child": ["son ", "son,", "sons", "child", "boy", "teen", "sohn", "fils", "enfant",
              "hijo", "niño", "anak", "oğlu", "息子", "兒子", "儿子", "아들", "母子", "모자", "자녀"],
    "tree": ["tree", "baum", "arbre", "árbol", "pohon", "ağaç", "樹", "树", "立ち木", "나무"],
    "truck": ["truck", "lorry", "lkw", "camion", "camión", "truk", "kamyon", "トラック",
              "卡车", "貨車", "货车", "皮卡", "트럭", "pickup"],
    "parked": ["parked", "park halinde", "geparkt", "parkend", "stationné", "estacionad",
               "parkir", "駐車", "停放", "주차"],
    "charging": ["charging", "lädt", "ladesäule", "recharge", "cargando", "mengisi daya", "şarj",
                 "充電", "充电", "충전"],
    "robotaxi": ["robotaxi", "cybercab", "ロボタクシー", "로보택시", "무인택시", "無人計程車",
                 "无人出租"],
    "battery": ["battery", "akku", "batterie", "batería", "baterai", "batarya", "電池", "电池",
                "배터리"],
    "highway": ["highway", "toll", " tol ", "autobahn", "autoroute", "autopista", "otoyol",
                "motorway", "expressway", "freeway", "高速", "고속도로"],
    "bus": ["bus ", "buses", "minibus", "autobus", "bis ", "otobüs", "バス", "巴士", "公交",
            "버스"],
}
EVENT_CONCEPTS = {"fire", "crash", "death", "injury", "lawsuit"}

# well-known places written in non-Latin scripts -> one key
PLACE_ALIASES = {
    "miami": ["miami", "邁阿密", "迈阿密", "マイアミ", "마이애미"],
    "georgia": ["georgia", "喬治亞", "佐治亚", "ジョージア", "조지아"],
    "jakarta": ["jakarta", "雅加達", "雅加达", "ジャカルタ", "자카르타"],
    "berlin": ["berlin", "柏林", "ベルリン", "베를린"],
    "london": ["london", "倫敦", "伦敦", "ロンドン", "런던"],
    "paris": ["paris", "巴黎", "パリ", "파리"],
    "seoul": ["seoul", "首爾", "首尔", "ソウル", "서울"],
    "shanghai": ["shanghai", "上海", "상하이"],
    "beijing": ["beijing", "北京", "베이징"],
    "hong kong": ["hong kong", "香港", "홍콩"],
    "california": ["california", "加州", "カリフォルニア", "캘리포니아"],
    "texas": ["texas", "德州", "テキサス", "텍사스"],
    "florida": ["florida", "佛州", "フロリダ", "플로리다"],
    "new york": ["new york", "紐約", "纽约", "ニューヨーク", "뉴욕"],
}

NUMBER_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "deux": 2, "trois": 3, "quatre": 4,
    "cinq": 5, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "dua": 2, "tiga": 3, "empat": 4,
    "lima": 5, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "两人": 2, "兩人": 2, "三人": 3, "四人": 4,
    "五人": 5, "二人": 2, "두 명": 2, "세 명": 3, "네 명": 4,
}

# capitalised words that are not place names
NOT_ANCHORS = set("""
watch viral video horror shocking breaking update live news report photos family families
second first third lawsuit lawsuits claim claims says said after before while during amid with
driver drivers motorist owner owners police firefighters firefighter fire crews officials
electric vehicle vehicles car cars truck trucks highway road street avenue boulevard blvd route
dies died dead killed death deaths fatal tragic tragedy video speeding speeding head-on head
model tesla polizei feuerwehr einsatz unfall auto autos elektroauto elektroautos news regional
mobil listrik usai tabrak terbakar pengemudi sopir diduga kronologi bagian belakang truk
impactante momento motociclista seulement première trois jours their they this that then there
what when where which while wouldn doors door trapped father mother sons youths friends people
plugs works wrecked charging charger battery batteries parked garage home house apartment
""".split())

ANCHOR_RE = re.compile(r"\b([A-ZÀ-Þ][a-zà-ÿ\-]{4,})\b")
DIGIT_RE = re.compile(r"(?<![\d.:/])(\d{1,2})(?![\d.:/])")


def anchors(raw: str) -> set[str]:
    """Capitalised words that are probably place or proper names.
    Skips the first word and headlines written in Title Case (or German, where every
    noun is capitalised), since capital letters there say nothing."""
    words = re.findall(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'\-]{3,}", raw)
    if len(words) >= 3 and sum(w[0].isupper() for w in words) / len(words) > 0.5:
        return set()
    out = set()
    for m in ANCHOR_RE.finditer(raw):
        if m.start() == 0:
            continue
        w = m.group(1).lower()
        if w not in NOT_ANCHORS and not any(w in terms for terms in CONCEPTS.values()):
            out.add(w)
    return out


def fingerprint(text: str, make: str = "", model: str = "", lang: str = "") -> set[str]:
    raw = text or ""
    t = " " + raw.lower() + " "
    fp = set()
    for c, terms in CONCEPTS.items():
        if any(term in t for term in terms):
            fp.add("c:" + c)
    for key, names in PLACE_ALIASES.items():
        if any(n in t for n in names):
            fp.add("p:" + key)
    fp |= {"p:" + w for w in anchors(raw)}
    nums = {int(n) for n in DIGIT_RE.findall(raw)}
    for w, n in NUMBER_WORDS.items():
        if re.search(r"(?<![a-zà-ÿ])" + re.escape(w) + r"(?![a-zà-ÿ])", t):
            nums.add(n)
    fp |= {f"n:{n}" for n in nums if 10 <= n <= 99}   # small counts are too common to tell events apart
    if lang:
        fp.add("l:" + lang)
    if make:
        fp.add("mk:" + make.lower())
    if model:
        fp.add("md:" + model.lower())
    return fp


def same_event(a: set, b: set) -> int:
    """How strongly two fingerprints describe the same incident (0 = not the same)."""
    same_lang = any(x.startswith("l:") for x in a & b)
    a = {x for x in a if not x.startswith("l:")}
    b = {x for x in b if not x.startswith("l:")}
    mk_a = {x for x in a if x.startswith("mk:")}
    mk_b = {x for x in b if x.startswith("mk:")}
    if mk_a and mk_b and not (mk_a & mk_b):
        return 0                           # different makes named: different incidents
    shared = (a & b) - mk_a - mk_b
    events = {x[2:] for x in shared if x.startswith("c:")} & EVENT_CONCEPTS
    if not events:
        return 0
    pl_a = {x for x in a if x.startswith("p:")}
    pl_b = {x for x in b if x.startswith("p:")}
    if pl_a and pl_b and not (pl_a & pl_b):
        return 0                           # both name places, none in common: different incidents
    same_make = bool(mk_a & mk_b)
    if any(x.startswith("p:") for x in shared) and (len(events) >= 2 or same_make):
        return len(shared) + 3             # same place, same kind of event
    if same_make and any(x.startswith("md:") for x in shared) and len(shared) >= 3:
        return len(shared) + 2             # same make and model, same kind of event
    small = min(len(a - mk_a), len(b - mk_b))
    # one report names a make and the other doesn't: across languages, ask for more in common
    need = 4 if same_lang or bool(mk_a) == bool(mk_b) else 5
    if len(shared) >= need and small and len(shared) / small >= 0.6:
        return len(shared)
    return 0


def _conflict(a: set, b: set) -> bool:
    mk_a = {x for x in a if x.startswith("mk:")}
    mk_b = {x for x in b if x.startswith("mk:")}
    pl_a = {x for x in a if x.startswith("p:")}
    pl_b = {x for x in b if x.startswith("p:")}
    return bool((mk_a and mk_b and not mk_a & mk_b) or (pl_a and pl_b and not pl_a & pl_b))


def _ts(s: str) -> datetime:
    try:
        d = datetime.fromisoformat((s or "").replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return datetime(1970, 1, 1, tzinfo=timezone.utc)


def consolidate(db, window_days: int = 3, lookback_days: int = 30) -> int:
    """Merge incidents that are the same event reported in different words or languages.
    Returns the number of incidents merged away."""
    rows = db.execute("SELECT * FROM incidents WHERE last_seen >= ? ORDER BY n_reports DESC, id",
                      ((datetime.now(timezone.utc) - timedelta(days=lookback_days)).isoformat(),)).fetchall()
    groups = []      # [target_row, [member fingerprints], first, last, micro, [ids]]
    for r in rows:
        arts = db.execute("SELECT title, title_en, summary, make, model, lang FROM articles "
                          "WHERE incident_id=?", (r["id"],)).fetchall()
        fp = set()
        for x in arts:
            fp |= fingerprint(f'{x["title"]} {x["title_en"] or ""} {x["summary"] or ""}',
                              x["make"] or "", x["model"] or "", x["lang"] or "")
        if r["make"]:
            fp.add("mk:" + r["make"].lower())
        first, last = _ts(r["first_seen"]), _ts(r["last_seen"])
        micro = r["category"] == "micromobility"
        best, best_score = None, 0
        for g in groups:
            if g[4] != micro:
                continue
            if first - g[3] > timedelta(days=window_days) or g[2] - last > timedelta(days=window_days):
                continue
            # every member must be compatible (no place or make conflict), best member decides
            scores = [same_event(m, fp) for m in g[1]]
            if any(_conflict(m, fp) for m in g[1]):
                continue
            if max(scores) > best_score:
                best, best_score = g, max(scores)
        if best is not None:
            best[1].append(fp)
            best[2], best[3] = min(best[2], first), max(best[3], last)
            best[5].append(r["id"])
        else:
            groups.append([r, [fp], first, last, micro, [r["id"]]])
    merged = 0
    for g in groups:
        target, others = g[5][0], g[5][1:]
        if not others:
            continue
        for oid in others:
            db.execute("UPDATE articles SET incident_id=? WHERE incident_id=?", (target, oid))
            db.execute("DELETE FROM incidents WHERE id=?", (oid,))
            merged += 1
        _recompute(db, target)
    return merged


def _recompute(db, iid: int):
    arts = db.execute("SELECT * FROM articles WHERE incident_id=? ORDER BY published",
                      (iid,)).fetchall()
    inc = db.execute("SELECT * FROM incidents WHERE id=?", (iid,)).fetchone()
    types, supp, toks = [], [], set(json.loads(inc["tokens"] or "[]"))
    for a in arts:
        types += json.loads(a["types"] or "[]")
        supp += json.loads(a["suppression"] or "[]")
    types = list(dict.fromkeys(types))
    # a real event type beats "crash (no fire reported)" once any report mentions fire
    if any("fire" in t for t in types):
        types = [t for t in types if t != "crash (no fire reported)"]

    def most_common(vals):
        vals = [v for v in vals if v]
        return max(set(vals), key=vals.count) if vals else ""

    countries = [a["country"] for a in arts if a["country"] and a["country_source"] != "news edition"]
    country = most_common(countries) or most_common([a["country"] for a in arts])
    english = [a for a in arts if a["lang"] == "en"]
    head = english[0] if english else arts[0]
    primary = next((t for t in types if not t.startswith("follow-up")), inc["primary_type"])
    db.execute(
        "UPDATE incidents SET first_seen=?, last_seen=?, headline=?, headline_orig=?, lang=?, "
        "primary_type=?, types=?, make=?, model=?, country=?, suppression=?, n_reports=?, tokens=? "
        "WHERE id=?",
        (arts[0]["published"], arts[-1]["published"],
         (head["title_en"] if head["translated"] else head["title"]) or head["title"],
         head["title"], head["lang"], primary, json.dumps(types),
         most_common([a["make"] for a in arts]) or inc["make"],
         most_common([a["model"] for a in arts]) or inc["model"], country,
         json.dumps(list(dict.fromkeys(supp))[:8]), len(arts), json.dumps(sorted(toks)), iid))
