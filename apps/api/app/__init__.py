"""GENESIS-X Research API (L2): authentication, versioned schemas, authorization, domain services."""

API_VERSION = "0.2.0"


def _ensure_repository_packages() -> None:
    """Keep the CLI working when an editable install predates a new shared package (as after the 1 Nov 2026 restructure).

    Appended, not prepended, so an up-to-date install always wins; `pip install -e .` remains the proper fix.
    """
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    for path in (root / "packages", root):
        if (path / "genesis_x_core").is_dir() or (path / "modules").is_dir():
            if str(path) not in sys.path:
                sys.path.append(str(path))


_ensure_repository_packages()
