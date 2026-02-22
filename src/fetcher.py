import os
import requests

MUSE_API_BASE = "https://www.themuse.com/api/public/jobs"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

CATEGORY_MAP = {
    "admin": "Administration and Office",
    "tech": "Computer and IT",
    "all": None,
}


def fetch_jobs(category="all", location=None, page=1, per_page=20):
    """Fetch entry-level jobs from The Muse API.

    Returns a list of dicts with: id, title, company, location, teaser, url, date.
    """
    params = {
        "level": "Entry Level",
        "page": page - 1,  # API is 0-indexed
        "per_page": per_page,
        "descending": "true",
    }

    api_key = os.environ.get("MUSE_API_KEY")
    if api_key:
        params["api_key"] = api_key

    mapped_category = CATEGORY_MAP.get(category)
    if mapped_category:
        params["category"] = mapped_category

    if location:
        params["location"] = location

    try:
        resp = requests.get(MUSE_API_BASE, params=params, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        raise RuntimeError(f"Failed to fetch jobs from The Muse: {e}")

    results = []
    for job in data.get("results", []):
        locations = [loc.get("name", "") for loc in job.get("locations", [])]
        results.append({
            "id": job.get("id"),
            "title": job.get("name", "Untitled"),
            "company": job.get("company", {}).get("name", "Unknown"),
            "location": ", ".join(locations) if locations else "Remote / Unspecified",
            "teaser": job.get("contents", "")[:300].strip(),
            "url": job.get("refs", {}).get("landing_page", "#"),
            "date": job.get("publication_date", "")[:10],
            "categories": [c.get("name", "") for c in job.get("categories", [])],
            "levels": [lv.get("name", "") for lv in job.get("levels", [])],
        })

    return results, data.get("page_count", 1)


def fetch_job_detail(muse_id):
    """Fetch a single job's full details including HTML description."""
    url = f"{MUSE_API_BASE}/{muse_id}"
    params = {}
    api_key = os.environ.get("MUSE_API_KEY")
    if api_key:
        params["api_key"] = api_key

    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        job = resp.json()
    except requests.RequestException as e:
        raise RuntimeError(f"Failed to fetch job {muse_id}: {e}")

    locations = [loc.get("name", "") for loc in job.get("locations", [])]
    return {
        "id": job.get("id"),
        "title": job.get("name", "Untitled"),
        "company": job.get("company", {}).get("name", "Unknown"),
        "location": ", ".join(locations) if locations else "Remote / Unspecified",
        "description": job.get("contents", ""),
        "url": job.get("refs", {}).get("landing_page", "#"),
        "date": job.get("publication_date", "")[:10],
        "categories": [c.get("name", "") for c in job.get("categories", [])],
        "levels": [lv.get("name", "") for lv in job.get("levels", [])],
    }
