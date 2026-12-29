import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    scripts_dir: Path = Path("/scripts")
    shoutrrr_url: str = "http://localhost/send"
    shoutrrr_token: str = ""
    admin_token: str = ""
    request_timeout: float = 10.0
    host: str = "0.0.0.0"
    port: int = 8080

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            scripts_dir=Path(os.getenv("SCRIPTS_DIR", str(cls.scripts_dir))),
            shoutrrr_url=os.getenv("SHOUTRRR_URL", cls.shoutrrr_url).rstrip("/"),
            shoutrrr_token=os.getenv("SHOUTRRR_TOKEN", ""),
            admin_token=os.getenv("ROUTER_ADMIN_TOKEN", ""),
            request_timeout=float(
                os.getenv("REQUEST_TIMEOUT", str(cls.request_timeout))
            ),
            host=os.getenv("HOST", cls.host),
            port=int(os.getenv("PORT", str(cls.port))),
        )
