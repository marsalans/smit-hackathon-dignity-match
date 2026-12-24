/**
 * DignityMatch Karachi — Parametric Clinical SVG Silhouette Renderer & Safe Share Poster
 * Zero hallucinated faces, zero graphic imagery.
 */
(function (global) {
  'use strict';

  const ZONE_COORDS = {
    head:          { x: 110, y: 38,  label: 'Head' },
    face:          { x: 110, y: 46,  label: 'Face' },
    neck:          { x: 110, y: 70,  label: 'Neck' },
    chest:         { x: 110, y: 118, label: 'Chest' },
    back:          { x: 110, y: 126, label: 'Upper Back' },
    abdomen:       { x: 110, y: 162, label: 'Abdomen' },
    left_forearm:  { x: 166, y: 166, label: 'Left Forearm' },
    right_forearm: { x: 54,  y: 166, label: 'Right Forearm' },
    left_wrist:    { x: 175, y: 186, label: 'Left Wrist' },
    right_wrist:   { x: 45,  y: 186, label: 'Right Wrist' },
    left_hand:     { x: 178, y: 198, label: 'Left Hand' },
    right_hand:    { x: 42,  y: 198, label: 'Right Hand' },
    left_leg:      { x: 129, y: 268, label: 'Left Leg' },
    right_leg:     { x: 91,  y: 268, label: 'Right Leg' },
    foot:          { x: 128, y: 312, label: 'Foot / Ankle' },
  };

  function safeHex(val, fallback) {
    if (typeof val === 'string' && /^#[0-9A-Fa-f]{3,6}$/.test(val.trim())) {
      return val.trim();
    }
    return fallback;
  }

  function escapeXml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function buildPatternDefs(uid, pattern, baseHex) {
    if (pattern === 'striped') {
      return `
        <defs>
          <pattern id="pat-${uid}" width="8" height="8" patternUnits="userSpaceOnUse">
            <rect width="8" height="8" fill="${baseHex}"/>
            <rect width="3" height="8" fill="#FFFFFF" fill-opacity="0.28"/>
          </pattern>
        </defs>`;
    }
    if (pattern === 'checkered') {
      return `
        <defs>
          <pattern id="pat-${uid}" width="12" height="12" patternUnits="userSpaceOnUse">
            <rect width="12" height="12" fill="${baseHex}"/>
            <rect width="6" height="6" fill="#0F2942" fill-opacity="0.18"/>
            <rect x="6" y="6" width="6" height="6" fill="#0F2942" fill-opacity="0.18"/>
          </pattern>
        </defs>`;
    }
    if (pattern === 'floral') {
      return `
        <defs>
          <pattern id="pat-${uid}" width="14" height="14" patternUnits="userSpaceOnUse">
            <rect width="14" height="14" fill="${baseHex}"/>
            <circle cx="7" cy="7" r="2.2" fill="#FFFFFF" fill-opacity="0.32"/>
            <circle cx="2" cy="2" r="1.2" fill="#FFFFFF" fill-opacity="0.22"/>
          </pattern>
        </defs>`;
    }
    return '';
  }

  function buildSilhouetteSVG(data, options) {
    const opts = options || {};
    const interactive = !!opts.interactive;
    const compact = !!opts.compact;
    const uid = Math.random().toString(36).slice(2, 8);

    const build = (data.build || 'medium').toLowerCase();
    const scaleX = build === 'slim' ? 0.90 : build === 'broad' ? 1.12 : build === 'heavy' ? 1.18 : 1.0;
    const gender = (data.gender || 'unknown').toLowerCase();
    const hair = (data.hair_style || 'short').toLowerCase();
    const facialHair = (data.facial_hair || 'none').toLowerCase();
    const eyewear = !!data.eyewear;
    const topHex = safeHex(data.top_color_hex, '#1E3A5F');
    const bottomHex = safeHex(data.bottom_color_hex, '#334155');
    const pattern = (data.pattern || 'solid').toLowerCase();
    const hasPattern = ['striped', 'checkered', 'floral'].includes(pattern);
    const topFill = hasPattern ? `url(#pat-${uid})` : topHex;
    const isLongTop = /kameez|kurta|abaya|coat|shawl/i.test(data.top_garment || 'shalwar kameez');
    const markers = Array.isArray(data.body_markers) ? data.body_markers : [];

    // Headgear / hair overlay (neutral, zero facial features)
    let hairSvg = '';
    if (hair.includes('hijab') || hair.includes('dupatta')) {
      hairSvg = `<path d="M84 44 C84 18 136 18 136 44 L142 78 C126 84 94 84 78 78 Z" fill="#CBD5E1" stroke="#0F2942" stroke-width="1.8" opacity="0.92"/>
                 <circle cx="110" cy="44" r="16" fill="#E2E8F0" stroke="#0F2942" stroke-width="1.5"/>`;
    } else if (hair.includes('topi') || hair.includes('cap')) {
      hairSvg = `<path d="M89 34 C91 18 129 18 131 34 Z" fill="#F8FAFC" stroke="#0F2942" stroke-width="1.6"/>`;
    } else if (hair.includes('short_grey') || hair.includes('grey') || hair.includes('white')) {
      hairSvg = `<path d="M89 36 C90 20 130 20 131 36 C125 28 95 28 89 36 Z" fill="#94A3B8" stroke="#0F2942" stroke-width="1"/>`;
    } else if (!hair.includes('bald')) {
      hairSvg = `<path d="M89 36 C90 20 130 20 131 36 C125 28 95 28 89 36 Z" fill="#334155" stroke="#0F2942" stroke-width="1"/>`;
    }

    let facialSvg = '';
    if (facialHair === 'white_beard') {
      facialSvg = `<path d="M94 49 C96 66 124 66 126 49 C120 55 100 55 94 49 Z" fill="#CBD5E1" stroke="#64748B" stroke-width="1"/>`;
    } else if (facialHair === 'beard') {
      facialSvg = `<path d="M94 49 C96 66 124 66 126 49 C120 55 100 55 94 49 Z" fill="#334155" stroke="#0F2942" stroke-width="1"/>`;
    } else if (facialHair === 'moustache') {
      facialSvg = `<path d="M101 50 Q110 47 119 50" fill="none" stroke="#334155" stroke-width="2.5" stroke-linecap="round"/>`;
    }

    const eyewearSvg = eyewear
      ? `<g stroke="#0F2942" stroke-width="1.6" fill="none">
           <rect x="97" y="38" width="10" height="6" rx="2"/>
           <rect x="113" y="38" width="10" height="6" rx="2"/>
           <line x1="107" y1="41" x2="113" y2="41"/>
         </g>`
      : '';

    const bottomHemY = isLongTop ? (gender === 'female' ? 216 : 204) : 176;
    const gridLines = compact
      ? ''
      : `<line x1="20" y1="60" x2="200" y2="60" stroke="#E2E8F0" stroke-dasharray="4 4"/>
         <line x1="20" y1="150" x2="200" y2="150" stroke="#E2E8F0" stroke-dasharray="4 4"/>
         <line x1="20" y1="240" x2="200" y2="240" stroke="#E2E8F0" stroke-dasharray="4 4"/>`;

    const pinsSvg = markers
      .map((m, idx) => {
        const key = (m.zone || 'left_forearm').toLowerCase().replace(/\s+/g, '_');
        const pt = ZONE_COORDS[key] || ZONE_COORDS.left_forearm;
        const offsetX = idx > 0 && key === (markers[idx - 1].zone || '').toLowerCase() ? 10 : 0;
        const cx = pt.x + offsetX;
        const cy = pt.y;
        const title = escapeXml(`${pt.label}: ${m.type || 'note'}`);
        const note = escapeXml(m.note || '');
        if (compact) {
          return `<circle cx="${cx}" cy="${cy}" r="7" fill="#D97706" stroke="#FFFFFF" stroke-width="2"/>`;
        }
        return `
          <g class="dm-marker-pin cursor-pointer" data-pin-idx="${idx}" data-pin-zone="${escapeXml(pt.label)}" data-pin-note="${note}" tabindex="${interactive ? 0 : -1}" role="button" aria-label="Pin ${idx + 1}: ${title}">
            <circle cx="${cx}" cy="${cy}" r="12" fill="#FEF3C7" stroke="#B36205" stroke-width="2">
              <animate attributeName="r" values="10;14;10" dur="2.2s" repeatCount="indefinite"/>
            </circle>
            <circle cx="${cx}" cy="${cy}" r="5" fill="#B36205"/>
            <text x="${cx}" y="${cy - 15}" text-anchor="middle" fill="#0F2942" font-size="11" font-family="Inter, sans-serif" font-weight="700">${idx + 1}</text>
          </g>`;
      })
      .join('');

    const svgClass = opts.className || (compact ? 'w-16 h-24 shrink-0' : 'w-full max-w-xs h-auto');
    const aria = escapeXml(`Non-graphic silhouette wearing ${data.top_color_name || ''} ${data.top_garment || 'clothing'}`);

    return `
      <svg viewBox="0 0 220 340" class="${svgClass}" role="img" aria-label="${aria}">
        ${buildPatternDefs(uid, pattern, topHex)}
        ${gridLines}
        <g transform="translate(110 0) scale(${scaleX} 1) translate(-110 0)">
          <!-- Head & Neck -->
          <circle cx="110" cy="42" r="22" fill="#E2E8F0" stroke="#0F2942" stroke-width="2"/>
          <rect x="102" y="64" width="16" height="14" fill="#E2E8F0" stroke="#0F2942" stroke-width="1.5"/>
          ${hairSvg}
          ${facialSvg}
          ${eyewearSvg}

          <!-- Lower Arms & Hands -->
          <path d="M48 152 L38 192 L52 196 L64 158 Z" fill="#E2E8F0" stroke="#0F2942" stroke-width="1.8"/>
          <path d="M172 152 L182 192 L168 196 L156 158 Z" fill="#E2E8F0" stroke="#0F2942" stroke-width="1.8"/>

          <!-- Bottom Garment -->
          <path d="M82 ${bottomHemY - 10} L138 ${bottomHemY - 10} L144 316 L118 316 L110 238 L102 316 L76 316 Z" fill="${bottomHex}" stroke="#0F2942" stroke-width="2"/>

          <!-- Top Garment -->
          <path d="M72 80 C72 74 148 74 148 80 L172 152 L152 158 L138 112 L138 ${bottomHemY} L82 ${bottomHemY} L82 112 L68 158 L48 152 Z" fill="${topFill}" stroke="#0F2942" stroke-width="2"/>
          <path d="M98 76 L110 92 L122 76" fill="none" stroke="#F8FAFC" stroke-width="2"/>
        </g>
        ${pinsSvg}
      </svg>`;
  }

  function renderInto(el, data, options) {
    if (!el) return;
    el.innerHTML = buildSilhouetteSVG(data, options);
    if (options && options.interactive && typeof options.onPinSelect === 'function') {
      el.querySelectorAll('.dm-marker-pin').forEach((pin) => {
        const handler = () => {
          const idx = Number(pin.dataset.pinIdx || 0);
          options.onPinSelect({
            index: idx + 1,
            zone: pin.dataset.pinZone,
            note: pin.dataset.pinNote,
          });
        };
        pin.addEventListener('click', handler);
        pin.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            handler();
          }
        });
      });
    }
  }

  function openSafeSharePoster(caseData) {
    const existing = document.getElementById('dm-poster-modal');
    if (existing) existing.remove();

    const dossierUrl = `${window.location.origin}/case/${encodeURIComponent(caseData.case_id)}`;
    const qrSrc = `https://api.qrserver.com/v1/create-qr-code/?size=132x132&margin=6&data=${encodeURIComponent(dossierUrl)}`;
    const silhouette = buildSilhouetteSVG(caseData, { compact: false, interactive: false, className: 'w-44 h-64 mx-auto' });

    const modal = document.createElement('div');
    modal.id = 'dm-poster-modal';
    modal.className = 'fixed inset-0 z-50 bg-primary/60 flex items-center justify-center p-4';
    modal.innerHTML = `
      <div class="bg-surface border border-outline-variant rounded-md max-w-xl w-full p-6 flex flex-col gap-4 max-h-[92vh] overflow-y-auto">
        <div class="flex items-center justify-between border-b border-outline-variant pb-3">
          <div class="flex items-center gap-2">
            <span class="font-headline text-title-lg text-primary">Safe Share Card — ${escapeXml(caseData.case_id)}</span>
            <span class="bg-verified-container text-on-verified-container px-2 py-0.5 rounded-full font-label text-label-sm">Zero Graphic</span>
          </div>
          <button type="button" id="dm-poster-close" class="text-outline hover:text-primary font-label text-label-md px-2 py-1 rounded border border-outline-variant cursor-pointer">Close</button>
        </div>

        <div id="dm-poster-printable" class="bg-canvas border border-outline-variant rounded-md p-5 flex flex-col gap-4">
          <div class="flex items-start justify-between gap-4 border-b border-outline-variant pb-3">
            <div>
              <p class="font-label text-label-sm text-accent-dark uppercase">DignityMatch Karachi • Official Public Card</p>
              <h2 class="font-headline text-headline-md text-primary mt-1">${escapeXml(caseData.case_id)}</h2>
              <p class="font-body text-body-sm text-on-surface-variant">${escapeXml(caseData.facility_name || 'Karachi Welfare Desk')}</p>
            </div>
            <img src="${qrSrc}" alt="QR Code to dossier ${escapeXml(caseData.case_id)}" width="84" height="84" class="rounded border border-outline-variant bg-surface p-1 shrink-0" />
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
            <div class="bg-surface border border-outline-variant rounded p-3">
              ${silhouette}
            </div>
            <div class="flex flex-col gap-3">
              <div>
                <span class="font-label text-label-sm text-outline block">Area Found</span>
                <span class="font-title text-title-md text-primary">${escapeXml(caseData.area_detail || caseData.karachi_zone || 'Karachi')}</span>
              </div>
              <div>
                <span class="font-label text-label-sm text-outline block">Clothing Summary</span>
                <span class="font-body text-body-md text-on-surface">${escapeXml((caseData.top_color_name || '') + ' ' + (caseData.top_garment || '') + ', ' + (caseData.bottom_color_name || '') + ' ' + (caseData.bottom_garment || ''))}</span>
              </div>
              <div class="text-right" dir="rtl">
                <p class="font-urdu text-urdu-md text-primary">${escapeXml(caseData.summary_ur || 'مزید تفصیل کے لیے کیو آر کوڈ اسکین کریں۔')}</p>
              </div>
              <div class="bg-primary-container rounded p-2 font-mono text-mono-sm text-primary">
                24/7 Helpline: 1102 (CPLC)
              </div>
            </div>
          </div>
          <p class="font-body text-body-sm text-outline text-center">Zero distressing imagery published. Scan QR code to request Official Desk Verification.</p>
        </div>

        <div class="flex items-center justify-end gap-3">
          <button type="button" id="dm-poster-copy" class="bg-surface-subtle text-primary border border-outline-variant px-4 py-2 rounded font-label text-label-md cursor-pointer hover:bg-surface-muted">Copy Dossier Link</button>
          <button type="button" id="dm-poster-print" class="bg-accent-dark text-on-accent-dark px-5 py-2 rounded font-label text-label-md cursor-pointer hover:bg-primary">Print / Save PDF</button>
        </div>
      </div>
    `;
    document.body.appendChild(modal);

    modal.querySelector('#dm-poster-close').addEventListener('click', () => modal.remove());
    modal.addEventListener('click', (e) => { if (e.target === modal) modal.remove(); });
    modal.querySelector('#dm-poster-copy').addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(dossierUrl);
        modal.querySelector('#dm-poster-copy').textContent = 'Link Copied!';
      } catch (_err) {
        modal.querySelector('#dm-poster-copy').textContent = dossierUrl;
      }
    });
    modal.querySelector('#dm-poster-print').addEventListener('click', () => {
      window.print();
    });
  }

  global.DignityRig = {
    buildSilhouetteSVG,
    renderInto,
    openSafeSharePoster,
  };
})(window);
