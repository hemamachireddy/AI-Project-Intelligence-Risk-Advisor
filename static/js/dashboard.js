/* ============================================================
   dashboard.js — AI Project Intelligence & Risk Advisor
   Handles: navigation, upload, multi-agent analysis, evidence inspection
   ============================================================ */

'use strict';

const NOT_SPECIFIED_TEXT = 'Not specified in uploaded documents.';

// ---- Utility helpers ----

function formatBytes(bytes) {
  if (bytes < 1024)        return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.appendChild(document.createTextNode(String(str ?? '')));
  return div.innerHTML;
}

function badgeSlug(val) {
  return String(val || 'neutral').toLowerCase().replace(/[^a-z0-9]+/g, '-');
}

// ---- Section Navigation ----

function showSection(sectionId) {
  document.querySelectorAll('.content-section').forEach(section => {
    section.classList.remove('active');
    section.hidden = true;
  });

  const target = document.getElementById(sectionId);
  if (target) {
    target.classList.add('active');
    target.hidden = false;
  }

  document.querySelectorAll('.nav-link').forEach(link => {
    link.classList.toggle('active', link.dataset.section === sectionId);
  });
}

// ---- Evidence Modal ----

function openEvidenceModal(sourceDoc, evidenceText) {
  const modal = document.getElementById('evidence-modal');
  const sourceEl = document.getElementById('modal-source');
  const textEl = document.getElementById('modal-evidence-text');
  if (!modal || !sourceEl || !textEl) return;

  sourceEl.textContent = 'Source: ' + (sourceDoc || 'Unknown');
  textEl.textContent = evidenceText || NOT_SPECIFIED_TEXT;
  modal.hidden = false;
}

function initEvidenceModal() {
  const modal = document.getElementById('evidence-modal');
  const closeBtn = document.getElementById('modal-close-btn');
  if (!modal || !closeBtn) return;

  closeBtn.addEventListener('click', () => { modal.hidden = true; });
  modal.addEventListener('click', e => {
    if (e.target === modal) modal.hidden = true;
  });

  // Event delegation for all dynamically rendered "View Evidence" buttons
  document.addEventListener('click', e => {
    const btn = e.target.closest('.view-evidence-btn');
    if (!btn) return;
    openEvidenceModal(btn.dataset.source, btn.dataset.evidence);
  });
}

// ---- Dashboard Overview Metrics ----

async function loadStatus() {
  try {
    const response = await fetch('/api/status');
    if (!response.ok) throw new Error('Status endpoint returned ' + response.status);
    const data = await response.json();

    document.getElementById('doc-count').textContent    = data.total_documents ?? '—';
    document.getElementById('chunk-count').textContent  = data.total_chunks    ?? '—';
    document.getElementById('vector-count').textContent = data.total_vectors   ?? '—';

    const formats = Array.isArray(data.supported_formats) && data.supported_formats.length
      ? data.supported_formats.map(f => f.toUpperCase()).join(' · ')
      : '—';
    document.getElementById('formats-list').textContent = formats;

    renderDocumentTable(data.documents || []);
  } catch (err) {
    console.error('loadStatus error:', err);
    document.getElementById('doc-count').textContent    = 'err';
    document.getElementById('chunk-count').textContent  = 'err';
    document.getElementById('vector-count').textContent = 'err';
  }
}

function renderDocumentTable(documents) {
  const tbody = document.getElementById('doc-table-body');
  if (!tbody) return;

  if (!documents || documents.length === 0) {
    tbody.innerHTML = `
      <tr class="empty-row">
        <td colspan="4">No documents processed yet. Upload files to get started.</td>
      </tr>`;
    return;
  }

  tbody.innerHTML = documents.map(doc => {
    const status     = doc.status || 'pending';
    const badgeClass = `badge badge-${badgeSlug(status)}`;
    const filename   = escapeHtml(doc.filename || 'Unknown');
    const fileType   = escapeHtml((doc.file_type || '—').toUpperCase());
    const chunks     = doc.chunk_count ?? '—';

    return `<tr>
      <td title="${filename}">${filename}</td>
      <td>${fileType}</td>
      <td><span class="${badgeClass}">${escapeHtml(status)}</span></td>
      <td>${chunks}</td>
    </tr>`;
  }).join('');
}

// ---- File Upload ----

let selectedFiles = [];

