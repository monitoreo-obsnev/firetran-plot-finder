"""
Manual and suggestions, as in MonitorEO and the Borreguiles app: the wiki of the
repository, GitHub issue forms (error and suggestion, in .github/ISSUE_TEMPLATE) and, for
people without a GitHub account, an anonymous form of this app, opened with the version
already filled in.

The wiki: GitHub only has wikis in public repositories (or paid plans), so while the
repository is private the pages live in the wiki/ folder of the repository, and the link
goes there. When it is public (or moved to monitoreo-obsnev), copy wiki/ to the wiki and
set WIKI_URL to REPO_URL + '/wiki'.

The anonymous form: a Google Form of the team account (everest@go.ugr.es), like that of
the Borreguiles app (see docs/feedback_form.md). If FORM_URL is empty the app does not
show it.
"""
from __future__ import annotations

import urllib.parse

from . import __date__, __version__

REPO_URL = 'https://github.com/monitoreo-obsnev/firetran-plot-finder'
WIKI_URL = REPO_URL + '/blob/main/wiki/Home.md'
# "MonitorEO4Restoration: suggestions and errors / sugerencias y errores", owned by
# everest@go.ugr.es (a copy of that of the Borreguiles app, 29-11-2026)
FORM_URL = ('https://docs.google.com/forms/d/e/'
            '1FAIpQLSfwUTvHrWHOjHsCQe0xE0ATiWypM2ZFRzm7735r0SaZBac1aQ/viewform')
FORM_VERSION_FIELD = 'entry.666897268'   # the "Version" question (prefilled link)


def version_text() -> str:
    """'0.2.0 · 29 Nov 2026'."""
    import datetime as dt
    d = dt.date.fromisoformat(__date__)
    return f'{__version__} · {d.day} {d.strftime("%b")} {d.year}'


def issue(template: str) -> str:
    """A new issue with that form (error.yml or suggestion.yml) and the version filled in."""
    return REPO_URL + '/issues/new?' + urllib.parse.urlencode({'template': template, 'version': __version__})


def form() -> str:
    if not FORM_URL:
        return ''
    if FORM_VERSION_FIELD:
        return FORM_URL + '?' + urllib.parse.urlencode({'usp': 'pp_url', FORM_VERSION_FIELD: __version__})
    return FORM_URL
