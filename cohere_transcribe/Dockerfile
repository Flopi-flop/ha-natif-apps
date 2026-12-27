# Construit par le Supervisor sur la box. Cette image entre dans chaque sauvegarde : elle reste petite.
FROM python:3.13-slim-trixie

# Seul le pilote Intel sert. Les autres amènent LLVM (200 Mo) et un faux processeur graphique, plus lent que le vrai processeur.
RUN apt-get update -q \
 && apt-get install -yq --no-install-recommends curl jq libgomp1 libvulkan1 mesa-vulkan-drivers \
 && cd /usr/lib/x86_64-linux-gnu \
 && find . /usr/share/vulkan/icd.d \( -name 'libLLVM*' -o -name 'libz3*' -o -name 'libvulkan_*' -o -name '*_icd*.json' \) \
      ! -name 'libvulkan_intel.so' ! -name 'intel_icd*.json' -delete \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir transcribe-cpp==0.6.0 pysilero-vad==3.4.1 wyoming==1.12.0

COPY run.sh serveur.py temoin.wav /

# Une vraie phrase, pas un simple port ouvert : un moteur bloqué est relancé par le Supervisor.
# Le premier démarrage télécharge le modèle : jusqu'à deux heures sans être jugé en panne.
HEALTHCHECK --start-period=2h --start-interval=10s --interval=10m --timeout=30s CMD ["python", "/serveur.py", "--sonde"]
ENTRYPOINT ["/bin/sh", "/run.sh"]
