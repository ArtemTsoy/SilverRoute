"""Сборка архива поставки SilverRoute_1.0.zip (ТЗ, пп. 4.6, 4.7).

В архив входят код, миграции, шаблон настроек, тестовый каталог, инструкции и
MANIFEST.txt с перечнем файлов, номером версии и датой сборки. Файл .env с
паролями, виртуальное окружение и резервные копии в архив не включаются.
"""
import hashlib
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "1.0"
NAME = f"SilverRoute_{VERSION}"
INCLUDE = ["manage.py", "requirements.txt", "README.md", ".env.example", ".gitignore", "start.command", "start.bat",
           "silverroute", "core", "templates", "static", "data", "scripts"]
SKIP_PARTS = {"__pycache__", ".venv", "backups", "dist", "staticfiles"}


def files():
    for item in INCLUDE:
        path = ROOT / item
        if path.is_file():
            yield path
        else:
            for p in sorted(path.rglob("*")):
                if p.is_file() and not SKIP_PARTS & set(p.parts) and p.suffix != ".pyc" and p.name != ".env":
                    yield p


def main():
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    out = dist / f"{NAME}.zip"
    paths = list(files())
    built = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    manifest = [f"SilverRoute версия {VERSION}", f"Дата сборки: {built}", f"Файлов: {len(paths) + 1}", ""]
    for p in paths:
        rel = p.relative_to(ROOT).as_posix()
        manifest.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {rel}")
    manifest.append("MANIFEST.txt")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            z.write(p, f"{NAME}/{p.relative_to(ROOT).as_posix()}")
        z.writestr(f"{NAME}/MANIFEST.txt", "\n".join(manifest) + "\n")
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    (dist / f"{NAME}.zip.sha256").write_text(f"{digest}  {NAME}.zip\n", encoding="utf-8")
    print(f"{out} ({len(paths) + 1} файлов)\nSHA-256: {digest}")


if __name__ == "__main__":
    main()
