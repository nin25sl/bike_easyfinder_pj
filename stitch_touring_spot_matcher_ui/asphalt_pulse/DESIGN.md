---
name: Asphalt Pulse
colors:
  surface: '#111316'
  surface-dim: '#111316'
  surface-bright: '#37393d'
  surface-container-lowest: '#0c0e11'
  surface-container-low: '#1a1c1f'
  surface-container: '#1e2023'
  surface-container-high: '#282a2d'
  surface-container-highest: '#333538'
  on-surface: '#e2e2e6'
  on-surface-variant: '#e4beb4'
  inverse-surface: '#e2e2e6'
  inverse-on-surface: '#2f3034'
  outline: '#ab8980'
  outline-variant: '#5b4039'
  surface-tint: '#ffb5a0'
  primary: '#ffb5a0'
  on-primary: '#5f1500'
  primary-container: '#ff5722'
  on-primary-container: '#541200'
  inverse-primary: '#b02f00'
  secondary: '#7dffa2'
  on-secondary: '#003918'
  secondary-container: '#05e777'
  on-secondary-container: '#00622e'
  tertiary: '#7bd0ff'
  on-tertiary: '#00354a'
  tertiary-container: '#009bd1'
  on-tertiary-container: '#002d40'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#ffdbd1'
  primary-fixed-dim: '#ffb5a0'
  on-primary-fixed: '#3b0900'
  on-primary-fixed-variant: '#862200'
  secondary-fixed: '#62ff96'
  secondary-fixed-dim: '#00e475'
  on-secondary-fixed: '#00210b'
  on-secondary-fixed-variant: '#005226'
  tertiary-fixed: '#c4e7ff'
  tertiary-fixed-dim: '#7bd0ff'
  on-tertiary-fixed: '#001e2c'
  on-tertiary-fixed-variant: '#004c69'
  background: '#111316'
  on-background: '#e2e2e6'
  surface-variant: '#333538'
typography:
  display-lg:
    fontFamily: Space Grotesk
    fontSize: 40px
    fontWeight: '700'
    lineHeight: 48px
    letterSpacing: -0.03em
  headline-xl:
    fontFamily: Space Grotesk
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 38px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Space Grotesk
    fontSize: 26px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Space Grotesk
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 26px
    letterSpacing: 0em
  body-xl:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '500'
    lineHeight: 26px
    letterSpacing: -0.01em
  body-md:
    fontFamily: Inter
    fontSize: 15px
    fontWeight: '400'
    lineHeight: 22px
    letterSpacing: 0em
  body-sm:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
    letterSpacing: 0.01em
  label-lg:
    fontFamily: Space Grotesk
    fontSize: 14px
    fontWeight: '700'
    lineHeight: 18px
    letterSpacing: 0.04em
  label-md:
    fontFamily: Space Grotesk
    fontSize: 12px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.06em
  telemetry-pill:
    fontFamily: Space Grotesk
    fontSize: 13px
    fontWeight: '700'
    lineHeight: 16px
    letterSpacing: 0.02em
rounded:
  sm: 0.5rem
  DEFAULT: 1rem
  md: 1.5rem
  lg: 2rem
  xl: 3rem
  full: 9999px
spacing:
  gutter: 1rem
  margin: 1rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2rem
---

## Brand & Style

The design system is engineered for motorcycle touring enthusiasts, open-road explorers, and weekend riders seeking immediate, high-frictionless destination discovery. It blends high-performance automotive instrumentation with the rapid tactile ergonomics of modern card-swiping mechanics. The emotional response evokes speed, asphalt freedom, mechanical precision, and spontaneous adventure.

The visual direction merges **High-Contrast Dark Mode Instrumentation** with **Subtle Frosted Glassmorphism (iOS Ultra-Thin Material)**. Interfaces mimic premium motorcycle digital displays (TFT dashboards) while honoring iOS 17 ergonomics: heavy contrast against deep road surfaces, glove-compatible direct-manipulation targets, and glowing status indicators for swift, single-handed decision making at a roadside stop.

## Colors

The palette draws directly from tarmac, nighttime road lighting, and high-visibility digital clusters:

- **Asphalt Surfaces (Neutrals)**: 
  - Canvas Base: `#121417` (Deep Asphalt)
  - Card/Container Surface: `#1A1D24` (Sub-frame Charcoal)
  - Elevated Chrome / Floating Surfaces: `#252A34` (Machined Graphite)
  - Stroke / Rim Highlights: `rgba(255, 255, 255, 0.08)` to `rgba(255, 255, 255, 0.16)`
  - Text Primary: `#F8FAFC` (Pure Road Line White)
  - Text Secondary: `#94A3B8` (Muted Alloy)
  - Text Dimmed: `#64748B` (Pavement Shadow)

- **Touring Action & Accent (Primary)**:
  - Primary Brand / Ignition: `#FF5722` (High-Heat Orange)
  - Primary Active / Glow: `#FF6B35` (Exhaust Ember)

- **Discovery & Swiping Actions**:
  - Positive / Match / Ride: `#00E676` (Electric Emerald) with deep-fill state `#10B981`
  - Negative / Skip / Bypass: `#EF4444` (Brake Light Red) with standby state `#64748B` (Muted Slate)
  - Saved / Waypoint / Visited: `#F59E0B` (Indicator Amber)
  - Live Conditions / Telemetry: `#38BDF8` (Electric Sky Blue) for weather, wind, and twisty-road grade ratings.

