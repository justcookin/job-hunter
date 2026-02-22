import json
import os
from datetime import date

JOBS_FILE = os.path.join(os.path.dirname(__file__), "..", "output", "jobs.json")


def _load():
    if not os.path.exists(JOBS_FILE):
        return []
    with open(JOBS_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []


def _save(jobs):
    os.makedirs(os.path.dirname(JOBS_FILE), exist_ok=True)
    with open(JOBS_FILE, "w") as f:
        json.dump(jobs, f, indent=2)


def get_all_jobs():
    return _load()


def get_job(muse_id):
    muse_id = str(muse_id)
    for job in _load():
        if str(job.get("muse_id")) == muse_id:
            return job
    return None


def save_job(muse_id, title, company, url):
    jobs = _load()
    muse_id = str(muse_id)
    # Don't duplicate
    for job in jobs:
        if str(job.get("muse_id")) == muse_id:
            return False  # already saved
    jobs.append({
        "muse_id": muse_id,
        "title": title,
        "company": company,
        "url": url,
        "date_saved": str(date.today()),
        "status": "interested",
    })
    _save(jobs)
    return True


def update_status(muse_id, status):
    valid = {"interested", "applied", "rejected"}
    if status not in valid:
        raise ValueError(f"Invalid status: {status}")
    jobs = _load()
    muse_id = str(muse_id)
    for job in jobs:
        if str(job.get("muse_id")) == muse_id:
            job["status"] = status
            _save(jobs)
            return True
    return False


def is_saved(muse_id):
    return get_job(muse_id) is not None
