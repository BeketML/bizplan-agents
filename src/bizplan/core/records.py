from dataclasses import fields
from typing import Any


def read_record[T](record_type: type[T], data: dict[str, Any]) -> T:
    """Create a dataclass from an item or a JSON object. Ignore the fields that the dataclass does not have."""
    return record_type(**{field.name: data[field.name] for field in fields(record_type)})