function updateSelectedFilesUI() {
  const listEl    = document.getElementById('selected-files-list');
  const uploadBtn = document.getElementById('upload-btn');
  const clearBtn  = document.getElementById('clear-btn');

  if (!selectedFiles.length) {
    listEl.innerHTML   = '';
    uploadBtn.disabled = true;
    clearBtn.disabled  = true;
    return;
  }

  listEl.innerHTML = selectedFiles.map(file => `
    <div class="selected-file-item">
      <span class="selected-file-name">${escapeHtml(file.name)}</span>
      <span class="selected-file-size">${formatBytes(file.size)}</span>
    </div>
  `).join('');

  uploadBtn.disabled = false;
  clearBtn.disabled  = false;
}

async function uploadFiles(files) {
  const resultsEl = document.getElementById('upload-results');
  const uploadBtn = document.getElementById('upload-btn');

  uploadBtn.disabled    = true;
  uploadBtn.textContent = 'Uploading…';
  resultsEl.innerHTML   = '<div class="result-item pending"><span class="result-icon">⏳</span><span class="result-text">Processing files…</span></div>';

  const formData = new FormData();
  Array.from(files).forEach(file => formData.append('files', file));

  try {
    const response = await fetch('/api/upload', {
      method: 'POST',
      body: formData,
    });

    const data = await response.json();

    if (!response.ok) {
      renderUploadResults(null, data.error || 'Upload failed.');
    } else {
      renderUploadResults(data.results);
      await loadStatus();
    }
  } catch (err) {
    renderUploadResults(null, 'Network error: ' + err.message);
  } finally {
    uploadBtn.disabled    = false;
    uploadBtn.textContent = 'Upload Documents';
  }
}

function renderUploadResults(results, errorMsg) {
  const resultsEl = document.getElementById('upload-results');

  if (errorMsg) {
    resultsEl.innerHTML = `
      <div class="result-item error">
        <span class="result-icon">✗</span>
        <span class="result-text">${escapeHtml(errorMsg)}</span>
      </div>`;
    return;
  }

  if (!results || results.length === 0) {
    resultsEl.innerHTML = '';
    return;
  }

  resultsEl.innerHTML = results.map(r => {
    if (r.status === 'completed') {
      return `
        <div class="result-item success">
          <span class="result-icon">✓</span>
          <span class="result-text">
            <strong>${escapeHtml(r.filename)}</strong> — processed successfully
            <div class="result-detail">${r.chunk_count} chunks · ${r.vector_count} vectors indexed</div>
          </span>
        </div>`;
    } else {
      return `
        <div class="result-item error">
          <span class="result-icon">✗</span>
          <span class="result-text">
            <strong>${escapeHtml(r.filename)}</strong> — failed
            <div class="result-detail">${escapeHtml(r.error || 'Unknown error')}</div>
          </span>
        </div>`;
    }
  }).join('');
}

// ---- Multi-Agent Project Analysis ----

function setBanner(type, message) {
  const banner = document.getElementById('analysis-banner');
  if (!banner) return;
  if (!message) {
    banner.hidden = true;
    banner.textContent = '';
    banner.className = 'analysis-banner';
    return;
  }
  banner.className = `analysis-banner ${type}`;
  banner.textContent = message;
  banner.hidden = false;
}

function setAnalyzeButtonsBusy(busy) {
  const buttons = [
    document.getElementById('analyze-btn'),
    ...document.querySelectorAll('.analyze-trigger'),
  ].filter(Boolean);

  buttons.forEach(btn => {
    btn.disabled = busy;
    btn.textContent = busy ? 'Analyzing Project…' : 'Analyze Project';
  });
}

async function runAnalysis() {
  setAnalyzeButtonsBusy(true);
  setBanner('loading', 'Running Scope, Risk & Forecasting, and Blocker & Action Item agents over FAISS RAG chunks…');

  try {
    const response = await fetch('/api/analyze', { method: 'POST' });
    const data = await response.json();

    if (!response.ok || data.status === 'no_data') {
      setBanner('error', data.message || 'Upload and process at least one document before running analysis.');
      return;
    }

    renderAnalysisResults(data);
    setBanner('success', 'Analysis complete! All three agents have updated the dashboard sections.');
  } catch (err) {
    setBanner('error', 'Analysis request failed: ' + err.message);
  } finally {
    setAnalyzeButtonsBusy(false);
  }
}

