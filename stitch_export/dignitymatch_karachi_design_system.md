---
name: "DignityMatch Karachi"
description: "Calm daylight clinical-humanitarian design system for non-graphic missing and unidentified person matching across Karachi welfare and forensic institutions."
---

## Overview

DignityMatch Karachi is a high-trust humanitarian civic platform connecting families in Karachi with Edhi Foundation, Chhipa Welfare, JPMC, Civil Hospital, CPLC, NADRA, and Sindh Forensic DNA Lab (SFDL). The interface is engineered to reduce trauma and cognitive load during moments of crisis through a **daylight clinical-humanitarian** aesthetic: generous off-white breathing room, crisp white cards with hairline slate borders, deep institutional navy typography, and strictly non-graphic vector silhouettes instead of distressing photography.

## Colors

The palette anchors on a warm off-white canvas (`#F8FAFC`) and crisp white surfaces (`#FFFFFF`) separated by subtle slate borders (`#E2E8F0`). Deep Navy (`#0F2942`) provides institutional authority and primary text legibility, while Calm Teal (`#0D9488`) guides primary interactive actions and civic links. Semantic statuses are reserved strictly for meaning: Emerald (`#059669`) for verified biometric/DNA/identity badges, Soft Amber (`#D97706`) for interactive body-zone pins and pending states, and Restricted Red (`#BA1A1A`) exclusively for the encrypted Private Evidence Vault boundary.

```yaml
colors:
  canvas: "#F8FAFC"
  surface: "#FFFFFF"
  surface-subtle: "#F1F5F9"
  surface-muted: "#E2E8F0"
  primary: "#0F2942"
  on-primary: "#FFFFFF"
  primary-container: "#E9F1FF"
  on-primary-container: "#011D35"
  accent: "#0D9488"
  accent-dark: "#0F766E"
  on-accent-dark: "#FFFFFF"
  accent-container: "#CCFBF1"
  on-accent-container: "#003732"
  warning: "#B36205"
  warning-container: "#FEF3C7"
  on-warning-container: "#6E3900"
  verified: "#059669"
  verified-container: "#D1FAE5"
  on-verified-container: "#065F46"
  restricted: "#BA1A1A"
  restricted-container: "#FFEDEA"
  on-restricted-container: "#690005"
  on-surface: "#0F2942"
  on-surface-variant: "#43474D"
  outline: "#64748B"
  outline-variant: "#E2E8F0"
  swatch-navy: "#1E3A5F"
  swatch-white: "#F8FAFC"
  swatch-beige: "#D6C7B2"
  swatch-olive: "#4D5D3C"
  swatch-maroon: "#7F1D1D"
  swatch-charcoal: "#334155"
  swatch-sky: "#38BDF8"
  swatch-mustard: "#CA8A04"
```

## Typography

**Inter** handles all English and Roman Urdu UI copy with clear hierarchy and open legibility. **Noto Nastaliq Urdu** renders native Urdu script inputs and bilingual search queries with generous line height to accommodate Nastaliq ascenders and descenders. **JetBrains Mono** formats Case IDs (`DM-KHI-1042`), DNA sample codes, badge numbers, and audit timestamps with tabular alignment.

```yaml
typography:
  display-lg:
    fontFamily: "Inter"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 44px
    letterSpacing: -0.75px
  display-lg-mobile:
    fontFamily: "Inter"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Inter"
    fontSize: 26px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.4px
  headline-md:
    fontFamily: "Inter"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.25px
  title-lg:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.15px
  title-md:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 14px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "JetBrains Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "JetBrains Mono"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
  urdu-lg:
    fontFamily: "Noto Nastaliq Urdu"
    fontSize: 18px
    fontWeight: 400
    lineHeight: 36px
    letterSpacing: 0px
  urdu-md:
    fontFamily: "Noto Nastaliq Urdu"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 30px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop web layouts use a **Fixed-Max-Width Grid** (`max-w-7xl`, 1280px container) with 24px horizontal page padding and a 12-column CSS Grid for split dossiers, intake desks, and candidate card grids. Multi-column grids collapse cleanly to single-column stacks on smaller viewports. All spacing adheres to a strict 4px/8px scale.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 24px
```

## Elevation & Depth

DignityMatch Karachi uses **Low-Contrast Outlines** rather than heavy drop shadows. Cards sit on `#FFFFFF` over the `#F8FAFC` canvas, bounded by `1px solid #E2E8F0` (`border-outline-variant`). Interactive hover states darken the border slightly or lift subtly with a whisper-quiet shadow, keeping the clinical calm intact. Never use backdrop blur or glassmorphism.

## Shapes

Corners are crisp and approachable: `8px` (`DEFAULT`) for inputs, buttons, and inner panels; `12px` (`md`) for primary cards and dossier containers; `9999px` (`full`) for status pills, confidence badges, and example search chips.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  full: 9999px
```

## Motion & Micro-interaction

Motion is restrained and clinical. Interactive controls respond in `120ms` on color and border transitions; tab panels and interactive silhouette pins transition smoothly without layout shift. Honour `prefers-reduced-motion`.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Calm, respectful, plain-spoken, and reassuring. Never sensationalist, never bureaucratic jargon.
- **Capitalisation:** Title Case for navigation links, screen titles, and primary action buttons; Sentence case for helper copy, privacy notices, and form labels.
- **Terminology:** Always use "Case ID" (`DM-KHI-XXXX`), "Candidate Profile" (not "suspect" or "body"), "Holding Facility", and "Official Desk Verification".
- **Zero Graphic Imagery:** Public-facing views never display morgue, injury, or distressing photographs. All physical descriptions use neutral clinical vector silhouettes and clothing color swatches.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`
