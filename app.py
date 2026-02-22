import os
import re
import html
import yaml
from flask import Flask, render_template, request, redirect, url_for, flash, session
from markupsafe import Markup

from src.fetcher import fetch_jobs, fetch_job_detail
from src.analyzer import analyze_job, generate_cover_letter
from src import tracker

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.yaml")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "job-hunter-dev-secret")


def _markdown_to_html(text):
    """Minimal markdown-to-HTML converter for Claude's analysis output."""
    text = html.escape(text)
    # Headers
    text = re.sub(r'^## (.+)$', r'<h2>\1</h2>', text, flags=re.MULTILINE)
    text = re.sub(r'^### (.+)$', r'<h3>\1</h3>', text, flags=re.MULTILINE)
    # Bold
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    # Italic / em
    text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)
    # Numbered list items
    text = re.sub(r'^\d+\. (.+)$', r'<li>\1</li>', text, flags=re.MULTILINE)
    # Bullet list items
    text = re.sub(r'^[-*] (.+)$', r'<li>\1</li>', text, flags=re.MULTILINE)
    # Wrap consecutive <li> blocks in <ul>
    text = re.sub(r'(<li>.*?</li>(\n|$))+', lambda m: '<ul>' + m.group(0) + '</ul>', text, flags=re.DOTALL)
    # Paragraphs: blank-line separated non-tag blocks
    lines = text.split('\n')
    result, para = [], []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if para:
                block = ' '.join(para)
                if not block.startswith('<'):
                    result.append(f'<p>{block}</p>')
                else:
                    result.append(block)
                para = []
        else:
            para.append(stripped)
    if para:
        block = ' '.join(para)
        if not block.startswith('<'):
            result.append(f'<p>{block}</p>')
        else:
            result.append(block)
    return Markup('\n'.join(result))


app.jinja_env.filters['markdown_to_html'] = _markdown_to_html

# In-memory cache: analysis and cover letters keyed by muse_id
_analysis_cache = {}
_cover_cache = {}


def load_config():
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)


def save_config(data):
    with open(CONFIG_PATH, "w") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True)


@app.route("/")
def index():
    return render_template("index.html", profile=load_config())


@app.route("/search")
def search():
    category = request.args.get("category", "all")
    location = request.args.get("location", "").strip()
    page = int(request.args.get("page", 1))

    if not location:
        location = load_config().get("location", "")

    try:
        jobs, page_count = fetch_jobs(
            category=category,
            location=location if location else None,
            page=page,
        )
        error = None
    except RuntimeError as e:
        jobs, page_count, error = [], 1, str(e)

    return render_template(
        "index.html",
        jobs=jobs,
        category=category,
        location=location,
        page=page,
        page_count=page_count,
        error=error,
        profile=load_config(),
    )


@app.route("/job/<int:muse_id>")
def job_detail(muse_id):
    try:
        job = fetch_job_detail(muse_id)
    except RuntimeError as e:
        return render_template("error.html", message=str(e)), 500

    analysis = _analysis_cache.get(muse_id)
    analyzing = False

    if not analysis:
        try:
            profile = load_config()
            analysis = analyze_job(job, profile)
            _analysis_cache[muse_id] = analysis
        except RuntimeError as e:
            analysis = f"_Error generating analysis: {e}_"

    saved = tracker.is_saved(muse_id)
    saved_job = tracker.get_job(muse_id)

    return render_template(
        "job.html",
        job=job,
        analysis=analysis,
        saved=saved,
        saved_job=saved_job,
        analyzing=analyzing,
        profile=load_config(),
    )


@app.route("/save/<int:muse_id>", methods=["POST"])
def save_job(muse_id):
    title = request.form.get("title", "")
    company = request.form.get("company", "")
    url = request.form.get("url", "")
    tracker.save_job(muse_id, title, company, url)
    flash(f'"{title}" saved to your job list.', "success")
    return redirect(url_for("job_detail", muse_id=muse_id))


@app.route("/status/<int:muse_id>", methods=["POST"])
def update_status(muse_id):
    status = request.form.get("status", "interested")
    tracker.update_status(muse_id, status)
    return redirect(url_for("saved"))


@app.route("/saved")
def saved():
    jobs = tracker.get_all_jobs()
    return render_template("saved.html", jobs=jobs, profile=load_config())


@app.route("/cover/<int:muse_id>")
def cover_letter(muse_id):
    cover = _cover_cache.get(muse_id)

    if not cover:
        try:
            job = fetch_job_detail(muse_id)
            profile = load_config()
            cover = generate_cover_letter(job, profile)
            _cover_cache[muse_id] = cover
        except RuntimeError as e:
            return render_template("error.html", message=str(e)), 500

    job = _cover_cache.get(f"job_{muse_id}") or {"title": "", "company": ""}
    try:
        job = fetch_job_detail(muse_id)
    except RuntimeError:
        pass

    return render_template("cover.html", cover=cover, job=job, muse_id=muse_id, profile=load_config())


@app.route("/cover/<int:muse_id>/regenerate", methods=["POST"])
def regenerate_cover(muse_id):
    _cover_cache.pop(muse_id, None)
    return redirect(url_for("cover_letter", muse_id=muse_id))


@app.route("/setup", methods=["GET", "POST"])
def setup():
    if request.method == "POST":
        config = {
            "name": request.form.get("name", "").strip(),
            "location": request.form.get("location", "").strip(),
            "target_roles": [r.strip() for r in request.form.get("target_roles", "").split("\n") if r.strip()],
            "skills": [s.strip() for s in request.form.get("skills", "").split("\n") if s.strip()],
            "education": request.form.get("education", "").strip(),
            "experience_years": int(request.form.get("experience_years", 0) or 0),
            "notes": request.form.get("notes", "").strip(),
        }
        save_config(config)
        flash("Profile updated.", "success")
        return redirect(url_for("setup"))

    return render_template("setup.html", config=load_config(), profile=load_config())


if __name__ == "__main__":
    app.run(debug=True, port=5000)
