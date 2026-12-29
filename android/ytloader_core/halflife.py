# -*- coding: utf-8 -*-
"""¿Ya salió Half-Life 3? Se le pregunta a la tienda de Steam; solo cuenta uno de Valve que ya se pueda jugar."""
from __future__ import annotations

import json
import logging
import urllib.request

log = logging.getLogger("ytloader.hl3")
MENSAJE = "Half-Life 3 salió. Ahora quiero el 4."
TIENDA = "https://store.steampowered.com/api/"


def _get(url: str, timeout: float = 10.0):
    request = urllib.request.Request(url, headers={"User-Agent": "YTLoader"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec - URL fija de Steam
        return json.load(response)


def salio(fetch=_get) -> bool:
    """True solo si es seguro. Sin red o ante cualquier duda, False (se vuelve a mirar la próxima vez)."""
    try:
        found = fetch(TIENDA + "storesearch/?term=Half-Life%203&l=english&cc=US")
        for item in found.get("items") or []:
            if str(item.get("name", "")).strip().lower() != "half-life 3":
                continue
            data = fetch(f"{TIENDA}appdetails?appids={int(item['id'])}&l=english")[str(item["id"])]["data"]
            if "Valve" in (data.get("developers") or []) and data["release_date"]["coming_soon"] is False:
                return True
    except Exception as exc:  # noqa: BLE001  (es un extra: nunca debe molestar a la app)
        log.info("No se pudo mirar si salió Half-Life 3: %s", exc)
    return False
