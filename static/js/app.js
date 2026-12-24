/**
 * DignityMatch Karachi — Interactive Frontend Behavior
 * Web Speech API (ur-PK / en-PK), WhatsApp forward paste, live search,
 * live intake preview, and governance queue API controls.
 */
(function () {
  'use strict';

  function esc(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function confidenceBadge(band) {
    if (band === 'High') {
      return `<span class="inline-flex items-center gap-gutter-xs bg-verified-container text-on-verified-container px-gutter-sm py-gutter-xs rounded-full border border-verified font-label text-label-sm">
        <span class="material-symbols-outlined text-body-sm" aria-hidden="true">verified</span><span>High Match</span></span>`;
    }
    if (band === 'Medium') {
      return `<span class="inline-flex items-center gap-gutter-xs bg-warning-container text-on-warning-container px-gutter-sm py-gutter-xs rounded-full border border-warning font-label text-label-sm">Medium Match</span>`;
    }
    return `<span class="inline-flex items-center gap-gutter-xs bg-surface-subtle text-on-surface-variant px-gutter-sm py-gutter-xs rounded-full border border-outline-variant font-label text-label-sm">Low Match</span>`;
  }

  function buildCandidateCard(c) {
    const svg = window.DignityRig
      ? window.DignityRig.buildSilhouetteSVG(c, { compact: true, interactive: false, className: 'w-16 h-24 shrink-0' })
      : '';
    const matched = (c.matched_traits || [])
      .map((t) => `<span class="font-label text-label-sm bg-verified-container text-on-verified-container px-gutter-sm py-gutter-xs rounded">Matched: ${esc(t)}</span>`)
      .join('');
    const unconfirmed = (c.unconfirmed_traits || [])
      .map((t) => `<span class="font-label text-label-sm bg-warning-container text-on-warning-container px-gutter-sm py-gutter-xs rounded">Unconfirmed: ${esc(t)}</span>`)
      .join('');

    return `
      <article class="candidate-card bg-surface border border-outline-variant rounded-md p-gutter-lg flex flex-col justify-between gap-gutter-md hover:border-accent transition-colors duration-state-change">
        <div class="flex flex-col gap-gutter-md">
          <header class="flex items-center justify-between gap-gutter-sm">
            <span class="font-mono text-mono-md text-primary bg-surface-subtle px-gutter-sm py-gutter-xs rounded border border-outline-variant">${esc(c.case_id)}</span>
            ${confidenceBadge(c.confidence_band)}
          </header>
          <div class="bg-canvas border border-outline-variant rounded p-gutter-md flex items-center gap-gutter-md">
            ${svg}
            <div class="flex flex-col gap-gutter-sm">
              <div>
                <span class="font-label text-label-sm text-outline block">Area Found</span>
                <span class="font-title text-title-md text-primary">${esc(c.area_detail || c.karachi_zone)}</span>
              </div>
              <div class="flex items-center gap-gutter-xs">
                <span class="font-label text-label-sm text-outline">Clothing:</span>
                <span class="w-4 h-4 rounded-full border border-outline" style="background-color:${esc(c.top_color_hex || '#1E3A5F')}" title="${esc(c.top_color_name || '')} ${esc(c.top_garment || '')}"></span>
                <span class="w-4 h-4 rounded-full border border-outline" style="background-color:${esc(c.bottom_color_hex || '#334155')}" title="${esc(c.bottom_color_name || '')} ${esc(c.bottom_garment || '')}"></span>
              </div>
            </div>
          </div>
          <div class="flex flex-col gap-gutter-xs">
            <div class="flex flex-wrap items-center gap-gutter-xs">${matched}</div>
            <div class="flex flex-wrap items-center gap-gutter-xs">${unconfirmed}</div>
          </div>
        </div>
        <footer class="pt-gutter-sm border-t border-outline-variant flex items-center justify-between gap-gutter-sm">
          <span class="inline-flex items-center gap-gutter-xs bg-primary-container text-on-primary-container px-gutter-sm py-gutter-xs rounded font-label text-label-sm">${esc(c.facility_short || c.facility_name)}</span>
          <a href="/case/${encodeURIComponent(c.case_id)}" class="font-label text-label-md text-accent-dark hover:text-primary transition-colors duration-state-change">View Dossier →</a>
        </footer>
      </article>`;
  }

  // ---- Page: Public Family Search Portal (/) ----
  function initSearchPage() {
    const searchInput = document.getElementById('bilingual-search');
    const searchBtn = document.getElementById('search-submit-btn');
    const grid = document.getElementById('candidate-grid');
    if (!searchInput || !grid) return;

    const countEl = document.getElementById('results-count');
    const whatsappToggle = document.getElementById('whatsapp-toggle');
    const whatsappBox = document.getElementById('whatsapp-paste-box');
    const whatsappText = document.getElementById('whatsapp-textarea');
    const voiceBtn = document.getElementById('voice-btn');

    // Hydrate initial server-rendered silhouette slots
    document.querySelectorAll('[data-svg-case]').forEach((el) => {
      try {
        const data = JSON.parse(el.dataset.svgCase);
        window.DignityRig && window.DignityRig.renderInto(el, data, { compact: true, className: 'w-16 h-24 shrink-0' });
      } catch (_e) {}
    });

    async function runSearch(query) {
      const q = (query || '').trim();
      if (searchBtn) {
        searchBtn.disabled = true;
        searchBtn.classList.add('opacity-75');
      }
      try {
        const resp = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
        const data = await resp.json();
        const items = data.results || [];
        grid.innerHTML = items.length
          ? items.map(buildCandidateCard).join('')
          : `<div class="col-span-full bg-surface border border-outline-variant rounded-md p-gutter-xl text-center text-on-surface-variant">No matching non-graphic profiles found. Try clearing filters or describing clothing colors.</div>`;
        if (countEl) {
          countEl.textContent = q
            ? `Showing ${items.length} ranked candidate profiles for "${q}"`
            : `Showing ${items.length} of ${data.total_registry || items.length} active Karachi intake records`;
        }
      } catch (_err) {
        // Keep current DOM intact on transient error
      } finally {
        if (searchBtn) {
          searchBtn.disabled = false;
          searchBtn.classList.remove('opacity-75');
        }
      }
    }

    if (searchBtn) {
      searchBtn.addEventListener('click', () => runSearch(searchInput.value));
    }
    searchInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        runSearch(searchInput.value);
      }
    });

    document.querySelectorAll('.example-pill').forEach((pill) => {
      pill.addEventListener('click', () => {
        searchInput.value = pill.dataset.query || '';
        runSearch(searchInput.value);
      });
    });

    if (whatsappToggle && whatsappBox) {
      whatsappToggle.addEventListener('click', () => {
        const expanded = whatsappToggle.getAttribute('aria-pressed') === 'true';
        whatsappToggle.setAttribute('aria-pressed', String(!expanded));
        whatsappBox.hidden = expanded;
        if (!expanded && whatsappText) whatsappText.focus();
      });
    }

    const whatsappApply = document.getElementById('whatsapp-apply-btn');
    if (whatsappApply && whatsappText) {
      whatsappApply.addEventListener('click', () => {
        const raw = whatsappText.value.trim();
        if (raw) {
          searchInput.value = raw.slice(0, 240);
          runSearch(searchInput.value);
        }
      });
    }

    // Web Speech API (ur-PK -> en-PK)
    if (voiceBtn) {
      voiceBtn.addEventListener('click', () => {
        const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRec) {
          searchInput.value = 'Saddar Empress Market navy shalwar kameez';
          runSearch(searchInput.value);
          return;
        }
        const rec = new SpeechRec();
        rec.lang = /[\u0600-\u06FF]/.test(searchInput.value) ? 'ur-PK' : 'en-PK';
        rec.interimResults = false;
        rec.maxAlternatives = 1;
        voiceBtn.classList.add('ring-2', 'ring-accent');
        rec.onresult = (event) => {
          const transcript = event.results[0][0].transcript;
          searchInput.value = transcript;
          runSearch(transcript);
        };
        rec.onerror = () => {
          voiceBtn.classList.remove('ring-2', 'ring-accent');
        };
        rec.onend = () => {
          voiceBtn.classList.remove('ring-2', 'ring-accent');
        };
        rec.start();
      });
    }
  }

  // ---- Page: Staff Intake Desk (/desk/intake) ----
  function initIntakePage() {
    const form = document.getElementById('intake-form');
    const notesEl = document.getElementById('intake-notes');
    const jsonEl = document.getElementById('live-json-preview');
    const svgHost = document.getElementById('live-svg-preview');
    const swatchesEl = document.getElementById('live-swatches');
    const pinBadge = document.getElementById('live-pin-badge');
    const toast = document.getElementById('publish-toast');
    if (!form || !notesEl) return;

    let selectedCategory = 'Lost / Shelter';
    document.querySelectorAll('.cat-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        selectedCategory = btn.dataset.cat || 'Lost / Shelter';
        document.querySelectorAll('.cat-btn').forEach((b) => {
          b.className = 'cat-btn bg-canvas text-on-surface-variant px-gutter-md py-gutter-sm rounded border border-outline-variant hover:border-accent font-label text-label-sm cursor-pointer';
        });
        btn.className = 'cat-btn bg-primary text-on-primary px-gutter-md py-gutter-sm rounded border border-primary font-label text-label-sm cursor-pointer';
        refreshPreview();
      });
    });

    let debounceTimer = null;
    async function refreshPreview() {
      const notes = notesEl.value.trim();
      if (!notes) return;
      try {
        const resp = await fetch('/api/extract-preview', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ notes, use_ai: false }),
        });
        if (!resp.ok) return;
        const data = await resp.json();
        const p = data.profile || {};
        if (window.DignityRig && svgHost) {
          window.DignityRig.renderInto(svgHost, p, { compact: false, interactive: false, className: 'w-32 h-48 shrink-0' });
        }
        if (swatchesEl) {
          swatchesEl.innerHTML = `
            <span class="inline-flex items-center gap-gutter-xs bg-surface px-gutter-sm py-gutter-xs rounded border border-outline-variant font-body text-body-sm">
              <span class="w-3 h-3 rounded-full border border-outline" style="background-color:${esc(p.top_color_hex || '#1E3A5F')}"></span>
              <span>${esc((p.top_color_name || '') + ' ' + (p.top_garment || ''))}</span>
            </span>
            <span class="inline-flex items-center gap-gutter-xs bg-surface px-gutter-sm py-gutter-xs rounded border border-outline-variant font-body text-body-sm">
              <span class="w-3 h-3 rounded-full border border-outline" style="background-color:${esc(p.bottom_color_hex || '#334155')}"></span>
              <span>${esc((p.bottom_color_name || '') + ' ' + (p.bottom_garment || ''))}</span>
            </span>`;
        }
        if (pinBadge) {
          const markers = p.body_markers || [];
          pinBadge.textContent = markers.length
            ? `Pin: ${markers.map((m) => m.zone.replace(/_/g, ' ') + ' (' + m.type + ')').join(', ')}`
            : 'No body-zone pins detected yet';
        }
        if (jsonEl) {
          jsonEl.textContent = JSON.stringify({
            category: selectedCategory,
            karachi_zone: p.karachi_zone,
            gender: p.gender,
            age_range: `${p.age_min}–${p.age_max}`,
            top: `${p.top_color_name} ${p.top_garment}`,
            bottom: `${p.bottom_color_name} ${p.bottom_garment}`,
            pattern: p.pattern,
            body_markers: p.body_markers,
            items_found: p.items_found,
            public_imagery: 'DISABLED_SVG_ONLY',
          }, null, 2);
        }
      } catch (_err) {}
    }

    notesEl.addEventListener('input', () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(refreshPreview, 250);
    });
    refreshPreview();

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const publishBtn = document.getElementById('publish-btn');
      if (publishBtn) publishBtn.disabled = true;
      const fd = new FormData(form);
      fd.set('category', selectedCategory);
      try {
        const resp = await fetch('/api/intake', { method: 'POST', body: fd });
        const data = await resp.json();
        if (!resp.ok) {
          alert(data.detail || 'Could not publish case.');
          return;
        }
        if (toast) {
          toast.hidden = false;
          toast.innerHTML = `<span class="material-symbols-outlined" aria-hidden="true">verified</span>
            <span class="font-body text-body-sm">Case <strong>${esc(data.case.case_id)}</strong> published via ${esc(data.ai_engine)} with zero graphic imagery.
            <a class="underline font-label ml-2" href="/case/${encodeURIComponent(data.case.case_id)}">Open Dossier →</a></span>`;
        }
      } catch (_err) {
        alert('Network error submitting intake.');
      } finally {
        if (publishBtn) publishBtn.disabled = false;
      }
    });
  }

  // ---- Page: Verification & Governance Queue (/desk/queue) ----
  function initQueuePage() {
    const tabs = document.querySelectorAll('.queue-tab');
    const panels = document.querySelectorAll('.queue-panel');
    if (!tabs.length) return;

    tabs.forEach((tab) => {
      tab.addEventListener('click', () => {
        tabs.forEach((t) => {
          t.setAttribute('aria-selected', 'false');
          t.setAttribute('tabindex', '-1');
          t.className = 'queue-tab px-gutter-md py-gutter-sm border-b-2 border-transparent text-on-surface-variant hover:text-primary font-label text-label-lg cursor-pointer';
        });
        panels.forEach((p) => { p.hidden = true; });
        tab.setAttribute('aria-selected', 'true');
        tab.setAttribute('tabindex', '0');
        tab.className = 'queue-tab px-gutter-md py-gutter-sm border-b-2 border-accent-dark text-primary font-label text-label-lg cursor-pointer';
        const target = document.getElementById(tab.getAttribute('aria-controls'));
        if (target) target.hidden = false;
      });
    });

    // Ticket status dropdowns
    document.querySelectorAll('[data-ticket-status]').forEach((sel) => {
      sel.addEventListener('change', async () => {
        const ticketId = sel.dataset.ticketStatus;
        await fetch(`/api/tickets/${encodeURIComponent(ticketId)}`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ status: sel.value }),
        });
      });
    });

    // Forensic updates
    document.querySelectorAll('[data-forensic-save]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const caseId = btn.dataset.forensicSave;
        const row = btn.closest('tr');
        const nadra = row.querySelector('[data-nadra-select]').value;
        const sample = row.querySelector('[data-sfdl-input]').value.trim();
        const dnaStatus = sample ? 'Sample Stored' : 'Pending';
        btn.disabled = true;
        try {
          const resp = await fetch(`/api/cases/${encodeURIComponent(caseId)}/forensics`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              nadra_biometric_status: nadra,
              sfdl_dna_status: dnaStatus,
              sfdl_sample_code: sample,
            }),
          });
          if (resp.ok) {
            btn.textContent = 'Saved ✓';
            setTimeout(() => { btn.textContent = 'Save Update'; }, 1800);
          } else {
            const err = await resp.json();
            alert(err.detail || 'Role not authorized for forensic updates.');
          }
        } finally {
          btn.disabled = false;
        }
      });
    });

    // Partner org approvals
    document.querySelectorAll('[data-approval-btn]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const userId = btn.dataset.userId;
        const decision = btn.dataset.approvalBtn;
        btn.disabled = true;
        const resp = await fetch(`/api/admin/approvals/${encodeURIComponent(userId)}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ decision }),
        });
        if (resp.ok) {
          const row = btn.closest('tr');
          const statusCell = row.querySelector('[data-status-pill]');
          if (statusCell) {
            statusCell.textContent = decision === 'APPROVE' ? 'ACTIVE' : 'REJECTED';
            statusCell.className = decision === 'APPROVE'
              ? 'bg-verified-container text-on-verified-container px-gutter-sm py-gutter-xs rounded-full font-mono text-mono-sm'
              : 'bg-restricted-container text-on-restricted-container px-gutter-sm py-gutter-xs rounded-full font-mono text-mono-sm';
          }
          btn.parentElement.innerHTML = `<span class="font-label text-label-sm text-outline">Processed</span>`;
        } else {
          const err = await resp.json();
          alert(err.detail || 'Only SUPER_ADMIN may approve operators.');
          btn.disabled = false;
        }
      });
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    initSearchPage();
    initIntakePage();
    initQueuePage();
  });
})();
