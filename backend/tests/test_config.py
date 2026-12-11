from app.core.config import DEFAULT_CORS_ORIGINS, Settings


def test_cors_origins_parsing_variants() -> None:
    csv_settings = Settings(
        DB_PASSWORD="dummy",
        CORS_ORIGINS="http://localhost:3000, https://app.example.edu",
    )
    assert csv_settings.CORS_ORIGINS == [
        "http://localhost:3000",
        "https://app.example.edu",
    ]

    json_settings = Settings(
        DB_PASSWORD="dummy",
        CORS_ORIGINS='["http://localhost:5173", "http://127.0.0.1:5173"]',
    )
    assert json_settings.CORS_ORIGINS == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    empty_settings = Settings(DB_PASSWORD="dummy", CORS_ORIGINS="")
    assert empty_settings.CORS_ORIGINS == DEFAULT_CORS_ORIGINS

