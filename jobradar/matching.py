import re
from .config import PREFERENCES

# Phrases that downgrade an experience requirement (should not cause exclusion).
_SOFT_REQUIREMENT = re.compile(r"preferred|preferable|nice to have|desirable|good to have|plus\b", re.I)

# Each pattern captures the minimum years of experience a sentence demands.
_YEAR_PATTERNS = [
    # "2+ years", "2 + years of experience"
    re.compile(r"(\d+(?:\.\d+)?)\s*\+\s*years?", re.I),
    # "minimum 2 years", "at least 2 years", "min. 2 yrs"
    re.compile(r"(?:minimum|min\.?|at least)\s*(?:of\s*)?(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", re.I),
    # "0-1 years", "1 to 2 years", "0–1 year"
    re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)\s*(?:years?|yrs?)", re.I),
    # "2 years of experience", "2 years exp"
    re.compile(r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp\b)", re.I),
]

_FRESHER_TERMS = [
    "fresher", "freshers", "entry level", "entry-level",
    "graduate trainee", "trainee", "new grad", "recent graduate",
    "0-1 year", "0-1 yr", "0 to 1 year", "0–1 year", "1 year",
    "junior", "associate", "beginner", "internship", "intern",
]

# Remote roles are only kept when the location is India-friendly: it mentions India,
# is worldwide/anywhere, or is generic "remote" with no blocking geography.
_REMOTE_FRIENDLY = ("india", "worldwide", "anywhere", "global")
_REMOTE_BLOCKED_RE = re.compile(
    r"\b(usa|u\.s\.|us|united states|canada|ontario|toronto|vancouver|uk|"
    r"united kingdom|england|europe|emea|germany|berlin|australia|brazil|"
    r"israel|poland|latam|americas|south america|new zealand)\b"
)


def _remote_india_friendly(location):
    if not location:
        return True
    if any(term in location for term in _REMOTE_FRIENDLY):
        return True
    if _REMOTE_BLOCKED_RE.search(location):
        return False
    return "remote" in location


def normalize(text):
    return re.sub(r"[^a-z0-9+#. ]+", " ", (text or "").lower()).strip()


def _required_years(text):
    """Return the largest minimum-years requirement found in non-'preferred' sentences."""
    required = 0.0
    for sentence in re.split(r"[.!?\n;]+", text or ""):
        if _SOFT_REQUIREMENT.search(sentence):
            continue
        for pattern in _YEAR_PATTERNS:
            for match in pattern.finditer(sentence):
                nums = [float(g) for g in match.groups() if g is not None]
                if nums:
                    required = max(required, nums[0])
    return required


def experience_label(job):
    """Human-readable experience requirement for notifications."""
    combined = normalize(f"{job.title} {job.description[:2500]}")
    if any(term in combined for term in _FRESHER_TERMS):
        return "Fresher / Entry-level (0-1 Yrs)"
    years = _required_years(f"{job.title}\n{job.description[:2500]}")
    if years > 0:
        return f"Up to {years:g} Yrs" if years < 1 else f"{years:g} Yrs"
    # UNKNOWN: experience not stated anywhere — never auto-label as fresher.
    return "Unknown / not specified"


def reject_reason(job):
    """Return None if the job matches, else a short reason string for stats."""
    prefs = PREFERENCES
    title = normalize(job.title)
    combined = normalize(f"{job.title} {job.description[:2500]}")
    locations = [normalize(x) for x in prefs.get("locations", [])]
    roles = [normalize(x) for x in prefs.get("roles", [])]
    excludes = [normalize(x) for x in prefs.get("exclude_keywords", [])]

    if any(term and term in title for term in excludes):
        return "excluded_keyword"

    role_match = any(role in title for role in roles)
    if not role_match:
        # Allow a role keyword in the description only if the title is clearly a developer/engineering role.
        dev_title = any(x in title for x in ["developer", "engineer", "programmer", "software"])
        role_match = dev_title and any(x in combined for x in ["react", "mern", "javascript", "python", "full stack", "frontend"])
    if not role_match:
        return "role"

    # Experience gate: reject jobs requiring more than the configured maximum (default 1 year).
    max_years = float(prefs.get("max_experience_years", 1))
    if _required_years(f"{job.title}\n{job.description[:2500]}") > max_years:
        return "experience"

    location = normalize(job.location)
    location_match = any(loc in location for loc in locations if loc)
    remote_match = bool(prefs.get("include_remote", True)) and (
        job.remote or "remote" in location
    ) and _remote_india_friendly(location)
    if not (location_match or remote_match):
        return "location"
    return None


def matches(job):
    return reject_reason(job) is None
