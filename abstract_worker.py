"""Look DOIs up in OpenAIRE on another machine. Standard library only, Python 3.6+, no credentials.

    python3 abstract_worker.py dois.txt out.jsonl

dois.txt has one DOI a line and may grow while this runs; a line END closes it. out.jsonl gets
{"doi", "text"} for a hit and {"doi"} for a miss, so a restarted run skips what was already asked.
Import the hits with `fast_abstracts.py --import-hits`.
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

GRAPH = 'https://api.openaire.eu/graph/v2/researchProducts?'
WORKERS, INTERVAL, BATCH = 12, 0.51, 10  # 7199 requests an hour, 10 DOIs each
LOCK, NEXT = threading.Lock(), [0.0]


def slot():
    with LOCK:
        start = max(time.time(), NEXT[0])
        NEXT[0] = start + INTERVAL
    time.sleep(max(0.0, start - time.time()))


def lookup(dois):
    url = GRAPH + urllib.parse.urlencode({'pid': ','.join(dois), 'pageSize': 100})
    for attempt in range(6):
        slot()
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'academic-crawler', 'Accept': 'application/json'})
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.loads(response.read().decode('utf-8'))
            break
        except urllib.error.HTTPError as exc:
            pause = int(exc.headers.get('Retry-After') or 0) if (exc.headers.get('Retry-After') or '0').isdigit() else 0
            if exc.code == 429:
                with LOCK:  # every thread waits
                    NEXT[0] = max(NEXT[0], time.time() + max(pause, 60))
            elif exc.code < 500:
                return None
            time.sleep(10 * (attempt + 1))
        except Exception:  # noqa: BLE001 - network trouble: try again
            time.sleep(10 * (attempt + 1))
    else:
        return None
    wanted, found = set(dois), {}
    for product in data.get('results') or []:
        text = next((t for t in product.get('descriptions') or [] if len(t or '') > 200), None)
        for pid in product.get('pids') or [] if text else []:
            doi = str(pid.get('value') or '').lower()
            if pid.get('scheme') == 'doi' and doi in wanted:
                found.setdefault(doi, text[:20000])
    return found


def main(source, target):
    done = set()
    if os.path.exists(target):
        with open(target, encoding='utf-8') as stream:
            for line in stream:
                try:
                    done.add(json.loads(line)['doi'])
                except (ValueError, KeyError):
                    pass
    counts, started, closed, at = [0, 0, 0], time.time(), False, 0
    out = open(target, 'a', encoding='utf-8')

    def work(batch):
        found = lookup(batch)
        with LOCK:
            if found is None:
                counts[2] += 1
                return
            for doi in batch:
                out.write(json.dumps({'doi': doi, 'text': found[doi]} if doi in found else {'doi': doi}) + '\n')
            out.flush()
            counts[0] += len(batch)
            counts[1] += len(found)

    with ThreadPoolExecutor(WORKERS) as pool:
        while not closed:
            with open(source, encoding='utf-8') as stream:
                lines = stream.read().split()
            fresh, at = lines[at:], len(lines)
            closed = 'END' in fresh
            todo = [doi for doi in dict.fromkeys(fresh) if doi != 'END' and doi not in done]
            done.update(todo)
            for _ in pool.map(work, [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]):
                if time.time() - started > 60 and counts[0] % 500 < BATCH:
                    print('asked %d hits %d failed batches %d, %d DOI/h' % (
                        counts[0], counts[1], counts[2], counts[0] / (time.time() - started) * 3600), flush=True)
            if not closed:
                time.sleep(20)
    out.close()
    print('DONE asked %d hits %d failed batches %d' % tuple(counts), flush=True)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
