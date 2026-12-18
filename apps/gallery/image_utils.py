from pathlib import Path


def resolve_media_name(name, media_root):
    """Resolve an extensionless or media-prefixed database path to a real media file."""
    if not name:
        return name

    normalized = str(name).replace("\\", "/").lstrip("/")
    if normalized.startswith("media/"):
        normalized = normalized[6:]
    if "/the-modern-effect1/" in f"/{normalized}/":
        normalized = normalized.replace("/the-modern-effect1/", "/the-modern-effect/")

    root = Path(media_root)
    exact = root / normalized
    if exact.is_file():
        return normalized

    candidates = []
    if exact.suffix:
        candidates = list(exact.parent.glob(f"{exact.stem}*"))
    else:
        candidates = list(exact.parent.glob(f"{exact.name}.*"))

    if not candidates:
        candidates = [
            path for path in exact.parent.glob("*")
            if path.is_file() and "_thumb" not in path.stem
        ] if exact.parent.is_dir() else []

    candidates = [
        path for path in candidates
        if path.is_file() and "_thumb" not in path.stem
    ]
    if not candidates:
        return normalized

    preferred = exact.parent / f"{exact.name}{'' if exact.suffix else ''}"
    if preferred.suffix:
        candidates = [path for path in candidates if path.name.startswith(preferred.name)]

    candidates.sort(key=lambda path: (path.name != f"{exact.name}{path.suffix}", path.name))
    resolved = candidates[0]
    return resolved.relative_to(root).as_posix()
