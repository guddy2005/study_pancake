from types import SimpleNamespace
from jobradar.matching import matches, experience_label

def make_job(title, description="", location="Noida", remote=False):
    return SimpleNamespace(title=title, description=description,
                           location=location, remote=remote)

def test_ncr_react_job_matches():
    job = make_job("React.js Developer", "Build React apps")
    assert matches(job)

def test_unrelated_location_does_not_match():
    job = make_job("Python Developer", "Python", location="Bengaluru")
    assert not matches(job)

def test_senior_excluded():
    job = make_job("Senior React Developer", "React", location="Gurugram")
    assert not matches(job)

def test_two_plus_years_excluded():
    job = make_job("Software Engineer", "We require 2+ years of experience",
                   location="Noida")
    assert not matches(job)

def test_minimum_three_years_excluded():
    job = make_job("Python Developer", "Minimum 3 years of experience required",
                   location="Delhi")
    assert not matches(job)

def test_preferred_experience_not_excluded():
    job = make_job("Junior Software Developer",
                   "0-1 years preferred; 2+ years a plus", location="Gurgaon")
    assert matches(job)

def test_fresher_job_matches_and_labeled():
    job = make_job("Fresher Frontend Developer", "0-1 years experience",
                   location="Greater Noida")
    assert matches(job)
    assert "Fresher" in experience_label(job) or "Entry" in experience_label(job)

def test_entry_level_label():
    job = make_job("Associate Software Engineer", "Entry level role",
                   location="Faridabad")
    assert matches(job)
    assert "Entry" in experience_label(job) or "Fresher" in experience_label(job)

def test_remote_india_matches():
    job = make_job("MERN Stack Developer", "Remote role",
                   location="Remote - India", remote=True)
    assert matches(job)

def test_remote_usa_rejected():
    job = make_job("Software Engineer", "Great role",
                   location="Remote - USA", remote=True)
    assert not matches(job)

def test_remote_canada_rejected():
    job = make_job("Backend Engineer", "Python",
                   location="Remote, Canada", remote=True)
    assert not matches(job)

def test_generic_remote_matches():
    job = make_job("Full Stack Developer", "Work from anywhere",
                   location="Remote", remote=True)
    assert matches(job)

def test_manager_excluded():
    job = make_job("Engineering Manager", "Manage a team", location="Noida")
    assert not matches(job)
