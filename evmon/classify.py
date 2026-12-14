"""Relevance filter and field extraction for EV incident news.

Works on the ORIGINAL-language text (multilingual keyword lists) plus the English
translation when one is available, so filtering does not depend on translation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Keyword lists. Latin-script terms match on word boundaries (prefix match);
# CJK/Thai terms match as substrings.
# ---------------------------------------------------------------------------
EV_TERMS = [
    # English
    "electric vehicle", "electric car", "electric suv", "electric truck", "electric lorry",
    "electric bus", "electric van", "electric pickup", "e-bus", "e-truck", "battery electric",
    "battery-powered car", "battery-powered vehicle", "ev", "evs", "bev", "phev", "plug-in hybrid",
    "hybrid car", "hybrid vehicle", "hybrid suv", "electric school bus", "electric taxi",
    "electric ferry", "cybertruck",
    # brands that are (almost) all-electric
    "tesla", "rivian", "lucid motors", "lucid air", "lucid gravity", "polestar", "byd", "nio",
    "xpeng", "zeekr", "li auto", "aito", "vinfast", "togg", "leapmotor", "xiaomi su7", "xiaomi yu7",
    "gac aion", "wuling mini", "xiaomi",
    "switch mobility", "olectra", "ebusco", "pmi electro", "lion electric", "blue bird electric",
    "ioniq", "kona electric", "niro ev", "ev6", "ev9", "id.3", "id.4", "id.buzz", "e-tron",
    "eqs", "eqe", "eqa", "eqb", "eqc", "mach-e", "f-150 lightning", "bolt ev", "bolt euv",
    "nissan leaf", "taycan", "bmw i3", "bmw i4", "bmw ix", "ix3", "renault zoe", "enyaq", "polestar 2", "model 3", "model y",
    "model s", "model x", "hummer ev", "blazer ev", "equinox ev", "silverado ev", "honda prologue",
    "zs ev", "mg4", "atto 3", "byd dolphin", "byd seal", "proterra", "new flyer", "yutong",
    # German / Dutch / Nordic
    "elektroauto", "e-auto", "e-autos", "elektrofahrzeug", "stromer", "hybridfahrzeug",
    "elektrobus", "e-lkw", "elektrische auto", "elektrische bus", "elektrische vrachtwagen",
    "elbil", "elbilen", "hybridbil", "laddhybrid", "sähköauto",
    # French / Italian / Spanish / Portuguese
    "voiture électrique", "véhicule électrique", "bus électrique", "camion électrique",
    "auto elettrica", "veicolo elettrico", "autobus elettrico", "bus elettrico",
    "coche eléctrico", "vehículo eléctrico", "auto eléctrico", "autobús eléctrico",
    "camión eléctrico", "carro elétrico", "veículo elétrico", "ônibus elétrico", "híbrido",
    # Polish / Turkish / Indonesian / Vietnamese
    "samochód elektryczny", "auto elektryczne", "elektrikli araç", "elektrikli otomobil",
    "mobil listrik", "bus listrik", "xe điện", "ô tô điện",
    # CJK / Thai / Russian
    "电动汽车", "電動汽車", "新能源车", "新能源車", "新能源汽车", "特斯拉", "比亚迪", "比亞迪",
    "电动车", "電動車", "電気自動車", "テスラ", "電気バス", "전기차", "전기자동차", "테슬라",
    "전기버스", "전기트럭", "하이브리드", "รถยนต์ไฟฟ้า", "เทสลา", "электромобиль", "тесла",
]

MICROMOBILITY_TERMS = [
    "e-bike", "ebike", "e-bikes", "electric bike", "electric bicycle", "e-scooter", "escooter",
    "electric scooter", "mobility scooter", "hoverboard", "e-cycle", "electric unicycle",
    "e-scooters", "pedelec", "e-roller", "e-scooter", "trottinette", "vélo électrique",
    "patinete", "monopattino", "bici elettrica", "elsparkcykel", "elsykkel", "sparkesykkel",
    "电动自行车", "電動自行車", "电瓶车", "電動機車", "電動バイク", "전동킥보드", "전기자전거",
    "e-moped", "electric moped", "electric motorcycle", "elektroroller", "e-motorrad",
]

FIRE_TERMS = [
    "fire", "fires", "blaze", "burning", "burned", "burnt", "burst into flames", "flames",
    "caught fire", "catches fire", "catch fire", "on fire", "ignited", "ignites", "inferno",
    "thermal runaway", "smoke", "smouldering", "smoldering", "explosion", "exploded", "explodes",
    "reignited", "re-ignited", "rekindled", "engulfed", "torched",
    "brand", "brennt", "feuer", "flammen", "abgebrannt", "ausgebrannt", "brandeinsatz",
    "incendie", "prend feu", "a pris feu", "en feu", "flammes", "brûlé", "calciné",
    "incendio", "fiamme", "rogo", "prende fuoco", "fuego", "llamas", "arde", "ardió", "calcinado",
    "incêndio", "fogo", "pegou fogo", "chamas", "brann", "brenner", "brinner", "brandweer",
    "vlam gevat", "explotó", "explosión", "estalló", "brennend", "fiery", "pożar", "płonie", "spłonął", "yangın", "alev", "yandı", "terbakar",
    "kebakaran", "meledak", "bốc cháy", "cháy",
    "起火", "着火", "著火", "自燃", "燃烧", "燃燒", "火灾", "火災", "火烧", "火燒", "烧毁", "燒毀",
    "爆炸", "炎上", "出火", "화재", "불길", "불이", "열폭주", "폭발", "ไฟไหม้", "ลุกไหม้",
    "пожар", "загорел", "возгоран",
]

CRASH_TERMS = [
    "crash", "crashed", "crashes", "collision", "collided", "wreck", "rollover", "rolled over",
    "plunged", "slammed", "smashed", "hit a", "struck", "head-on", "accident", "pileup", "pile-up",
    "trapped", "entrapment", "entrapped", "pinned", "extricat", "jaws of life", "cut free",
    "unfall", "eingeklemmt", "zusammenstoß", "aufprall", "accident", "incarcéré", "collision",
    "incidente", "scontro", "accidente", "choque", "atrapado", "acidente", "batida", "colisão",
    "ulykke", "olycka", "krasch", "wypadek", "kaza", "kecelakaan", "tabrakan", "tai nạn",
    "车祸", "車禍", "事故", "碰撞", "撞击", "撞擊", "相撞", "受困", "衝突", "사고", "충돌", "갇혀",
    "อุบัติเหตุ", "авари", "дтп",
]

WATER_TERMS = [
    "submerged", "submersion", "flood", "flooded", "floodwater", "saltwater", "salt water",
    "seawater", "storm surge", "hurricane", "into the river", "into a canal", "into the lake",
    "into the sea", "überflutet", "hochwasser", "inondé", "inondation", "allagat", "inundad",
    "泡水", "浸水", "水淹", "冠水", "침수",
]

# Signals that a story is about EVs in general rather than a specific incident.
GENERIC_TERMS = [
    "study", "studies", "research", "researchers", "report finds", "survey", "statistics",
    "data shows", "myth", "myths", "facts about", "fact check", "faktencheck", "how to",
    "what to do", "explained", "explainer", "guide", "tips", "are evs", "are electric",
    "more likely", "less likely", "risk of", "risks of", "webinar", "training", "course",
    "conference", "opinion", "editorial", "column", "podcast", "review:", "test drive",
    "stock", "shares", "earnings", "sales", "price cut", "tariff", "subsidy", "subsidies", "merger",
    "patent", "patents", "patenta", "fake", "concept", "prototype", "unveil", "standards",
    "standard for", "new rules", "proposal", "policy", "spacex", "starship", "booster", "static fire",
    "regulation", "legislation", "bill would", "lawmakers", "ban on", "insurance premiums",
    "how firefighters", "why ev", "why electric", "should you", "the truth about",
    "ratgeber", "so löscht", "brennen e-autos",
    "häufiger als", "dossier", "enquête", "risques", "les ve sont-ils",
    "포비아", "가이드", "분석", "보상", "대책", "얼마나", "추진", "막는다", "제한", "방안",
    "의무화", "도입", "자문", "standar", "rancang", "aturan", "対策", "義務", "规定", "标准", "標準", "合併", "是发展阵痛", "安全隐患切勿大意", "专家",
    "experts", "education", "mitigation", "awareness", "on the rise", "risks", "safety coverage",
    "fire safety", "inside the", "incidents", "coverage", "challenge", "prepare", "readiness",
    "can catch fire", "can ignite", "can explode", "rising", "linked to", "half of", "percent",
]

LEGAL_TERMS = ["lawsuit", "sues", "sued", "suing", "wrongful-death", "wrongful death", "suit ", "court",
               "trial", "verdict", "settlement", "klage", "verklagt", "procès", "plainte", "demanda",
               "소송", "피소", "提訴", "訴訟", "起诉", "起訴"]

RECALL_TERMS = ["recall", "recalls", "recalled", "rückruf", "rappel", "richiamo", "retirada",
                "召回", "リコール", "리콜"]

# Verbs/outcomes that mark a specific event rather than a topic.
EVENT_TERMS = [
    "caught fire", "catches fire", "catching fire", "bursts into flames", "burst into flames",
    "went up in flames", "goes up in flames", "engulf", "destroyed", "destroys", "gutted",
    "ignited", "ignites", "erupted", "exploded", "explodes", "killed", "kills", "dies", "died",
    "dead", "deadly", "fatal", "injured", "injures", "hurt", "trapped", "rescued", "crashed",
    "crashes into", "slammed", "plunged", "overturned", "spread", "spreads", "displaced",
    "displaces", "evacuated", "evacuate", "damaged", "torched", "burned", "burnt-out", "shut down",
    "shutting down", "closed", "investigat", "sparking", "sparks", "sparked", "suspected", "extinguished", "put out", "reignited",
    "brennt", "brennendes", "brennender", "zerstört", "ausgebrannt", "abgebrannt", "verletzt",
    "gelöscht", "tot ", "prend feu", "a pris feu", "détruit", "calciné", "blessé", "se incendia",
    "ardió", "calcinado", "muere", "murió", "herido", "prende fuoco", "distrutto", "morto",
    "pegou fogo", "destruído", "spłonął", "yandı", "terbakar", "bốc cháy",
    "起火", "着火", "著火", "自燃", "烧毁", "燒毀", "死亡", "受伤", "受傷", "撞", "炎上", "出火",
    "全焼", "불이 나", "불이 붙", "불타", "전소", "숨져", "사망", "부상", "대피", "났다",
]

EV_REGEX = re.compile(
    r"\belectric(?:al)?\s+(?:[a-z\-]+\s+){0,2}(?:car|suv|truck|van|vehicle|sedan|pickup|jeep|bus|"
    r"lorry|taxi|hatchback|minivan)s?\b|\belectric\s+(?:tesla|mercedes|bmw|audi|porsche|jaguar|"
    r"volvo|hyundai|kia|ford|chevy|chevrolet|nissan|volkswagen|vw|renault|peugeot|fiat|mini|"
    r"toyota|honda|mg|byd|jeep|range rover|land rover|cadillac|gmc|ram|rivian)\b", re.I)

# Words that make an incident concrete (place, casualties, responders).
CONCRETE_TERMS = [
    "firefighters", "fire crews", "fire department", "fire brigade", "fire rescue", "crews",
    "police said", "deputies", "troopers", "authorities said", "killed", "dies", "died",
    "dead", "injured", "hospitalized", "driver", "occupants", "passenger", "garage", "driveway",
    "carport", "home", "house", "apartment", "parking", "highway", "freeway", "interstate",
    "motorway", "i-", "route", "road", "street", "avenue", "boulevard", "lanes", "closed",
    "feuerwehr", "polizei", "pompiers", "sapeurs-pompiers", "vigili del fuoco", "bomberos",
    "bombeiros", "brannvesenet", "räddningstjänsten", "straż", "itfaiye", "pemadam", "bomba",
    "消防", "소방", "警方", "경찰", "고속도로", "주차장", "车库", "車庫", "停车场", "停車場",
    "block of", "county", "township", "station", "haus", "maison", "casa", "아파트",
]
CONCRETE_REGEX = re.compile(r"\b\d+\s+(?:[Cc]ars|[Vv]ehicles|[Hh]omes|[Hh]ouses|[Pp]eople|[Rr]esidents|[Uu]nits)\b|"
                            r"\b(?:I|US|SR|A|M|B|E|N|D|R|CA|NJ|NY)-?\d{1,4}\b")

# ---------------------------------------------------------------------------
# Incident sub-types (multi-label). Order = priority for the primary type.
# ---------------------------------------------------------------------------
TYPE_RULES = [
    ("vessel", ["ferry", "cargo ship", "car carrier", "vessel", "ro-ro", "fähre", "frachter",
                "navire", "traghetto", "运输船", "운반선"]),
    ("submersion", WATER_TERMS),
    ("entrapment/extrication", ["trapped", "entrapment", "entrapped", "pinned", "extricat",
                                "jaws of life", "cut free", "door handle", "doors would not open",
                                "couldn't open", "could not open", "unable to open", "eingeklemmt",
                                "incarcéré", "atrapado", "preso", "受困", "被困", "갇혀",
                                "閉じ込め"]),
    ("fire while charging", ["charging", "charger", "supercharger", "plugged in", "charge point",
                             "charging station", "ladestation", "ladesäule", "beim laden",
                             "en charge", "borne", "in carica", "cargando", "carregando",
                             "lading", "laddning", "充电", "充電", "충전", "รถชาร์จ"]),
    ("post-crash fire", []),            # computed: crash + fire
    ("fire in structure/garage", ["garage", "carport", "car park", "parking garage", "parking deck",
                                  "underground parking", "house fire", "home", "apartment",
                                  "tiefgarage", "parking souterrain", "parkhaus", "地下车库",
                                  "地下車庫", "지하주차장", "主車庫"]),
    ("fire while parked", ["parked", "stationary", "overnight", "driveway", "abgestellt",
                           "stationné", "parcheggiat", "estacionad", "停放", "주차"]),
    ("fire while driving", ["while driving", "on the highway", "on the freeway", "on the interstate",
                            "on the motorway", "on the road", "während der fahrt", "auf der autobahn",
                            "en roulant", "行驶中", "行駛中", "주행 중"]),
    ("spontaneous ignition", ["spontaneous", "self-ignit", "for no apparent reason", "自燃"]),
    ("crash (no fire reported)", []),   # computed: crash, no fire
    ("fire (unspecified)", []),         # fallback when fire but nothing more specific
]

VEHICLE_CLASS_RULES = [
    ("bus", ["electric bus", "e-bus", "school bus", "transit bus", "elektrobus", "bus électrique",
             "autobus", "ônibus", "bus listrik", "电动大巴", "電動巴士", "전기버스", "公交", "公車"]),
    ("truck", ["electric truck", "e-truck", "electric lorry", "semi", "e-lkw", "camion",
               "camión", "电动卡车", "전기트럭", "tractor-trailer", "tesla semi"]),
    ("hybrid/PHEV", ["hybrid", "phev", "plug-in hybrid", "hybride", "híbrido", "ibrida",
                     "hybridbil", "laddhybrid", "混动", "混動", "하이브리드", "ハイブリッド"]),
]

MAKES = {
    "Tesla": ["model 3", "model y", "model s", "model x", "cybertruck", "semi", "roadster"],
    "BYD": ["seal", "dolphin", "atto 3", "han", "tang", "song", "qin", "yuan", "seagull", "sealion"],
    "Hyundai": ["ioniq 5", "ioniq 6", "ioniq 9", "kona electric", "kona", "ioniq"],
    "Kia": ["ev6", "ev9", "ev3", "ev5", "niro ev", "niro"],
    "Chevrolet": ["bolt euv", "bolt ev", "bolt", "equinox ev", "blazer ev", "silverado ev"],
    "Ford": ["mustang mach-e", "mach-e", "f-150 lightning", "lightning", "e-transit"],
    "Rivian": ["r1t", "r1s", "r2", "edv"], "Lucid": ["air", "gravity"],
    "Volkswagen": ["id.3", "id.4", "id.7", "id.buzz", "id. buzz"],
    "Audi": ["e-tron gt", "q4 e-tron", "q8 e-tron", "e-tron"],
    "Mercedes-Benz": ["eqs", "eqe", "eqa", "eqb", "eqc", "eqv", "esprinter"],
    "BMW": ["ix3", "ix1", "ix", "i3", "i4", "i5", "i7"], "Porsche": ["taycan", "macan electric"],
    "Nissan": ["leaf", "ariya"], "Jaguar": ["i-pace"], "Volvo": ["ex30", "ex90", "xc40 recharge", "c40"],
    "Polestar": ["polestar 2", "polestar 3", "polestar 4"], "Renault": ["zoe", "megane e-tech", "5 e-tech"],
    "Skoda": ["enyaq", "elroq"], "MG": ["mg4", "zs ev", "cyberster"], "Jeep": ["wagoneer s", "recon", "4xe"],
    "GMC": ["hummer ev", "sierra ev"], "Cadillac": ["lyriq", "optiq", "escalade iq"],
    "Honda": ["prologue", "e:ny1"], "Toyota": ["bz4x", "prius", "rav4 prime", "rav4 hybrid"],
    "NIO": ["es6", "es8", "et5", "et7"], "XPeng": ["g6", "g9", "p7"], "Zeekr": ["001", "007", "x"],
    "Li Auto": ["l6", "l7", "l8", "l9", "mega"], "Xiaomi": ["su7", "yu7"], "AITO": ["m5", "m7", "m9"],
    "VinFast": ["vf 8", "vf8", "vf 9", "vf9", "vf e34", "vf 3", "vf 5"], "Togg": ["t10x", "t10f"],
    "Leapmotor": ["c10", "c11", "t03"], "Fisker": ["ocean"],
    "Proterra": [], "New Flyer": ["xcelsior charge"], "Yutong": [], "Lion Electric": [],
}
DISTINCTIVE_MODELS = {"cybertruck", "ioniq", "taycan", "enyaq", "elroq", "lyriq", "ariya",
                      "i-pace", "kona electric"}
MAKE_ALIASES = {"chevy": "Chevrolet", "vw": "Volkswagen", "mercedes": "Mercedes-Benz",
                "特斯拉": "Tesla", "テスラ": "Tesla", "테슬라": "Tesla", "เทสลา": "Tesla",
                "比亚迪": "BYD", "比亞迪": "BYD", "蔚来": "NIO", "小鹏": "XPeng", "小米": "Xiaomi",
                "理想": "Li Auto", "问界": "AITO", "현대": "Hyundai", "기아": "Kia",
                "保時捷": "Porsche", "保时捷": "Porsche", "賓士": "Mercedes-Benz", "奔驰": "Mercedes-Benz",
                "寶馬": "BMW", "宝马": "BMW", "福斯": "Volkswagen", "大众": "Volkswagen", "小鵬": "XPeng",
                "蔚來": "NIO", "極氪": "Zeekr", "极氪": "Zeekr", "現代": "Hyundai", "起亞": "Kia",
                "日產": "Nissan", "日产": "Nissan", "特斯拉": "Tesla"}

SUPPRESSION_PATTERNS = [
    (r"\b[\d,\.]+\s*(?:\(?[\d,\.]+\)?\s*)?(?:gallons?|gal)\b(?:\s+of\s+water)?", "water volume"),
    (r"\b[\d,\.]+\s*(?:litres?|liters?|l)\s+(?:of\s+)?water\b", "water volume"),
    (r"\b[\d,\.]+\s*(?:liter|litern)\s+wasser\b", "water volume"),
    (r"\b[\d,\.]+\s*(?:litres?)\s+d'eau\b", "water volume"),
    (r"\b(?:took|for|after|nearly|about|over|more than)\s+[\w\-]+\s+hours?\b", "duration"),
    (r"\b[\d\.]+\s*(?:hours?|hrs)\b", "duration"),
    (r"\b(?:re-?ignit\w*|rekindl\w*|flared (?:up )?again|reflash\w*)\b", "reignition"),
    (r"\b(?:immersion|container|dumpster|submerg\w+ (?:it|the car|the vehicle) in|water tank|"
     r"quarantin\w*|tow(?:ed)? to an? (?:isolated|secure))\b", "isolation/immersion"),
    (r"\b(?:fire blanket|piercing nozzle|battery nozzle|cooling lance|löschlanze|löschcontainer)\b", "special tool"),
    (r"\b(?:toxic|hazmat|hydrogen fluoride|off-?gas\w*|vapou?r cloud)\b", "toxic gas"),
    (r"\b(?:evacuat\w+|shelter in place)\b", "evacuation"),
]

COUNTRY_HINTS = {
    "United States": ["united states", "u.s.", "usa", "miami", "nashville", "邁阿密", "迈阿密", "マイアミ", "마이애미", "美國", "美国", "アメリカ", "미국", "california", "texas", "florida", "new york",
                      "new jersey", "pennsylvania", "illinois", "ohio", "georgia", "michigan",
                      "arizona", "nevada", "washington state", "colorado", "oregon", "virginia",
                      "maryland", "massachusetts", "minnesota", "north carolina", "tennessee",
                      "utah", "fdny", "chp", "i-95", "i-80", "i-5 ", "i-280", "i-10"],
    "Canada": ["canada", "ontario", "quebec", "british columbia", "alberta", "toronto", "vancouver"],
    "United Kingdom": ["united kingdom", " uk ", "england", "scotland", "wales", "london",
                       "manchester", "birmingham", "fire and rescue service"],
    "Ireland": ["ireland", "dublin"], "Australia": ["australia", "sydney", "melbourne", "nsw",
                                                     "queensland", "victoria police"],
    "New Zealand": ["new zealand", "auckland"], "Germany": ["deutschland", "germany", "berlin",
                                                           "münchen", "hamburg", "bayern"],
    "Austria": ["österreich", "austria", "wien"], "Switzerland": ["schweiz", "switzerland", "suisse"],
    "France": ["france", "paris", "lyon", "marseille", "sdis"], "Netherlands": ["netherlands",
                                                                              "nederland", "amsterdam"],
    "Belgium": ["belgium", "belgique", "belgië"], "Italy": ["italy", "italia", "milano", "roma"],
    "Spain": ["spain", "españa", "madrid", "barcelona"], "Portugal": ["portugal", "lisboa"],
    "Norway": ["norway", "norge", "oslo"], "Sweden": ["sweden", "sverige", "stockholm"],
    "Denmark": ["denmark", "danmark"], "Finland": ["finland", "suomi"],
    "Poland": ["poland", "polska", "warszaw"], "Turkey": ["turkey", "türkiye", "istanbul"],
    "China": ["china", "chinese", "中国", "上海", "北京", "广东", "深圳", "浙江"],
    "Taiwan": ["taiwan", "台灣", "台北", "台中", "高雄"], "Hong Kong": ["hong kong", "香港", "kowloon", "new territories", "pat heung", "yuen long", "tuen mun", "sha tin", "tsuen wan"],
    "Japan": ["japan", "日本", "東京", "大阪"], "South Korea": ["korea", "seoul", "busan",
                                                              "인천", "서울", "부산", "경기"],
    "Singapore": ["singapore", "scdf"], "Malaysia": ["malaysia", "kuala lumpur", "bomba"],
    "Indonesia": ["indonesia", "jakarta"], "Thailand": ["thailand", "bangkok", "ไทย"],
    "Vietnam": ["vietnam", "hanoi", "ho chi minh", "việt nam"], "India": ["india", "delhi", "mumbai",
                                                                         "bengaluru", "hyderabad"],
    "Brazil": ["brazil", "brasil", "são paulo", "rio de janeiro"], "Mexico": ["mexico", "méxico"],
    "United Arab Emirates": ["dubai", "abu dhabi", "uae"], "Israel": ["israel", "tel aviv"],
    "South Africa": ["south africa", "johannesburg", "cape town"],
}
EDITION_COUNTRY = {"US": "United States", "GB": "United Kingdom", "CA": "Canada", "AU": "Australia",
                   "IN": "India", "SG": "Singapore", "NZ": "New Zealand", "DE": "Germany",
                   "AT": "Austria", "FR": "France", "NL": "Netherlands", "IT": "Italy", "ES": "Spain",
                   "NO": "Norway", "SE": "Sweden", "PL": "Poland", "MX": "Mexico", "BR": "Brazil",
                   "TW": "Taiwan", "HK": "Hong Kong", "JP": "Japan", "KR": "South Korea",
                   "ID": "Indonesia", "TH": "Thailand", "VN": "Vietnam", "TR": "Turkey"}

from . import config as _config

MIN_SCORE = _config.MIN_SCORE
_LATIN = re.compile(r"^[\x00-ɏ\s\-\.\'’:]+$")
_cache: dict[str, re.Pattern] = {}


def _pattern(term: str) -> re.Pattern:
    p = _cache.get(term)
    if p is None:
        esc = re.escape(term)
        if _LATIN.match(term):
            # word boundary at start; prefix match at end only for multi-char stems
            tail = r"(?![a-z0-9])" if len(term) <= 4 else ""
            p = re.compile(r"(?<![a-z0-9])" + esc + tail, re.I)
        else:
            p = re.compile(esc, re.I)
        _cache[term] = p
    return p


def find_terms(text: str, terms) -> list[str]:
    return [t for t in terms if _pattern(t).search(text)]


@dataclass
class Assessment:
    is_incident: bool
    score: int
    category: str                     # passenger EV / bus / truck / hybrid/PHEV / micromobility
    incident_types: list[str]
    primary_type: str
    make: str = ""
    model: str = ""
    suppression_notes: list[str] = field(default_factory=list)
    country: str = ""
    country_source: str = ""
    reasons: list[str] = field(default_factory=list)
    is_recall: bool = False


# Terms that are fire words in some languages but ordinary English words.
NON_ENGLISH_ONLY = {"brand", "arde", "feu", "brann", "fogo", "bomba", "alev"}


def assess(text_orig: str, text_en: str = "", edition_gl: str = "", source_country: str = "",
           lang: str = "") -> Assessment:
    """Score one article (title + summary) for being a specific EV incident."""
    text = f" {text_orig} \n {text_en} ".lower()
    if lang in ("", "en"):
        # only the English text is present (or language unknown): drop false friends
        _fire_terms = [t for t in FIRE_TERMS if t not in NON_ENGLISH_ONLY]
    else:
        _fire_terms = FIRE_TERMS
    ev = find_terms(text, EV_TERMS)
    micro = find_terms(text, MICROMOBILITY_TERMS)
    fire = find_terms(text, _fire_terms)
    crash = find_terms(text, CRASH_TERMS)
    water = find_terms(text, WATER_TERMS)
    generic = find_terms(text, GENERIC_TERMS)
    concrete = find_terms(text, CONCRETE_TERMS)
    recall = find_terms(text, RECALL_TERMS)
    reasons = []

    # Chinese 电动车/電動車 alone usually means e-bike/e-scooter, not a car.
    ev_car_terms = [t for t in ev if t not in ("电动车", "電動車")]
    if not ev_car_terms and ("电动车" in ev or "電動車" in ev) and extract_make_model(text)[0]:
        ev_car_terms.append("電動車+make")
    if "xiaomi" in ev_car_terms and re.search(r"phone|smartphone|redmi|power ?bank|手机", text):
        ev_car_terms.remove("xiaomi")
    if not ev_car_terms and ("电动车" in ev or "電動車" in ev) and not any(
            k in text for k in ("汽车", "汽車", "轿车", "轎車", "新能源")) and not extract_make_model(text)[0]:
        micro = micro + ["电动车 (ambiguous)"]

    if EV_REGEX.search(text) and "electric vehicle" not in ev_car_terms:
        ev_car_terms.append(EV_REGEX.search(text).group(0).strip())
    event = find_terms(text, EVENT_TERMS)
    if CONCRETE_REGEX.search(f"{text_orig} {text_en}"):
        concrete = concrete + [CONCRETE_REGEX.search(f"{text_orig} {text_en}").group(0)]

    score = 0
    if ev_car_terms:
        score += 2
        reasons.append("ev:" + ",".join(ev_car_terms[:3]))
    elif micro:
        score += 2
        reasons.append("micromobility:" + ",".join(micro[:2]))
    if fire or crash or water:
        score += 2
        reasons.append("event-type:" + ",".join((fire + crash + water)[:3]))
    if event:
        score += 2
        reasons.append("event:" + ",".join(event[:3]))
    if concrete:
        score += 1
        reasons.append("concrete:" + ",".join(concrete[:3]))
    make_named, _ = extract_make_model(text)
    if make_named:
        score += 1
    if generic:
        score -= 3 + (len(generic) > 1)
        reasons.append("generic:" + ",".join(generic[:3]))
    if "?" in text_orig or "？" in text_orig or \
            re.search(r"\b(ev|electric vehicle|electric car|e-bike|battery|vehicle) fires\b(?! (?:in|at|on) )", text):
        score -= 2
        reasons.append("explainer framing")
    if recall:
        score -= 2
        reasons.append("recall")

    has_vehicle = bool(ev_car_terms or micro)
    has_event = bool(fire or crash or water)
    is_incident = has_vehicle and has_event and score >= MIN_SCORE and not (recall and not concrete)

    # category
    if micro and not ev_car_terms:
        category = "micromobility"
    else:
        category = "passenger EV"
        for cls, terms in VEHICLE_CLASS_RULES:
            if find_terms(text, terms):
                category = cls
                break

    # incident types
    types = []
    for name, terms in TYPE_RULES:
        if name == "post-crash fire":
            if crash and fire:
                types.append(name)
        elif name == "crash (no fire reported)":
            if crash and not fire:
                types.append(name)
        elif name == "fire (unspecified)":
            if fire and not any(t for t in types if t not in ("entrapment/extrication",)):
                types.append(name)
        elif terms and find_terms(text, terms):
            if name.startswith("fire") and not fire:
                continue
            types.append(name)
    primary = types[0] if types else ("fire (unspecified)" if fire else "other")
    if find_terms(text, LEGAL_TERMS):
        types.append("follow-up: lawsuit/legal")

    make, model = extract_make_model(text)
    supp = extract_suppression(f"{text_orig} {text_en}")
    country, csrc = detect_country(text, edition_gl, source_country, lang)

    return Assessment(is_incident, score, category, types, primary, make, model, supp,
                      country, csrc, reasons, bool(recall))


def extract_make_model(text: str) -> tuple[str, str]:
    t = text.lower()
    for alias, make in MAKE_ALIASES.items():
        if alias in t:
            models = [m for m in MAKES.get(make, []) if _pattern(m).search(t)]
            return make, (models[0].upper() if models and len(models[0]) <= 4 else
                          models[0].title() if models else "")
    for make, models in MAKES.items():
        if _pattern(make.lower()).search(t):
            found = [m for m in models if _pattern(m).search(t)]
            if found:
                m = found[0]
                return make, (m.upper() if len(m) <= 4 else m.title())
            return make, ""
    # model-only mentions (e.g. "Cybertruck", "Ioniq 5")
    for make, models in MAKES.items():
        for m in models:
            if (re.search(r"[\d\-\.]", m) or m in DISTINCTIVE_MODELS) and len(m) > 3 and _pattern(m).search(t):
                return make, m.title()
    return "", ""


def extract_suppression(text: str) -> list[str]:
    notes = []
    for pat, label in SUPPRESSION_PATTERNS:
        for m in re.finditer(pat, text, re.I):
            snippet = m.group(0).strip()
            if label == "duration" and not re.search(r"fire|burn|extinguish|blaze|took|crews", text, re.I):
                continue
            notes.append(f"{label}: {snippet}")
    # de-dup while keeping order
    seen, out = set(), []
    for n in notes:
        if n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
    return out[:6]


def _hint_in(hint: str, low: str) -> bool:
    """Latin-script hints must match whole words ("usa" is not in Indonesian "usai")."""
    h = hint.lower()
    if re.fullmatch(r"[a-z .'\-]+", h):
        return re.search(r"(?<![a-z])" + re.escape(h) + r"(?![a-z])", low) is not None
    return h in low


def detect_country(text: str, edition_gl: str = "", source_country: str = "", lang: str = "") -> tuple[str, str]:
    low = text.lower()
    for country, hints in COUNTRY_HINTS.items():
        if any(_hint_in(h, low) for h in hints):
            return country, "text"
    lang_country = {"id": "Indonesia", "ko": "South Korea", "ja": "Japan", "tr": "Turkey", "th": "Thailand",
                    "vi": "Vietnam", "pl": "Poland", "it": "Italy", "nl": "Netherlands", "sv": "Sweden",
                    "no": "Norway", "fi": "Finland", "da": "Denmark"}.get(lang)
    if lang_country and edition_gl in ("US", "GB", "CA", "AU", "IN", "SG", "NZ", ""):
        return lang_country, "article language"
    if source_country:
        return source_country, "outlet country"
    if edition_gl and edition_gl in EDITION_COUNTRY:
        return EDITION_COUNTRY[edition_gl], "news edition"
    return "", ""
