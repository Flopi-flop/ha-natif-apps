"""Synthèse vocale en français (NeuTTS Mini 1 ou Phonon 40M, sur le processeur) servie à Home Assistant en Wyoming.

    serveur.py            serveur sur :10200
    serveur.py --sonde    un vrai mot par le réseau ; échoue si aucun son ne vient

Réglages par variables : MOTEUR (neutts, phonon), MODELE (son dossier), VOIX (celle dite quand aucune n'est demandée ou qu'elle est
inconnue), PRONONCIATION (fichier facultatif, une ligne « écrit = dit » par mot).
Chaque voix existe aussi en « -lecture » : même timbre, avec une vraie pause entre deux lignes, pour un texte long.
"""
import asyncio
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from functools import partial
from pathlib import Path

import numpy as np
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.event import Event
from wyoming.info import Attribution, Describe, Info, TtsProgram, TtsVoice
from wyoming.server import AsyncEventHandler, AsyncServer
from wyoming.tts import Synthesize, SynthesizeChunk, SynthesizeStart, SynthesizeStop, SynthesizeStopped

from en_lettres import en_lettres

PORT = 10200
LECTURE, PAUSE, PAUSE_LECTURE = "-lecture", .35, 1.1  # secondes entre deux lignes
SILENCE, GARDE = .012, .12  # sous ce niveau, un son est un silence ; on n'en garde que 0,12 s en fin de morceau
MORCEAU = 300  # caractères : NeuTTS refuse plus de 30 s par demande
FIN = re.compile(r"(?<=[.!?…])\s+")  # un point sans espace derrière (« 18.4 ») ne coupe pas


class Neutts:
    AUTEUR = Attribution(name="Neuphonic, NeuTTS Open License 1.1", url="https://huggingface.co/neuphonic/neutts-mini-1")

    def __init__(self, dossier: str):
        from neutts import NeuTTSMini, neutts_mini
        # telemetry : statistiques d'usage envoyées à l'éditeur par défaut, refusées ici.
        self.m = NeuTTSMini(dossier, language="fr", seed=7, n_threads=4, telemetry=False)
        self.debit = self.m.sample_rate
        self.voix = [n for n, v in neutts_mini._VOICES.items() if v["language"] == "fr"]

    def flux(self, texte: str, voix: str):
        return self.m.infer_stream(texte, speaker=voix, language="fr")


class Phonon:
    AUTEUR = Attribution(name="Gradium, CC BY-NC 4.0", url="https://huggingface.co/gradium/phonon-40m-fr")

    def __init__(self, dossier: str):
        import ptts
        ptts.set_num_threads(4)
        self.m = ptts.TTS(dossier, lang="fr", quant="q8")
        self.debit = self.m.sample_rate
        self.noms = {n.lower(): n for n in self.m.voices if n != "default"}
        self.voix = list(self.noms)

    def flux(self, texte: str, voix: str):
        return self.m.stream(texte, voice=self.noms[voix])


def prononciations(chemin: str) -> list[tuple[re.Pattern, str]]:
    lignes = Path(chemin).read_text().splitlines() if chemin and Path(chemin).exists() else []
    paires = [ligne.split("=", 1) for ligne in lignes if "=" in ligne and not ligne.startswith("#")]
    return [(re.compile(rf"(?<!\w){re.escape(a.strip())}(?!\w)", re.I), b.strip()) for a, b in paires]


def propre(texte: str, dits: list) -> str:
    texte = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", texte)  # lien Markdown : son texte seul
    texte = re.sub(r"[*_#`~|]|[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", " ", texte)
    for motif, dit in dits:
        texte = motif.sub(lambda _: dit, texte)
    return re.sub(r"\s+", " ", en_lettres(texte)).strip()


def morceaux(texte: str) -> list[str]:
    """Phrases regroupées : plusieurs d'un trait s'enchaînent mieux qu'une par une."""
    groupes = [""]
    for phrase in FIN.split(texte):
        if groupes[-1] and len(groupes[-1]) + len(phrase) > MORCEAU:
            groupes.append("")
        groupes[-1] = f"{groupes[-1]} {phrase}".strip()
    return [g for g in groupes if re.search(r"\w", g)]


