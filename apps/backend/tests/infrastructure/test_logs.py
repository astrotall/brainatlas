import ast
import json
import logging
import sys
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import ValidationError

from neuroctivity.application.errors import (
    DamagedRecordError,
    Dependency,
    DependencyUnavailableError,
    HumanCheckUnavailableError,
    StoreUnreachableError,
)
from neuroctivity.config import LogLevel, Settings
from neuroctivity.infrastructure.logs import (
    LOGGED_FIELDS,
    PACKAGE_LOGGER,
    JsonLineFormatter,
    StandardStreamHandler,
    configure_logging,
)
from neuroctivity.main import create_app

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src" / "neuroctivity"
LOG_METHODS = frozenset({"debug", "info", "warning", "error", "exception", "critical"})
PRIVATE = "Секретный отзыв 203.0.113.7"


def package_logger() -> logging.Logger:
    return logging.getLogger(f"{PACKAGE_LOGGER}.under_test")


def lines(text: str) -> list[dict[str, object]]:
    parsed: list[dict[str, object]] = [json.loads(line) for line in text.splitlines()]
    return parsed


def test_the_default_level_is_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LOG_LEVEL")

    assert Settings().log_level is LogLevel.WARNING


@pytest.mark.parametrize(
    ("value", "level"),
    [
        ("debug", LogLevel.DEBUG),
        ("INFO", LogLevel.INFO),
        (" Warning ", LogLevel.WARNING),
        ("error", LogLevel.ERROR),
    ],
)
def test_reads_the_level_in_any_case(monkeypatch: pytest.MonkeyPatch, value: str, level: LogLevel) -> None:
    monkeypatch.setenv("LOG_LEVEL", value)

    assert Settings().log_level is level


