from pyjobber.providers.base import JobProvider
from pyjobber.providers.bestjobs import BestJobsProvider
from pyjobber.providers.ejobs import EJobsProvider
from pyjobber.providers.undelucram import UndelucramProvider


def get_providers(remote: bool = True) -> list[JobProvider]:
    bjobs = BestJobsProvider(remote)
    ejobs = EJobsProvider()
    undelucram = UndelucramProvider(remote)

    return [bjobs, ejobs, undelucram]
