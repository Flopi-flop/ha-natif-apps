# Construit par le Supervisor sur la box, sans registre : image officielle de Radicale + demarrage.py.
FROM ghcr.io/kozea/radicale:3.9.4

# L'image s'exécute en utilisateur 1000, mais le dossier de données d'une App (/data) appartient à root.
USER root
COPY demarrage.py /demarrage.py

# Une vraie réponse du serveur, pas un simple port ouvert.
HEALTHCHECK --start-period=1m --start-interval=2s --interval=2m --timeout=10s CMD ["curl", "-fsS", "-o", "/dev/null", "http://127.0.0.1:5232/.web/"]
ENTRYPOINT ["/app/bin/python", "-u", "/demarrage.py"]
