"""TinyASR (processeur) servi à Home Assistant en Wyoming, avec les noms de la maison en vocabulaire.

    serveur.py            serveur sur :10300
    serveur.py --sonde    une vraie phrase par le réseau ; échoue si rien n'est compris

Un moteur peut inventer des bouts de phrase sur un silence ou un bourdonnement : le détecteur Silero passe d'abord, et sans
parole le texte rendu est vide.
"""
import asyncio
import json
import os
import socket
import struct
import subprocess
import sys
import time
import wave
from functools import partial
from pathlib import Path

from wyoming.asr import Transcript
from wyoming.audio import AudioChunk, AudioChunkConverter, AudioStart, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.event import Event
from wyoming.info import AsrModel, AsrProgram, Attribution, Describe, Info
from wyoming.server import AsyncEventHandler, AsyncServer

import vocabulaire

PORT = 10300
MODELES, VOCABULAIRE = Path(os.environ.get("MODELES", "/data/modeles")), Path("/data/vocabulaire.txt")
MOTEUR = ["/opt/tinyasr/tinyasr-serveur", str(MODELES / "fr-de.tzf"), str(MODELES / "silero_vad.onnx"), str(VOCABULAIRE), "1.3"]  # 1,3 : force du vocabulaire
RELECTURE = 15 * 60
TRAME, SEUIL, PAROLE_MIN, MARGE = 1024, .5, 6, 10  # trames de 32 ms : 0,2 s de parole au moins, 0,3 s gardées autour
with wave.open("/temoin.wav") as w:  # 16 kHz, mono, 16 bits
    TEMOIN = w.readframes(w.getnframes())

A = Attribution(name="TinyASR (GPL-3.0)", url="https://huggingface.co/TelegramMessenger/TinyASR")
COMMUN = dict(attribution=A, installed=True, version="1")
INFO = Info(asr=[AsrProgram(name="TinyASR", description="Reconnaissance vocale sur la box", **COMMUN, models=[
    AsrModel(name="tinyasr-fr", description="TinyASR", languages=["fr"], **COMMUN)])])


class Moteur:
    def __init__(self):
        from pysilero_vad import SileroVoiceActivityDetector
        self.vad, self.tiny = SileroVoiceActivityDetector(), None

    def demander(self, pcm: bytes) -> str:
        if self.tiny is None or self.tiny.poll() is not None:
            self.tiny = subprocess.Popen(MOTEUR, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.tiny.stdin.write(struct.pack("<I", len(pcm) // 2) + pcm)
        self.tiny.stdin.flush()
        ligne = self.tiny.stdout.readline()
        if not ligne:
            raise RuntimeError("moteur arrêté")
        return ligne.decode().strip()

    def transcrire(self, pcm: bytes) -> str:
        """pcm : 16 kHz, mono, 16 bits."""
        self.vad.reset()
        parole = [i for i in range(0, len(pcm) - TRAME + 1, TRAME) if self.vad(pcm[i:i + TRAME]) >= SEUIL]
        if len(parole) < PAROLE_MIN:
            return ""
        son = pcm[max(0, parole[0] - MARGE * TRAME):parole[-1] + (1 + MARGE) * TRAME]
        try:
            return self.demander(son)
        except (OSError, RuntimeError) as e:
            print(f"TinyASR relancé ({e})")
            self.tiny = None
            return self.demander(son)


class Client(AsyncEventHandler):
    def __init__(self, moteur: Moteur, verrou: asyncio.Lock, *args):
        super().__init__(*args)
        self.moteur, self.verrou, self.son = moteur, verrou, bytearray()
        self.convertir = AudioChunkConverter(rate=16000, width=2, channels=1).convert

    async def handle_event(self, e: Event) -> bool:
        if Describe.is_type(e.type):
            await self.write_event(INFO.event())
        elif AudioStart.is_type(e.type):
            self.son.clear()
        elif AudioChunk.is_type(e.type):
            self.son += self.convertir(AudioChunk.from_event(e)).audio
        elif AudioStop.is_type(e.type):
            async with self.verrou:
                debut = time.perf_counter()
                texte = await asyncio.to_thread(self.moteur.transcrire, bytes(self.son))
            # Ni texte ni son au journal : seulement de quoi diagnostiquer une lenteur.
            print(f"{len(self.son) / 32000:.1f} s de son, {len(texte)} caractères en {time.perf_counter() - debut:.2f} s")
            await self.write_event(Transcript(text=texte).event())
            return False
        return True


async def sonder() -> str:
    format_ = dict(rate=16000, width=2, channels=1)
    async with AsyncTcpClient("127.0.0.1", PORT) as c:
        for e in (AudioStart(**format_), AudioChunk(audio=TEMOIN, **format_), AudioStop()):
            await c.write_event(e.event())
        return Transcript.from_event(await c.read_event()).text


def annoncer() -> None:
    """Home Assistant propose alors l'intégration tout seul. La prise du Supervisor reconnaît l'App, sans jeton."""
    corps = {"service": "wyoming", "config": {"uri": f"tcp://{socket.gethostname()}:{PORT}"}}
    subprocess.run(["curl", "-fsS", "-o", "/dev/null", "--unix-socket", os.environ["SUPERVISOR_SOCKET"],
                    "--json", json.dumps(corps), "http://supervisor/discovery"], check=True, timeout=30)


async def suivre_vocabulaire() -> None:
    echec = None
    while True:
        try:
            await asyncio.wait_for(vocabulaire.deposer(VOCABULAIRE), 60)
            echec = None
        except Exception as e:  # HA redémarre : le vocabulaire d'avant sert encore ; dit une fois, pas toutes les minutes
            if str(e) != echec:
                echec = str(e)
                print(f"Vocabulaire non relu, nouvel essai chaque minute ({type(e).__name__} : {e})")
        await asyncio.sleep(60 if echec is not None else RELECTURE)


async def servir() -> None:
    moteur = Moteur()
    if not moteur.transcrire(TEMOIN):
        sys.exit("La phrase d'essai n'est pas comprise : arrêt.")
    await AsyncServer.from_uri(f"tcp://0.0.0.0:{PORT}").start(partial(Client, moteur, asyncio.Lock()))
    if "SUPERVISOR_SOCKET" in os.environ:  # absent sur un banc, hors de Home Assistant
        await asyncio.to_thread(annoncer)
    print("Prêt.")
    await suivre_vocabulaire()


if __name__ == "__main__":
    sys.exit(not asyncio.run(sonder()) if "--sonde" in sys.argv else asyncio.run(servir()))
