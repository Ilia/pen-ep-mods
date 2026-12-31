"""Host branch coverage and targeted predicate mutation for recipe.c."""
import json
import os
from pathlib import Path
import re
from subprocess import check_call, check_output, run, DEVNULL
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
source = (here/"recipe.c").read_text()
operators = {"<": "<=", ">": ">=", "<=": "<", ">=": ">", "==": "!=",
             "!=": "==", "&&": "||", "||": "&&"}


def check(directory):
    def build(text, *flags):
        (directory/"recipe.c").write_text(text)
        check_call(["clang", "-O0", *flags, "test_recipe.c", "-o", "test"], cwd=directory)

    (directory/"test_recipe.c").write_bytes((here/"test_recipe.c").read_bytes())
    build(source, "-fprofile-instr-generate", "-fcoverage-mapping")
    check_call(["./test"], cwd=directory)
    check_call(["xcrun", "llvm-profdata", "merge", "-sparse", "default.profraw", "-o", "run.profdata"],
               cwd=directory)
    report = json.loads(check_output(["xcrun", "llvm-cov", "export", "./test",
                                      "-instr-profile=run.profdata"], cwd=directory))
    for f in report["data"][0]["functions"]:
        if not f["filenames"][0].endswith("/recipe.c"):
            continue
        branches = f["branches"]
        covered = sum(int(x > 0) for b in branches for x in b[4:6])
        coverage = covered/(2*len(branches)) if branches else int(f["count"] > 0)
        cc = 1 + len(branches)
        print(f["name"], cc, coverage, "CRAP", round(cc + cc*cc*(1-coverage)**3, 2))
    killed, survivors = 0, []
    # Exclude loop controls: these mutants would run beyond the array.
    for match in re.finditer(r"<=|>=|==|!=|&&|\|\||(?<!<)<(?!<)|(?<!>)>(?!>)", source):
        pos = match.start()
        if "for (" in source[source.rfind("\n",0,pos):pos]:
            continue
        build(source[:pos]+operators[match.group()]+source[match.end():])
        result = run(["./test"], cwd=directory, stderr=DEVNULL, timeout=3)
        if result.returncode:
            killed += 1
        else:
            survivors.append((source.count("\n",0,pos)+1, match.group()))
    print("Killed",killed,"survived",survivors)


if __name__ == "__main__":
    os.nice(10)
    with TemporaryDirectory(dir=here.parents[1]/"build") as tmp:
        check(Path(tmp))
