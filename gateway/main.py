"""Start the local gateway: python -m gateway.main --config gateway/config.yaml."""
import argparse
import logging
from pathlib import Path
import sys
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gateway.engine import Gateway, RELAY_COMMAND, RELAY_RESPONSE, TELEMETRY_TOPICS, VISION_TOPIC
from gateway.engine import CLOUD_CONNECT, CLOUD_TELEMETRY, CLOUD_RPC, parse


def main():
    from gateway.config import load_config
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(Path(__file__).with_name("config.yaml")))
    parser.add_argument("--check-config", action="store_true")
    args = parser.parse_args()
    try:
        config = load_config(args.config)
    except (ValueError, OSError) as error:
        if hasattr(error, "errors"):
            parser.error("Invalid configuration fields: " + ", ".join(".".join(map(str, e["loc"])) or "credentials" for e in error.errors()))
        parser.error(str(error))
    if args.check_config:
        print("Configuration valid")
        return
    import uvicorn
    from gateway.bootstrap import create_app
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run(create_app(config), host=config.web.host, port=config.web.port, log_level="info")


if __name__ == "__main__":
    main()
