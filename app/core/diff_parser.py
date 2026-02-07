"""Parse unified diff format into FileChange objects."""

import re

from app.models.review_context import FileChange

_DIFF_HEADER_RE = re.compile(r"^diff --git a/(.*?) b/(.*?)$")
_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
_NEW_FILE_RE = re.compile(r"^new file mode")
_DELETED_FILE_RE = re.compile(r"^deleted file mode")


def _detect_language(file_path: str) -> str:
    ext_map = {
        ".cpp": "cpp",
        ".cc": "cpp",
        ".cxx": "cpp",
        ".c": "c",
        ".h": "cpp",
        ".hpp": "cpp",
        ".hxx": "cpp",
        ".py": "python",
        ".java": "java",
        ".rs": "rust",
        ".go": "go",
    }
    for ext, lang in ext_map.items():
        if file_path.endswith(ext):
            return lang
    return "text"


class DiffParser:
    """Parse unified diff text into a list of FileChange objects."""

    @staticmethod
    def parse(diff_text: str) -> list[FileChange]:
        if not diff_text.strip():
            return []

        files: list[FileChange] = []
        current_file: FileChange | None = None
        current_diff_lines: list[str] = []
        current_new_line = 0

        for line in diff_text.splitlines():
            header_match = _DIFF_HEADER_RE.match(line)
            if header_match:
                # Flush previous file
                if current_file is not None:
                    current_file.diff_text = "\n".join(current_diff_lines)
                    files.append(current_file)

                old_path = header_match.group(1)
                new_path = header_match.group(2)
                current_file = FileChange(
                    file_path=new_path,
                    old_path=old_path if old_path != new_path else None,
                    language=_detect_language(new_path),
                )
                current_diff_lines = [line]
                current_new_line = 0
                continue

            if current_file is None:
                continue

            current_diff_lines.append(line)

            if _NEW_FILE_RE.match(line):
                current_file.is_new = True
                continue
            if _DELETED_FILE_RE.match(line):
                current_file.is_deleted = True
                continue

            hunk_match = _HUNK_RE.match(line)
            if hunk_match:
                current_new_line = int(hunk_match.group(1))
                continue

            if current_new_line == 0:
                continue

            if line.startswith("+") and not line.startswith("+++"):
                current_file.changed_lines.append(current_new_line)
                current_new_line += 1
            elif line.startswith("-") and not line.startswith("---"):
                pass  # deleted lines don't advance new line counter
            else:
                current_new_line += 1

        # Flush last file
        if current_file is not None:
            current_file.diff_text = "\n".join(current_diff_lines)
            files.append(current_file)

        return files