async function loadCachedAnalysis() {
  try {
    const response = await fetch('/api/analysis');
    if (!response.ok) return;
    const data = await response.json();
    if (data && data.status === 'ok') {
      renderAnalysisResults(data);
    }
  } catch (err) {
    console.warn('No cached analysis loaded:', err);
  }
}

function renderAnalysisResults(data) {
  const scope = data.scope || {};
  const risks = data.risks || {};
  const blockers = data.blockers || {};

  // Update overview summary cards
  const summaryGrid = document.getElementById('analysis-summary-grid');
  if (summaryGrid) {
    summaryGrid.hidden = false;
    document.getElementById('summary-project-name').textContent =
      scope.project_name || NOT_SPECIFIED_TEXT;
    document.getElementById('summary-risk-count').textContent =
      (risks.identified_risks || []).length;
    document.getElementById('summary-forecast-status').textContent =
      (risks.delivery_forecast && risks.delivery_forecast.status) || 'Insufficient Evidence';
    document.getElementById('summary-blocker-action-count').textContent =
      `${(blockers.blockers || []).length} blockers · ${(blockers.action_items || []).length} actions`;
  }

  renderScopeSection(scope);
  renderRiskSection(risks);
  renderForecastSection(risks);
  renderBlockerSection(blockers);
  renderActionItemsSection(blockers);
}

function renderEvidenceButton(sourceDoc, evidence) {
  if (!evidence && !sourceDoc) return '';
  return `<button class="btn btn-outline btn-sm view-evidence-btn" type="button"
    data-source="${escapeHtml(sourceDoc || 'Unknown')}"
    data-evidence="${escapeHtml(evidence || '')}">Inspect Evidence</button>`;
}

function renderScopeListCard(title, items) {
  const body = (!items || items.length === 0)
    ? `<p class="muted-empty">${NOT_SPECIFIED_TEXT}</p>`
    : `<ul class="item-list">
        ${items.map(item => `
          <li>
            <div>${escapeHtml(item.text || '')}</div>
            <div class="item-meta">
              <span class="badge badge-${badgeSlug(item.information_type)}">${escapeHtml(item.information_type || 'explicit')}</span>
              <span class="badge badge-neutral">Source: ${escapeHtml(item.source_document || 'unknown')}</span>
              ${renderEvidenceButton(item.source_document, item.evidence)}
            </div>
          </li>
        `).join('')}
      </ul>`;

  return `
    <div class="panel-card">
      <div class="panel-card-header">
        <h2>${escapeHtml(title)}</h2>
        <span class="badge badge-info">${(items || []).length}</span>
      </div>
      ${body}
    </div>`;
}

function renderScopeSection(scope) {
  const container = document.getElementById('scope-content');
  if (!container) return;

  const sources = (scope.source_documents || []).map(s =>
    `<span class="badge badge-neutral">${escapeHtml(s)}</span>`
  ).join(' ') || `<span class="muted-empty">${NOT_SPECIFIED_TEXT}</span>`;

  container.innerHTML = `
    <div class="panel-card">
      <div class="panel-card-header">
        <h2>Project Identity &amp; Grounded Sources</h2>
      </div>
      <p><strong>Project Name:</strong> ${escapeHtml(scope.project_name || NOT_SPECIFIED_TEXT)}</p>
      <div class="item-meta" style="margin-top:0.75rem;">
        <span><strong>Source Documents:</strong></span> ${sources}
      </div>
    </div>
    <div class="cards-grid">
      ${renderScopeListCard('Objectives', scope.objectives)}
      ${renderScopeListCard('Goals', scope.goals)}
      ${renderScopeListCard('Project Scope', scope.scope)}
      ${renderScopeListCard('Expected Deliverables', scope.deliverables)}
      ${renderScopeListCard('Milestones', scope.milestones)}
      ${renderScopeListCard('Timelines', scope.timelines)}
      ${renderScopeListCard('Assigned Responsibilities', scope.responsibilities)}
      ${renderScopeListCard('Key Requirements', scope.requirements)}
    </div>
  `;
}

