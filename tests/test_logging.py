import json
import logging
import sys

from app.logging_config import JsonFormatter


def make_record(**kwargs) -> logging.LogRecord:
    defaults = {
        "name": "test",
        "level": logging.WARNING,
        "pathname": __file__,
        "lineno": 1,
        "msg": "disk at %d%%",
        "args": (91,),
        "exc_info": None,
    }
    return logging.LogRecord(**{**defaults, **kwargs})


def test_record_is_one_json_object():
    line = JsonFormatter().format(make_record())

    assert "\n" not in line
    payload = json.loads(line)
    assert payload["level"] == "WARNING"
    assert payload["logger"] == "test"
    assert payload["message"] == "disk at 91%"
    assert payload["time"].endswith("+00:00")


def test_extra_fields_are_included():
    record = make_record()
    record.status = 503

    assert json.loads(JsonFormatter().format(record))["status"] == 503


def test_exception_is_included():
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        record = make_record(exc_info=sys.exc_info())

    payload = json.loads(JsonFormatter().format(record))
    assert "RuntimeError: boom" in payload["exception"]
