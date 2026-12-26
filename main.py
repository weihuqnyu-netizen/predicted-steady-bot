"""Steady Broad Market sandbox entrypoint.

The live bot (bot.py) runs on the entrant's own machine against
predicted.gg; this offline entrypoint only hands the signed bind
receipt to the grader by copying PREDICTED.json into /output.
"""

import json
import os
import shutil
import sys
from pathlib import Path


def receipt_path() -> Path:
    bot_dir = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    return bot_dir / "PREDICTED.json"


def main() -> int:
    src = receipt_path()
    if not src.is_file():
        print(f"missing bind receipt: {src}", file=sys.stderr)
        return 1
    receipt = json.loads(src.read_text(encoding="utf-8"))
    handle = receipt.get("handle", "unknown")
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, out_dir / "PREDICTED.json")
    print(f"bind receipt for {handle} copied to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