function renderRiskSection(risksData) {
  const container = document.getElementById('risk-content');
  if (!container) return;

  const risks = risksData.identified_risks || [];
  const gaps = risksData.dependency_gaps || [];
  const recs = risksData.recommendations || [];

  const riskRows = risks.length === 0
    ? `<tr class="empty-row"><td colspan="7">${NOT_SPECIFIED_TEXT}</td></tr>`
    : risks.map(r => `
        <tr>
          <td class="wrap-cell">
            <strong>${escapeHtml(r.risk_title)}</strong>
            <div style="margin-top:0.25rem; color:var(--text-muted); font-size:0.8rem;">${escapeHtml(r.description)}</div>
          </td>
          <td>
            <span class="badge badge-neutral">${escapeHtml(r.category)}</span>
            <div style="margin-top:0.3rem;">
              <span class="badge badge-${r.risk_origin === 'inferred_from_gap' ? 'inferred' : 'explicit'}">
                ${r.risk_origin === 'inferred_from_gap' ? 'Inferred from Gap' : 'Document Supported'}
              </span>
            </div>
          </td>
          <td><span class="badge badge-${badgeSlug(r.severity)}">${escapeHtml(r.severity)}</span></td>
          <td><span class="badge badge-${badgeSlug(r.likelihood)}">${escapeHtml(r.likelihood)}</span></td>
          <td class="wrap-cell">${escapeHtml(r.impact)}</td>
          <td class="wrap-cell">${escapeHtml(r.mitigation)}</td>
          <td>
            <div><span class="badge badge-neutral">${escapeHtml(r.source_document)}</span></div>
            <div style="margin-top:0.4rem;">${renderEvidenceButton(r.source_document, r.evidence)}</div>
          </td>
        </tr>
      `).join('');

  const gapHtml = gaps.length === 0
    ? `<p class="muted-empty">No explicit dependency gaps identified in uploaded documents.</p>`
    : `<ul class="item-list">
        ${gaps.map(g => `
          <li>
            <strong>${escapeHtml(g.gap)}</strong>
            <div style="margin-top:0.25rem;">${escapeHtml(g.description)}</div>
            <div class="item-meta">
              <span class="badge badge-${badgeSlug(g.severity)}">${escapeHtml(g.severity)}</span>
              <span class="badge badge-neutral">Source: ${escapeHtml(g.source_document)}</span>
              ${renderEvidenceButton(g.source_document, g.evidence)}
            </div>
          </li>
        `).join('')}
      </ul>`;

  const recHtml = recs.length === 0
    ? `<p class="muted-empty">${NOT_SPECIFIED_TEXT}</p>`
    : `<ul class="item-list">${recs.map(r => `<li>${escapeHtml(r)}</li>`).join('')}</ul>`;

  container.innerHTML = `
    <div class="table-card">
      <div class="table-header">
        <h2>Identified Project Risks (${risks.length})</h2>
      </div>
      <div class="table-scroll-wrapper">
        <table class="doc-table" aria-label="Identified risks">
          <thead>
            <tr>
              <th>Risk &amp; Description</th>
              <th>Category &amp; Basis</th>
              <th>Severity</th>
              <th>Likelihood</th>
              <th>Impact</th>
              <th>Mitigation</th>
              <th>Source &amp; Evidence</th>
            </tr>
          </thead>
          <tbody>${riskRows}</tbody>
        </table>
      </div>
    </div>

    <div class="cards-grid">
      <div class="panel-card">
        <div class="panel-card-header">
          <h2>Dependency Gaps</h2>
          <span class="badge badge-info">${gaps.length}</span>
        </div>
        ${gapHtml}
      </div>
      <div class="panel-card">
        <div class="panel-card-header">
          <h2>Actionable Recommendations</h2>
          <span class="badge badge-info">${recs.length}</span>
        </div>
        ${recHtml}
      </div>
    </div>
  `;
}

