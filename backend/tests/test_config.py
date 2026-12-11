from app.core.config import DEFAULT_CORS_ORIGINS, Settings


def test_cors_origins_parsing_variants() -> None:
    csv_settings = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        CORS_ORIGINS="http://localhost:3000, https://app.example.edu",
    )
    assert csv_settings.CORS_ORIGINS == [
        "http://localhost:3000",
        "https://app.example.edu",
    ]

    json_settings = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        CORS_ORIGINS='["http://localhost:5173", "http://127.0.0.1:5173"]',
    )
    assert json_settings.CORS_ORIGINS == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    empty_settings = Settings(_env_file=None, DB_PASSWORD="dummy", CORS_ORIGINS="")
    assert empty_settings.CORS_ORIGINS == DEFAULT_CORS_ORIGINS


def test_university_email_domains_parsing_and_fail_closed_default() -> None:
    default_settings = Settings(_env_file=None, DB_PASSWORD="dummy")
    assert default_settings.UNIVERSITY_EMAIL_DOMAINS == []

    csv_settings = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        UNIVERSITY_EMAIL_DOMAINS="University.EDU, @Student.University.Edu ",
    )
    assert csv_settings.UNIVERSITY_EMAIL_DOMAINS == [
        "university.edu",
        "student.university.edu",
    ]

    json_settings = Settings(
        _env_file=None,
        DB_PASSWORD="dummy",
        UNIVERSITY_EMAIL_DOMAINS='["Campus.Edu", "Alumni.Campus.Edu"]',
    )
    assert json_settings.UNIVERSITY_EMAIL_DOMAINS == [
        "campus.edu",
        "alumni.campus.edu",
    ]

