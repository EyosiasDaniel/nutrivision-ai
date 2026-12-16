import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

@dataclass(frozen=True)
class VisionSettings:
    api_key: str = field(repr=False)
    model: str = "gpt-4o-mini"

def get_settings() -> VisionSettings:
    load_dotenv(Path(__file__).resolve().parents[3] / ".env", override=False)
    return VisionSettings(os.getenv("OPENAI_API_KEY", "").strip(),
                          os.getenv("OPENAI_VISION_MODEL", "gpt-4o-mini").strip())
