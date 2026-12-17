#!/usr/bin/env python3
"""Capture the left-stick axes of a DualSense (PS5) controller over USB.

Examples
--------
    python src/measure.py --list
    python src/measure.py --phase baseline --test rest --duration 120 --model CFI-ZCT1W --serial <SERIAL>
    python src/measure.py --phase baseline --test sweep --duration 30 --model CFI-ZCT1W --serial <SERIAL>

Each run writes two files into data/<phase>/ :
    <phase>_<test>_<UTC timestamp>.csv    columns t_s, lx, ly (raw samples, range -1..+1)
    <phase>_<test>_<UTC timestamp>.json   run metadata + summary + SHA-256 of the CSV
"""
import argparse
import csv
import hashlib
import json
import os
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Must be set BEFORE importing pygame: no window needed, read the pad even without focus.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

PHASES = ("baseline", "post_cleaning", "post_repair")
TESTS = ("rest", "sweep")
AXIS_LX, AXIS_LY = 0, 1  # left stick in SDL2 (same indices on Windows and Linux)
REPO_ROOT = Path(__file__).resolve().parent.parent


def open_joystick(index=0):
    pygame.init()
    pygame.joystick.init()
    if pygame.joystick.get_count() == 0:
        sys.exit("No controller found. Connect it with a data USB cable and close Steam / DS4Windows.")
    joy = pygame.joystick.Joystick(index)
    if joy.get_numaxes() < 2:
        sys.exit("The device has fewer than 2 axes - is it really a gamepad?")
    return joy


def list_axes(joy):
    print(f"Name: {joy.get_name()}\nGUID: {joy.get_guid()}\nAxes: {joy.get_numaxes()}")
    print("Move the LEFT stick: axes 0 and 1 should change. Ctrl+C to exit.")
    try:
        while True:
            pygame.event.pump()
            line = "  ".join(f"a{i}={joy.get_axis(i):+.3f}" for i in range(joy.get_numaxes()))
            print("\r" + line, end="", flush=True)
            time.sleep(0.05)
    except KeyboardInterrupt:
        print()


def capture(joy, duration, rate_hz):
    period = 1.0 / rate_hz
    rows = []
    t0 = time.perf_counter()
    next_tick = t0
    while True:
        t = time.perf_counter() - t0
        if t >= duration:
            return rows
        pygame.event.pump()
        rows.append((round(t, 4), round(joy.get_axis(AXIS_LX), 6), round(joy.get_axis(AXIS_LY), 6)))
        next_tick += period
        delay = next_tick - time.perf_counter()
        if delay > 0:
            time.sleep(delay)


def summarize(rows):
    summary = {}
    for name, col in (("lx", 1), ("ly", 2)):
        values = [r[col] for r in rows]
        summary[name] = {
            "mean": round(statistics.fmean(values), 6),
            "stdev": round(statistics.pstdev(values), 6),
            "min": min(values),
            "max": max(values),
            "max_abs": max(abs(v) for v in values),
        }
    return summary


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="show live axis values and exit")
    ap.add_argument("--phase", choices=PHASES)
    ap.add_argument("--test", choices=TESTS)
    ap.add_argument("--duration", type=float, default=120.0, help="seconds (default 120)")
    ap.add_argument("--hz", type=float, default=100.0, help="target sample rate (default 100)")
    ap.add_argument("--countdown", type=int, default=5, help="seconds before capture starts")
    ap.add_argument("--model", default="", help="model number from the label, e.g. CFI-ZCT1W")
    ap.add_argument("--serial", default="", help="serial number from the label")
    ap.add_argument("--notes", default="", help="free text: conditions, observations")
    args = ap.parse_args()

    joy = open_joystick()
    if args.list:
        list_axes(joy)
        return
    if not args.phase or not args.test:
        ap.error("--phase and --test are required (or use --list)")

    instructions = {
        "rest": "Put the controller flat on the table. DO NOT touch the sticks or triggers.",
        "sweep": "Hold the controller and rotate the left stick slowly along the full edge, both directions.",
    }
    print(instructions[args.test])
    for s in range(args.countdown, 0, -1):
        print(f"Starting in {s} s...", end="\r", flush=True)
        time.sleep(1)
    print(f"Capturing {args.duration:.0f} s at ~{args.hz:.0f} Hz ...        ")

    started = datetime.now(timezone.utc)
    rows = capture(joy, args.duration, args.hz)
    if len(rows) < 2:
        sys.exit("No samples captured.")
    stamp = started.strftime("%Y%m%dT%H%M%SZ")

    out_dir = REPO_ROOT / "data" / args.phase
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{args.phase}_{args.test}_{stamp}"
    csv_path = out_dir / f"{stem}.csv"
    with open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["t_s", "lx", "ly"])
        writer.writerows(rows)

    elapsed = rows[-1][0] - rows[0][0]
    meta = {
        "phase": args.phase,
        "test": args.test,
        "started_utc": started.isoformat(),
        "duration_requested_s": args.duration,
        "rate_requested_hz": args.hz,
        "n_samples": len(rows),
        "rate_actual_hz": round((len(rows) - 1) / elapsed, 2) if elapsed else None,
        "controller": {
            "name": joy.get_name(),
            "guid": joy.get_guid(),
            "model": args.model,
            "serial": args.serial,
        },
        "environment": {
            "os": platform.platform(),
            "python": platform.python_version(),
            "pygame": pygame.version.ver,
            "sdl": ".".join(map(str, pygame.get_sdl_version())),
        },
        "notes": args.notes,
        "summary": summarize(rows),
        "csv_file": csv_path.name,
        "csv_sha256": sha256_of(csv_path),
    }
    json_path = out_dir / f"{stem}.json"
    json_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    for axis in ("lx", "ly"):
        s = meta["summary"][axis]
        print(f"{axis}: mean={s['mean']:+.4f}  stdev={s['stdev']:.4f}  max|v|={s['max_abs']:.4f}")
    print(f"Saved: {csv_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()