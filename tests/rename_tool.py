from __future__ import annotations

import argparse
import csv
from datetime import datetime
import re
import sys
from pathlib import Path
from typing import Iterable, Tuple


def list_files(root: Path, pattern: str) -> list[Path]:
    return [p for p in root.rglob(pattern) if p.is_file()]


def apply_spaces(name: str, mode: str) -> str:
    if mode == "dash":
        return re.sub(r"\s+", "-", name)
    if mode == "underscore":
        return re.sub(r"\s+", "_", name)
    return name  # keep


def plan_renames(
    files: Iterable[Path],
    *,
    prefix: str,
    suffix: str,
    repl_from: str | None,
    repl_to: str,
    spaces: str,
    force_ext: str | None,
    numbering: bool,
    start: int,
    digits: int,
    base: str,
) -> list[Tuple[Path, Path]]:
    plan: list[Tuple[Path, Path]] = []
    n = start
    for src in files:
        stem, ext = src.stem, src.suffix

        if numbering:
            num = f"{n:0{digits}d}"
            new_stem = f"{prefix}{base}{num}{suffix}"
            n += 1
        else:
            new_stem = stem
            if repl_from:
                new_stem = new_stem.replace(repl_from, repl_to)
            new_stem = f"{prefix}{new_stem}{suffix}"
            new_stem = apply_spaces(new_stem, spaces)

        new_ext = force_ext if force_ext else ext
        if new_ext and not new_ext.startswith("."):
            new_ext = "." + new_ext

        dst = src.with_name(new_stem + (new_ext or ""))
        # Evitar colisiones simples
        bump = 1
        while dst.exists() and dst.resolve() != src.resolve():
            dst = dst.with_name(f"{dst.stem}__{bump}{dst.suffix}")
            bump += 1

        if src != dst:
            plan.append((src, dst))
    return plan


def write_log(rows: list[Tuple[Path, Path]], log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_path.exists()
    with log_path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if write_header:
            w.writerow(["timestamp", "old_path", "new_path"])
        ts = datetime.now().isoformat(timespec="seconds")
        for old, new in rows:
            w.writerow([ts, str(old), str(new)])


def do_moves(plan: list[Tuple[Path, Path]]) -> None:
    for src, dst in plan:
        dst.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dst)


def undo_from_log(log_path: Path, root: Path) -> int:
    if not log_path.exists():
        print("No hay log para deshacer:", log_path)
        return 0
    # Lee el log y deshace SOLO la última tanda (último timestamp)
    with log_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return 0
    last_ts = rows[-1]["timestamp"]
    batch = [(Path(r["new_path"]), Path(r["old_path"]))
             for r in rows if r["timestamp"] == last_ts]
    moved = 0
    for src, dst in reversed(batch):  # revertir en orden inverso
        try:
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                src.rename(dst)
                moved += 1
        except Exception as e:
            print(f"⚠️ No se pudo revertir {src} -> {dst}: {e}")
    return moved


def main() -> None:
    p = argparse.ArgumentParser(
        description="Renombrado masivo con vista previa, registro y deshacer."
    )
    p.add_argument("--path", default=".", help="Carpeta raíz (default: .)")
    p.add_argument("--pattern", default="*", help="Patrón glob, ej: *.jpg, **/*.pdf")
    p.add_argument("--prefix", default="", help="Prefijo a añadir")
    p.add_argument("--suffix", default="", help="Sufijo a añadir")
    p.add_argument("--replace-from", dest="repl_from", help="Texto a reemplazar")
    p.add_argument("--replace-to", dest="repl_to", default="", help="Reemplazar por")
    p.add_argument(
        "--spaces",
        choices=["keep", "dash", "underscore"],
        default="keep",
        help="Cómo tratar espacios en el nombre (default: keep)",
    )
    p.add_argument("--ext", help="Forzar extensión (ej: jpg, .png)")
    p.add_argument("--number", action="store_true", help="Activar numeración secuencial")
    p.add_argument("--start", type=int, default=1, help="Inicio de numeración (1)")
    p.add_argument("--digits", type=int, default=3, help="Cifras para el número (3)")
    p.add_argument("--base", default="", help="Base del nombre al numerar (ej: foto_)")
    p.add_argument("--dry-run", action="store_true", help="Solo mostrar el plan")
    p.add_argument("--log", default=".data/rename_log.csv", help="Ruta del log CSV")
    p.add_argument("--undo", action="store_true", help="Deshacer la última tanda")
    args = p.parse_args()

    root = Path(args.path).resolve()
    log_path = Path(args.log)

    if args.undo:
        restored = undo_from_log(log_path, root)
        print(f"🔄 Deshechos: {restored} cambios desde {log_path}")
        return

    files = list_files(root, args.pattern)
    if not files:
        print("No se encontraron archivos con ese patrón.")
        return

    plan = plan_renames(
        files,
        prefix=args.prefix,
        suffix=args.suffix,
        repl_from=args.repl_from,
        repl_to=args.repl_to,
        spaces=args.spaces,
        force_ext=args.ext,
        numbering=args.number,
        start=args.start,
        digits=args.digits,
        base=args.base,
    )

    if not plan:
        print("No hay nada por renombrar (los nombres resultarían iguales).")
        return

    print("👉 Plan de renombrado:")
    for src, dst in plan[:20]:
        print(f"  {src.name}  →  {dst.name}")
    if len(plan) > 20:
        print(f"  ... y {len(plan) - 20} más")

    if args.dry_run:
        print("🧪 Vista previa (dry-run). No se realizaron cambios.")
        return

    do_moves(plan)
    write_log(plan, log_path)
    print(f"✅ Renombrados {len(plan)} archivos. Log: {log_path}")
    

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
