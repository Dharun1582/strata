import re

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_SLUG = 60


class SlugError(ValueError):
    pass


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:MAX_SLUG].strip("-")
    return slug or "album"


def normalise_slug(raw: str) -> str:
    slug = raw.strip().lower()
    if not SLUG_RE.fullmatch(slug) or len(slug) > MAX_SLUG:
        raise SlugError("Use lowercase letters, numbers and single hyphens (max 60 characters)")
    return slug
