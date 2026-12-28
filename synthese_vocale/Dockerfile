# Construit par le Supervisor sur la box. Cette image entre dans chaque sauvegarde : elle reste petite (ni PyTorch ni puce graphique).
FROM python:3.13-slim-trixie

RUN apt-get update -q && apt-get install -yq --no-install-recommends curl jq && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir neutts==2.0.1 ptts==0.10.2 num2words==0.5.14 wyoming==1.12.0

COPY run.sh serveur.py en_lettres.py /

# Un vrai mot, pas un simple port ouvert : un moteur bloqué est relancé par le Supervisor.
# Le premier démarrage télécharge le modèle : jusqu'à une heure sans être jugé en panne.
HEALTHCHECK --start-period=1h --start-interval=10s --interval=10m --timeout=35s CMD ["python", "/serveur.py", "--sonde"]
ENTRYPOINT ["/bin/sh", "/run.sh"]