function renderForecastSection(risksData) {
  const container = document.getElementById('forecast-content');
  if (!container) return;

  const forecast = risksData.delivery_forecast || {};
  const status = forecast.status || 'Insufficient Evidence';
  const confidence = forecast.confidence || 'Insufficient Data';
  const prob = forecast.on_time_probability != null
    ? Math.round(forecast.on_time_probability * 100) + '%'
    : 'Not predicted';
  const challenges = forecast.challenges || [];

  container.innerHTML = `
    <div class="metrics-grid">
      <div class="metric-card">
        <div class="metric-label">Forecast Status</div>
        <div class="metric-value metric-text-sm">
          <span class="badge badge-${badgeSlug(status)}">${escapeHtml(status)}</span>
        </div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Confidence</div>
        <div class="metric-value metric-text-sm">${escapeHtml(confidence)}</div>
      </div>
      <div class="metric-card">
        <div class="metric-label">Signal-Based On-Time Estimate</div>
        <div class="metric-value metric-text-sm">${escapeHtml(prob)}</div>
      </div>
    </div>

    <div class="panel-card">
      <div class="panel-card-header">
        <h2>Forecast Explanation</h2>
      </div>
      <p>${escapeHtml(forecast.explanation || NOT_SPECIFIED_TEXT)}</p>
    </div>

    <div class="panel-card">
      <div class="panel-card-header">
        <h2>Key Delivery Challenges</h2>
        <span class="badge badge-info">${challenges.length}</span>
      </div>
      ${challenges.length === 0
        ? `<p class="muted-empty">${NOT_SPECIFIED_TEXT}</p>`
        : `<ul class="item-list">${challenges.map(c => `<li>${escapeHtml(c)}</li>`).join('')}</ul>`}
    </div>
  `;
}

function renderBlockerSection(blockersData) {
  const container = document.getElementById('blocker-content');
  if (!container) return;

  const blockers = blockersData.blockers || [];
  const issues = blockersData.unresolved_issues || [];
  const pending = blockersData.pending_decisions || [];
  const confirmed = blockersData.confirmed_decisions || [];

  const renderItemCards = (items, emptyMsg, badgeField, badgeFallback) => {
    if (!items || items.length === 0) return `<p class="muted-empty">${emptyMsg}</p>`;
    return `<ul class="item-list">
      ${items.map(item => `
        <li>
          <div>${escapeHtml(item.description || '')}</div>
          <div class="item-meta">
            <span class="badge badge-${badgeSlug(item[badgeField] || badgeFallback)}">${escapeHtml(item[badgeField] || badgeFallback)}</span>
            <span class="badge badge-neutral">Owner: ${escapeHtml(item.owner || 'Not assigned')}</span>
            <span class="badge badge-neutral">Source: ${escapeHtml(item.source_document || 'unknown')}</span>
            ${renderEvidenceButton(item.source_document, item.evidence)}
          </div>
        </li>
      `).join('')}
    </ul>`;
  };

  container.innerHTML = `
    <div class="cards-grid">
      <div class="panel-card">
        <div class="panel-card-header">
          <h2>Project Blockers</h2>
          <span class="badge badge-blocked">${blockers.length}</span>
        </div>
        ${renderItemCards(blockers, 'No blockers identified in uploaded documents.', 'severity', 'Medium')}
      </div>

      <div class="panel-card">
        <div class="panel-card-header">
          <h2>Unresolved Issues</h2>
          <span class="badge badge-pending">${issues.length}</span>
        </div>
        ${renderItemCards(issues, 'No unresolved issues identified in uploaded documents.', 'status', 'Unresolved')}
      </div>

      <div class="panel-card">
        <div class="panel-card-header">
          <h2>Pending Decisions</h2>
          <span class="badge badge-pending">${pending.length}</span>
        </div>
        ${renderItemCards(pending, 'No pending decisions identified in uploaded documents.', 'decision_status', 'pending')}
      </div>

      <div class="panel-card">
        <div class="panel-card-header">
          <h2>Confirmed Decisions</h2>
          <span class="badge badge-confirmed">${confirmed.length}</span>
        </div>
        ${renderItemCards(confirmed, 'No confirmed decisions extracted from uploaded documents.', 'decision_status', 'confirmed')}
      </div>
    </div>
  `;
}

