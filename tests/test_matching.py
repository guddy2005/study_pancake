from types import SimpleNamespace
from jobradar.matching import matches, reject_reason, category, experience_label

def make_job(title, description="", location="Noida", remote=False):
    return SimpleNamespace(title=title, description=description,
                           location=location, remote=remote)

# --- Core matching -----------------------------------------------------------

def test_ncr_react_job_matches():
    job = make_job("React.js Developer", "Build React apps")
    assert matches(job)
    assert category(job) == "ncr"

def test_unrelated_location_does_not_match():
    job = make_job("Python Developer", "Python", location="Lusaka")
    assert not matches(job)
    assert reject_reason(job) == "location"

def test_senior_excluded():
    job = make_job("Senior React Developer", "React", location="Gurugram")
    assert not matches(job)
    assert reject_reason(job) == "excluded_keyword"

def test_two_plus_years_excluded():
    job = make_job("Software Engineer", "We require 2+ years of experience",
                   location="Noida")
    assert reject_reason(job) == "experience"

def test_minimum_three_years_excluded():
    job = make_job("Python Developer", "Minimum 3 years of experience required",
                   location="Delhi")
    assert reject_reason(job) == "experience"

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

def test_unknown_experience_is_not_labeled_fresher():
    job = make_job("Software Engineer", "Build things", location="Noida")
    assert "Unknown" in experience_label(job)
    assert "Fresher" not in experience_label(job)

# --- Geography: NCR only -----------------------------------------------------

def test_bengaluru_is_not_ncr():
    job = make_job("Software Engineer", "Build things", location="Bengaluru")
    assert not matches(job)
    assert reject_reason(job) == "location"

def test_bangalore_on_site_rejected():
    job = make_job("Backend Developer", "Python services", location="Bangalore, India")
    assert not matches(job)

def test_hyderabad_pune_mumbai_rejected():
    for loc in ("Hyderabad", "Pune", "Mumbai"):
        job = make_job("Software Engineer", "Code", location=loc)
        assert not matches(job), loc

def test_ncr_cities_match():
    for loc in ("Gurugram", "Noida", "Greater Noida", "Delhi", "New Delhi",
                "Faridabad", "Ghaziabad"):
        job = make_job("Software Engineer", "Code", location=loc)
        assert matches(job), loc
        assert category(job) == "ncr"

def test_remote_india_matches_as_remote_category():
    job = make_job("MERN Stack Developer", "Remote role",
                   location="Remote - India", remote=True)
    assert matches(job)
    assert category(job) == "remote"

def test_remote_usa_rejected():
    job = make_job("Software Engineer", "Great role",
                   location="Remote - USA", remote=True)
    assert not matches(job)
    assert reject_reason(job) == "location"

def test_remote_canada_rejected():
    job = make_job("Backend Engineer", "Python",
                   location="Remote, Canada", remote=True)
    assert not matches(job)

def test_generic_remote_matches():
    job = make_job("Full Stack Developer", "Work from anywhere",
                   location="Remote", remote=True)
    assert matches(job)
    assert category(job) == "remote"

def test_remote_emea_rejected():
    job = make_job("Developer Advocate", "DevRel",
                   location="France, Remote; Spain, Remote; Netherlands, Remote",
                   remote=True)
    assert not matches(job)
    assert reject_reason(job) == "location"

def test_remote_europe_country_rejected():
    for loc in ("Remote - Germany", "Remote, Poland", "Remote - Australia",
                "Remote - Singapore", "Remote - Japan", "Remote - Brazil"):
        job = make_job("Software Engineer", "Code", location=loc, remote=True)
        assert not matches(job), loc

def test_remote_apac_allowed():
    job = make_job("Software Engineer", "Code", location="Remote - APAC", remote=True)
    assert matches(job)
    assert category(job) == "remote"

def test_seniority_numeral_excluded():
    job = make_job("Salesforce Developer III", "CRM development",
                   location="Gurugram")
    assert not matches(job)
    assert reject_reason(job) == "excluded_keyword"

def test_software_test_engineer_rejected():
    job = make_job("Software Test Engineer", "Manual and automation testing",
                   location="Remote")
    assert reject_reason(job) == "role"

def test_validator_engineer_rejected():
    job = make_job("Validator Engineer", "Run blockchain validators",
                   location="Remote", remote=True)
    assert reject_reason(job) == "role"

# --- Irrelevant engineering roles --------------------------------------------

def test_field_engineer_rejected():
    job = make_job("Field Engineer", "Install and maintain equipment on site",
                   location="Noida")
    assert not matches(job)
    assert reject_reason(job) == "role"

def test_sales_engineer_rejected():
    job = make_job("Sales Engineer", "Python knowledge a plus",
                   location="Gurugram")
    assert reject_reason(job) == "role"

def test_hardware_network_civil_mechanical_rejected():
    for title in ("Hardware Engineer", "Network Engineer", "Civil Engineer",
                  "Mechanical Engineer", "Electrical Engineer", "Robotics Engineer"):
        job = make_job(title, "Engineering work", location="Noida")
        assert reject_reason(job) == "role", title

def test_support_and_bpo_rejected():
    for title in ("Technical Support Engineer", "Customer Support Engineer",
                  "BPO Executive"):
        job = make_job(title, "Help customers", location="Delhi")
        assert reject_reason(job) == "role", title

# --- Bare "engineer" titles need real dev responsibilities -------------------

def test_bare_engineer_without_dev_desc_rejected():
    job = make_job("Engineer", "Manage projects and vendors",
                   location="Noida")
    assert reject_reason(job) == "role"

def test_bare_engineer_with_dev_desc_accepted():
    job = make_job("Engineer", "Write Python code, review pull requests, "
                   "build REST APIs", location="Noida")
    assert matches(job)

def test_engineer_with_sw_qualifier_strong():
    job = make_job("Platform Engineer", "Kubernetes and Terraform",
                   location="Gurgaon")
    assert matches(job)

def test_software_engineer_title_always_strong():
    job = make_job("Software Engineer", "", location="Noida")
    assert matches(job)

# --- Misc --------------------------------------------------------------------

def test_manager_excluded():
    job = make_job("Engineering Manager", "Manage a team", location="Noida")
    assert not matches(job)

def test_role_reject_reason():
    job = make_job("Accountant", "Manage books", location="Noida")
    assert reject_reason(job) == "role"

def test_graduate_trainee_matches():
    job = make_job("Graduate Engineer Trainee", "0-1 years, learn development",
                   location="Delhi")
    assert matches(job)
