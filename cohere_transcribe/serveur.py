"""Cohere Transcribe 2 (transcribe.cpp, Vulkan) servi à Home Assistant en Wyoming.

    serveur.py <modèle.gguf>    serveur sur :10300
    serveur.py --sonde          une vraie phrase par le réseau ; échoue si rien n'est compris

Le modèle invente des bouts de phrase sur un silence ou un bourdonnement : le détecteur Silero passe d'abord, et sans
parole le texte rendu est vide.
"""
import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import wave
from array import array
from functools import partial

from wyoming.asr import Transcript
from wyoming.audio import AudioChunk, AudioChunkConverter, AudioStart, AudioStop
from wyoming.client import AsyncTcpClient
from wyoming.event import Event
from wyoming.info import AsrModel, AsrProgram, Attribution, Describe, Info
from wyoming.server import AsyncEventHandler, AsyncServer

PORT = 10300
TRAME, SEUIL, PAROLE_MIN, MARGE = 1024, .5, 6, 10  # trames de 32 ms : 0,2 s de parole au moins, 0,3 s gardées autour
with wave.open("/temoin.wav") as w:  # 16 kHz, mono, 16 bits
    TEMOIN = w.readframes(w.getnframes())

COHERE = Attribution(name="Cohere Labs", url="https://huggingface.co/CohereLabs/cohere-transcribe-2.0")
COMMUN = dict(attribution=COHERE, installed=True, version="2.0")
INFO = Info(asr=[AsrProgram(name="Cohere Transcribe", description="Reconnaissance vocale sur la box", **COMMUN, models=[
    AsrModel(name="cohere-transcribe-2", description="Cohere Transcribe 2", languages=["fr"], **COMMUN)])])


class Moteur:
    def __init__(self, chemin: str):
        import transcribe_cpp
        from pysilero_vad import SileroVoiceActivityDetector
        modele = transcribe_cpp.Model(chemin)
        self.session, self.vad = modele.session(), SileroVoiceActivityDetector()
        print("Transcription sur", modele.device.description if modele.device.kind == "vulkan"
              else "le processeur, plus lente : pas de puce graphique Intel visible")

    def transcrire(self, pcm: bytes) -> str:
        """pcm : 16 kHz, mono, 16 bits."""
        self.vad.reset()
        parole = [i for i in range(0, len(pcm) - TRAME + 1, TRAME) if self.vad(pcm[i:i + TRAME]) >= SEUIL]
        if len(parole) < PAROLE_MIN:
            return ""
        son = array("h", pcm[max(0, parole[0] - MARGE * TRAME):parole[-1] + (1 + MARGE) * TRAME])
        return self.session.run(array("f", (s / 32768 for s in son)), language="fr").text.strip()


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


async def servir(chemin: str) -> None:
    moteur = Moteur(chemin)
    if not moteur.transcrire(TEMOIN):  # prépare aussi la puce avant la première demande
        sys.exit("La phrase d'essai n'est pas comprise : arrêt.")
    await AsyncServer.from_uri(f"tcp://0.0.0.0:{PORT}").start(partial(Client, moteur, asyncio.Lock()))
    if "SUPERVISOR_SOCKET" in os.environ:  # absent sur un banc, hors de Home Assistant
        await asyncio.to_thread(annoncer)
    print("Prêt.")
    await asyncio.Event().wait()


if __name__ == "__main__":
    sys.exit(not asyncio.run(sonder()) if sys.argv[1] == "--sonde" else asyncio.run(servir(sys.argv[1])))
