"""Search configuration: which news editions and queries to pull.

Edit this file to add languages, countries or extra RSS feeds. Everything here is
plain data; no network calls happen at import time.
"""

# --- Google News RSS editions -------------------------------------------------
# Each edition: (hl, gl, ceid, language code used for keyword matching/translation)
# Queries are written in that edition's language. `when:Nd` limits recency.
GOOGLE_NEWS_EDITIONS = [
    # English-language editions (largest volume)
    {"hl": "en-US", "gl": "US", "ceid": "US:en", "lang": "en"},
    {"hl": "en-GB", "gl": "GB", "ceid": "GB:en", "lang": "en"},
    {"hl": "en-CA", "gl": "CA", "ceid": "CA:en", "lang": "en"},
    {"hl": "en-AU", "gl": "AU", "ceid": "AU:en", "lang": "en"},
    {"hl": "en-IN", "gl": "IN", "ceid": "IN:en", "lang": "en"},
    {"hl": "en-SG", "gl": "SG", "ceid": "SG:en", "lang": "en"},
    {"hl": "en-NZ", "gl": "NZ", "ceid": "NZ:en", "lang": "en"},
    # Europe
    {"hl": "de", "gl": "DE", "ceid": "DE:de", "lang": "de"},
    {"hl": "de-AT", "gl": "AT", "ceid": "AT:de", "lang": "de"},
    {"hl": "fr", "gl": "FR", "ceid": "FR:fr", "lang": "fr"},
    {"hl": "nl", "gl": "NL", "ceid": "NL:nl", "lang": "nl"},
    {"hl": "it", "gl": "IT", "ceid": "IT:it", "lang": "it"},
    {"hl": "es", "gl": "ES", "ceid": "ES:es", "lang": "es"},
    {"hl": "no", "gl": "NO", "ceid": "NO:no", "lang": "no"},
    {"hl": "sv", "gl": "SE", "ceid": "SE:sv", "lang": "sv"},
    {"hl": "pl", "gl": "PL", "ceid": "PL:pl", "lang": "pl"},
    # Americas
    {"hl": "es-419", "gl": "MX", "ceid": "MX:es-419", "lang": "es"},
    {"hl": "pt-BR", "gl": "BR", "ceid": "BR:pt-419", "lang": "pt"},
    # Asia-Pacific
    {"hl": "zh-TW", "gl": "TW", "ceid": "TW:zh-Hant", "lang": "zh"},
    {"hl": "zh-HK", "gl": "HK", "ceid": "HK:zh-Hant", "lang": "zh"},
    {"hl": "ja", "gl": "JP", "ceid": "JP:ja", "lang": "ja"},
    {"hl": "ko", "gl": "KR", "ceid": "KR:ko", "lang": "ko"},
    {"hl": "id", "gl": "ID", "ceid": "ID:id", "lang": "id"},
    {"hl": "th", "gl": "TH", "ceid": "TH:th", "lang": "th"},
    {"hl": "vi", "gl": "VN", "ceid": "VN:vi", "lang": "vi"},
    {"hl": "tr", "gl": "TR", "ceid": "TR:tr", "lang": "tr"},
]

