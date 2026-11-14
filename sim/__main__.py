"""Allow ``py -3.11 -m sim``."""

from sim.cli.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
