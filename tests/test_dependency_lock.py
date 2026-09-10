"""The installed runtime must be described by a portable, closed lock."""

from importlib.metadata import distribution
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


ROOT = Path(__file__).resolve().parents[1]


def pinned_requirements(path):
    requirements = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        requirement = Requirement(line)
        assert requirement.url is None, f"Nonportable URL in {path.name}: {line}"
        pins = list(requirement.specifier)
        assert len(pins) == 1 and pins[0].operator == "==", line
        if requirement.marker is None or requirement.marker.evaluate():
            requirements[canonicalize_name(requirement.name)] = pins[0].version
    return requirements


def test_runtime_lock_is_portable_and_matches_direct_requirements():
    locked = pinned_requirements(ROOT / "requirements-lock.txt")
    direct = pinned_requirements(ROOT / "requirements.txt")
    assert direct.items() <= locked.items()


def test_runtime_lock_contains_the_installed_dependency_graph_only():
    locked = pinned_requirements(ROOT / "requirements-lock.txt")
    direct = pinned_requirements(ROOT / "requirements.txt")
    seen = {}
    queue = [(name, set()) for name in direct]
    while queue:
        name, extras = queue.pop()
        name = canonicalize_name(name)
        if name in seen and extras <= seen[name]:
            continue
        seen.setdefault(name, set()).update(extras)
        installed = distribution(name)
        assert locked.get(name) == installed.version, f"Install requirements-dev.txt: {name}"
        for text in installed.requires or []:
            dependency = Requirement(text)
            if dependency.marker and not any(
                dependency.marker.evaluate({"extra": extra}) for extra in extras | {""}
            ):
                continue
            assert locked.get(canonicalize_name(dependency.name)) in dependency.specifier, text
            queue.append((dependency.name, set(dependency.extras)))
    assert set(locked) == set(seen), f"Unrelated lock packages: {set(locked) - set(seen)}"
