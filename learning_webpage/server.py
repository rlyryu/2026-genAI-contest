"""과제 코드 학습용 로컬 웹서버.

외부 패키지 없이 파이썬 표준 라이브러리(http.server)만으로 동작합니다.
- /                  : 학습 웹페이지 (static/index.html)
- /static/<path>     : 정적 리소스 (JS/CSS/vendor 라이브러리)
- /data/<path>       : 개념 매핑 JSON, before/after 스냅샷 원본 파일
- /api/tree          : PROJECT_ROOT 하위 디렉토리 트리 (JSON)
- /api/file?path=... : 코드 뷰어용 파일 내용 (JSON)
- /api/diff          : before/after 스냅샷을 비교한 통합 diff 텍스트 (JSON)
"""

import difflib
import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

WEBROOT = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(WEBROOT)
STATIC_DIR = os.path.join(WEBROOT, "static")
DATA_DIR = os.path.join(WEBROOT, "data")
SNAPSHOT_BEFORE = os.path.join(DATA_DIR, "snapshots", "before")
SNAPSHOT_AFTER = os.path.join(DATA_DIR, "snapshots", "after")

# 코드 뷰어 트리에서 제외할 디렉토리/파일 이름
EXCLUDED_NAMES = {".git", "__pycache__", "node_modules", "vendor", ".DS_Store", ".agents", ".claude", "docs"}

LANGUAGE_BY_EXT = {
    ".py": "python",
    ".json": "json",
    ".md": "markdown",
    ".txt": "plaintext",
    ".gitignore": "plaintext",
}


def detect_language(filename):
    _, ext = os.path.splitext(filename)
    return LANGUAGE_BY_EXT.get(ext, "plaintext")


def safe_join(base, relpath):
    """base 디렉토리 바깥으로 벗어나는 경로 접근(경로 순회 공격)을 차단합니다."""
    relpath = relpath.lstrip("/\\")
    target = os.path.abspath(os.path.join(base, relpath))
    base_abs = os.path.abspath(base)
    if target != base_abs and not target.startswith(base_abs + os.sep):
        return None
    return target


def build_tree(root):
    def walk(dir_path):
        entries = []
        try:
            names = sorted(os.listdir(dir_path))
        except OSError:
            return entries
        # 디렉토리 먼저, 그다음 파일 (둘 다 이름순)
        dirs = [n for n in names if os.path.isdir(os.path.join(dir_path, n)) and n not in EXCLUDED_NAMES]
        files = [n for n in names if os.path.isfile(os.path.join(dir_path, n)) and n not in EXCLUDED_NAMES]

        for name in dirs:
            full = os.path.join(dir_path, name)
            entries.append({
                "name": name,
                "type": "dir",
                "path": os.path.relpath(full, root).replace(os.sep, "/"),
                "children": walk(full),
            })
        for name in files:
            full = os.path.join(dir_path, name)
            entries.append({
                "name": name,
                "type": "file",
                "path": os.path.relpath(full, root).replace(os.sep, "/"),
            })
        return entries

    return walk(root)


