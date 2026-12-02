#!/usr/bin/env python3
"""Check all v0.7 languages without a sound device or running speech server."""

import argparse
from pathlib import Path
import subprocess
import tempfile
import wave


# Deliberately independent of the recipe's LANGS assignment: missing or
# accidentally duplicated language modules must fail package validation.
SAMPLES = {
    0x00010000: ("en-US", "Hello from OpenEVV.", "cp1252"),
    0x00010001: ("en-GB", "Hello from OpenEVV.", "cp1252"),
    0x00020000: ("es-ES", "El pingüino está aquí.", "cp1252"),
    0x00020001: ("es-MX", "El pingüino está aquí.", "cp1252"),
    0x00030000: ("fr-FR", "L'été à Paris.", "cp1252"),
    0x00030001: ("fr-CA", "L'été à Montréal.", "cp1252"),
    0x00040000: ("de-DE", "Grüße aus Köln.", "cp1252"),
    0x00050000: ("it-IT", "Perché è così.", "cp1252"),
    0x00070000: ("pt-BR", "Açúcar e café em São Paulo.", "cp1252"),
    0x00080000: ("ja-JP", "こんにちは。", "shift_jis"),
    0x00090000: ("fi-FI", "Hyvää yötä, Jyväskylä.", "cp1252"),
    0x00110000: ("pl-PL", "Zażółć gęślą jaźń.", "utf-8"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    parser.add_argument("--module", type=Path)
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    engine = str(args.engine.resolve())
    listed = subprocess.check_output([engine, "-L", "list"], text=True, timeout=30)
    ids = [int(line.strip(), 0) for line in listed.splitlines() if line.strip()]
    if set(ids) != set(SAMPLES) or len(ids) != len(SAMPLES):
        raise SystemExit(f"Expected all 12 CLI language IDs; received {ids!r}")

    with tempfile.TemporaryDirectory(prefix="openevv-language-check-") as temporary:
        directory = Path(temporary)
        text, audio = directory / "input.txt", directory / "speech.wav"
        for language_id, (locale, sentence, encoding) in SAMPLES.items():
            text.write_bytes(sentence.encode(encoding))
            subprocess.run(
                [engine, "-L", hex(language_id), "-f", str(text), "-o", str(audio)],
                check=True, timeout=30,
            )
            with wave.open(str(audio), "rb") as sound:
                if (sound.getnchannels() != 1 or sound.getsampwidth() != 2
                        or sound.getframerate() != 11025 or sound.getnframes() <= 0):
                    raise SystemExit(f"Invalid synthesized WAV for {locale}")
            print(f"CLI language passed: {locale}", flush=True)
            audio.unlink()

    if args.module:
        if not args.config:
            parser.error("--module requires --config")
        result = subprocess.run(
            [str(args.module.resolve()), str(args.config.resolve())],
            input="INIT\nLIST VOICES\nQUIT\n", text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=30,
        )
        for response in ("299 OK LOADED SUCCESSFULLY", "200 OK VOICE LIST SENT",
                         "210 OK QUIT"):
            if response not in result.stdout:
                raise SystemExit(f"Missing Speech Dispatcher response: {response}")
        voices = [line[4:].split("\t") for line in result.stdout.splitlines()
                  if line.startswith("200-") and "\t" in line]
        expected = {sample[0] for sample in SAMPLES.values()} - {"ja-JP"}
        offered = {voice[1] for voice in voices}
        if offered != expected or len(voices) != 8 * len(expected):
            raise SystemExit(f"Expected 11 Speech Dispatcher languages and 88 voices; "
                             f"received {sorted(offered)!r}, {len(voices)} voices")
        print("Speech Dispatcher passed: all 11 languages and 88 voices", flush=True)


if __name__ == "__main__":
    main()
