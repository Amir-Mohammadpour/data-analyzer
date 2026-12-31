class DomainError(Exception):
    pass


class InvalidFileError(DomainError):
    pass


class FileTooLargeError(DomainError):
    pass


class AITimeoutError(DomainError):
    pass


class AIUpstreamError(DomainError):
    pass
