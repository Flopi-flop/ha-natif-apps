"""Prépare Radicale depuis les options de l'App, puis le lance.

Les comptes, les droits et le partage de l'agenda familial sont réécrits à chaque démarrage. Les agendas et les
contacts, eux, ne sont créés que s'ils manquent : leur contenu, leur nom et leur couleur appartiennent au foyer.
"""
import csv
import json
import os
import sys
import time
from pathlib import Path

import bcrypt
from radicale import config, sharing, storage

DONNEES = Path("/data")
COMPTES = DONNEES / "comptes"
CONFIG = DONNEES / "radicale.conf"
DROITS = DONNEES / "droits"
PARTAGES = DONNEES / "partages.csv"

FAMILLE = "famille"
AGENDA_FAMILIAL = f"/{FAMILLE}/agenda/"

# Collections de chacun : chemin sous /<identifiant>/, puis propriétés. VEVENT seul : les tâches restent dans HA.
AGENDA = {"tag": "VCALENDAR", "C:supported-calendar-component-set": "VEVENT"}
PERSONNELLES = {
    "personnel": {**AGENDA, "D:displayname": "Personnel", "ICAL:calendar-color": "#1e88e5ff"},
    "contacts": {"tag": "VADDRESSBOOK", "D:displayname": "Contacts"},
}
FAMILIAL = {**AGENDA, "D:displayname": "Agenda familial", "ICAL:calendar-color": "#43a047ff"}


def ecrire(chemin: Path, texte: str) -> None:
    """Fichier remplacé d'un coup : une coupure ne laisse jamais un fichier de comptes à moitié écrit."""
    provisoire = chemin.with_name(chemin.name + ".nouveau")
    provisoire.write_text(texte, encoding="utf-8")
    provisoire.replace(chemin)


def empreinte(identifiant: str, clair: str, connue: str | None) -> str | None:
    """Empreinte bcrypt du compte, ou None s'il ne peut pas être ouvert. Le mot de passe n'est jamais affiché."""
    if not clair:
        if not connue:
            print(f"ERREUR : « {identifiant} » n'a pas de mot de passe, compte fermé.", file=sys.stderr)
        return connue
    octets = clair.encode()
    if len(octets) > 72:  # bcrypt ignore la suite : deux mots de passe différents ouvriraient le même compte
        print(f"ERREUR : mot de passe de « {identifiant} » trop long (72 octets au plus), compte inchangé.", file=sys.stderr)
        return connue
    if connue and bcrypt.checkpw(octets, connue.encode()):
        return connue
    print(f"Compte « {identifiant} » : mot de passe {'changé' if connue else 'posé'}.")
    # Coût 10 : les téléphones se réauthentifient à chaque requête, et le processeur de la box est modeste.
    return bcrypt.hashpw(octets, bcrypt.gensalt(10)).decode()


def poser_comptes(options: dict) -> list[str]:
    """Écrit les comptes et rend les identifiants des personnes. Mot de passe vide : l'empreinte déjà connue est gardée."""
    connues = dict(l.split(":", 1) for l in COMPTES.read_text().splitlines() if ":" in l) if COMPTES.exists() else {}
    personnes = [u["identifiant"] for u in options["utilisateurs"]]
    if len(set(personnes)) != len(personnes) or FAMILLE in personnes:
        sys.exit(f"Option « utilisateurs » : un identifiant est en double, ou s'appelle « {FAMILLE} » (réservé à l'agenda partagé).")
    comptes = {u["identifiant"]: empreinte(u["identifiant"], u.get("mot_de_passe") or "", connues.get(u["identifiant"]))
               for u in options["utilisateurs"]}
    # Compte facultatif, qui ne voit que l'agenda familial : c'est celui de Home Assistant.
    if options.get("mot_de_passe_famille") or FAMILLE in connues:
        comptes[FAMILLE] = empreinte(FAMILLE, options.get("mot_de_passe_famille") or "", connues.get(FAMILLE))
    ecrire(COMPTES, "".join(f"{nom}:{e}\n" for nom, e in comptes.items() if e))
    return personnes


