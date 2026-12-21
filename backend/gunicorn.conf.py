"""Initialize telemetry after fork, before Gunicorn imports the WSGI app."""


def post_fork(server, worker):
    # SDK processors/exporters must be created in workers, not copied across fork.
    from opentelemetry.instrumentation.auto_instrumentation import initialize

    initialize(swallow_exceptions=False)
