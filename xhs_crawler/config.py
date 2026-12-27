from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Paths:
    data: Path = ROOT / "data"

    @property
    def database(self):
        return self.data / "database" / "xhs.db"

    @property
    def archive(self):
        return self.data / "小红书语料"

    @property
    def logs(self):
        return self.data / "logs"

    @property
    def reports(self):
        return self.data / "reports"

    @property
    def browser(self):
        return self.data / "browser_profile"

    def prepare(self):
        for folder in (self.database.parent, self.archive, self.logs, self.reports):
            folder.mkdir(parents=True, exist_ok=True)
