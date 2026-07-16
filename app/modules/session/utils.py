"""Small helpers shared across session module files."""
import json


def parse_jsonb(value: object) -> object:
    """asyncpg returns jsonb columns as raw text unless a codec is registered."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            return None
    return value