def poser_configuration(niveau: str) -> config.Configuration:
    ecrire(DROITS, f"""\
[racine]
user: .+
collection:
permissions: R

# Ni D ni O : personne n'efface ni ne remplace l'agenda familial en entier ; les événements, si.
[agenda-familial]
user: {FAMILLE}
collection: {FAMILLE}/agenda
permissions: rwP

[famille]
user: {FAMILLE}
collection: {FAMILLE}
permissions: R

[chacun]
user: .+
collection: {{user}}
permissions: RW

[chacun-agendas-et-contacts]
user: .+
collection: {{user}}/[^/]+
permissions: rwDO
""")
    ecrire(CONFIG, f"""\
[server]
type = cheroot
hosts = 0.0.0.0:5232

[auth]
type = htpasswd
htpasswd_filename = {COMPTES}
htpasswd_encryption = bcrypt
cache_logins = True
# Les téléphones mettent souvent une majuscule au nom d'utilisateur.
lc_username = True
realm = Agendas du foyer

[rights]
type = from_file
file = {DROITS}
# Refusé d'office, accordé collection par collection dans le fichier des droits (D et O).
permit_delete_collection = False
permit_overwrite_collection = False

[storage]
filesystem_folder = {DONNEES}/collections

[sharing]
type = csv
database_path = {PARTAGES}
collection_by_map = True

[logging]
level = {niveau}
mask_passwords = True
""")
    return config.load([(str(CONFIG), False)])


def creer_si_absente(depot: storage.BaseStorage, chemin: str, proprietes: dict) -> None:
    if next(iter(depot.discover(chemin)), None) is None:
        depot.create_collection(chemin, props=proprietes)
        print(f"Créé : {chemin}")


def poser_collections(configuration: config.Configuration, personnes: list[str]) -> None:
    depot = storage.load(configuration)
    with depot.acquire_lock("w"):
        creer_si_absente(depot, f"/{FAMILLE}/", {})
        creer_si_absente(depot, AGENDA_FAMILIAL, FAMILIAL)
        for personne in personnes:
            creer_si_absente(depot, f"/{personne}/", {})
            for nom, proprietes in PERSONNELLES.items():
                creer_si_absente(depot, f"/{personne}/{nom}/", proprietes)


def poser_partages(personnes: list[str]) -> None:
    """Agenda familial placé chez chacun : les téléphones ne découvrent que ce qui est sous /<identifiant>/."""
    champs = sharing.DB_FIELDS_V1
    anciens = {}
    if PARTAGES.exists():
        with PARTAGES.open(newline="", encoding="utf-8") as f:
            anciens = {ligne["User"]: ligne for ligne in csv.DictReader(f, delimiter=";")}
    maintenant = int(time.time())
    provisoire = PARTAGES.with_name(PARTAGES.name + ".nouveau")
    with provisoire.open("w", newline="", encoding="utf-8") as f:
        sortie = csv.DictWriter(f, fieldnames=champs, delimiter=";")
        sortie.writeheader()
        for personne in personnes:
            ancien = anciens.get(personne, {})
            sortie.writerow({
                "ShareType": "map", "PathOrToken": f"/{personne}/{FAMILLE}/", "PathMapped": AGENDA_FAMILIAL,
                "Conversion": "none", "Owner": FAMILLE, "User": personne,
                # P : nom et couleur changés sur un téléphone ne valent que pour cette personne.
                "Permissions": "rwP", "EnabledByOwner": True, "EnabledByUser": True,
                "HiddenByOwner": False, "HiddenByUser": False,
                "TimestampCreated": ancien.get("TimestampCreated") or maintenant, "TimestampUpdated": maintenant,
                "Properties": ancien.get("Properties") or "", "Actions": "",
            })
    provisoire.replace(PARTAGES)


def main() -> None:
    os.umask(0o077)
    options = json.loads((DONNEES / "options.json").read_text(encoding="utf-8"))
    personnes = poser_comptes(options)
    configuration = poser_configuration(options["niveau_journal"])
    poser_collections(configuration, personnes)
    poser_partages(personnes)
    print(f"Radicale : {len(personnes)} personne(s), agenda familial partagé.")
    os.execv(sys.executable, [sys.executable, "-u", "/app/bin/radicale", "--config", str(CONFIG)])


if __name__ == "__main__":
    main()
