"""Check the TeX formulas in quiz YAML and part notes.

    python scripts/check_math.py [files...]      (default: every quiz file and every notes file)

For every quiz/notes file it checks:
  * every `$...$` (and `$$...$$` in notes) renders with KaTeX (via node + frontend/node_modules/katex);
  * no string has an unmatched `$`;
  * against the committed version (git HEAD): the same quizzes, the same number of questions and options, the same
    answer letters (a formula rewrite must never change what is right);
  * leftovers: plain-text maths outside `$...$` such as x^2, sqrt(, inverse(, x_i (printed as warnings).
Exit status 1 when there is an error (warnings alone do not fail).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

BACKEND = Path(__file__).resolve().parent.parent
QUIZ_DIR = BACKEND / "content" / "quizzes"
NOTES_DIR = BACKEND / "content" / "part_notes"
FRONTEND = BACKEND.parent / "frontend"

DISPLAY = re.compile(r"\$\$(.+?)\$\$", re.S)
INLINE = re.compile(r"\$([^$\n]+)\$")
LEFTOVER = re.compile(r"[A-Za-z0-9)\]]\^[A-Za-z0-9({]|\bsqrt\(|\binverse\(|\b[A-Za-z]_[A-Za-z0-9{]|\bexp\(|\bsigma\(|<=|>=|!=")


def strip_math(text: str) -> str:
    return INLINE.sub(" ", DISPLAY.sub(" ", text))


def formulas(text: str) -> list[str]:
    out = [m.group(1) for m in DISPLAY.finditer(text)]
    out += [m.group(1) for m in INLINE.finditer(DISPLAY.sub(" ", text))]
    return out


def quiz_strings(data: dict):
    for quiz in data.get("quizzes", []):
        for n, q in enumerate(quiz.get("questions", []), 1):
            where = f"{quiz.get('slug')} q{n}"
            yield f"{where} question", str(q.get("q", ""))
            for i, o in enumerate(q.get("options", [])):
                yield f"{where} option {'ABCDEF'[i]}", str(o)
            yield f"{where} explanation", str(q.get("explain", ""))


def shape(data: dict):
    return [
        (quiz.get("slug"), [(len(q.get("options", [])), str(q.get("answer", "")).strip().upper()) for q in quiz.get("questions", [])])
        for quiz in data.get("quizzes", [])
    ]


def committed(path: Path) -> str | None:
    try:
        root = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=BACKEND, capture_output=True, text=True, check=True).stdout.strip()
        rel = path.resolve().relative_to(Path(root).resolve())
        return subprocess.run(["git", "show", f"HEAD:{rel.as_posix()}"], cwd=root, capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, ValueError):
        return None


def main(argv: list[str]) -> int:
    paths = [Path(a) for a in argv] or sorted(QUIZ_DIR.glob("*.yaml")) + sorted(NOTES_DIR.glob("*.md"))
    errors: list[str] = []
    warnings: list[str] = []
    tex: list[dict] = []
    for path in paths:
        name = path.name
        if path.suffix == ".yaml":
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
            except yaml.YAMLError as e:
                errors.append(f"{name}: YAML does not parse: {e}")
                continue
            old = committed(path)
            if old is not None and shape(yaml.safe_load(old)) != shape(data):
                errors.append(f"{name}: quizzes, question/option counts or answer letters differ from the committed file")
            items = list(quiz_strings(data))
        else:
            items = [("notes", path.read_text(encoding="utf-8"))]
        for where, text in items:
            bad = [c for c in text if ord(c) < 32 and c not in "\n"]
            if bad:
                # e.g. "\top" or "\beta" inside a double-quoted YAML string becomes a tab or a backspace
                errors.append(f"{name} {where}: control character {bad[0]!r}; put TeX in a single-quoted YAML string")
            if strip_math(text).count("$"):
                errors.append(f"{name} {where}: unmatched $")
            for f in formulas(text):
                tex.append({"where": f"{name} {where}", "tex": f})
            for line in strip_math(text).splitlines():
                if LEFTOVER.search(line):
                    warnings.append(f"{name} {where}: plain-text maths left? {line.strip()[:110]}")

    if tex:
        js = (
            "const k=require('katex');const items=JSON.parse(require('fs').readFileSync(0,'utf8'));"
            "for(const it of items){try{k.renderToString(it.tex,{throwOnError:true})}catch(e){"
            "console.log(it.where+': KaTeX: '+String(e.message).split('\\n')[0]+'  in  $'+it.tex+'$')}}"
        )
        r = subprocess.run(["node", "-e", js], input=json.dumps(tex), capture_output=True, text=True, cwd=FRONTEND)
        if r.returncode:
            errors.append("node/katex failed: " + r.stderr.strip()[:300])
        errors += [line for line in r.stdout.splitlines() if line.strip()]

    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print(f"{len(paths)} files, {len(tex)} formulas, {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
