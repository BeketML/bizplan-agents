import logging


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    logging.getLogger().setLevel(logging.INFO)  # basicConfig does nothing if OpenTelemetry added a handler
