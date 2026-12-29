import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ytloader_core import halflife


def steam(name="Half-Life 3", devs=("Valve",), soon=False):
    def fetch(url):
        if "storesearch" in url:
            return {"items": [{"id": 70, "name": "Half-Life"}, {"id": 9, "name": name}]}
        assert "appids=9" in url, url
        return {"9": {"data": {"developers": list(devs), "release_date": {"coming_soon": soon}}}}
    return fetch


def sin_red(url):
    raise OSError("sin red")


assert halflife.salio(steam()) is True
assert halflife.salio(steam(soon=True)) is False           # anunciado, todavía no sale
assert halflife.salio(steam(devs=("Fans",))) is False      # uno de fans no vale
assert halflife.salio(steam(name="Half-Life 2")) is False
assert halflife.salio(sin_red) is False
print("BIEN")