def sans_traine(flux, debit: int):
    """Phonon laisse jusqu'à 1,5 s de silence à la fin : un silence n'est rendu que si du son le suit."""
    attente = []
    for bloc in flux:
        bloc = np.asarray(bloc, dtype=np.float32).reshape(-1)
        fort = np.flatnonzero(np.abs(bloc) > SILENCE)
        if not len(fort):
            attente.append(bloc)
            continue
        yield from attente
        coupe = fort[-1] + 1
        yield bloc[:coupe]
        attente = [bloc[coupe:]]
    if attente:
        yield np.concatenate(attente)[:int(GARDE * debit)]


class Moteur:
    def __init__(self):
        genre = {"neutts": Neutts, "phonon": Phonon}[os.environ.get("MOTEUR", "neutts")]
        self.moteur = genre(os.environ["MODELE"])
        self.debit, self.voix = self.moteur.debit, self.moteur.voix
        self.defaut = os.environ.get("VOIX", "").lower() or self.voix[0]
        if self.defaut not in self.voix:
            sys.exit(f"Voix « {self.defaut} » inconnue. Voix possibles : {', '.join(self.voix)}")
        self.dits = prononciations(os.environ.get("PRONONCIATION", ""))
        ordre = sorted(self.voix, key=lambda v: v != self.defaut)
        commun = dict(attribution=genre.AUTEUR, installed=True, version="1")
        self.info = Info(tts=[TtsProgram(
            name=os.environ.get("NOM", "Synthèse vocale"), description="Synthèse vocale locale", supports_synthesize_streaming=True, **commun,
            voices=[TtsVoice(name=v + s, description=v.capitalize() + d, languages=["fr_FR"], **commun)
                    for s, d in (("", ""), (LECTURE, " (lecture)")) for v in ordre])])
        for _ in self.moteur.flux("Bonjour.", self.defaut):  # prépare le moteur avant la première demande
            pass

    def dire(self, texte: str, voix: str, stop: threading.Event):
        for groupe in morceaux(texte):
            for bloc in sans_traine(self.moteur.flux(groupe, voix), self.debit):
                if stop.is_set():
                    return
                yield (np.clip(bloc, -1, 1) * 32767).astype("<i2").tobytes()


