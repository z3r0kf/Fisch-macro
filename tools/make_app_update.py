"""Zip the app's own code for the Update button: make_app_update.py <build> [folder]."""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from zero_client_boot import RUNTIME  # noqa: E402

FIXED = {"main.py", "zero_client_boot.py", "zero_client_build.py"}


def make(build: int, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"ZeroClient-App-r{RUNTIME}-0.1.{build}.zip"
    files = [p for p in sorted(ROOT.glob("*.py")) if p.name not in FIXED]
    files += [p for p in sorted((ROOT / "web").rglob("*")) if p.is_file()]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(ROOT).as_posix())
        archive.writestr("zero_client_build.py", f"BUILD = {build}\n")
    return target


if __name__ == "__main__":
    print(make(int(sys.argv[1]), Path(sys.argv[2] if len(sys.argv) > 2 else "dist/app")))