@pytest.mark.parametrize("value", ["verbose", "critical", "notset", "10", "warn"])
def test_a_malformed_level_fails_at_startup_without_echoing_it(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("LOG_LEVEL", value)

    with pytest.raises(ValidationError) as raised:
        Settings()

    assert f"'{value}'" not in str(raised.value)


@pytest.mark.parametrize("level", list(LogLevel))
def test_sets_the_package_level_and_installs_exactly_one_handler(level: LogLevel) -> None:
    configure_logging(level.value)
    configure_logging(level.value)

    logger = logging.getLogger(PACKAGE_LOGGER)
    assert logger.level == logging.getLevelNamesMapping()[level.value.upper()]
    assert [type(handler) for handler in logger.handlers].count(StandardStreamHandler) == 1
    assert logger.propagate


def test_leaves_the_root_and_third_party_loggers_alone() -> None:
    root_handlers = list(logging.getLogger().handlers)

    configure_logging("debug")

    assert logging.getLogger().handlers == root_handlers
    assert not any(
        isinstance(handler, StandardStreamHandler) for handler in logging.getLogger("httpx").handlers
    )


def test_writes_warnings_to_stderr_and_the_rest_to_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("debug")

    package_logger().info("an_info")
    package_logger().warning("a_warning")
    package_logger().error("an_error")

    captured = capsys.readouterr()
    assert [line["event"] for line in lines(captured.out)] == ["an_info"]
    assert [line["event"] for line in lines(captured.err)] == ["a_warning", "an_error"]


def test_drops_records_below_the_configured_level(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("warning")

    package_logger().info("hidden")
    package_logger().warning("shown")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert [line["event"] for line in lines(captured.err)] == ["shown"]


def test_one_event_is_one_json_line_with_its_listed_fields(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("debug")

    package_logger().warning(
        "visit_not_recorded", extra={"operation": "record_visit", "error": "ReadTimeout"}
    )

    assert lines(capsys.readouterr().err) == [
        {
            "level": "warning",
            "logger": f"{PACKAGE_LOGGER}.under_test",
            "event": "visit_not_recorded",
            "operation": "record_visit",
            "error": "ReadTimeout",
        }
    ]


def test_an_unlisted_field_is_never_written(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("debug")

    package_logger().warning("event", extra={"text": PRIVATE, "client": PRIVATE, "token": PRIVATE})

    err = capsys.readouterr().err
    assert lines(err) == [{"level": "warning", "logger": f"{PACKAGE_LOGGER}.under_test", "event": "event"}]
    assert "203.0.113.7" not in err


def test_message_arguments_are_never_interpolated(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("debug")

    package_logger().warning("event %s", PRIVATE)

    err = capsys.readouterr().err
    assert lines(err)[0]["event"] == "event %s"
    assert "203.0.113.7" not in err


def fail_privately() -> None:
    raise ValueError(PRIVATE)


def test_an_exception_is_written_as_its_type_and_frames_never_its_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging("debug")

    try:
        fail_privately()
    except ValueError:
        package_logger().exception("unhandled_error")

    err = capsys.readouterr().err
    line = lines(err)[0]
    assert line["exception"] == "ValueError"
    assert "test_an_exception_is_written_as_its_type_and_frames_never_its_message" in str(line["traceback"])
    assert "203.0.113.7" not in err
    assert "\\u0421" not in err


@pytest.mark.parametrize("value", ["line\nbreak", "sep\u2028arator", "nul\u0000", "ёж🧠", "\u202eevil"])
def test_any_field_value_stays_on_one_ascii_line(capsys: pytest.CaptureFixture[str], value: str) -> None:
    configure_logging("debug")

    package_logger().warning("event", extra={"reason": value})

    err = capsys.readouterr().err
    assert err.count("\n") == 1
    assert err.isascii()
    assert lines(err)[0]["reason"] == value


def test_a_value_json_cannot_encode_is_written_as_text(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("debug")

    package_logger().warning("event", extra={"variables": frozenset({"A"})})

    assert lines(capsys.readouterr().err)[0]["variables"] == "frozenset({'A'})"


def test_a_closed_stream_is_reported_by_logging_and_never_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    class ClosedStream:
        def write(self, _text: str) -> int:
            message = "I/O operation on closed file"
            raise ValueError(message)

    reported: list[logging.LogRecord] = []
    handler = StandardStreamHandler()
    handler.setFormatter(JsonLineFormatter())
    monkeypatch.setattr(sys, "stderr", ClosedStream())
    monkeypatch.setattr(handler, "handleError", reported.append)

    handler.emit(logging.LogRecord("neuroctivity", logging.WARNING, __file__, 1, "event", None, None))

    assert len(reported) == 1


Function = ast.FunctionDef | ast.AsyncFunctionDef


def enclosing_function(tree: ast.Module, node: ast.AST) -> Function:
    found: Function | None = None
    for candidate in ast.walk(tree):
        if isinstance(candidate, Function) and any(child is node for child in ast.walk(candidate)):
            found = candidate
    assert found is not None
    return found


def is_log_fields(node: ast.expr) -> bool:
    return isinstance(node, ast.Attribute) and node.attr == "log_fields"


class LoggedFields:
    def __init__(self, trees: list[ast.Module]) -> None:
        self._trees = trees

    def all(self) -> set[str]:
        return {
            key
            for tree in self._trees
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in LOG_METHODS
            for keyword in node.keywords
            if keyword.arg == "extra"
            for key in self.of_value(enclosing_function(tree, node), keyword.value)
        }

    def of_value(self, function: Function, value: ast.expr) -> set[str]:
        if is_log_fields(value):
            return self.log_fields()
        if isinstance(value, ast.Name):
            return self.assigned(function, value.id)
        assert isinstance(value, ast.Dict), ast.dump(value)
        keys = {
            key.value for key in value.keys if isinstance(key, ast.Constant) and isinstance(key.value, str)
        }
        for key, spread in zip(value.keys, value.values, strict=True):
            if key is None:
                keys |= self.of_spread(function, spread)
        return keys

    def of_spread(self, function: Function, spread: ast.expr) -> set[str]:
        assert is_log_fields(spread) or isinstance(spread, ast.Name), ast.dump(spread)
        if isinstance(spread, ast.Name) and function.args.kwarg and function.args.kwarg.arg == spread.id:
            return self.keywords_passed_to(function.name)
        return self.of_value(function, spread)

    def assigned(self, function: Function, name: str) -> set[str]:
        values = [
            node.value
            for node in ast.walk(function)
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)
        ]
        assert values, f"cannot resolve the logged fields in {name}"
        return set().union(*(self.of_value(function, value) for value in values))

    def keywords_passed_to(self, function: str) -> set[str]:
        return {
            keyword.arg
            for tree in self._trees
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == function
            for keyword in node.keywords
            if keyword.arg is not None
        }

    def log_fields(self) -> set[str]:
        for tree in self._trees:
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name == "log_fields":
                    return {
                        key.value
                        for child in ast.walk(node)
                        if isinstance(child, ast.Dict)
                        for key in child.keys
                        if isinstance(key, ast.Constant) and isinstance(key.value, str)
                    }
        message = "log_fields not found"
        raise AssertionError(message)


def test_every_field_the_code_logs_is_listed_and_every_listed_field_is_logged() -> None:
    trees = [ast.parse(path.read_text(encoding="utf-8")) for path in sorted(SOURCE_ROOT.rglob("*.py"))]

    assert LoggedFields(trees).all() == set(LOGGED_FIELDS)


@pytest.mark.parametrize(
    ("error", "fields"),
    [
        (DependencyUnavailableError(Dependency.CONFIGURATION), {}),
        (DependencyUnavailableError(Dependency.STORE, "list_approved"), {"operation": "list_approved"}),
        (DependencyUnavailableError(Dependency.STORE, None, "KeyError"), {"error": "KeyError"}),
        (
            StoreUnreachableError("record_visit", "ReadTimeout"),
            {"operation": "record_visit", "error": "ReadTimeout"},
        ),
        (StoreUnreachableError(), {}),
        (
            HumanCheckUnavailableError("siteverify", "http_status"),
            {"operation": "siteverify", "reason": "http_status"},
        ),
        (
            HumanCheckUnavailableError("siteverify", "provider_error", None, ""),
            {"operation": "siteverify", "reason": "provider_error", "detail": ""},
        ),
        (
            DamagedRecordError("read_hash", "damaged", "KeyError", UUID(int=1)),
            {
                "operation": "read_hash",
                "error": "KeyError",
                "reason": "damaged",
                "review_id": "00000000-0000-0000-0000-000000000001",
            },
        ),
    ],
)
def test_a_failure_carries_only_the_detail_it_has(
    error: DependencyUnavailableError, fields: dict[str, str]
) -> None:
    assert error.log_fields == fields


def test_startup_warnings_already_go_through_the_configured_handler(
    capsys: pytest.CaptureFixture[str],
) -> None:
    logging.getLogger(PACKAGE_LOGGER).handlers.clear()

    create_app(Settings())

    events = [line["event"] for line in lines(capsys.readouterr().err)]
    assert "review_configuration_missing" in events


def test_no_listed_field_shadows_an_attribute_every_record_has() -> None:
    record = logging.LogRecord("neuroctivity", logging.WARNING, __file__, 1, "event", None, None)
    standard = {*vars(record), "message", "asctime"}

    assert standard.isdisjoint(LOGGED_FIELDS)