# Queries per language. Google News supports OR, quotes and when:Nd.
QUERIES = {
    "en": [
        '("electric vehicle" OR "electric car" OR EV OR Tesla) (fire OR blaze OR "caught fire" OR flames)',
        '("electric vehicle" OR EV OR Tesla OR "electric SUV") (crash OR collision) (fire OR trapped OR killed)',
        '("electric bus" OR "electric truck" OR "e-bus" OR "electric lorry") (fire OR blaze OR crash)',
        '("plug-in hybrid" OR hybrid OR PHEV) (car OR vehicle) (fire OR "caught fire")',
        '("lithium-ion" OR battery) ("car fire" OR "vehicle fire") (EV OR electric)',
        '(EV OR "electric car") (submerged OR flood OR "salt water" OR canal OR river) (fire OR rescue)',
        '(EV OR "electric vehicle") charging (fire OR blaze OR explosion)',
    ],
    "de": [
        '(Elektroauto OR E-Auto OR Tesla OR Hybridfahrzeug) (Brand OR brennt OR Feuer OR "in Flammen")',
        '(Elektroauto OR E-Auto OR Tesla) (Unfall OR eingeklemmt OR Feuerwehr)',
        '(Elektrobus OR E-Bus OR E-Lkw) (Brand OR Feuer)',
    ],
    "fr": [
        '("voiture électrique" OR "véhicule électrique" OR Tesla OR hybride) (incendie OR feu OR "prend feu" OR flammes)',
        '("voiture électrique" OR Tesla) (accident OR incarcéré OR pompiers)',
        '("bus électrique" OR "camion électrique") (incendie OR feu)',
    ],
    "nl": [
        '("elektrische auto" OR Tesla OR hybride) (brand OR "vlam gevat" OR brandweer)',
        '("elektrische bus" OR "elektrische vrachtwagen") brand',
    ],
    "it": [
        '("auto elettrica" OR Tesla OR ibrida) (incendio OR fiamme OR "prende fuoco" OR rogo)',
        '("autobus elettrico" OR "bus elettrico") incendio',
    ],
    "es": [
        '("coche eléctrico" OR "vehículo eléctrico" OR "auto eléctrico" OR Tesla OR híbrido) (incendio OR fuego OR llamas OR arde)',
        '("autobús eléctrico" OR "camión eléctrico") (incendio OR fuego)',
    ],
    "pt": [
        '("carro elétrico" OR "veículo elétrico" OR Tesla OR BYD OR híbrido) (incêndio OR fogo OR "pegou fogo" OR chamas)',
        '("ônibus elétrico") (incêndio OR fogo)',
    ],
    "no": ['(elbil OR Tesla OR hybridbil) (brann OR brenner OR brannvesenet)'],
    "sv": ['(elbil OR Tesla OR laddhybrid) (brand OR brinner OR räddningstjänsten)'],
    "pl": ['("samochód elektryczny" OR "auto elektryczne" OR Tesla) (pożar OR płonie OR spłonął)'],
    "zh": [
        '(電動車 OR 電動汽車 OR 特斯拉 OR 比亞迪 OR 新能源車) (起火 OR 自燃 OR 火燒 OR 燒毀 OR 爆炸)',
        '(電動車 OR 特斯拉) (車禍 OR 撞擊 OR 受困)',
    ],
    "ja": ['(電気自動車 OR EV OR テスラ OR ハイブリッド車) (火災 OR 炎上 OR 出火)'],
    "ko": [
        '(전기차 OR 전기자동차 OR 테슬라 OR 하이브리드) (화재 OR 불 OR 열폭주)',
        '(전기차 OR 테슬라) (사고 OR 충돌 OR 갇혀)',
        '(전기버스 OR 전기트럭) 화재',
    ],
    "id": ['("mobil listrik" OR Tesla OR "bus listrik") (terbakar OR kebakaran OR meledak)'],
    "th": ['(รถยนต์ไฟฟ้า OR รถไฟฟ้า OR เทสลา) (ไฟไหม้ OR ลุกไหม้)'],
    "vi": ['("xe điện" OR "ô tô điện" OR VinFast) ("bốc cháy" OR cháy)'],
    "tr": ['("elektrikli araç" OR "elektrikli otomobil" OR Tesla OR Togg) (yangın OR alev OR yandı)'],
}

# How far back each Google News query looks. Daily runs only need ~2 days.
RECENCY = "when:3d"

# --- GDELT DOC 2.0 -------------------------------------------------------------
# GDELT searches ~65 languages of world news. Free, no key; rate limit ~1 req / 5 s.
GDELT_QUERIES = [
    '("electric vehicle" OR "electric car" OR tesla OR "electric bus") (fire OR blaze OR "caught fire")',
    '("electric vehicle" OR "electric car" OR tesla) (crash OR collision) (trapped OR fire)',
]
GDELT_TIMESPAN = "3d"
GDELT_MAX_RECORDS = 250

# --- Extra RSS feeds -----------------------------------------------------------
# Any RSS/Atom feed whose items should be screened. Add fire-service or regional
# outlets here. Leave empty if unsure; the filter screens everything regardless.
EXTRA_FEEDS = [
    # {"name": "CTIF news", "url": "https://ctif.org/rss.xml", "lang": "en"},
]

# --- Run behaviour -------------------------------------------------------------
REQUEST_DELAY_SECONDS = 2.5      # pause between Google News requests
GDELT_DELAY_SECONDS = 6.0        # GDELT asks for >=5 s between calls
USER_AGENT = "ev-incident-monitor/1.0 (+news screening; RSS only)"
DEDUP_WINDOW_DAYS = 4            # same incident reported within this many days
DEDUP_SIMILARITY = 0.34          # token Jaccard threshold for clustering
MIN_SCORE = 5                    # relevance score needed to count as an incident (see classify.py)
FEED_DAYS = 120                  # how many days of incidents the HTML feed shows
