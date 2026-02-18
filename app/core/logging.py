import logging
import sys
from contextvars import ContextVar
from typing import Any, Dict, Optional

import structlog
from structlog.types import Processor

from app.core.config import get_settings

_log_context_var: ContextVar[Dict[str, Any]] = ContextVar("log_context", default={})


def add_context_vars(
    logger: logging.Logger, method_name: str, event_dict: Dict[str, Any]
) -> Dict[str, Any]:
    context = _log_context_var.get()
    event_dict.update(context)
    return event_dict


def setup_logging(
    level: Optional[str] = None,
    json_format: Optional[bool] = None,
    app_name: Optional[str] = None,
) -> structlog.stdlib.BoundLogger:
    settings = get_settings()

    log_level = level or settings.LOG_LEVEL
    use_json = (
        json_format if json_format is not None else (settings.APP_ENV != "development")
    )
    service_name = app_name or settings.APP_NAME

    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
        add_context_vars,
    ]

    if use_json:
        renderer: Processor = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=True)

    structlog.configure(
        processors=shared_processors
        + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    for lib in ["uvicorn", "uvicorn.access", "httpx", "httpcore", "motor"]:
        logging.getLogger(lib).setLevel(logging.WARNING)

    logger = structlog.get_logger(service_name)
    logger.info(
        "Logging configured", environment=settings.APP_ENV, json_format=use_json
    )

    return logger


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)


class LogContext:
    def __init__(self, **kwargs: Any):
        self._updates = kwargs
        self._token: Optional[Any] = None

    def __enter__(self) -> "LogContext":
        current = _log_context_var.get()
        self._token = _log_context_var.set({**current, **self._updates})
        return self

    def __exit__(self, *args: Any) -> None:
        if self._token:
            _log_context_var.reset(self._token)

    @staticmethod
    def get(key: str, default: Any = None) -> Any:
        return _log_context_var.get().get(key, default)

    @staticmethod
    def get_all() -> Dict[str, Any]:
        return _log_context_var.get().copy()


def bind_contextvars(**kwargs: Any) -> None:
    structlog.contextvars.bind_contextvars(**kwargs)


def clear_contextvars() -> None:
    structlog.contextvars.clear_contextvars()
