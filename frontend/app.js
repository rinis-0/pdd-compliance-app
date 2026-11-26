// Фронтенд — чистый JS без сборки.

const API_BASE = "/api";

document.getElementById("tabs").addEventListener("click", (e) => {
  const btn = e.target.closest(".tab");
  if (!btn) return;
  document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
  document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
  btn.classList.add("active");
  document.getElementById(`panel-${btn.dataset.tab}`).classList.add("active");

  if (btn.dataset.tab === "requirements") loadRequirements();
  if (btn.dataset.tab === "history") loadHistory();
});

async function loadSampleDocuments() {
  const container = document.getElementById("sample-doc-list");
  try {
    const res = await fetch(`${API_BASE}/sample-documents`);
    const docs = await res.json();
    container.innerHTML = "";
    docs.forEach((doc) => {
      const btn = document.createElement("button");
      btn.className = "sample-doc-btn";
      btn.textContent = doc.title;
      btn.addEventListener("click", () => evaluateSampleDocument(doc.name));
      container.appendChild(btn);
    });
  } catch (err) {
    container.innerHTML = `<p class="error-text">Не удалось загрузить список: ${err}</p>`;
  }
}

async function evaluateSampleDocument(name) {
  await runEvaluation(() =>
    fetch(`${API_BASE}/evaluate/sample/${encodeURIComponent(name)}`, { method: "POST" })
  );
}

const fileInput = document.getElementById("file-input");
const dropzone = document.getElementById("dropzone");
const dropzoneLabel = document.getElementById("dropzone-label");
const uploadBtn = document.getElementById("upload-evaluate-btn");
let selectedFile = null;

fileInput.addEventListener("change", () => {
  if (fileInput.files.length > 0) setSelectedFile(fileInput.files[0]);
});

["dragenter", "dragover"].forEach((evt) =>
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropzone.classList.add("drag-over");
  })
);
["dragleave", "drop"].forEach((evt) =>
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropzone.classList.remove("drag-over");
  })
);
dropzone.addEventListener("drop", (e) => {
  const file = e.dataTransfer.files[0];
  if (file) setSelectedFile(file);
});

function setSelectedFile(file) {
  selectedFile = file;
  dropzoneLabel.textContent = file.name;
  uploadBtn.disabled = false;
}

uploadBtn.addEventListener("click", async () => {
  if (!selectedFile) return;
  const formData = new FormData();
  formData.append("file", selectedFile);
  await runEvaluation(() =>
    fetch(`${API_BASE}/evaluate`, { method: "POST", body: formData })
  );
});

async function runEvaluation(fetchFn) {
  const loadingCard = document.getElementById("loading-card");
  const errorCard = document.getElementById("error-card");
  const errorText = document.getElementById("error-text");
  const reportContainer = document.getElementById("report-container");

  errorCard.hidden = true;
  reportContainer.innerHTML = "";
  loadingCard.hidden = false;

  try {
    const res = await fetchFn();
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.detail || `Ошибка ${res.status}`);
    }
    const report = await res.json();
    renderReport(report, reportContainer);
  } catch (err) {
    errorText.textContent = err.message;
    errorCard.hidden = false;
  } finally {
    loadingCard.hidden = true;
  }
}

