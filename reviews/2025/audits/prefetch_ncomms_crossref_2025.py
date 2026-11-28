"""Fetch publisher-deposited 2025 Nature Communications metadata in pages.

Only the 865 candidate DOI matches are cached in /tmp; no review is changed.
"""
import difflib
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CACHE = Path('/tmp/wangwanting-ncomms-crossref-2025.json')
SOURCE = 'https://api.crossref.org/journals/2041-1723/works'

def main():
    papers = [x for x in json.loads((ROOT/'reviews/2025/Blueblue1101.json').read_text()) if x['venue']=='ncomms']
    bydoi = {x['doi'].lower(): x for x in papers}
    assert len(papers)==len(bydoi)==865
    cursor = '*'
    found = {}
    processed = 0
    while True:
        params = urllib.parse.urlencode({'filter':'from-pub-date:2025-01-01,until-pub-date:2025-12-31',
            'select':'DOI,title,author,URL','rows':1000,'cursor':cursor})
        url = SOURCE + '?' + params
        for attempt in range(6):
            try:
                req=urllib.request.Request(url,headers={'User-Agent':'BUPT-AI4S publisher metadata audit'})
                with urllib.request.urlopen(req,timeout=90) as response: data=json.load(response)['message']
                break
            except (urllib.error.HTTPError, TimeoutError) as exc:
                if attempt==5:raise
                time.sleep(3*(attempt+1))
        assert data['total-results']==12633, data['total-results']
        items=data['items']
        for item in items:
            doi=item['DOI'].lower()
            if doi in bydoi:
                p=bydoi[doi]
                title=html.unescape((item.get('title') or [''])[0])
                norm=lambda s:re.sub(r'[^a-z0-9]','',s.lower())
                assert difflib.SequenceMatcher(None,norm(title),norm(p['title'])).ratio()>=.9,(doi,title,p['title'])
                authors=[' '.join(filter(None,[a.get('given'),a.get('family')])) for a in item.get('author',[])]
                found[p['id']]={'doi':p['doi'],'title':title,'authors':authors,
                    'url':p.get('url') or item.get('URL'),'checked_at':'2026-11-28',
                    'evidence_urls':['https://api.crossref.org/works/'+urllib.parse.quote(p['doi'],safe='/')]}
        processed+=len(items)
        print(processed,len(found),flush=True)
        if len(items)<1000:break
        cursor=data['next-cursor']
    assert processed==12633,processed
    assert len(found)==865,(len(found),[p['doi'] for p in papers if p['id'] not in found][:10])
    CACHE.write_text(json.dumps(found,ensure_ascii=False,indent=2)+'\n')
    print('Matched all 865 candidate DOI/titles. Records without registered authors need individual document-type review:',
          [bydoi[x['doi'].lower()]['title'] for x in found.values() if not x['authors']])
    print('Candidate metadata cache:',CACHE)

if __name__=='__main__':main()
