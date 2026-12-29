# Construit par le Supervisor sur la box. Cette image entre dans chaque sauvegarde : elle reste petite.
FROM python:3.13-slim-trixie

RUN apt-get update -q && apt-get install -yq --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pysilero-vad==3.4.1 wyoming==1.12.0 websockets==15.0.1

# Binaire statique (musl), déjà compilé : la box n'a pas à télécharger Rust. LICENSE : GPL-3.0, à garder à côté.
COPY tinyasr-serveur LICENSE /opt/tinyasr/
COPY run.sh serveur.py vocabulaire.py temoin.wav /
RUN chmod 755 /opt/tinyasr/tinyasr-serveur

# Une vraie phrase, pas un simple port ouvert : un moteur bloqué est relancé par le Supervisor.
# Le premier démarrage télécharge le modèle : jusqu'à une heure sans être jugé en panne.
HEALTHCHECK --start-period=1h --start-interval=10s --interval=10m --timeout=30s CMD ["python", "/serveur.py", "--sonde"]
ENTRYPOINT ["/bin/sh", "/run.sh"]