function renderReport(report, container) {
  const template = document.getElementById("report-template");
  const node = template.content.cloneNode(true);

  node.querySelector(".report-doc-name").textContent = report.document_name;
  node.querySelector(".report-meta").textContent =
    `${report.chunk_count} фрагментов документа · ` +
    `${report.summary.covered_requirements} требований затронуто · ` +
    new Date(report.created_at).toLocaleString("ru-RU");

  node.querySelectorAll(".summary-count").forEach((el) => {
    const key = el.dataset.key;
    el.textContent = report.summary[key] ?? 0;
  });

  const itemsContainer = node.querySelector(".report-items");
  const itemTemplate = document.getElementById("report-item-template");

  const order = { non_compliant: 0, insufficient_data: 1, parse_error: 1, compliant: 2 };
  const sortedItems = [...report.items].sort(
    (a, b) => (order[a.verdict] ?? 3) - (order[b.verdict] ?? 3)
  );

  sortedItems.forEach((item) => {
    const itemNode = itemTemplate.content.cloneNode(true);

    const badge = itemNode.querySelector(".verdict-badge");
    badge.textContent = verdictLabel(item.verdict);
    badge.classList.add(item.verdict || "parse_error");

    itemNode.querySelector(".requirement-source").textContent = item.requirement_source;

    if (!item.quote_verified) {
      itemNode.querySelector(".quote-flag").hidden = false;
    }

    itemNode.querySelector(".requirement-quote").textContent =
      item.requirement_quote ? `«${item.requirement_quote}»` : "(цитата не выдана)";
    itemNode.querySelector(".explanation").textContent = item.explanation || "";
    itemNode.querySelector(".document-chunk").textContent = item.document_chunk;

    itemsContainer.appendChild(itemNode);
  });

  container.innerHTML = "";
  container.appendChild(node);
}

function verdictLabel(verdict) {
  return (
    {
      compliant: "Соответствует",
      non_compliant: "Не соответствует",
      insufficient_data: "Недостаточно данных",
      parse_error: "Ошибка разбора ответа",
    }[verdict] || verdict
  );
}

async function loadRequirements() {
  const container = document.getElementById("requirements-list");
  container.innerHTML = `<p class="muted">Загрузка…</p>`;
  try {
    const res = await fetch(`${API_BASE}/requirements`);
    const reqs = await res.json();
    container.innerHTML = "";
    reqs.forEach((r) => {
      const row = document.createElement("div");
      row.className = "requirement-row";
      row.innerHTML = `
        <div class="req-source">${escapeHtml(r.source)}</div>
        <p class="req-text">${escapeHtml(r.text)}</p>
        <div class="req-meta">${escapeHtml(r.applicability)}</div>
      `;
      container.appendChild(row);
    });
  } catch (err) {
    container.innerHTML = `<p class="error-text">${err}</p>`;
  }
}

async function loadHistory() {
  const container = document.getElementById("history-list");
  const reportContainer = document.getElementById("history-report-container");
  reportContainer.innerHTML = "";
  container.innerHTML = `<p class="muted">Загрузка…</p>`;
  try {
    const res = await fetch(`${API_BASE}/reports`);
    const reports = await res.json();
    container.innerHTML = "";
    if (reports.length === 0) {
      container.innerHTML = `<p class="muted">Отчётов пока нет — запустите оценку на первой вкладке.</p>`;
      return;
    }
    reports.forEach((r) => {
      const row = document.createElement("div");
      row.className = "history-row";
      row.innerHTML = `
        <div>
          <div class="hist-name">${escapeHtml(r.document_name)}</div>
          <div class="hist-date">${new Date(r.created_at).toLocaleString("ru-RU")}</div>
        </div>
        <div class="hist-date">
          ✅ ${r.summary.compliant} · ❌ ${r.summary.non_compliant} · ❓ ${r.summary.insufficient_data}
        </div>
      `;
      row.addEventListener("click", () => openHistoryReport(r.report_id));
      container.appendChild(row);
    });
  } catch (err) {
    container.innerHTML = `<p class="error-text">${err}</p>`;
  }
}

async function openHistoryReport(reportId) {
  const reportContainer = document.getElementById("history-report-container");
  reportContainer.innerHTML = `<p class="muted">Загрузка отчёта…</p>`;
  try {
    const res = await fetch(`${API_BASE}/reports/${encodeURIComponent(reportId)}`);
    const report = await res.json();
    renderReport(report, reportContainer);
  } catch (err) {
    reportContainer.innerHTML = `<p class="error-text">${err}</p>`;
  }
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

loadSampleDocuments();
