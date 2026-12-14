class AppError(Exception):
    """Доменная ошибка: превращается в ответ {"error": ..., "detail": ...}."""

    def __init__(self, status_code: int, error: str, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.error = error
        self.detail = detail