function renderActionItemsSection(blockersData) {
  const container = document.getElementById('action-items-content');
  if (!container) return;

  const actions = blockersData.action_items || [];
  const nextActions = blockersData.recommended_next_actions || [];

  const rows = actions.length === 0
    ? `<tr class="empty-row"><td colspan="6">${NOT_SPECIFIED_TEXT}</td></tr>`
    : actions.map(a => `
        <tr>
          <td class="wrap-cell">${escapeHtml(a.description)}</td>
          <td>${escapeHtml(a.assigned_to || 'Not assigned')}</td>
          <td>${escapeHtml(a.deadline || 'Not specified')}</td>
          <td><span class="badge badge-${badgeSlug(a.priority)}">${escapeHtml(a.priority || 'Medium')}</span></td>
          <td><span class="badge badge-${badgeSlug(a.status)}">${escapeHtml(a.status || 'Open')}</span></td>
          <td>
            <div><span class="badge badge-neutral">${escapeHtml(a.source_document || 'unknown')}</span></div>
            <div style="margin-top:0.4rem;">${renderEvidenceButton(a.source_document, a.evidence)}</div>
          </td>
        </tr>
      `).join('');

  const nextHtml = nextActions.length === 0
    ? `<p class="muted-empty">${NOT_SPECIFIED_TEXT}</p>`
    : `<ul class="item-list">${nextActions.map(n => `<li>${escapeHtml(n)}</li>`).join('')}</ul>`;

  container.innerHTML = `
    <div class="table-card">
      <div class="table-header">
        <h2>Extracted Action Items (${actions.length})</h2>
      </div>
      <div class="table-scroll-wrapper">
        <table class="doc-table" aria-label="Action items">
          <thead>
            <tr>
              <th>Description</th>
              <th>Assigned To</th>
              <th>Deadline</th>
              <th>Priority</th>
              <th>Status</th>
              <th>Source &amp; Evidence</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>

    <div class="panel-card">
      <div class="panel-card-header">
        <h2>Recommended Next Actions</h2>
        <span class="badge badge-info">${nextActions.length}</span>
      </div>
      ${nextHtml}
    </div>
  `;
}

// ---- Drag and Drop ----

function initDragDrop() {
  const zone      = document.getElementById('upload-zone');
  const fileInput = document.getElementById('file-input');
  if (!zone || !fileInput) return;

  zone.addEventListener('dragover', e => {
    e.preventDefault();
    zone.classList.add('drag-over');
  });

  zone.addEventListener('dragleave', e => {
    if (!zone.contains(e.relatedTarget)) {
      zone.classList.remove('drag-over');
    }
  });

  zone.addEventListener('drop', e => {
    e.preventDefault();
    zone.classList.remove('drag-over');
    const files = Array.from(e.dataTransfer.files);
    if (files.length) {
      selectedFiles = files;
      updateSelectedFilesUI();
    }
  });

  fileInput.addEventListener('change', () => {
    selectedFiles = Array.from(fileInput.files);
    updateSelectedFilesUI();
  });
}

// ---- Button Handlers ----

function initHandlers() {
  const uploadBtn = document.getElementById('upload-btn');
  const clearBtn  = document.getElementById('clear-btn');
  const analyzeBtn = document.getElementById('analyze-btn');
  const gotoUploadBtn = document.getElementById('goto-upload-btn');

  uploadBtn?.addEventListener('click', () => {
    if (selectedFiles.length) uploadFiles(selectedFiles);
  });

  clearBtn?.addEventListener('click', () => {
    selectedFiles = [];
    const fileInput = document.getElementById('file-input');
    if (fileInput) fileInput.value = '';
    updateSelectedFilesUI();
    document.getElementById('upload-results').innerHTML = '';
  });

  analyzeBtn?.addEventListener('click', runAnalysis);
  document.querySelectorAll('.analyze-trigger').forEach(btn => {
    btn.addEventListener('click', runAnalysis);
  });

  gotoUploadBtn?.addEventListener('click', () => {
    showSection('document-upload');
  });
}

// ---- Mobile Hamburger ----

function initHamburger() {
  const btn     = document.getElementById('hamburger-btn');
  const sidebar = document.getElementById('sidebar');
  if (!btn || !sidebar) return;

  btn.addEventListener('click', () => {
    sidebar.classList.toggle('open');
  });

  document.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', () => {
      if (window.innerWidth <= 768) {
        sidebar.classList.remove('open');
      }
    });
  });
}

// ---- Navigation ----

function initNavigation() {
  document.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', e => {
      e.preventDefault();
      const sectionId = link.dataset.section;
      if (sectionId) showSection(sectionId);
    });
  });
}

// ---- Init ----

document.addEventListener('DOMContentLoaded', () => {
  initNavigation();
  initDragDrop();
  initHandlers();
  initHamburger();
  initEvidenceModal();
  showSection('dashboard-overview');
  loadStatus();
  loadCachedAnalysis();
});
