"""Errors returned by OCIO image utilities."""


class RelayError(Exception):
    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status, self.code = status, code
