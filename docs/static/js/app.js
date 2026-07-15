(() => {
  "use strict";

  /** ---------- 전역 상태 ---------- */
  const state = {
    conceptMapping: null,   // data/concept_mapping.json 내용
    currentFilePath: null,  // 현재 코드 뷰어에 열린 파일의 상대 경로
    pinnedLine: null,       // 클릭으로 고정된 줄 번호 (없으면 null)
    diffLoaded: false,
    diffText: "",
    diffUi: null,
    staticFiles: null,      // GitHub Pages 등 정적 호스팅에서 사용하는 파일 내용 번들 캐시
  };

  const HLJS_LANG_MAP = { python: "python", json: "json", markdown: "markdown" };

  /** ---------- 유틸 ---------- */
  function el(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k === "html") node.innerHTML = v;
      else node.setAttribute(k, v);
    }
    for (const c of [].concat(children)) if (c) node.appendChild(c);
    return node;
  }

  function escapeHtml(str) {
    return str.replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  async function fetchJson(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`요청 실패 (${res.status}): ${url}`);
    return res.json();
  }

  /**
   * 데이터 접근 계층: server.py를 통해 로컬에서 실행 중이면 동적 API(api/...)를
   * 사용하고, GitHub Pages처럼 서버가 없는 정적 호스팅에서는 api/* 요청이
   * 404가 되므로 build_static.py가 미리 구워둔 data/static/*.json으로 자동
   * 전환합니다. 두 모드 모두 이 함수들만 거쳐가므로 나머지 코드는 실행 환경을
   * 신경 쓸 필요가 없습니다.
   */
  async function loadTreeData() {
    try {
      return await fetchJson("api/tree");
    } catch (err) {
      return fetchJson("data/static/tree.json");
    }
  }

  async function loadFileData(path) {
    try {
      return await fetchJson(`api/file?path=${encodeURIComponent(path)}`);
    } catch (err) {
      if (!state.staticFiles) {
        state.staticFiles = await fetchJson("data/static/files.json");
      }
      const entry = state.staticFiles[path];
      if (!entry) throw new Error(`파일을 찾을 수 없습니다: ${path}`);
      return { path, language: entry.language, content: entry.content };
    }
  }

  async function loadDiffData() {
    try {
      return await fetchJson("api/diff");
    } catch (err) {
      return fetchJson("data/static/diff.json");
    }
  }

  /** ---------- 탭 전환 ---------- */
  function setupTabs() {
    const buttons = document.querySelectorAll(".tab-btn");
    buttons.forEach((btn) => {
      btn.addEventListener("click", () => {
        buttons.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
        const target = document.getElementById(`view-${btn.dataset.tab}`);
        target.classList.add("active");

        if (btn.dataset.tab === "diff" && !state.diffLoaded) {
          loadDiff();
        }
      });
    });
  }

  /** ---------- 테마 토글 ---------- */
  function setupThemeToggle() {
    const btn = document.getElementById("theme-toggle");
    const hljsLink = document.getElementById("hljs-theme");
    btn.addEventListener("click", () => {
      const root = document.documentElement;
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      hljsLink.setAttribute("href", `static/vendor/hljs-github${next === "dark" ? "-dark" : ""}.min.css`);
      btn.textContent = next === "dark" ? "🌙" : "☀️";
    });
  }

  /** ---------- 파일 트리 ---------- */
  function renderTree(entries, container) {
    const ul = el("div", { class: "tree-children" });
    for (const entry of entries) {
      if (entry.type === "dir") {
        const row = el("div", { class: "tree-row dir" }, [
          el("span", { class: "icon", text: "▸" }),
          el("span", { class: "name", text: entry.name }),
        ]);
        const childWrap = renderTree(entry.children, container);
        childWrap.classList.add("collapsed");
        row.addEventListener("click", () => {
          childWrap.classList.toggle("collapsed");
          row.querySelector(".icon").textContent = childWrap.classList.contains("collapsed") ? "▸" : "▾";
        });
        const node = el("div", { class: "tree-node" }, [row, childWrap]);
        ul.appendChild(node);
      } else {
        const row = el("div", { class: "tree-row file", "data-path": entry.path }, [
          el("span", { class: "icon", text: "📄" }),
          el("span", { class: "name", text: entry.name }),
        ]);
        row.addEventListener("click", () => selectFile(entry.path, row));
        ul.appendChild(el("div", { class: "tree-node" }, [row]));
      }
    }
    return ul;
  }

  async function loadTree() {
    const container = document.getElementById("file-tree");
    try {
      const data = await loadTreeData();
      document.getElementById("project-root-label").textContent = data.root;
      container.innerHTML = "";
      container.appendChild(renderTree(data.entries, container));

      // 기본으로 src/main.py 를 열어줍니다 (있으면).
      const defaultRow = container.querySelector('.tree-row.file[data-path="src/main.py"]');
      if (defaultRow) {
        // 상위 폴더 펼치기
        let node = defaultRow.closest(".tree-node");
        let parent = node.parentElement;
        while (parent && parent.classList.contains("tree-children")) {
          parent.classList.remove("collapsed");
          const parentRow = parent.previousElementSibling;
          if (parentRow) {
            const icon = parentRow.querySelector(".icon");
            if (icon) icon.textContent = "▾";
          }
          const parentNode = parent.closest(".tree-node");
          parent = parentNode ? parentNode.parentElement : null;
        }
        defaultRow.click();
      }
    } catch (err) {
      container.innerHTML = `<div class="tree-loading">트리를 불러오지 못했습니다: ${escapeHtml(err.message)}</div>`;
    }
  }

  /** ---------- 코드 뷰어 ---------- */
  function highlightLine(code, language) {
    if (code === "") return "";
    const hljsLang = HLJS_LANG_MAP[language];
    if (!hljsLang || typeof hljs === "undefined") return escapeHtml(code);
    try {
      return hljs.highlight(code, { language: hljsLang, ignoreIllegals: true }).value;
    } catch (e) {
      return escapeHtml(code);
    }
  }

  function annotationsForFile(path) {
    if (!state.conceptMapping) return [];
    return state.conceptMapping.fileAnnotations[path] || [];
  }

  function matchAnnotations(annotations, lineNumber) {
    return annotations.filter((a) => lineNumber >= a.lineStart && lineNumber <= a.lineEnd);
  }

  async function selectFile(path, rowEl) {
    document.querySelectorAll(".tree-row.file.selected").forEach((r) => r.classList.remove("selected"));
    if (rowEl) rowEl.classList.add("selected");

    document.getElementById("code-empty").style.display = "none";
    document.getElementById("current-file-path").textContent = "불러오는 중...";

    try {
      const data = await loadFileData(path);
      state.currentFilePath = data.path;
      state.pinnedLine = null;
      renderConceptPlaceholder();

      document.getElementById("current-file-path").textContent = data.path;
      document.getElementById("current-file-lang").textContent = data.language;

      renderCode(data.content, data.language, data.path);
    } catch (err) {
      document.getElementById("current-file-path").textContent = `오류: ${err.message}`;
    }
  }

  function renderCode(content, language, path) {
    const tbody = document.getElementById("code-table-body");
    tbody.innerHTML = "";

    let lines = content.split("\n");
    // 파일 끝의 개행으로 생긴 마지막 빈 줄은 표시하지 않음
    if (lines.length > 1 && lines[lines.length - 1] === "") lines.pop();

    const annotations = annotationsForFile(path);
    const frag = document.createDocumentFragment();

    lines.forEach((lineText, idx) => {
      const lineNumber = idx + 1;
      const matches = matchAnnotations(annotations, lineNumber);
      const tr = el("tr", { class: "code-row" + (matches.length ? " has-concept" : ""), "data-line": String(lineNumber) });
      const tdNo = el("td", { class: "line-no", text: String(lineNumber) });
      const tdCode = el("td", { class: "line-code" });
      const codeEl = el("code", { html: highlightLine(lineText, language) || "&nbsp;" });
      tdCode.appendChild(codeEl);
      tr.appendChild(tdNo);
      tr.appendChild(tdCode);

      if (matches.length) {
        tr.addEventListener("mouseenter", () => {
          if (state.pinnedLine === null) showConceptPanel(lineNumber, matches, false);
        });
        tr.addEventListener("mouseleave", () => {
          if (state.pinnedLine === null) renderConceptPlaceholder();
        });
        tr.addEventListener("click", () => {
          if (state.pinnedLine === lineNumber) {
            state.pinnedLine = null;
            tr.classList.remove("pinned");
            renderConceptPlaceholder();
          } else {
            document.querySelectorAll("#code-table tr.pinned").forEach((r) => r.classList.remove("pinned"));
            state.pinnedLine = lineNumber;
            tr.classList.add("pinned");
            showConceptPanel(lineNumber, matches, true);
          }
        });
      }

      frag.appendChild(tr);
    });

    tbody.appendChild(frag);
    document.getElementById("code-scroll-container").scrollTop = 0;
  }

  function renderConceptPlaceholder() {
    const body = document.getElementById("concept-panel-body");
    body.className = "concept-placeholder";
    body.innerHTML = `점 표시(●)가 있는 줄에 마우스를 올리면 이 자리에 해당 줄과 연결된 프로그래밍 개념 설명이 나타납니다.<br/><br/>줄을 클릭하면 설명을 고정(pin)할 수 있고, 다시 클릭하면 해제됩니다.`;
  }

  function showConceptPanel(lineNumber, matches, pinned) {
    const body = document.getElementById("concept-panel-body");
    body.className = "";

    const cards = matches.map((m) => {
      const concept = state.conceptMapping.concepts[m.conceptId] || {};
      return `
        <div class="concept-card">
          <h3>${escapeHtml(concept.name || m.conceptId)}</h3>
          <div class="field-label">일반 개념 설명</div>
          <p>${escapeHtml(concept.generalExplanation || "")}</p>
          <div class="field-label">이 코드에서의 적용</div>
          <p>${escapeHtml(m.appliedExplanation || "")}</p>
          ${m.executionFlow ? `<div class="field-label">실행 흐름</div><p>${escapeHtml(m.executionFlow)}</p>` : ""}
          ${concept.sourceSlide ? `<div class="source-slide">출처: ${escapeHtml(concept.sourceSlide)}</div>` : ""}
        </div>`;
    }).join("");

    const lineLabel = `L${lineNumber}${pinned ? " · 고정됨 (다시 클릭하면 해제)" : ""}`;
    body.innerHTML = `<p class="concept-panel-line-label">${escapeHtml(lineLabel)}</p>${cards}`;
  }

  /** ---------- Diff 비교 ---------- */
  function setupDiffControls() {
    document.querySelectorAll('input[name="diffmode"]').forEach((radio) => {
      radio.addEventListener("change", () => renderDiff());
    });
  }

  async function loadDiff() {
    const summaryEl = document.getElementById("diff-summary");
    try {
      const data = await loadDiffData();
      state.diffText = data.diffText;
      state.diffLoaded = true;

      if (!data.diffText.trim()) {
        summaryEl.textContent = "변경된 파일이 없습니다.";
        document.getElementById("diff-container").innerHTML = "";
        return;
      }

      const added = data.files.filter((f) => f.status === "added").length;
      const modified = data.files.filter((f) => f.status === "modified").length;
      const deleted = data.files.filter((f) => f.status === "deleted").length;
      const totalAdd = data.files.reduce((s, f) => s + f.additions, 0);
      const totalDel = data.files.reduce((s, f) => s + f.deletions, 0);
      summaryEl.textContent =
        `총 ${data.files.length}개 파일 변경 ` +
        `(신규 ${added} · 수정 ${modified} · 삭제 ${deleted}, +${totalAdd} / -${totalDel})`;

      renderDiff();
    } catch (err) {
      summaryEl.textContent = `diff를 불러오지 못했습니다: ${err.message}`;
    }
  }

  function renderDiff() {
    if (!state.diffText) return;
    const mode = document.querySelector('input[name="diffmode"]:checked').value;
    const container = document.getElementById("diff-container");
    container.innerHTML = "";

    const ui = new Diff2HtmlUI(container, state.diffText, {
      drawFileList: true,
      matching: "lines",
      outputFormat: mode,
      highlight: true,
      renderNothingWhenEmpty: false,
      fileListToggle: false,
      fileContentToggle: true,
    });
    ui.draw();
    ui.highlightCode();
    state.diffUi = ui;
  }

  /** ---------- 초기화 ---------- */
  async function init() {
    setupTabs();
    setupThemeToggle();
    setupDiffControls();

    try {
      state.conceptMapping = await fetchJson("data/concept_mapping.json");
    } catch (err) {
      console.error("개념 매핑 데이터를 불러오지 못했습니다.", err);
      state.conceptMapping = { concepts: {}, fileAnnotations: {} };
    }

    await loadTree();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
