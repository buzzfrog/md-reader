"""Discovery and confinement of reader files."""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Self

MARKDOWN_EXTENSIONS = {".md", ".markdown"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp", ".ico"}


def is_excluded_directory(name: str) -> bool:
    """Return whether a directory should be excluded from discovery."""
    return name.startswith(".") or name.casefold() == "node_modules"


@dataclass(frozen=True)
class Library:
    """A selected directory and its initial document."""

    root: Path
    initial: str

    @classmethod
    def open(cls, source: Path) -> Self:
        """Resolve a file or directory into a browsable library."""
        try:
            path = source.expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ValueError(f"Cannot access path: {source}") from exc
        if path.is_file():
            if path.suffix.lower() not in MARKDOWN_EXTENSIONS:
                raise ValueError("The selected file must be Markdown (.md or .markdown).")
            return cls(path.parent, path.name)
        if not path.is_dir():
            raise ValueError("The selected path is not a file or directory.")
        files = discover(path)
        if not files:
            raise ValueError("No Markdown files found in the selected directory.")
        initial = next((name for name in files if name.lower() == "readme.md"), files[0])
        return cls(path, initial)

    def resolve(self, name: str, extensions: set[str]) -> Path:
        """Resolve an allowed relative file without leaving the selected root."""
        relative = PurePosixPath(name)
        if not name or relative.is_absolute() or ".." in relative.parts or "\\" in name:
            raise ValueError("Invalid relative path.")
        if any(is_excluded_directory(part) for part in relative.parts[:-1]):
            raise ValueError("Invalid relative path.")
        try:
            path = self.root.joinpath(*relative.parts).resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ValueError("File not found.") from exc
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ValueError("File is outside the selected root or is not a file.")
        if path.suffix.lower() not in extensions:
            raise ValueError("Unsupported file type.")
        return path


def discover(root: Path) -> list[str]:
    """Return sorted, root-confined Markdown paths."""
    if is_excluded_directory(root.name):
        return []
    files = []
    for directory, dirnames, filenames in root.walk(follow_symlinks=False):
        dirnames[:] = [name for name in dirnames if not is_excluded_directory(name)]
        for filename in filenames:
            candidate = directory / filename
            if candidate.suffix.lower() not in MARKDOWN_EXTENSIONS:
                continue
            try:
                resolved = candidate.resolve(strict=True)
                if resolved.is_relative_to(root) and resolved.is_file():
                    files.append(candidate.relative_to(root).as_posix())
            except (OSError, RuntimeError):
                continue
    return sorted(files, key=lambda name: (name.casefold(), name))


def search_library(library: Library, query: str) -> dict[str, object]:
    """Search Markdown source lines within one selected root."""
    needle = query.strip().casefold()
    if not needle or len(query) > 500:
        raise ValueError("Search text must contain 1 to 500 characters.")
    results = []
    errors = []
    for path in discover(library.root):
        try:
            text = library.resolve(path, MARKDOWN_EXTENSIONS).read_text(encoding="utf-8")
        except (ValueError, OSError, UnicodeError):
            errors.append(path)
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if needle in line.casefold():
                results.append({"path": path, "line": number, "text": line.strip()})
    return {"results": results, "errors": errors}
