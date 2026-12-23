import re
from .config import PREFERENCES

# ---------------------------------------------------------------------------
# Experience requirement parsing
# ---------------------------------------------------------------------------

_SOFT_REQUIREMENT = re.compile(r"preferred|preferable|nice to have|desirable|good to have|plus\b", re.I)

_YEAR_PATTERNS = [
    re.compile(r"(\d+(?:\.\d+)?)\s*\+\s*years?", re.I),
    re.compile(r"(?:minimum|min\.?|at least)\s*(?:of\s*)?(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", re.I),
    re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)\s*(?:years?|yrs?)", re.I),
    re.compile(r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp\b)", re.I),
]

_FRESHER_TERMS = [
    "fresher", "freshers", "entry level", "entry-level",
    "graduate trainee", "trainee", "new grad", "recent graduate",
    "0-1 year", "0-1 yr", "0 to 1 year", "0–1 year", "1 year",
    "junior", "associate", "beginner", "internship", "intern",
]

# ---------------------------------------------------------------------------
# Role relevance — a bare "engineer" must NEVER qualify on its own.
# ---------------------------------------------------------------------------

# Engineering disciplines that are never software-development roles.
_NON_SOFTWARE_TITLE_RE = re.compile(
    r"\b(field|sales|hardware|network|civil|mechanical|electrical|electronics|"
    r"robotics|telecom\w*|customer|bpo|manufacturing|industrial|chemical|"
    r"biomedical|firmware|aerospace|automotive|marine|nuclear|petroleum|"
    r"geological|mining|agriculture|food|textile|architectural|structural|"
    r"environmental|acoustic|broadcast|facilities|maintenance|quality assurance|"
    r"test engineer|qa engineer|quality engineer|validator|"
    r"solutions?|presales?|pre-sales|support|technician|service engineer|"
    r"field service|application support)\b",
    re.I,
)

# Roman-numeral / level suffixes in titles ("Software Engineer III") indicate
# mid-level-or-above roles — excluded even without explicit year requirements.
_SENIORITY_NUMERAL_RE = re.compile(r"(?<![a-z0-9])(ii|iii|iv|v|vi|vii|viii)\b")

# Qualifiers that make an "... Engineer" title a software role.
_SOFTWARE_QUALIFIERS = [
    "software", "backend", "back end", "back-end", "frontend", "front end",
    "front-end", "full stack", "full-stack", "fullstack", "web", "mobile",
    "android", "ios", "application", "app", "python", "java", "javascript",
    "typescript", "react", "node", "angular", "vue", "devops", "cloud",
    "platform", "infrastructure", "security", "data", "machine learning",
    "ml", "ai", "integration", "api", "blockchain",
]
_SW_QUALIFIER_RE = re.compile(
    r"(?<![a-z0-9])(" + "|".join(re.escape(q) for q in _SOFTWARE_QUALIFIERS) + r")(?![a-z0-9])"
)

# Description must show real development work for weak (bare "engineer") titles.
_DEV_RESPONSIBILITY_RE = re.compile(
    r"\b(programming|software development|write code|coding|code review|"
    r"python|javascript|typescript|java\b|react|node\.?js|frontend|backend|"
    r"full.?stack|api|database|sql|algorithm|debug|deploy|agile|scrum|"
    r"unit test|git|rest|graphql|microservice)\b",
    re.I,
)

# ---------------------------------------------------------------------------
# Geography
# ---------------------------------------------------------------------------

