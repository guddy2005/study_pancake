from dataclasses import dataclass
from typing import Optional

@dataclass
class Job:
    source: str
    source_id: str
    title: str
    company: str
    location: str
    url: str
    description: str = ""
    posted_at: Optional[str] = None
    remote: bool = False
    experience: str = "Not specified"

    @property
    def key(self):
        return f"{self.source}:{self.source_id}"
