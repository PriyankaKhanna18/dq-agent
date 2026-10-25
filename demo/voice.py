"""Generate the demo narration with ElevenLabs: one demo/out/audio/<scene>.wav per scene in script.json.

Reads ELEVENLABS_API_KEY from .env. Each clip is cached under demo/out/tts_cache/ by a hash of its text,
voice, model and settings, so rebuilding the video does not spend characters again.
The earlier macOS 'say' clips are kept in demo/out/audio_macos/.

  .venv/bin/python demo/voice.py              # all scenes
  .venv/bin/python demo/voice.py s01_title    # just these scenes
  .venv/bin/python demo/voice.py --script demo/script_short.json   # another cut (audio_<name>/)
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo" / "out"
FF = str(ROOT / "tools" / "ffmpeg")
API = "https://api.elevenlabs.io/v1"


def api_key() -> str:
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("ELEVENLABS_API_KEY="):
            return line.split("=", 1)[1].strip().strip("'\"")
    sys.exit("ELEVENLABS_API_KEY is not set in .env")


def main(only: list[str], script_path: Path):
    script = json.loads(script_path.read_text())
    tts = script["elevenlabs"]
    scenes = script["scenes"]
    key = api_key()
    name = script.get("name")
    audio, cache, backup = OUT / (f"audio_{name}" if name else "audio"), OUT / "tts_cache", OUT / "audio_macos"
    cache.mkdir(parents=True, exist_ok=True)
    if not name and audio.exists() and not backup.exists():
        shutil.copytree(audio, backup)
    audio.mkdir(exist_ok=True)

    spent = 0
    for i, sc in enumerate(scenes):
        if only and sc["id"] not in only:
            continue
        body = {
            "text": sc["text"],
            "model_id": tts["model_id"],
            "voice_settings": tts["voice_settings"],
            # neighbouring scenes keep intonation continuous across clip boundaries
            "previous_text": scenes[i - 1]["text"] if i else None,
            "next_text": scenes[i + 1]["text"] if i + 1 < len(scenes) else None,
        }
        digest = hashlib.sha256(json.dumps([tts["voice_id"], body], sort_keys=True).encode()).hexdigest()[:16]
        mp3 = cache / f"{sc['id']}-{digest}.mp3"
        fresh = not mp3.exists()
        if fresh:
            r = requests.post(
                f"{API}/text-to-speech/{tts['voice_id']}",
                params={"output_format": "mp3_44100_128"},
                headers={"xi-api-key": key},
                json=body,
                timeout=120,
            )
            if not r.ok:
                sys.exit(f"{sc['id']}: ElevenLabs returned {r.status_code}: {r.text[:300]}")
            mp3.write_bytes(r.content)
            spent += len(sc["text"])
        subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(mp3), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2",
                        str(audio / f"{sc['id']}.wav")], check=True)
        print(f"{sc['id']}: {'generated' if fresh else 'cached'} -> {audio.name}/{sc['id']}.wav")
    print(f"characters spent this run: {spent}")


if __name__ == "__main__":
    args = sys.argv[1:]
    path = ROOT / "demo" / "script.json"
    if "--script" in args:
        i = args.index("--script")
        path = Path(args[i + 1]).resolve()
        del args[i:i + 2]
    main(args, path)
