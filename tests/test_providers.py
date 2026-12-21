"""Provider parsing tests using mocked HTTP responses — no network needed."""
import json
from unittest.mock import patch

from jobradar import providers
from jobradar.models import Job


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def test_himalayas_parsing():
    payload = {"jobs": [{
        "guid": "https://himalayas.app/companies/acme/jobs/eng-1",
        "title": "Software Engineer",
        "companyName": "Acme",
        "locationRestrictions": ["India"],
        "applicationLink": "https://acme.com/apply/1",
        "description": "<p>Fresher friendly</p>",
        "pubDate": 1896000000,
        "expiryDate": 1899000000,
    }]}
    with patch.object(providers.SESSION, "get", return_value=FakeResponse(payload)):
        jobs = list(providers.himalayas_jobs())
    assert len(jobs) == 1
    j = jobs[0]
    assert j.source == "himalayas"
    assert j.company == "Acme"
    assert j.location == "India"
    assert j.url == "https://acme.com/apply/1"
    assert j.remote is True
    assert "Fresher friendly" in j.description


def test_himalayas_skips_expired():
    payload = {"jobs": [{
        "guid": "g1", "title": "T", "companyName": "C",
        "applicationLink": "https://x.com/1",
        "pubDate": 1000, "expiryDate": 1001,  # long expired
    }]}
    with patch.object(providers.SESSION, "get", return_value=FakeResponse(payload)):
        assert list(providers.himalayas_jobs()) == []


def test_jobicy_parsing():
    payload = {"jobs": [{
        "id": 42, "jobTitle": "React Developer", "companyName": "Acme",
        "jobGeo": "APAC", "url": "https://jobicy.com/jobs/42-x",
        "jobDescription": "<p>MERN</p>", "pubDate": "2026-12-20T00:00:00+00:00",
    }]}
    with patch.object(providers.SESSION, "get", return_value=FakeResponse(payload)):
        jobs = list(providers.jobicy_jobs())
    assert len(jobs) == 1
    j = jobs[0]
    assert j.source == "jobicy"
    assert j.title == "React Developer"
    assert j.url == "https://jobicy.com/jobs/42-x"
    assert j.posted_at.startswith("2026-12-20")


def test_remoteok_parsing_skips_legal_notice():
    payload = [
        {"legal": "RemoteOK is a job board..."},  # disclaimer element
        {"id": "abc", "position": "Python Developer", "company": "Acme",
         "location": "Worldwide", "url": "https://remoteok.com/jobs/1",
         "apply_url": "https://acme.com/apply/9",
         "date": "2026-12-21T00:00:00+00:00", "description": "<p>hi</p>"},
    ]
    with patch.object(providers.SESSION, "get", return_value=FakeResponse(payload)):
        jobs = list(providers.remoteok_jobs())
    assert len(jobs) == 1
    j = jobs[0]
    assert j.source == "remoteok"
    # apply_url (direct application) preferred over the board URL
    assert j.url == "https://acme.com/apply/9"


def test_is_valid_url():
    assert providers.is_valid_url("https://example.com/job/1")
    assert providers.is_valid_url("http://example.com")
    assert not providers.is_valid_url("ftp://example.com/x")
    assert not providers.is_valid_url("notaurl")
    assert not providers.is_valid_url("")
    assert not providers.is_valid_url(None)
