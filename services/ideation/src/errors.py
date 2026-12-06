"""Failures that stop a run. The service does not invent ideas, ids or objections."""


class ModelUnavailable(RuntimeError):
    pass


class UpstreamError(RuntimeError):
    pass
