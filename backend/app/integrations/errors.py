class SourceError(Exception):
    """Falha de comunicação ou resposta inutilizável da fonte de dados."""


class ContestNotFound(SourceError):
    """A fonte informou que o concurso não existe (HTTP 404)."""


class ContestValidationError(Exception):
    """A resposta foi recebida, mas viola as regras de integridade do concurso."""

    def __init__(self, message: str, raw: dict | None = None):
        super().__init__(message)
        self.raw = raw
