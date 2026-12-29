"""Vocabulaire de TinyASR : les noms de la maison, relus dans Home Assistant.

Le moteur penche vers ces mots quand il hésite (« lampe buffet » plutôt que « lampe du fait »). Il relit le fichier seul quand il change.
"""
import json
import os
import re
import unicodedata
from pathlib import Path

DOMAINES = {"light", "switch", "cover", "climate", "media_player", "vacuum", "fan", "scene", "todo", "person", "lock", "input_boolean"}
FIXES = ("allume", "éteins", "mets", "baisse", "monte", "ferme", "ouvre", "règle", "lance", "arrête", "Home Assistant", "Zigbee", "Spotify", "Deezer")
LIMITE = 256  # au-delà, le moteur ignore les expressions sans un mot


def ranger(mots) -> list[str]:
    """Sans doublon ni signe imprononçable, 5 mots au plus : les plus utiles d'abord, la fin peut être coupée."""
    vus, liste = set(), []
    for m in mots:
        m = re.sub(r"\s+", " ", re.sub(r"[(){}\[\]:;,·«»\"/_]|\d{3,}", " ", m or "")).strip()
        cle = unicodedata.normalize("NFC", m).casefold()
        if len(m) > 2 and len(m.split()) <= 5 and cle not in vus:
            vus.add(cle)
            liste.append(m)
    return liste


async def lire() -> list[str]:
    from websockets.asyncio.client import connect, unix_connect
    prise, adresse = os.environ.get("SUPERVISOR_SOCKET"), "ws://supervisor/core/websocket"
    async with (unix_connect(prise, adresse, max_size=None) if prise else connect(adresse, max_size=None)) as ws:
        await ws.recv()
        await ws.send(json.dumps({"type": "auth", "access_token": os.environ.get("SUPERVISOR_TOKEN", "")}))
        if json.loads(await ws.recv())["type"] != "auth_ok":
            raise ConnectionError("Home Assistant refuse l'accès")
        n = 0

        async def demander(type_, **champs):
            nonlocal n
            n += 1
            await ws.send(json.dumps({"id": n, "type": type_, **champs}))
            rep = json.loads(await ws.recv())
            if not rep.get("success"):
                raise ConnectionError(f"{type_} : {rep.get('error')}")
            return rep["result"]

        noms = {e["entity_id"]: e["attributes"].get("friendly_name", "") for e in await demander("get_states")}
        pieces = await demander("config/area_registry/list")
        exposees = [e for e, a in (await demander("homeassistant/expose_entity/list"))["exposed_entities"].items()
                    if a.get("conversation") and e.split(".")[0] in DOMAINES and e in noms]
        registre = await demander("config/entity_registry/get_entries", entity_ids=exposees) if exposees else {}
    mots = [*FIXES, *(p["name"] for p in pieces), *(a for p in pieces for a in p["aliases"]),
            *(nom for e, nom in noms.items() if e.startswith("person."))]
    # Un alias est ce qu'on dit ; « SdB Plafonnier » ne se dit pas.
    for e in exposees:
        mots += [a for a in (registre.get(e) or {}).get("aliases") or [] if a] or [noms[e]]
    return ranger(mots)


async def deposer(fichier: Path) -> None:
    liste = await lire()
    texte = "\n".join(liste[:LIMITE]) + "\n"
    if fichier.exists() and fichier.read_text() == texte:
        return
    neuf = fichier.with_suffix(".neuf")
    neuf.write_text(texte)
    neuf.replace(fichier)
    trop = len(liste) - LIMITE
    print(f"Vocabulaire : {min(len(liste), LIMITE)} expressions" + (f", {trop} de trop laissées de côté : {', '.join(liste[LIMITE:][:10])}…" if trop > 0 else ""))
