class ApiError(Exception):
    """Raised anywhere in the app; turned into a JSON error response."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message
