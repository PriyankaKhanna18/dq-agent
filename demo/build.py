"""Assemble the demo video: one clip per scene (slide or screen recording) fitted to its voice-over,
then concatenated into demo/out/dq_agent_demo.mp4 with a matching .srt subtitle file.

Inputs (all under demo/out/): audio/<scene>.wav, slides/<scene>.png, frames_*/frames.txt + marks.json.
A script with a "name" (e.g. demo/script_short.json) reads audio_<name>/ and writes dq_agent_demo_<name>.mp4.

  tools/venv/bin/python demo/build.py [demo/script_short.json]
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "demo" / "out"
FF = str(ROOT / "tools" / "ffmpeg")
LEAD, TAIL, FPS = 0.35, 0.65, 30
V = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS)]
A = ["-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]


def ff(*args):
    subprocess.run([FF, "-y", "-loglevel", "error", *args], check=True)


def wav_seconds(path: Path) -> float:
    import wave
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def recordings():
    """scene id -> (frames folder, [(start, end), ...]) from every recording's marks.json."""
    found = {}
    for marks in OUT.glob("frames_*/marks.json"):
        for scene, m in json.loads(marks.read_text()).items():
            pieces = m.get("pieces") or [[m["start"], m["end"]]]
            found[scene] = (marks.parent, [(max(a, 0.0), z) for a, z in pieces])
    return found


def constant_rate(folder: Path) -> Path:
    """Screencast frames arrive at a variable rate; re-time them once to constant 30 fps before cutting."""
    cfr = folder / "cfr.mp4"
    if not cfr.exists() or cfr.stat().st_mtime < (folder / "frames.txt").stat().st_mtime:
        ff("-f", "concat", "-safe", "0", "-i", str(folder / "frames.txt"),
           "-vf", f"fps={FPS},scale=1920:1080:flags=lanczos", "-c:v", "libx264", "-crf", "14", "-preset", "fast",
           "-pix_fmt", "yuv420p", str(cfr))
    return cfr


def fit(T: float, pieces) -> str:
    """Filter graph from [0:v] that joins the recorded pieces and maps them onto exactly T seconds."""
    L = sum(z - a for a, z in pieces)
    speed = min(max(L / T, 0.8), 1.6)  # gentle speed-up or slow-down, then trim or hold the last frame
    n = len(pieces)
    cut = f"[0:v]split={n}" + "".join(f"[p{i}]" for i in range(n)) + ";" + "".join(
        f"[p{i}]trim={a:.3f}:{z:.3f},setpts=PTS-STARTPTS[q{i}];" for i, (a, z) in enumerate(pieces))
    cut += "".join(f"[q{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,"
    return (cut + f"setpts=PTS/{speed:.4f},fps={FPS},tpad=stop_mode=clone:stop_duration={T:.3f},trim=0:{T:.3f}")


def main(script_path: Path):
    script = json.loads(script_path.read_text())
    suffix = f"_{script['name']}" if script.get("name") else ""
    audio, clips_dir = OUT / f"audio{suffix}", OUT / f"clips{suffix}"
    recs = recordings()
    clips, srt, t = [], [], 0.0
    clips_dir.mkdir(exist_ok=True)
    for n, sc in enumerate(script["scenes"], 1):
        sid, wav = sc["id"], audio / f"{sc['id']}.wav"
        T = LEAD + wav_seconds(wav) + TAIL
        fade = f"fade=t=in:st=0:d=0.3,fade=t=out:st={T - 0.3:.3f}:d=0.3"
        af = f"[1:a]adelay={int(LEAD * 1000)}|{int(LEAD * 1000)},apad,atrim=0:{T:.3f}[a]"
        clip = clips_dir / f"{n:02d}_{sid}.mp4"
        if sc["kind"] == "slide":
            frames = int(T * FPS)
            vf = (f"scale=2112:1188,zoompan=z='1+0.04*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                  f":d={frames}:s=1920x1080:fps={FPS},{fade}")
            ff("-i", str(OUT / "slides" / f"{sid}.png"),
               "-i", str(wav), "-filter_complex", f"[0:v]{vf}[v];{af}",
               "-map", "[v]", "-map", "[a]", "-t", f"{T:.3f}", *V, *A, str(clip))
        else:
            folder, pieces = recs[sid]
            ff("-i", str(constant_rate(folder)), "-i", str(wav),
               "-filter_complex", f"{fit(T, pieces)},{fade}[v];{af}",
               "-map", "[v]", "-map", "[a]", "-t", f"{T:.3f}", *V, *A, str(clip))
        clips.append(clip)
        srt.append((t + LEAD, t + LEAD + wav_seconds(wav), sc["text"]))
        t += T
        print(f"{clip.name}: {T:.1f}s")

    (clips_dir / "list.txt").write_text("".join(f"file '{c.name}'\n" for c in clips))
    final = OUT / f"dq_agent_demo{suffix}.mp4"
    ff("-f", "concat", "-safe", "0", "-i", str(clips_dir / "list.txt"), "-c", "copy", "-movflags", "+faststart", str(final))

    def ts(x):
        h, r = divmod(x, 3600)
        m, s = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
    (OUT / f"dq_agent_demo{suffix}.srt").write_text("".join(
        f"{i}\n{ts(a)} --> {ts(b)}\n{txt.replace('D Q', 'DQ').replace('U A E', 'UAE')}\n\n" for i, (a, b, txt) in enumerate(srt, 1)))
    print(f"wrote {final} ({t / 60:.1f} min)")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "demo" / "script.json")
