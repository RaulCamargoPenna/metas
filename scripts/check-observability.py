"""Check observability endpoints and a successful backend scrape from the app network."""
import json
import sys
import time
import urllib.parse
import urllib.request


def get_json(url):
    with urllib.request.urlopen(url, timeout=3) as response:
        return json.load(response)


def main():
    checks = (
        "http://tempo:3200/ready",
        "http://grafana:3000/api/health",
        "http://prometheus:9090/-/ready",
    )
    query = "http://prometheus:9090/api/v1/query?" + urllib.parse.urlencode({"query": 'up{job="backend"}'})
    for attempt in range(30):
        try:
            for url in checks:
                with urllib.request.urlopen(url, timeout=3) as response:
                    if response.status != 200:
                        raise RuntimeError(f"{url} returned {response.status}")
            results = get_json(query)["data"]["result"]
            if len(results) != 1 or results[0]["value"][1] != "1":
                raise RuntimeError("backend metrics target is not UP")
            print("Observability ready: Tempo, Grafana, Prometheus, backend scrape UP")
            return 0
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            if attempt == 29:
                print(f"Observability readiness failed: {exc}", file=sys.stderr)
                return 1
            time.sleep(3)
    return 1


if __name__ == "__main__":
    sys.exit(main())