def list_files_recursive(root):
    """root 하위 모든 파일의 상대경로(슬래시 통일) 집합을 반환합니다."""
    result = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_NAMES]
        for name in filenames:
            if name in EXCLUDED_NAMES:
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            result.add(rel)
    return result


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def build_full_diff():
    """snapshots/before 와 snapshots/after 를 비교해 하나의 통합 diff 텍스트를 만듭니다.

    diff2html이 파싱할 수 있는 git-diff 스타일 헤더를 직접 구성합니다.
    새로 추가된 파일은 '--- /dev/null' 로 표시되어 diff2html에서 신규 파일로 인식됩니다.
    """
    before_files = list_files_recursive(SNAPSHOT_BEFORE)
    after_files = list_files_recursive(SNAPSHOT_AFTER)
    all_paths = sorted(before_files | after_files)

    chunks = []
    summary = []

    for rel in all_paths:
        before_path = os.path.join(SNAPSHOT_BEFORE, rel)
        after_path = os.path.join(SNAPSHOT_AFTER, rel)
        before_exists = rel in before_files
        after_exists = rel in after_files

        before_text = read_text(before_path) if before_exists else ""
        after_text = read_text(after_path) if after_exists else ""
        if before_text is None or after_text is None:
            continue
        if before_text == after_text:
            continue

        before_lines = before_text.splitlines()
        after_lines = after_text.splitlines()

        from_label = "/dev/null" if not before_exists else f"a/{rel}"
        to_label = "/dev/null" if not after_exists else f"b/{rel}"

        status = "modified"
        if not before_exists:
            status = "added"
        elif not after_exists:
            status = "deleted"

        header = [f"diff --git a/{rel} b/{rel}"]
        if status == "added":
            header.append("new file mode 100644")
        elif status == "deleted":
            header.append("deleted file mode 100644")

        diff_lines = list(difflib.unified_diff(
            before_lines, after_lines,
            fromfile=from_label, tofile=to_label,
            lineterm="",
        ))
        if not diff_lines:
            continue

        chunks.append("\n".join(header) + "\n" + "\n".join(diff_lines) + "\n")

        additions = sum(1 for line in diff_lines if line.startswith("+") and not line.startswith("+++"))
        deletions = sum(1 for line in diff_lines if line.startswith("-") and not line.startswith("---"))
        summary.append({
            "path": rel,
            "status": status,
            "additions": additions,
            "deletions": deletions,
        })

    return "\n".join(chunks), summary


class Handler(BaseHTTPRequestHandler):
    server_version = "LearningWebpage/1.0"

    def log_message(self, fmt, *args):
        pass  # 콘솔 출력을 조용히 유지

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, status, message):
        self._send_json({"error": message}, status=status)

    def _send_file(self, path):
        if not os.path.isfile(path):
            self._send_error_json(404, f"파일을 찾을 수 없습니다: {path}")
            return
        ctype, _ = mimetypes.guess_type(path)
        ctype = ctype or "application/octet-stream"
        with open(path, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)

        if path == "/":
            self._send_file(os.path.join(STATIC_DIR, "index.html"))
            return

        if path.startswith("/static/"):
            target = safe_join(STATIC_DIR, path[len("/static/"):])
            if target is None:
                self._send_error_json(403, "허용되지 않은 경로입니다.")
                return
            self._send_file(target)
            return

        if path.startswith("/data/"):
            target = safe_join(DATA_DIR, path[len("/data/"):])
            if target is None:
                self._send_error_json(403, "허용되지 않은 경로입니다.")
                return
            self._send_file(target)
            return

        if path == "/api/tree":
            tree = build_tree(PROJECT_ROOT)
            self._send_json({
                "root": os.path.basename(PROJECT_ROOT),
                "entries": tree,
            })
            return

        if path == "/api/file":
            rel = (query.get("path") or [""])[0]
            target = safe_join(PROJECT_ROOT, rel)
            if target is None:
                self._send_error_json(403, "허용되지 않은 경로입니다.")
                return
            content = read_text(target)
            if content is None:
                self._send_error_json(404, f"파일을 읽을 수 없습니다: {rel}")
                return
            self._send_json({
                "path": rel.replace("\\", "/"),
                "language": detect_language(target),
                "content": content,
            })
            return

        if path == "/api/diff":
            diff_text, summary = build_full_diff()
            self._send_json({
                "diffText": diff_text,
                "files": summary,
            })
            return

        self._send_error_json(404, "찾을 수 없는 경로입니다.")


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"학습 웹페이지 서버 시작: http://127.0.0.1:{port}")
    print(f"프로젝트 루트: {PROJECT_ROOT}")
    print("Ctrl+C 를 눌러 종료할 수 있습니다.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
