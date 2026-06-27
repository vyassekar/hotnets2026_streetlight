import json
import time
import urllib.request
from pathlib import Path

BASE_URL = "https://dblp.org/search/publ/api?q=toc%3Adb/conf/sigcomm/sigcomm{year}.bht%3A&h=1000&format=json"
DATA_DIR = Path("sigcomm_data")
SLEEP_SECONDS = 30.0

def year_file(year: int) -> Path:
    return DATA_DIR / f"{year}.json"

def fetch_year(year: int) -> list[dict]:
    url = BASE_URL.format(year=year)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
        hits = data.get("result", {}).get("hits", {}).get("hit", [])
        papers = []
        for hit in hits:
            info = hit.get("info", {})
            papers.append({
                "title": info.get("title", ""),
                "authors": info.get("authors", {}).get("author", []),
                "year": info.get("year", str(year)),
                "doi": info.get("doi", ""),
            })
        return papers
    except Exception as e:
        print(f"  ERROR: {e}")
        return []

def main():
    DATA_DIR.mkdir(exist_ok=True)
    years = range(1990, 2026)
    fetched = 0

    for year in years:
        out = year_file(year)
        if out.exists():
            papers = json.loads(out.read_text())
            print(f"Skipping {year} (cached: {len(papers)} papers)")
            continue

        print(f"Fetching {year}...", end=" ", flush=True)
        papers = fetch_year(year)
        if papers:
            out.write_text(json.dumps(papers, indent=2))
            print(f"{len(papers)} papers")
        else:
            print("no results")

        fetched += 1
        if fetched > 0:
            time.sleep(SLEEP_SECONDS)

    all_papers = []
    for year in years:
        out = year_file(year)
        if out.exists():
            all_papers.extend(json.loads(out.read_text()))

    print(f"\nTotal: {len(all_papers)} papers across {sum(1 for y in years if year_file(y).exists())} years")

if __name__ == "__main__":
    main()
