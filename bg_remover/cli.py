"""CLI for Free Background Remover."""
from __future__ import annotations

import argparse
from pathlib import Path

from . import remover


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="free-bg-remover",
        description="Remove image backgrounds locally, free — no account, no per-image fee.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_remove = sub.add_parser("remove", help="Remove the background from one image.")
    p_remove.add_argument("input", type=Path)
    p_remove.add_argument("output", type=Path)
    p_remove.add_argument("--method", default="auto", choices=["auto", "ai", "solid"])
    p_remove.add_argument("--bg-color", default=None, help="Hex colour, e.g. #0ea5e9")

    p_batch = sub.add_parser("batch", help="Remove backgrounds from a folder of images.")
    p_batch.add_argument("input_dir", type=Path)
    p_batch.add_argument("output_dir", type=Path)
    p_batch.add_argument("--method", default="auto", choices=["auto", "ai", "solid"])

    p_methods = sub.add_parser("methods", help="Show which removal methods are available.")

    args = parser.parse_args(argv)

    if args.command == "methods":
        print("Available methods:", ", ".join(remover.available_methods()))
        print("rembg installed:", remover.rembg_available())
        return 0

    if args.command == "remove":
        data = args.input.read_bytes()
        result = remover.replace_background(
            data, bg_color=args.bg_color, method=args.method
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(result.png_bytes)
        print(
            f"{args.input} -> {args.output} "
            f"[{result.method}, {result.width}x{result.height}, "
            f"{result.transparent_fraction:.0%} transparent]"
        )
        return 0

    # batch
    args.output_dir.mkdir(parents=True, exist_ok=True)
    exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    done = 0
    for path in sorted(args.input_dir.iterdir()):
        if path.suffix.lower() not in exts or not path.is_file():
            continue
        result = remover.remove_background(path.read_bytes(), method=args.method)
        (args.output_dir / f"{path.stem}-no-bg.png").write_bytes(result.png_bytes)
        print(f"{path.name} [{result.method}]")
        done += 1
    print(f"Done: {done} image(s) -> {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
