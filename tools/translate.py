"""Windows front end for the pinned recomp64.py. Emits private build products."""
import argparse
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / ".local/Recomp-Framework-wotw"
sys.path.insert(0, str(FW / "tools"))
import recomp64 as rc


class SerialPool:
    """Windows lacks fork. Each module gets a separate process and decoder."""
    imap = staticmethod(map)

    def __init__(self, jobs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("output")
    parser.add_argument("--sample", type=int, default=0)
    parser.add_argument("--module")
    parser.add_argument("--rebase")
    args = parser.parse_args()
    sys.argv = [rc.__file__, args.image, args.output]
    if args.module:
        sys.argv.extend(["--module", args.module])
    if args.rebase:
        sys.argv.extend(["--rebase", args.rebase])
    if args.sample:
        if args.sample < 2:
            parser.error("sample must be at least 2")
        translator = rc.Translator(args.image, int(args.rebase, 16) if args.rebase else None)
        order = sorted(set(translator.funcs))
        selected = {translator.pe.entry}
        n = min(args.sample - 1, len(order))
        selected.update(order[i * len(order) // n] for i in range(n))
        sys.argv.extend(["--only", ",".join(f"{a:x}" for a in sorted(selected))])
        # Reuse the exact map used for sampling. This process handles one image.
        rc.Translator = lambda path, base: translator
        print("sample", len(selected), "of", len(order), flush=True)
    rc.mp = SimpleNamespace(get_context=lambda method: SimpleNamespace(Pool=SerialPool))
    rc.main()


if __name__ == "__main__":
    main()
