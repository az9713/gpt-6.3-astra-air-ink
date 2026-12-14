"""Download and verify the assets for offline operation. Run once after installation."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / "assets.json").read_text(encoding="utf-8"))
SDK = ROOT / "web" / "mediapipe"


def verify(path, expected, algorithm="sha256"):
    if not path.is_file():
        return False
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, algorithm).hexdigest() == expected


def download(url, path, expected, algorithm="sha256"):
    if verify(path, expected, algorithm):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    print("Downloading", path.name, flush=True)
    for attempt in range(3):
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
                tmp = Path(out.name)
                with urllib.request.urlopen(url, timeout=120) as response:
                    shutil.copyfileobj(response, out, 1024 * 1024)
            if not verify(tmp, expected, algorithm):
                raise ValueError(f"Checksum mismatch for {path.name}")
            tmp.replace(path)
            return
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)


def install_sdk():
    package = MANIFEST["mediapipe"]
    if all(verify(SDK / name, sha) for name, sha in package["files"].items()):
        return
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        archive = Path(folder) / "tasks-vision.tgz"
        download(package["url"], archive, package["sha512"], "sha512")
        with tarfile.open(archive, "r:gz") as tar:
            for name, sha in package["files"].items():
                target = SDK / name
                item = tar.getmember("package/" + name)
                if not item.isfile() or not target.resolve().is_relative_to(SDK.resolve()):
                    raise ValueError(f"Invalid package member {name}")
                data = tar.extractfile(item).read()
                if hashlib.sha256(data).hexdigest() != sha:
                    raise ValueError(f"Bad MediaPipe file {name}")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)


def main():
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = [pool.submit(install_sdk)]
        for filename, entry in MANIFEST["downloads"].items():
            tasks.append(pool.submit(download, entry["url"], ROOT / filename, entry["sha256"]))
        for task in tasks:
            task.result()
    print("Hand tracking and both handwriting models verified.")


if __name__ == "__main__":
    main()
