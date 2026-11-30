import concurrent.futures
import hashlib
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

BASE = 'https://www.nature.com/natcomputsci/sitemap/2026/{}/articles.xml'
DOIS = ['10.1038/s43588-026-' + x for x in (
    '01041-6', '01058-x', '01082-x', '01084-9', '01099-2', '01103-9', '01109-3')]

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=45) as response:
        return response.read().decode('utf-8')

def month(n):
    xml = ET.fromstring(fetch(BASE.format(n)))
    return n, [e.text for e in xml.iter() if e.tag.endswith('loc')]

def article(doi):
    url = 'https://www.nature.com/articles/' + doi.split('/')[-1]
    source = fetch(url)
    ld = json.loads(re.search(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', source, re.S).group(1))
    ld = ld.get('mainEntity', ld)
    meta_type = re.search(r'<meta name="citation_article_type" content="([^"]+)', source)
    meta_authors = re.findall(r'<meta name="citation_author" content="([^"]+)', source)
    crossref_url = 'https://api.crossref.org/works/' + doi
    try:
        crossref = json.loads(fetch(crossref_url))['message']
    except Exception:
        crossref = {}
    abstract = crossref.get('abstract') or ld.get('description') or ''
    if crossref.get('abstract'):
        abstract = html.unescape(re.sub(r'<[^>]+>', ' ', abstract))
        abstract = ' '.join(abstract.split())
        abstract = re.sub(r'^Abstract\s+', '', abstract)
    return {
        'doi': doi, 'url': url, 'crossref_url': crossref_url if crossref else None,
        'title': html.unescape(ld.get('headline', '')),
        'article_type': meta_type.group(1) if meta_type else None,
        'published': ld.get('datePublished', '')[:10],
        'authors': [html.unescape(n) for n in meta_authors] or [a.get('name') for a in ld.get('author', [])],
        'orcid': [a.get('url') for a in ld.get('author', []) if a.get('url', '').startswith('http://orcid.org/')],
        'abstract': abstract,
        'keywords': ld.get('keywords', []),
        'pages': crossref.get('page'),
    }

with concurrent.futures.ThreadPoolExecutor(max_workers=11) as pool:
    months = dict(pool.map(month, range(1, 12)))
urls = sorted(set(u for v in months.values() for u in v))
official = sorted('10.1038/' + u.rsplit('/', 1)[-1] for u in urls)
with concurrent.futures.ThreadPoolExecutor(max_workers=7) as pool:
    articles = list(pool.map(article, DOIS))
out = {
    'source': 'Nature Computational Science 2026 publisher monthly article sitemaps',
    'checked_at': datetime.now(timezone.utc).isoformat(),
    'official_directory': 'https://www.nature.com/natcomputsci/articles?year=2026',
    'monthly_sitemaps': [{'month': n, 'url': BASE.format(n), 'count': len(months[n])} for n in range(1,12)],
    'official_unique_doi_count': len(official),
    'official_doi_sha256': hashlib.sha256('\n'.join(official).encode()).hexdigest(),
    'official_dois': official,
    'new_articles': articles,
}
with open('/tmp/natcomputsci-official-2026.json', 'w') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print(json.dumps({'count': len(official), 'articles': [{k:a[k] for k in ('doi','title','article_type','published','abstract')} for a in articles]}, ensure_ascii=False, indent=2))
