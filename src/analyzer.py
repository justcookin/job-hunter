import os
import re
import anthropic

_client = None


def _get_client():
    global _client
    if _client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY environment variable is not set.")
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


def _profile_text(profile):
    skills = ", ".join(profile.get("skills", []))
    roles = ", ".join(profile.get("target_roles", []))
    return (
        f"Name: {profile.get('name', 'Applicant')}\n"
        f"Location: {profile.get('location', 'Not specified')}\n"
        f"Target roles: {roles}\n"
        f"Skills: {skills}\n"
        f"Education: {profile.get('education', 'Not specified')}\n"
        f"Years of experience: {profile.get('experience_years', 0)}\n"
        f"Notes: {profile.get('notes', '')}"
    )


def analyze_job(job, profile):
    """Analyze a job posting with Claude and return structured markdown."""
    # Strip HTML tags from description for cleaner input
    description = re.sub(r"<[^>]+>", " ", job.get("description", ""))
    description = re.sub(r"\s+", " ", description).strip()

    profile_text = _profile_text(profile)

    prompt = f"""You are a career coach helping a job seeker evaluate and prepare for a job application.

## Candidate Profile
{profile_text}

## Job Posting
**Title:** {job['title']}
**Company:** {job['company']}
**Location:** {job['location']}

**Description:**
{description[:4000]}

---

Analyze this job posting for the candidate. Return your analysis in exactly this markdown format:

## Requirements Breakdown
**Must-haves:** List the non-negotiable requirements
**Nice-to-haves:** List the preferred but optional qualifications
**Learning/apprenticeship signals:** Note any language suggesting training, mentorship, or on-the-job learning

## Your Fit  (score: X/10)
**You likely have:** Skills and experience the candidate probably has
**Gaps to address:** Skills or experience the candidate may be missing

## How to Stand Out
1. First specific tip
2. Second specific tip
3. Third specific tip

## Research Before Applying
- Key things to research about the company or role before applying

Be specific, practical, and encouraging. Focus on entry-level realities."""

    client = _get_client()
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text


def generate_cover_letter(job, profile):
    """Generate a tailored cover letter for the job."""
    description = re.sub(r"<[^>]+>", " ", job.get("description", ""))
    description = re.sub(r"\s+", " ", description).strip()

    profile_text = _profile_text(profile)

    prompt = f"""You are an expert cover letter writer. Write a compelling, genuine 3-paragraph cover letter.

## Candidate Profile
{profile_text}

## Job Posting
**Title:** {job['title']}
**Company:** {job['company']}
**Location:** {job['location']}

**Description:**
{description[:4000]}

---

Write a 3-paragraph cover letter that:
1. Opens with genuine enthusiasm for this specific role and company (not generic)
2. Connects the candidate's transferable skills to the job requirements — emphasize eagerness to learn and grow
3. Closes confidently, requests an interview, and thanks them

Use a warm, professional tone. Keep it under 350 words. Do NOT include placeholders like [Your Name] — use the actual candidate name from the profile. Start directly with "Dear Hiring Manager," and end with the candidate's name.

Return only the cover letter text, no commentary."""

    client = _get_client()
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text
