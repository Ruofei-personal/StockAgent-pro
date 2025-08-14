import feedparser, os, hashlib
import re
from src.utils.logging import log

def clean_html(text: str) -> str:
    """清理HTML标签，保留纯文本"""
    if not text:
        return ""
    
    # 移除HTML标签
    clean_text = re.sub(r'<[^>]+>', '', text)
    
    # 移除HTML实体（更全面的处理）
    html_entities = {
        '&nbsp;': ' ',
        '&amp;': '&',
        '&lt;': '<',
        '&gt;': '>',
        '&quot;': '"',
        '&apos;': "'",
        '&copy;': '©',
        '&reg;': '®',
        '&trade;': '™',
        '&hellip;': '...',
        '&mdash;': '—',
        '&ndash;': '–',
        '&lsquo;': ''',
        '&rsquo;': ''',
        '&ldquo;': '"',
        '&rdquo;': '"',
        '&times;': '×',
        '&divide;': '÷',
        '&plusmn;': '±',
        '&deg;': '°',
        '&infin;': '∞',
        '&ne;': '≠',
        '&le;': '≤',
        '&ge;': '≥',
        '&sum;': '∑',
        '&prod;': '∏',
        '&radic;': '√',
        '&int;': '∫',
        '&alpha;': 'α',
        '&beta;': 'β',
        '&gamma;': 'γ',
        '&delta;': 'δ',
        '&epsilon;': 'ε',
        '&theta;': 'θ',
        '&lambda;': 'λ',
        '&mu;': 'μ',
        '&pi;': 'π',
        '&sigma;': 'σ',
        '&phi;': 'φ',
        '&omega;': 'ω'
    }
    
    for entity, replacement in html_entities.items():
        clean_text = clean_text.replace(entity, replacement)
    
    # 移除多余的空白字符
    clean_text = re.sub(r'\s+', ' ', clean_text)
    
    return clean_text.strip()

def parse_rss_list():
    urls = [u.strip() for u in os.getenv("NEWS_RSS","").split("|") if u.strip()]
    return urls

def iter_entries():
    for url in parse_rss_list():
        try:
            f = feedparser.parse(url)
            for e in f.entries:
                # 清理HTML标签
                title = clean_html(e.get("title",""))
                summary = clean_html(e.get("summary",""))
                
                yield {
                    "title": title,
                    "summary": summary,
                    "link": e.get("link",""),
                    "published": e.get("published","") or e.get("updated",""),
                    "source": url
                }
        except Exception as e:
            log("rss_error", url=url, err=str(e))

def entry_id(entry: dict) -> str:
    base = (entry.get("link") or entry.get("title") or "") + (entry.get("published") or "")
    return hashlib.sha1(base.encode("utf-8")).hexdigest()
