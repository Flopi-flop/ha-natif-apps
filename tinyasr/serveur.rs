//! TinyASR gardé chargé, piloté par serveur_stt.py : entrée = nombre d'échantillons (u32) puis PCM 16 bits à 16 kHz ; sortie = une ligne de texte.
//! Usage : tinyasr-serveur <modèle.tzf> <silero_vad.onnx> <vocabulaire.txt> [force]. Le vocabulaire est relu quand le fichier change.
use std::io::{Read, Write};
use std::{env, fs, io, time::SystemTime};

fn main() {
    let a: Vec<String> = env::args().collect();
    let mut m = tinyasr::Models::load_file(&a[1], &a[2]).expect("modèle illisible");
    m.set_threads(4);
    let force = a.get(4).map_or(tinyasr::DEFAULT_CONTEXT_SCORE, |f| f.parse().expect("force"));
    let (mut vocabulaire, mut date): (String, Option<SystemTime>) = (String::new(), None);
    let (mut entree, mut sortie) = (io::stdin().lock(), io::stdout().lock());
    let mut n = [0u8; 4];
    while entree.read_exact(&mut n).is_ok() {
        let mut b = vec![0u8; u32::from_le_bytes(n) as usize * 2];
        entree.read_exact(&mut b).expect("son incomplet");
        let vue = fs::metadata(&a[3]).and_then(|f| f.modified()).ok();
        if vue != date {
            vocabulaire = fs::read_to_string(&a[3]).unwrap_or_default();
            date = vue;
        }
        let mots: Vec<&str> = vocabulaire.lines().filter(|l| !l.trim().is_empty()).collect();
        let mut x: Vec<f32> = b.chunks_exact(2).map(|c| i16::from_le_bytes([c[0], c[1]]) as f32 / 32768.0).collect();
        x.extend(std::iter::repeat_n(0.0, 8000)); // sans silence final, le dernier mot peut manquer
        let mut f = tinyasr::Transcription::new(&m, "fr", 4).expect("français absent du modèle");
        f.set_context_phrases(&mots, force);
        f.push(&x);
        f.finish();
        let mut dit: Vec<String> = vec![];
        while let Some(w) = f.next() {
            dit.extend(w.iter().map(|w| w.text.replace('\n', " ")));
        }
        writeln!(sortie, "{}", dit.join(" ")).and_then(|_| sortie.flush()).expect("sortie fermée");
    }
}
