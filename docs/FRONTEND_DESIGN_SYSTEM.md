# Frontend Design System & Enterprise Aesthetics

## 1. Visual Identity Direction
The Hitachi VSP 5600 Simulator console adheres to a **Classic Enterprise Storage Console** design language.
It rejects neon dashboards, aggressive glassmorphism, oversized cartoonish cards, and SaaS tropes in favor of restrained, mission-critical engineering workstations.

### Core Palette
- **Backgrounds**: Warm ivory, off-white, subtle paper/slate textures (`#fbfaf7`, `#f3f1ea`, dark: `#0d0e12`, `#16181f`).
- **Typography & Text**: Charcoal and deep slate (`#1e2025`, `#333742`, muted: `#64748b`).
- **Accents**: Muted bronze / brass (`#8f6b32`, `#d4af37`), signifying precision engineering.
- **Status Indicators (Restrained)**:
  - **Normal / Healthy**: Olive green (`#3d7a46`, `text-olive`, `border-olive/40`).
  - **Warning / Degraded**: Warm amber (`#b45309`, `text-amber-600`, `border-amber-500/40`).
  - **Critical / Failed**: Deep brick red (`#b91c1c`, `text-destructive`, `border-destructive/40`).

## 2. Typography & Information Density
- **Monospace Identifiers**: All LDEV IDs (`0x0000`), Port WWNs, SIM codes, Sense Bytes (`SSB1=2E10`), CTG identifiers, and DKC serial numbers are formatted in monospace font with uppercase padding.
- **Compact Density**: Tight row padding (32px–36px height) maximizing information visibility on standard 1080p and 1440p displays.
- **Text + Indicator**: Statuses never rely solely on color; they always pair a text label with an explicit glyph indicator or status pill to ensure full accessibility.

## 3. Reusable Enterprise UI Components
1. **`<StatusBadge />`**: Text + indicator badge with semantic normal/warning/critical levels.
2. **`<DataTable />`**: High-density sortable, filterable, and paginated table with row selection.
3. **`<ErrorPanel />`**: Structured display for Hitachi SSB1/SSB2, detail code, operation, and status.
4. **`<StateViews />`**: Standardized LoadingState, EmptyState, UnknownState, NotProvidedState, and DisconnectedState.
5. **`<ConfirmationDialog />`**: Modal dialog for destructive operations displaying target resource details.
6. **`<Hardware2D />` & `<Hardware3D />`**: Dual-view physical rack and enclosure explorer.
