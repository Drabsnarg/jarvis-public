"""The logon task's entry point (STEP4_DESIGN section 8):

    pythonw.exe -I -B C:\\Jarvis\\current\\20_SRC\\jarvis_engine\\run_jarvis.py --home C:\\Jarvis\\home core

-I keeps the environment and the current folder out of the import path, so this file puts its
own release's 20_SRC (resolved through the C:\\Jarvis\\current junction) first on sys.path, sets
JARVIS_HOME from --home and hands the rest to the command line. `core` then refuses to start
unless that folder is a verified release under C:\\Jarvis\\releases.
"""
import os
import sys


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 3 or argv[0] != "--home":
        print("usage: run_jarvis.py --home <JARVIS_HOME> <command> [options]", file=sys.stderr)
        return 2
    home, rest = argv[1], argv[2:]
    src = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    if src not in sys.path:
        sys.path.insert(0, src)
    from jarvis_engine import cli
    return cli.main(rest, environ={"JARVIS_HOME": home})


if __name__ == "__main__":
    sys.exit(main())