class Client(AsyncEventHandler):
    def __init__(self, moteur: Moteur, verrou: asyncio.Lock, *args):
        super().__init__(*args)
        self.moteur, self.verrou = moteur, verrou
        self.tampon, self.flux, self.ouvert, self.stop = "", False, False, threading.Event()
        self.choisir(None)

    def choisir(self, voix) -> None:
        nom = (voix.name or "").lower() if voix else ""
        base = nom.removesuffix(LECTURE)
        self.voix = base if base in self.moteur.voix else self.moteur.defaut
        self.pause = PAUSE_LECTURE if nom.endswith(LECTURE) else PAUSE

    async def son(self, audio: bytes) -> None:
        forme = dict(rate=self.moteur.debit, width=2, channels=1)
        if not self.ouvert:
            self.ouvert = True
            await self.write_event(AudioStart(**forme).event())
        if audio:
            await self.write_event(AudioChunk(audio=audio, **forme).event())

    async def fermer(self) -> None:
        await self.son(b"")
        await self.write_event(AudioStop().event())
        self.ouvert = False

    async def dire(self, texte: str) -> None:
        for ligne in texte.splitlines(keepends=True):
            net = propre(ligne, self.moteur.dits)
            if not re.search(r"\w", net):
                continue
            await self.dire_ligne(net)
            if ligne.endswith("\n"):
                await self.son(bytes(2 * int(self.pause * self.moteur.debit)))

    async def dire_ligne(self, texte: str) -> None:
        boucle, file, debut, premier, n = asyncio.get_running_loop(), asyncio.Queue(), time.perf_counter(), None, 0

        def produire():
            try:
                for bloc in self.moteur.dire(texte, self.voix, self.stop):
                    boucle.call_soon_threadsafe(file.put_nowait, bloc)
            except Exception as e:
                boucle.call_soon_threadsafe(file.put_nowait, e)
            finally:
                boucle.call_soon_threadsafe(file.put_nowait, None)

        async with self.verrou:
            tache = asyncio.create_task(asyncio.to_thread(produire))
            try:
                while (bloc := await file.get()) is not None:
                    if isinstance(bloc, Exception):
                        raise bloc
                    premier = premier or time.perf_counter() - debut
                    n += len(bloc)
                    await self.son(bloc)
            except BaseException:
                self.stop.set()
                raise
            finally:
                await tache
        # Pas de texte au journal : seulement de quoi diagnostiquer une lenteur.
        print(f"{len(texte)} caractères : premier son {premier or 0:.2f} s, total {time.perf_counter() - debut:.2f} s "
              f"pour {n / 2 / self.moteur.debit:.1f} s parlées", flush=True)

    async def handle_event(self, e: Event) -> bool:
        if Describe.is_type(e.type):
            await self.write_event(self.moteur.info.event())
        elif SynthesizeStart.is_type(e.type):
            self.flux, self.tampon = True, ""
            self.choisir(SynthesizeStart.from_event(e).voice)
        elif SynthesizeChunk.is_type(e.type):
            # Tout ce qui est déjà complet part d'un trait ; la phrase en cours attend sa fin.
            self.tampon += SynthesizeChunk.from_event(e).text
            fins = [m.end() for m in re.finditer(r"[.!?…]\s+|\n", self.tampon)]
            if fins:
                pret, self.tampon = self.tampon[:fins[-1]], self.tampon[fins[-1]:]
                await self.dire(pret)
        elif SynthesizeStop.is_type(e.type):
            await self.dire(self.tampon)
            await self.fermer()
            await self.write_event(SynthesizeStopped().event())
            self.flux, self.tampon = False, ""
        elif Synthesize.is_type(e.type) and not self.flux:  # en flux, HA envoie aussi le texte entier, pour les anciens serveurs
            demande = Synthesize.from_event(e)
            self.choisir(demande.voice)
            await self.dire(demande.text)
            await self.fermer()
        return True

    async def disconnect(self) -> None:
        self.stop.set()


async def sonder() -> int:
    async with AsyncTcpClient("127.0.0.1", PORT) as c:
        await c.write_event(Synthesize(text="Test.").event())
        n = 0
        while e := await c.read_event():
            if AudioChunk.is_type(e.type):
                n += len(AudioChunk.from_event(e).audio)
            if AudioStop.is_type(e.type):
                return n
    return 0


def annoncer() -> None:
    """Home Assistant propose alors l'intégration tout seul. La prise du Supervisor reconnaît l'App, sans jeton."""
    corps = {"service": "wyoming", "config": {"uri": f"tcp://{socket.gethostname()}:{PORT}"}}
    subprocess.run(["curl", "-fsS", "-o", "/dev/null", "--unix-socket", os.environ["SUPERVISOR_SOCKET"],
                    "--json", json.dumps(corps), "http://supervisor/discovery"], check=True, timeout=30)


async def servir() -> None:
    moteur = Moteur()
    await AsyncServer.from_uri(f"tcp://0.0.0.0:{PORT}").start(partial(Client, moteur, asyncio.Lock()))
    if "SUPERVISOR_SOCKET" in os.environ:  # absent hors de Home Assistant
        await asyncio.to_thread(annoncer)
    print(f"Prêt : voix {moteur.defaut} parmi {', '.join(moteur.voix)}.", flush=True)
    await asyncio.Event().wait()


if __name__ == "__main__":
    if "--sonde" in sys.argv:
        sys.exit(0 if asyncio.run(asyncio.wait_for(sonder(), 30)) > 4000 else "aucun son")
    asyncio.run(servir())