## Typography

Typography delivers immediate legibility under bright outdoor light or quick glance-down stops. 

- **Headlines and Telemetry**: Set in `Space Grotesk`. The structured, subtly geometric glyphs mimic digital tachometers, heads-up navigation displays, and high-performance engineering equipment.
- **Body and Narrative Descriptions**: Set in `Inter` to guarantee high legibility for spot bios, twisty grade notes, and rider warnings.
- **All-Caps Application**: Use all-caps exclusively for telemetry tags (e.g., `TWISTY GRADE: S`, `ROUTE BUFFER +15M`, `PASS CLOSED`) paired with tight letter-spacing to reinforce dashboard instrumentation feel.

## Layout & Spacing

The layout is built for native iOS viewport constraints, anchored to the bottom thumb-sweep zone for one-handed operation while seated or wearing motorcycling gloves.

- **Grid Architecture**: Single-column vertical stack with `margin: 1rem` (16pt) side boundaries. Discovery cards occupy maximum safe-area width and dynamic height, stretching between the top floating navigation pill and the bottom action cockpit.
- **Touch Zone Constraints**: Critical action buttons strictly conform to high ergonomics: minimum 56pt height on primary round triggers, with 12pt minimum gutter between interactive zones to prevent mis-taps.
- **Dynamic Insets**: Dynamic Island and safe area margins reserved at top (54pt) and home-indicator bar at bottom (34pt) are protected using fluid system spacers.

## Elevation & Depth

Visual hierarchy does not rely on diffused paper dropshadows; instead, it relies on light emission, luminous rims, and multi-layered physical layering:

- **Level 0 (Asphalt Floor)**: `#121417` solid canvas.
- **Level 1 (Discovery Deck Cards)**: `#1A1D24` with a 1px border (`rgba(255, 255, 255, 0.08)`) and directional bottom gradient scrim (`rgba(18, 20, 23, 0.95)` to `transparent`) to frame spot photography and typography clearly.
- **Level 2 (Tactile Control Cockpit & Glass Chrome)**: Floating navigation bar and card controls feature Apple iOS Ultra-Thin Material: `rgba(26, 29, 36, 0.72)` with a 30px backdrop blur, bordered by a sharp outer perimeter rim (`rgba(255, 255, 255, 0.12)`).
- **Level 3 (Action Triggers & Overlays)**: High-luminance buttons emit an ambient colored rim glow:
  - Match Button: `0 8px 24px -4px rgba(0, 230, 118, 0.35)`
  - Ignition Button: `0 8px 24px -4px rgba(255, 87, 34, 0.40)`

## Shapes

The interface embraces oversized curvature to contrast technical readouts with inviting tactile card play:

- **Spot Swipe Cards**: `rounded-3xl` (28pt to 32pt continuous Apple smooth corners / squircles) framing full-bleed destination visuals.
- **Floating Controls & Action Buttons**: Circular (50% radius) floating triggers for pass, like, inspect, and detour.
- **Badges & Telemetry Chips**: Pill capsules (fully rounded with radial terminal ends) housing real-time distance, elevation profile, and twisty-road ratings.

## Components

### Swipeable Spot Card
- **Structure**: Stacked card deck with full-bleed media, layered with a bottom-to-midpoint dark scrim. Top edge features route condition badges; bottom edge contains location title, altitude/distance metrics, and quick-expand chevron.
- **Corner Radius**: 32pt smooth corner continuous curvature.
- **Indicators**: Dynamic swipe stamp overlays (e.g., tilted glowing emerald green `RIDE` badge at 15° for right swipe; muted crimson `SKIP` badge at -15° for left swipe).

### Action Cockpit (Tinder-Style Ride Controls)
- Fixed at the bottom thumb zone, arranged horizontally:
  - **Detour / Undo**: 44pt circular button in `#252A34` with amber iconography.
  - **Pass**: 58pt circular button in `#252A34` with `#EF4444` icon.
  - **Spot Details / Info**: 48pt circular button in `#252A34` with `#38BDF8` icon.
  - **Match / Ride**: 64pt circular hero button in solid `#00E676` or heavy frosted ring with `#00E676` icon and luminous green ambient bloom.

### Telemetry & Route Buffer Chips
- **Geometry**: Compact capsules (`height: 28pt`, `padding: 0 12pt`).
- **Surface**: High-contrast glass (`rgba(26, 29, 36, 0.85)` + `rgba(255, 255, 255, 0.12)` border).
- **Variants**:
  - *Time & Buffer*: Space Grotesk bold text (`1h 45m (+15m buffer)`), neon white with orange dot.
  - *Hazard / Alert*: Muted red translucent fill with warning icon for mountain pass closures or rain squalls.
  - *Road Quality*: Emerald chip with curved apex badge (`Twisty Grade: A+`).

### Buttons
- **Primary Route Button**: Large (minimum 54pt height) high-heat orange (`#FF5722`) pill with bold Space Grotesk all-caps text, ensuring confident activation with riding gear.
- **Ghost/Tertiary**: Frosted glass surface with 1px border (`rgba(255, 255, 255, 0.15)`).

### Input Fields & Search Bars
- Recessed fuel-tank style inputs with `#121417` background set inside `#1A1D24` surfaces. 1px active border shifts to `#FF5722` when engaged, flanked by clear, glove-sized quick-dismiss triggers.