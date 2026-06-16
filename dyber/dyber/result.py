"""Dyber SDK: Job and Result objects."""
from __future__ import annotations


class Result:
    def __init__(self, counts, shots, backend, metadata=None):
        self._counts = counts
        self.shots = shots
        self.backend = backend
        self.metadata = metadata or {}

    def counts(self):
        return dict(self._counts)

    get_counts = counts

    def probabilities(self):
        return {k: v / self.shots for k, v in self._counts.items()}

    def most_frequent(self):
        return max(self._counts, key=self._counts.get) if self._counts else None

    @property
    def resources(self):
        return self.metadata.get("resources")

    @property
    def noise(self):
        return self.metadata.get("noise")

    def __repr__(self):
        return f"Result(backend={self.backend!r}, shots={self.shots}, outcomes={len(self._counts)})"


class Job:
    """Base job. Local jobs are completed on creation; remote jobs poll."""
    def __init__(self, job_id, backend_name, result=None, status="completed"):
        self.job_id = job_id
        self.backend_name = backend_name
        self._result = result
        self._status = status

    def status(self):
        return self._status

    def result(self):
        return self._result

    def __repr__(self):
        return f"Job(id={self.job_id!r}, backend={self.backend_name!r}, status={self._status!r})"
