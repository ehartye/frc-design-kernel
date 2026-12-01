"""The one error type of the converter: something could not be converted exactly."""


class ConversionError(Exception):
    """Raised when any part of the manual cannot be converted exactly. Names the page and the item."""

    def __init__(self, page, item, message):
        self.page = page
        self.item = item
        self.message = message
        where = f"page {page}" if page else "document"
        super().__init__(f"{where}: {item}: {message}")
