import time, hashlib, re, os
from src.utils import db

from src.utils.config import env_float, env_int

DR_EVIDENCE_WINDOW_HOURS = env_int("DR_EVIDENCE_WINDOW_HOURS", 24)
DR_EVIDENCE_THRESHOLD = env_float("DR_EVIDENCE_THRESHOLD", 2.0)
DR_EVIDENCE_THRESHOLD_HELD = env_float("DR_EVIDENCE_THRESHOLD_HELD", 1.6)
DR_DEBOUNCE_MIN = env_int("DR_DEBOUNCE_MIN", 15)
DR_FAST_JUMP = env_float("DR_FAST_JUMP", 1.5)

DR_W_SRC_SEC = env_float("DR_W_SRC_SEC", 1.0)
DR_W_SRC_MAJOR = env_float("DR_W_SRC_MAJOR", 0.8)
DR_W_SRC_BLOG = env_float("DR_W_SRC_BLOG", 0.4)
DR_W_TAG_EARNINGS = env_float("DR_W_TAG_EARNINGS", 1.0)
DR_W_TAG_REGULATORY = env_float("DR_W_TAG_REGULATORY", 0.9)
DR_W_TAG_MA = env_float("DR_W_TAG_MA", 0.8)
DR_W_TAG_RATING = env_float("DR_W_TAG_RATING", 0.6)
DR_W_SENT_EXTREME = env_float("DR_W_SENT_EXTREME", 0.2)

MAINSTREAM = {x.strip() for x in os.getenv("DR_MAINSTREAM_SOURCES","").split(",") if x.strip()}
DUP_DECAY = env_float("DR_TOPIC_DUP_DECAY", 0.2)
DUP_DECAY_MS = env_float("DR_TOPIC_DUP_DECAY_MAINSTREAM", 0.5)

_E_KWS = ("earnings","财报","业绩预告","guidance","盈利预警")
_R_KWS = ("sec","antitrust","反垄断","监管","处罚","调查","诉讼","lawsuit")
_M_KWS = ("merger","acquisition","并购","收购","deal","contract","订单","产能")
_T_KWS = ("rating","评级","目标价","target price")

def _domain(url: str) -> str:
    try:
        return re.sub(r"^https?://", "", url).split("/")[0].lower()
    except Exception:
        return ""

def _src_w(url: str) -> float:
    d = _domain(url)
    if "sec.gov" in d: return DR_W_SRC_SEC
    if any(m in d for m in MAINSTREAM): return DR_W_SRC_MAJOR
    return DR_W_SRC_BLOG

def _tag(text: str) -> str:
    t = (text or "").lower()
    if any(k in t for k in _E_KWS): return "earnings"
    if any(k in t for k in _R_KWS): return "regulatory"
    if any(k in t for k in _M_KWS): return "ma"
    if any(k in t for k in _T_KWS): return "rating"
    return "other"

def _tag_w(tag: str) -> float:
    return {
        "earnings": DR_W_TAG_EARNINGS,
        "regulatory": DR_W_TAG_REGULATORY,
        "ma": DR_W_TAG_MA,
        "rating": DR_W_TAG_RATING,
        "other": 0.4
    }.get(tag, 0.4)

def process_news_item(raw: dict, tickers: list[str], sentiment: dict):
    text = (raw.get("title","") + " " + raw.get("summary","")).strip()
    url = raw.get("link","")
    lbl = (sentiment.get("label") or "neutral").lower()
    sc  = float(sentiment.get("score") or 0.5)

    HARD_KEEP = any(k in text.lower() for k in (
        "earnings","财报","业绩预告","guidance","盈利预警",
        "market share","份额","出货","销量",
        "sec","antitrust","反垄断","监管","处罚","调查","诉讼","lawsuit",
        "rating","评级","目标价","target price",
        "merger","acquisition","并购","收购","deal","contract","订单","产能"
    ))
    # LLM screening moved to worker's caller if needed. Here we assume caller ensures keep.
    tag = _tag(text)
    w_src = _src_w(url)
    w_tag = _tag_w(tag)
    w_sent = DR_W_SENT_EXTREME if (lbl in ("positive","negative") and sc >= 0.7) else 0.0

    topic_fp = hashlib.sha1(((_domain(url) or "") + "|" + (raw.get("title","") or "")).lower().encode("utf-8")).hexdigest()[:16]
    per_item = max(0.0, w_src + w_tag + w_sent)

    out = {}
    for t in tickers:
        item = {
            "id": f"{t}:{topic_fp}:{int(time.time())}",
            "ticker": t,
            "title": raw.get("title"),
            "summary": raw.get("summary"),
            "url": url,
            "source": raw.get("source") or url,
            "tag": tag,
            "sentiment_label": lbl,
            "sentiment_score": sc,
            "keep": True,
            "value_score": 1.0 if HARD_KEEP else 0.6,
            "score": per_item,
            "topic_fp": topic_fp,
            "ts": db.nowz()
        }
        db.save_evidence_item(item)
        total = db.sum_evidence(t, DR_EVIDENCE_WINDOW_HOURS)
        db.set_evidence_total(t, total)
        out[t] = total
    return out
