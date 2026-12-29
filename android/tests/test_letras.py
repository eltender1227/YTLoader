import shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ytloader_core import letras
from mutagen.id3 import ID3

LRC = "[00:01.50]Hola\n[00:03.00]Adiós"
assert letras.title_and_artist({"title": "Gorillaz - 19-2000 (Official Video)"}) == ("19-2000", "Gorillaz")
assert letras.title_and_artist({"track": "19-2000", "artist": "Gorillaz, Miho Hatori"}) == ("19-2000", "Gorillaz")
assert letras.title_and_artist({"title": "19-2000", "uploader": "Gorillaz - Topic"}) == ("19-2000", "Gorillaz")
found = [{"duration": 300, "syncedLyrics": "[00:00.00]otra"}, {"duration": 208, "syncedLyrics": LRC}, {"duration": 207, "syncedLyrics": None}]
assert letras.find({"title": "A - B", "duration": 207}, fetch=lambda u: found) == LRC
assert letras.find({"title": "A - B", "duration": 100}, fetch=lambda u: found) == ""
assert letras.timed_lines(LRC) == [("Hola", 1500), ("Adiós", 3000)]
with tempfile.TemporaryDirectory() as td:
    mp3 = f"{td}/c.mp3"
    subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=d=1", mp3], check=True)
    lrc = letras.save(mp3, LRC)
    assert Path(lrc).read_text(encoding="utf-8") == LRC
    tags = ID3(mp3)
    assert tags.getall("USLT")[0].text == LRC and len(tags.getall("SYLT")[0].text) == 2
print("OK letras")
with tempfile.TemporaryDirectory() as td:
    mp3 = f"{td}/c.mp3"
    subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=d=1", mp3], check=True)
    letras.save(mp3, LRC)
    letras.remove(mp3)
    assert not ID3(mp3).getall("USLT") and not ID3(mp3).getall("SYLT")
print("OK quitar letra")
