"""PostToolUse hook: po urejanju datoteke zažene formatter in linter samo za to datoteko.

Vhod (stdin): JSON s tool_input.file_path (Claude Code hook).
Izhod 0: vse v redu (datoteka je po potrebi samodejno popravljena).
Izhod 2: ostale so napake, ki jih je treba popraviti ročno – izpis gre nazaj agentu.
"""

import json
import os
import shutil
import subprocess
import sys

# koren projekta izračunamo iz lege skripte (zanesljivo na Windows, Linux in macOS) #
KOREN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _normaliziraj(pot):
    # Git Bash na Windows lahko poda pot v obliki /c/Uporabnik/... #
    if os.name == "nt" and len(pot) > 2 and pot[0] == "/" and pot[2] == "/":
        return pot[1].upper() + ":" + pot[2:]
    return pot


def _orodje(ime):
    for mapa in ("Scripts", "bin"):
        for koncnica in (".exe", ""):
            pot = os.path.join(KOREN, ".venv", mapa, ime + koncnica)
            if os.path.isfile(pot):
                return pot
    return shutil.which(ime)


def _pozeni(ukaz):
    rezultat = subprocess.run(ukaz, cwd=KOREN, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return rezultat.returncode, (rezultat.stdout + rezultat.stderr).strip()


def preveri(pot):
    rel = os.path.relpath(pot, KOREN).replace("\\", "/")
    if rel.startswith(("..", ".venv/", "node_modules/")):
        return 0, ""

    if rel.endswith(".py"):
        ruff = _orodje("ruff")
        if not ruff:
            return 0, "ruff ni nameščen – preskakujem."
        _pozeni([ruff, "format", "--quiet", rel])
        koda, izpis = _pozeni([ruff, "check", "--fix", "--quiet", "--output-format", "concise", rel])
        return koda, izpis

    if rel.startswith("frontend/") and rel.endswith(".html"):
        djlint = _orodje("djlint")
        if not djlint:
            return 0, "djlint ni nameščen – preskakujem."
        return _pozeni([djlint, rel, "--lint", "--quiet"])

    if rel.endswith(".css"):
        npx = shutil.which("npx")
        if not npx or not os.path.isdir(os.path.join(KOREN, "node_modules")):
            return 0, "stylelint ni nameščen (npm ci) – preskakujem."
        return _pozeni([npx, "--no-install", "stylelint", rel, "--fix"])

    return 0, ""


def main():
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        podatki = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return 0
    pot = (podatki.get("tool_input") or {}).get("file_path")
    if not pot:
        return 0

    koda, izpis = preveri(os.path.abspath(_normaliziraj(pot)))
    if koda != 0:
        print(f"Lint napake v {pot} (popravi jih):\n{izpis}", file=sys.stderr)
        return 2
    if izpis:
        print(izpis, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
