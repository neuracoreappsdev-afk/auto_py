from pathlib import Path

import requests


def main() -> None:
    url = "https://jsonplaceholder.typicode.com/todos"
    out = Path(".data")
    out.mkdir(exist_ok=True)
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    p = out / "data.json"
    p.write_text(r.text, encoding="utf-8")
    print("✅ Listo:", p.resolve())


if __name__ == "__main__":
    main()
