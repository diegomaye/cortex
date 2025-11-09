"""
Observability support for CORTEX (OpenTelemetry, logging).
"""

import logging
from typing import Optional, Dict, Any
from functools import wraps

try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor
    from opentelemetry.sdk.resources import Resource
    OPENTELEMETRY_AVAILABLE = True
except ImportError:
    OPENTELEMETRY_AVAILABLE = False


logger = logging.getLogger(__name__)


class ObservabilityManager:
    """Manages observability features (tracing, logging)."""
    
    def __init__(self, enable_tracing: bool = True, enable_logging: bool = True):
        self.enable_tracing = enable_tracing and OPENTELEMETRY_AVAILABLE
        self.enable_logging = enable_logging
        self.tracer: Optional[Any] = None
        
        if self.enable_tracing:
            self._setup_tracing()
    
    def _setup_tracing(self):
        """Setup OpenTelemetry tracing."""
        if not OPENTELEMETRY_AVAILABLE:
            logger.warning("OpenTelemetry not available. Install with: pip install opentelemetry-api opentelemetry-sdk")
            return
        
        resource = Resource.create({
            "service.name": "cortex",
            "service.version": "0.1.0",
        })
        
        provider = TracerProvider(resource=resource)
        
        # Add console exporter for development
        console_exporter = ConsoleSpanExporter()
        provider.add_span_processor(BatchSpanProcessor(console_exporter))
        
        trace.set_tracer_provider(provider)
        self.tracer = trace.get_tracer(__name__)
    
    def trace_operation(self, operation_name: str):
        """
        Decorator to trace an operation.
        
        Usage:
            @observability.trace_operation("call_tool")
            def call_tool(self, ...):
                ...
        """
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                if self.enable_tracing and self.tracer:
                    with self.tracer.start_as_current_span(operation_name) as span:
                        span.set_attribute("function.name", func.__name__)
                        try:
                            result = func(*args, **kwargs)
                            span.set_status(trace.Status(trace.StatusCode.OK))
                            return result
                        except Exception as e:
                            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
                            span.record_exception(e)
                            raise
                else:
                    return func(*args, **kwargs)
            return wrapper
        return decorator
    
    def log_event(
        self,
        level: str,
        message: str,
        extra: Optional[Dict[str, Any]] = None,
    ):
        """
        Log an event with optional extra context.
        
        Args:
            level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            message: Log message
            extra: Additional context to include
        """
        if not self.enable_logging:
            return
        
        log_func = getattr(logger, level.lower(), logger.info)
        log_func(message, extra=extra)


def setup_observability(
    enable_tracing: bool = True,
    enable_logging: bool = True,
    log_level: str = "INFO",
) -> ObservabilityManager:
    """
    Setup observability for CORTEX.
    
    Args:
        enable_tracing: Enable OpenTelemetry tracing
        enable_logging: Enable structured logging
        log_level: Log level
        
    Returns:
        ObservabilityManager instance
    """
    # Setup logging
    if enable_logging:
        logging.basicConfig(
            level=getattr(logging, log_level.upper(), logging.INFO),
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )
    
    return ObservabilityManager(enable_tracing=enable_tracing, enable_logging=enable_logging)

