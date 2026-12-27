"""Check GitHub action refs using only public action repositories."""
import json
from pathlib import Path
import re
import subprocess

import yaml


def references(node, visiting):
    if id(node) in visiting:
        raise ValueError("recursive YAML alias")
    if isinstance(node, yaml.MappingNode):
        for key, value in node.value:
            if key.value == "uses":
                if not isinstance(value, yaml.ScalarNode):
                    raise ValueError("expected an action reference")
                yield value
            else:
                yield from references(value, visiting | {id(node)})
    elif isinstance(node, yaml.SequenceNode):
        for child in node.value:
            yield from references(child, visiting | {id(node)})


def verify(ref, comment):
    if ref.startswith("./"):
        return
    match = re.fullmatch(r"([\w.-]+/[\w.-]+)(?:/[\w./-]+)?@([0-9a-f]{40})", ref)
    version = re.fullmatch(r"\s*#\s+([\w./+-]+)\s*", comment)
    if not match or not version:
        raise ValueError("use a full commit SHA followed by a version comment")
    repo, sha = match.groups()
    # Comparing commits also dereferences annotated tags. A tag object's
    # ID cannot pass as the actual commit the runner will execute.
    result = json.loads(subprocess.check_output(
        ["gh", "api", f"repos/{repo}/compare/{sha}...{version[1]}"]))
    if result["status"] not in ("identical", "ahead") or result["base_commit"]["sha"] != sha:
        raise ValueError("the pin is not a commit in the stated version's history")


def main():
    tracked = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
    for path in sorted(tracked):
        if not re.fullmatch(r"(?:\.github/workflows/[^/]+|(?:.*/)?action)\.ya?ml", path):
            continue
        source = subprocess.check_output(["git", "show", f"HEAD:{path}"]).decode()
        lines = source.splitlines()
        for value in references(yaml.compose(source, Loader=yaml.SafeLoader), set()):
            mark = value.end_mark
            try:
                verify(value.value, lines[mark.line][mark.column:])
            except ValueError as error:
                raise SystemExit(f"{path} line {mark.line + 1} — {error}") from error


if __name__ == "__main__":
    main()
