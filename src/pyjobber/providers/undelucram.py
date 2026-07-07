

from src.pyjobber.providers.base import JobProvider


class UndelucramProvider(JobProvider):
    def __init__(self) -> None:
        super().__init__()
        self.url = "https://www.undelucram.ro/ro/locuri-de-munca/student-internship,entry-level-2-ani/toate-localitatile?page=1"
        