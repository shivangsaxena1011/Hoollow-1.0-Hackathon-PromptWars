from app.config import Settings


def test_cors_origins_normalizes_render_slugs_and_urls() -> None:
    settings = Settings(
        cors_origins="protocol-zero-frontend, https://custom.example.com/, http://localhost:3000"
    )
    assert settings.cors_origins_list == [
        "https://protocol-zero-frontend.onrender.com",
        "https://custom.example.com",
        "http://localhost:3000",
    ]


def test_database_url_normalizes_postgres_schemes() -> None:
    s1 = Settings(database_url="postgres://user:pass@host:5432/db")
    s2 = Settings(database_url="postgresql://user:pass@host:5432/db")
    assert s1.database_url == "postgresql+psycopg://user:pass@host:5432/db"
    assert s2.database_url == "postgresql+psycopg://user:pass@host:5432/db"
