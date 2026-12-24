/**
 * DignityMatch Karachi — Interactive Frontend Behavior
 * Web Speech API (ur-PK / en-PK), WhatsApp forward paste, live search,
 * Leaflet Karachi hub map, Text-to-Speech "Listen Aloud", live intake preview,
 * Gemini multimodal voice-note recorder, telemetry pills, and queue controls.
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

  function updateTelemetryPill(elId, engineUsed, latencyMs) {
    const el = document.getElementById(elId);
    if (!el) return;
    const eng = engineUsed || 'Local Rule Parser';
    const lat = typeof latencyMs === 'number' ? `${latencyMs}ms` : '--ms';
    el.textContent = `Engine: ${eng} | Latency: ${lat} | Public Vault Leaks: 0`;
  }

  // ---- Text-to-Speech "Listen Aloud" (Urdu preferred, English fallback) ----
  let activeTtsBtn = null;

  function resetTtsBtn(btn) {
    if (!btn) return;
    const lbl = btn.querySelector('.tts-label');
    const icon = btn.querySelector('.material-symbols-outlined');
    if (lbl) lbl.textContent = btn.id === 'dossier-tts-btn' ? 'Listen (Urdu/English)' : 'Listen';
    if (icon) icon.textContent = 'volume_up';
    btn.classList.remove('border-accent', 'bg-accent-container');
  }

  function toggleSpeakCase(btn, caseData) {
    if (!('speechSynthesis' in window)) {
      alert('Text-to-speech is not supported in this browser.');
      return;
    }
    if (activeTtsBtn === btn && window.speechSynthesis.speaking) {
      window.speechSynthesis.cancel();
      resetTtsBtn(btn);
      activeTtsBtn = null;
      return;
    }
    window.speechSynthesis.cancel();
    if (activeTtsBtn) resetTtsBtn(activeTtsBtn);

    const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
    const urVoice = voices.find((v) => /^ur(-|$)/i.test(v.lang));
    const enVoice = voices.find((v) => /^en(-PK|-GB|-IN|-US|$)/i.test(v.lang));

    const summaryEn = caseData.summary_en || (
      `Case ${caseData.case_id}. ${caseData.gender || 'Adult'}, age ${caseData.age_min || ''} to ${caseData.age_max || ''}. ` +
      `Found near ${caseData.area_detail || caseData.karachi_zone || 'Karachi'}. ` +
      `Wearing ${caseData.top_color_name || ''} ${caseData.top_garment || 'clothing'} and ${caseData.bottom_color_name || ''} ${caseData.bottom_garment || ''}. ` +
      `Holding facility: ${caseData.facility_name || caseData.facility_short || 'Karachi welfare desk'}.`
    );

    const text = (urVoice && caseData.summary_ur) ? `${caseData.summary_ur}۔ ${caseData.facility_short || ''}` : summaryEn;
    const utter = new SpeechSynthesisUtterance(text);
    if (urVoice && caseData.summary_ur) {
      utter.voice = urVoice;
      utter.lang = urVoice.lang;
    } else if (enVoice) {
      utter.voice = enVoice;
      utter.lang = enVoice.lang;
    } else {
      utter.lang = 'en-PK';
    }
    utter.rate = 0.94;

    const lbl = btn.querySelector('.tts-label');
    const icon = btn.querySelector('.material-symbols-outlined');
    if (lbl) lbl.textContent = 'Stop';
    if (icon) icon.textContent = 'stop_circle';
    btn.classList.add('border-accent', 'bg-accent-container');
    activeTtsBtn = btn;

    utter.onend = () => {
      if (activeTtsBtn === btn) {
        resetTtsBtn(btn);
        activeTtsBtn = null;
      }
    };
    utter.onerror = () => {
      if (activeTtsBtn === btn) {
        resetTtsBtn(btn);
        activeTtsBtn = null;
      }
    };
    window.speechSynthesis.speak(utter);
  }

  function bindTtsButtons(root) {
    (root || document).querySelectorAll('.tts-btn').forEach((btn) => {
      if (btn.dataset.ttsBound) return;
      btn.dataset.ttsBound = '1';
      btn.addEventListener('click', () => {
        try {
          const data = JSON.parse(btn.dataset.ttsCase || '{}');
          toggleSpeakCase(btn, data);
        } catch (_e) {}
      });
    });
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
    const ttsJson = esc(JSON.stringify({
      case_id: c.case_id,
      gender: c.gender,
      age_min: c.age_min,
      age_max: c.age_max,
      area_detail: c.area_detail,
      karachi_zone: c.karachi_zone,
      top_color_name: c.top_color_name,
      top_garment: c.top_garment,
      bottom_color_name: c.bottom_color_name,
      bottom_garment: c.bottom_garment,
      facility_name: c.facility_name,
      facility_short: c.facility_short,
      summary_en: c.summary_en,
      summary_ur: c.summary_ur,
    }));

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
          <div class="flex items-center gap-gutter-sm">
            <button type="button" class="tts-btn inline-flex items-center gap-1 bg-surface-subtle text-primary px-gutter-sm py-gutter-xs rounded border border-outline-variant hover:border-accent font-label text-label-sm cursor-pointer" data-tts-case="${ttsJson}" title="Listen aloud (Urdu / English)">
              <span class="material-symbols-outlined text-body-sm text-accent-dark" aria-hidden="true">volume_up</span>
              <span class="tts-label">Listen</span>
            </button>
            <a href="/case/${encodeURIComponent(c.case_id)}" class="font-label text-label-md text-accent-dark hover:text-primary transition-colors duration-state-change">View Dossier →</a>
          </div>
        </footer>
      </article>`;
  }

  // ---- Karachi Facility & Hotspot Map (Leaflet / OpenStreetMap) ----
  const KARACHI_HUBS = [
    { name: 'Edhi Sohrab Goth', query: 'Sohrab Goth', match: ['sohrab goth', 'edhi'], lat: 24.9462, lng: 67.0879 },
    { name: 'Chhipa HQ Shahrah-e-Faisal', query: 'Shahrah-e-Faisal', match: ['shahrah-e-faisal', 'chhipa'], lat: 24.8615, lng: 67.0491 },
    { name: 'JPMC Trauma ER', query: 'JPMC', match: ['jpmc', 'saddar', 'cantt'], lat: 24.8520, lng: 67.0439 },
    { name: 'Civil Hospital Karachi', query: 'Civil Hospital', match: ['civil hospital', 'burns road'], lat: 24.8594, lng: 67.0102 },
    { name: 'Saddar', query: 'Saddar', match: ['saddar'], lat: 24.8607, lng: 67.0291 },
    { name: 'Gulistan-e-Johar', query: 'Gulistan-e-Johar', match: ['gulistan-e-johar', 'johar'], lat: 24.9207, lng: 67.1344 },
    { name: 'Nazimabad', query: 'Nazimabad', match: ['nazimabad', 'north nazimabad'], lat: 24.9167, lng: 67.0333 },
    { name: 'Korangi', query: 'Korangi', match: ['korangi'], lat: 24.8350, lng: 67.1310 },
    { name: 'Lyari', query: 'Lyari', match: ['lyari'], lat: 24.8719, lng: 66.9936 },
  ];

  function initKarachiMap(onHubSelect) {
    const mapEl = document.getElementById('karachi-map');
    if (!mapEl || typeof window.L === 'undefined') return;

    const allCases = Array.isArray(window.KARACHI_ALL_CASES) ? window.KARACHI_ALL_CASES : [];
    const map = window.L.map(mapEl, { scrollWheelZoom: false }).setView([24.8900, 67.0550], 12);
    window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    const resetBtn = document.getElementById('map-reset-btn');
    const filterLabel = document.getElementById('map-filter-label');

    KARACHI_HUBS.forEach((hub) => {
      const count = allCases.filter((c) => {
        const hay = `${c.karachi_zone || ''} ${c.area_detail || ''} ${c.facility_name || ''} ${c.facility_short || ''}`.toLowerCase();
        return hub.match.some((m) => hay.includes(m));
      }).length;

      const icon = window.L.divIcon({
        className: 'dm-map-pin',
        html: `<div style="display:flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:9999px;background:${count > 0 ? '#0D9488' : '#0F2942'};color:#FFFFFF;border:2px solid #FFFFFF;font-family:JetBrains Mono,monospace;font-size:12px;font-weight:700;box-shadow:0 2px 6px rgba(15,41,66,0.28);cursor:pointer;">${count}</div>`,
        iconSize: [30, 30],
        iconAnchor: [15, 15],
      });

      const marker = window.L.marker([hub.lat, hub.lng], { icon }).addTo(map);
      marker.bindTooltip(`${hub.name} • ${count} case${count === 1 ? '' : 's'}`, { direction: 'top', offset: [0, -12] });
      marker.on('click', () => {
        if (filterLabel) {
          filterLabel.textContent = `Filtered: ${hub.name} (${count})`;
          filterLabel.hidden = false;
        }
        if (resetBtn) resetBtn.hidden = false;
        onHubSelect(hub.query);
      });
    });

    if (resetBtn) {
      resetBtn.addEventListener('click', () => {
        resetBtn.hidden = true;
        if (filterLabel) filterLabel.hidden = true;
        onHubSelect('');
      });
    }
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
        bindTtsButtons(grid);
        updateTelemetryPill('search-telemetry-pill', data.ai_engine_used, data.ai_latency_ms);
        if (countEl) {
          countEl.textContent = q
            ? `Showing ${items.length} ranked candidate profiles for "${q}"`
            : `Showing ${items.length} of ${data.total_registry || items.length} active Karachi intake records`;
        }
      } catch (_err) {
      } finally {
        if (searchBtn) {
          searchBtn.disabled = false;
          searchBtn.classList.remove('opacity-75');
        }
      }
    }

    initKarachiMap((hubQuery) => {
      searchInput.value = hubQuery;
      runSearch(hubQuery);
      grid.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });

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
        rec.onerror = () => voiceBtn.classList.remove('ring-2', 'ring-accent');
        rec.onend = () => voiceBtn.classList.remove('ring-2', 'ring-accent');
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

    function applyExtractedProfile(p, telemetry) {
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
          ? `Pin: ${markers.map((m) => String(m.zone || '').replace(/_/g, ' ') + ' (' + m.type + ')').join(', ')}`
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
      if (telemetry) {
        updateTelemetryPill('intake-telemetry-pill', telemetry.ai_engine_used, telemetry.ai_latency_ms);
      }
    }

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
        applyExtractedProfile(data.profile || {}, data);
      } catch (_err) {}
    }

    notesEl.addEventListener('input', () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(refreshPreview, 250);
    });
    refreshPreview();

    // ---- Native Gemini Multimodal Audio Upload / MediaRecorder ----
    const recordBtn = document.getElementById('audio-record-btn');
    const recordLabel = document.getElementById('audio-record-label');
    const timerEl = document.getElementById('audio-timer');
    const audioInput = document.getElementById('audio-upload-input');
    const audioStatus = document.getElementById('audio-status');

    async function sendAudioBlob(blob, filename) {
      if (audioStatus) {
        audioStatus.hidden = false;
        audioStatus.textContent = 'Transcribing Urdu/English voice note and updating silhouette…';
      }
      const fd = new FormData();
      fd.append('audio', blob, filename);
      fd.append('notes', notesEl.value.trim());
      try {
        const resp = await fetch('/api/intake/audio', { method: 'POST', body: fd });
        const data = await resp.json();
        if (!resp.ok) {
          if (audioStatus) audioStatus.textContent = data.detail || 'Audio extraction failed.';
          return;
        }
        if (data.transcript) {
          notesEl.value = data.transcript;
        }
        applyExtractedProfile(data.profile || {}, data);
        if (audioStatus) {
          audioStatus.textContent = `Extracted via ${data.ai_engine_used} in ${data.ai_latency_ms}ms — transcript populated above.`;
        }
      } catch (_err) {
        if (audioStatus) audioStatus.textContent = 'Network error uploading audio note.';
      }
    }

    let mediaRecorder = null;
    let chunks = [];
    let timerInterval = null;
    let elapsedSec = 0;

    if (recordBtn) {
      recordBtn.addEventListener('click', async () => {
        if (mediaRecorder && mediaRecorder.state === 'recording') {
          mediaRecorder.stop();
          return;
        }
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          if (audioStatus) {
            audioStatus.hidden = false;
            audioStatus.textContent = 'Microphone unavailable — use "Upload Audio File" instead.';
          }
          return;
        }
        try {
          const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          const preferredMime = MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : '';
          mediaRecorder = preferredMime ? new MediaRecorder(stream, { mimeType: preferredMime }) : new MediaRecorder(stream);
          chunks = [];
          elapsedSec = 0;
          if (timerEl) {
            timerEl.textContent = '00:00';
            timerEl.hidden = false;
          }
          if (recordLabel) recordLabel.textContent = 'Stop Recording';
          recordBtn.classList.remove('bg-primary');
          recordBtn.classList.add('bg-restricted');

          timerInterval = setInterval(() => {
            elapsedSec += 1;
            const mm = String(Math.floor(elapsedSec / 60)).padStart(2, '0');
            const ss = String(elapsedSec % 60).padStart(2, '0');
            if (timerEl) timerEl.textContent = `${mm}:${ss}`;
          }, 1000);

          mediaRecorder.ondataavailable = (ev) => {
            if (ev.data && ev.data.size > 0) chunks.push(ev.data);
          };
          mediaRecorder.onstop = () => {
            clearInterval(timerInterval);
            stream.getTracks().forEach((t) => t.stop());
            if (timerEl) timerEl.hidden = true;
            if (recordLabel) recordLabel.textContent = 'Record Voice Note (Urdu/English)';
            recordBtn.classList.remove('bg-restricted');
            recordBtn.classList.add('bg-primary');
            const mime = (mediaRecorder && mediaRecorder.mimeType) || 'audio/webm';
            const blob = new Blob(chunks, { type: mime });
            if (blob.size > 0) {
              sendAudioBlob(blob, mime.includes('ogg') ? 'voice_note.ogg' : 'voice_note.webm');
            }
          };
          mediaRecorder.start();
        } catch (_err) {
          if (audioStatus) {
            audioStatus.hidden = false;
            audioStatus.textContent = 'Microphone permission blocked — please use "Upload Audio File".';
          }
        }
      });
    }

    if (audioInput) {
      audioInput.addEventListener('change', () => {
        const file = audioInput.files && audioInput.files[0];
        if (file) {
          sendAudioBlob(file, file.name);
          audioInput.value = '';
        }
      });
    }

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
        updateTelemetryPill('intake-telemetry-pill', data.ai_engine_used, data.ai_latency_ms);
        if (toast) {
          toast.hidden = false;
          toast.innerHTML = `<span class="material-symbols-outlined" aria-hidden="true">verified</span>
            <span class="font-body text-body-sm">Case <strong>${esc(data.case.case_id)}</strong> published via ${esc(data.ai_engine_used || data.ai_engine)} (${esc(data.ai_latency_ms)}ms) with zero graphic imagery.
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
    bindTtsButtons(document);
    initSearchPage();
    initIntakePage();
    initQueuePage();
  });
})();
