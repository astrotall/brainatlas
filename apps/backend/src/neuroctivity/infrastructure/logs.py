import json
import logging
import sys
import traceback

PACKAGE_LOGGER = "neuroctivity"
LOGGED_FIELDS = (
    "dependency",
    "operation",
    "error",
    "reason",
    "detail",
    "codes",
    "method",
    "status",
    "error_code",
    "review_id",
    "update_id",
    "window",
    "limit",
    "shown",
    "count",
    "variables",
)


class JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, object] = {
            "level": record.levelname.lower(),
            "logger": record.name,
            "event": str(record.msg),
        }
        attributes = vars(record)
        line.update({name: attributes[name] for name in LOGGED_FIELDS if name in attributes})
        if record.exc_info is not None and record.exc_info[0] is not None:
            exception_type, _, trace = record.exc_info
            line["exception"] = exception_type.__name__
            line["traceback"] = "".join(traceback.format_tb(trace))
        return json.dumps(line, default=str)


class StandardStreamHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        stream = sys.stderr if record.levelno >= logging.WARNING else sys.stdout
        try:
            stream.write(f"{self.format(record)}\n")
            stream.flush()
        except (OSError, ValueError):
            self.handleError(record)


def configure_logging(level_name: str) -> None:
    logger = logging.getLogger(PACKAGE_LOGGER)
    logger.setLevel(logging.getLevelNamesMapping()[level_name.upper()])
    if not any(isinstance(handler, StandardStreamHandler) for handler in logger.handlers):
        handler = StandardStreamHandler()
        handler.setFormatter(JsonLineFormatter())
        logger.addHandler(handler)
