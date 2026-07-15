"""GitHub Pages 등 정적 호스팅을 위한 빌드 스크립트.

server.py가 요청마다 동적으로 만들어주는 API 응답(/api/tree, /api/file,
/api/diff)과 동일한 내용을 JSON 파일로 미리 구워 PROJECT_ROOT/docs 에
저장합니다. static/js/app.js는 실행 시점에 동적 API를 먼저 시도하고,
(GitHub Pages처럼 API가 없어) 실패하면 이 정적 JSON으로 자동 전환합니다.

사용법:
    python learning_webpage/build_static.py

server.py를 수정할 필요는 없습니다 - 이 스크립트는 server.py의 트리 구성,
파일 읽기, diff 계산 로직을 그대로 재사용해 두 모드의 데이터가 항상
일치하도록 합니다.
"""

import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import server as srv  # noqa: E402  (경로 설정 이후 import)

DOCS_DIR = os.path.join(srv.PROJECT_ROOT, "docs")


def dump_json(path, payload):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)


def build():
    # docs 디렉토리 자체는 에디터의 파일 워처 등이 핸들을 잡고 있어 삭제가
    # 실패할 수 있으므로, 통째로 지우는 대신 하위 산출물만 새로 덮어씁니다.
    os.makedirs(DOCS_DIR, exist_ok=True)

    # 1. 정적 자산(css/js/vendor/index.html) 통째로 복사
    static_dest = os.path.join(DOCS_DIR, "static")
    if os.path.exists(static_dest):
        shutil.rmtree(static_dest, ignore_errors=True)
    shutil.copytree(srv.STATIC_DIR, static_dest, dirs_exist_ok=True)
    shutil.copy(os.path.join(srv.STATIC_DIR, "index.html"), os.path.join(DOCS_DIR, "index.html"))
    dup_index = os.path.join(DOCS_DIR, "static", "index.html")
    if os.path.exists(dup_index):
        os.remove(dup_index)  # docs/index.html과 중복되므로 제거

    # 2. 개념 매핑 데이터 복사
    docs_data_dir = os.path.join(DOCS_DIR, "data")
    os.makedirs(docs_data_dir, exist_ok=True)
    shutil.copy(
        os.path.join(srv.DATA_DIR, "concept_mapping.json"),
        os.path.join(docs_data_dir, "concept_mapping.json"),
    )

    # 3. /api/tree 와 동일한 트리 데이터
    tree_payload = {
        "root": os.path.basename(srv.PROJECT_ROOT),
        "entries": srv.build_tree(srv.PROJECT_ROOT),
    }

    # 4. /api/file 을 대체할, 모든 파일 내용을 담은 번들 (경로 -> {language, content})
    files_payload = {}
    for rel in sorted(srv.list_files_recursive(srv.PROJECT_ROOT)):
        full = os.path.join(srv.PROJECT_ROOT, rel)
        content = srv.read_text(full)
        if content is None:
            continue  # 바이너리 파일 등 텍스트로 읽을 수 없는 파일은 제외
        files_payload[rel] = {"language": srv.detect_language(full), "content": content}

    # 5. /api/diff 와 동일한 통합 diff 데이터
    diff_text, diff_summary = srv.build_full_diff()
    diff_payload = {"diffText": diff_text, "files": diff_summary}

    static_data_dir = os.path.join(docs_data_dir, "static")
    os.makedirs(static_data_dir, exist_ok=True)
    dump_json(os.path.join(static_data_dir, "tree.json"), tree_payload)
    dump_json(os.path.join(static_data_dir, "files.json"), files_payload)
    dump_json(os.path.join(static_data_dir, "diff.json"), diff_payload)

    # GitHub Pages가 _로 시작하는 폴더를 Jekyll이 무시하지 않도록
    open(os.path.join(DOCS_DIR, ".nojekyll"), "w").close()

    print(f"정적 사이트 생성 완료: {DOCS_DIR}")
    print(f"  - 파일 {len(files_payload)}개 번들링")
    print(f"  - diff 변경 파일 {len(diff_summary)}개")
    print("GitHub 저장소에 docs/ 를 커밋한 뒤, Settings > Pages 에서")
    print("Source: Deploy from a branch, Branch: main /docs 로 설정하면 배포됩니다.")


if __name__ == "__main__":
    build()
