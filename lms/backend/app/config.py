from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://lws:lws@localhost:5432/lws"
    # JWT signing + token secret. MUST be overridden in production.
    secret: str = "dev-only-change-me"

    # Where the React app lives, and the public URL of the API (OAuth callback).
    frontend_url: str = "http://localhost:5173"
    public_url: str = "http://localhost:5173"  # origin the browser sees; /api is proxied
    cors_origins: list[str] = ["http://localhost:5173"]

    cookie_secure: bool = False  # True in production (HTTPS)
    require_verified_email: bool = False  # True in production

    google_client_id: str = ""
    google_client_secret: str = ""

    # Outgoing email (password reset, verification). Leave SMTP_HOST empty in development: emails are logged.
    smtp_host: str = ""
    smtp_port: int = 587  # 587 = STARTTLS, 465 = implicit TLS
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""  # e.g. "Learn With Sateesh <no-reply@learnwithsateesh.in>"
    smtp_starttls: bool = True

    # Growth features. All optional: nothing here is needed for the site to work.
    # YouTube channel: the subscribe button uses the channel id when set, else the handle link.
    youtube_channel_id: str = ""  # "UC..." (channel id)
    youtube_handle: str = "learnwithsateesh"  # without the @
    # Student channels: "Join on WhatsApp / Telegram" buttons appear only when a link is set.
    whatsapp_channel_url: str = "https://whatsapp.com/channel/0029VbE3vvyHQbSC9GgDsa0b"
    telegram_channel_url: str = "https://t.me/learnwithsateesh"
    # Public (read-only) YouTube Data API key: lets the owner dashboard show views, likes and subscribers.
    youtube_api_key: str = ""
    # Public "students / videos watched / quizzes taken" strip on the home page. Off until the numbers look good.
    show_public_counters: bool = False
    # Owner-only YouTube Analytics (watch time, traffic sources): OAuth refresh token with the yt-analytics.readonly and
    # youtube.readonly scopes, made once in the pipeline folder (python -m lws.yt_analytics_auth). Empty = "not connected".
    yt_analytics_client_id: str = ""
    yt_analytics_client_secret: str = ""
    yt_analytics_refresh_token: str = ""


settings = Settings()