_REMOTE_FRIENDLY = ("india", "worldwide", "anywhere", "global")
_REMOTE_BLOCKED_RE = re.compile(
    r"\b(usa|u\.s\.|us|united states|canada|ontario|toronto|vancouver|uk|"
    r"united kingdom|england|scotland|wales|northern ireland|"
    # Europe
    r"europe|emea|eu|france|paris|spain|madrid|barcelona|netherlands|"
    r"amsterdam|portugal|lisbon|italy|milan|rome|ireland|dublin|sweden|"
    r"norway|denmark|finland|belgium|austria|switzerland|zurich|germany|"
    r"berlin|munich|hamburg|czech|prague|romania|bucharest|hungary|budapest|"
    r"greece|athens|turkey|istanbul|ukraine|kyiv|russia|moscow|belarus|"
    r"serbia|croatia|slovenia|slovakia|bulgaria|lithuania|latvia|estonia|"
    r"iceland|luxembourg|malta|cyprus|montenegro|albania|bosnia|moldova|"
    r"georgia|armenia|azerbaijan|poland|warsaw|krakow|london|"
    # Asia-Pacific (excl. India)
    r"japan|tokyo|singapore|philippines|manila|vietnam|hanoi|thailand|"
    r"bangkok|indonesia|jakarta|malaysia|kuala lumpur|south korea|seoul|"
    r"taiwan|hong kong|australia|sydney|melbourne|new zealand|auckland|"
    # Middle East / Africa
    r"uae|united arab emirates|dubai|abu dhabi|saudi|riyadh|qatar|doha|"
    r"israel|tel aviv|egypt|cairo|south africa|nigeria|kenya|ghana|"
    r"morocco|tunisia|algeria|pakistan|bangladesh|sri lanka|nepal|"
    # Americas (excl. nothing India-related)
    r"brazil|sao paulo|argentina|buenos aires|chile|santiago|colombia|"
    r"bogota|peru|lima|mexico|guadalajara|monterrey|uruguay|costa rica|"
    r"panama|ecuador|bolivia|paraguay|latam|americas|south america|"
    r"central america|caribbean)\b"
)
# "APAC" and "India" are intentionally NOT blocked: they include India.


def normalize(text):
    return re.sub(r"[^a-z0-9+#. ]+", " ", (text or "").lower()).strip()


def _remote_india_friendly(location):
    if not location:
        return True
    if any(term in location for term in _REMOTE_FRIENDLY):
        return True
    if _REMOTE_BLOCKED_RE.search(location):
        return False
    return "remote" in location


def _required_years(text):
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
    combined = normalize(f"{job.title} {job.description[:2500]}")
    if any(term in combined for term in _FRESHER_TERMS):
        return "Fresher / Entry-level (0-1 Yrs)"
    years = _required_years(f"{job.title}\n{job.description[:2500]}")
    if years > 0:
        return f"Up to {years:g} Yrs" if years < 1 else f"{years:g} Yrs"
    return "Unknown / not specified"


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------

def _title_role_status(job):
    """'strong' | 'weak' | None — never let a bare 'engineer' qualify alone."""
    title = normalize(job.title)
    if _NON_SOFTWARE_TITLE_RE.search(job.title or ""):
        return None
    roles = [normalize(x) for x in PREFERENCES.get("roles", [])]
    if any(role and role in title for role in roles):
        return "strong"
    if any(q in title for q in ["software", "developer", "programmer"]):
        return "strong"
    if "engineer" in title:
        if _SW_QUALIFIER_RE.search(title):
            return "strong"
        return "weak"
    return None


def _experience_ok(job):
    max_years = float(PREFERENCES.get("max_experience_years", 1))
    return _required_years(f"{job.title}\n{job.description[:2500]}") <= max_years


def _location_status(job):
    """Return ('ncr'|'remote'|None)."""
    prefs = PREFERENCES
    location = normalize(job.location)
    ncr_locations = [normalize(x) for x in prefs.get("locations", [])]
    if any(loc and loc in location for loc in ncr_locations):
        return "ncr"
    remote_ok = bool(prefs.get("include_remote", True)) and (
        job.remote or "remote" in location
    ) and _remote_india_friendly(location)
    return "remote" if remote_ok else None


def reject_reason(job):
    """None if the job matches preferences, else a short reason for stats."""
    prefs = PREFERENCES
    title = normalize(job.title)
    combined = normalize(f"{job.title} {job.description[:2500]}")
    excludes = [normalize(x) for x in prefs.get("exclude_keywords", [])]

    exclude_re = re.compile(
        r"(?<![a-z0-9])(" + "|".join(re.escape(t) for t in excludes if t) + r")(?![a-z0-9])"
    ) if any(excludes) else None
    if exclude_re and exclude_re.search(title):
        return "excluded_keyword"
    if _SENIORITY_NUMERAL_RE.search(title):
        return "excluded_keyword"

    status = _title_role_status(job)
    if status is None:
        return "role"
    if status == "weak" and not _DEV_RESPONSIBILITY_RE.search(
            f"{job.title}\n{job.description[:2500]}"):
        return "role"
    if not _experience_ok(job):
        return "experience"
    if _location_status(job) is None:
        return "location"
    return None


def category(job):
    return _location_status(job) if reject_reason(job) is None else None


def matches(job):
    return reject_reason(job) is None
