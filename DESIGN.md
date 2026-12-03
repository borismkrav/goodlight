# Design System: GoodLight
**Project ID:** 17483069757729361324. The Stitch project is "Photo Shoot Planner Web App". This file describes the visual theme. The screens in that project are the layout source.

## 1. Visual Theme & Atmosphere

GoodLight is a **dark, quiet studio desk**. The interface is minimal and sparse: one job on screen at a time, wide empty areas, and almost no decoration. The mood is **premium and photographic**, closer to a late-evening editing bay than a consumer dashboard. Warm amber is the only color that asks for attention, the way a single lamp does in a dark room.

The product plans a photo shoot from one sentence. The home screen is a prompt. The plans screen is a list of shoots the user has started. Both sit inside the same shell: a narrow left sidebar and a dark main area.

**Key Characteristics:**
- Near-black canvas with charcoal panels, separated by hairline borders rather than shadows
- One warm amber accent for the active nav item, the primary button, and focus
- Generous empty space; the prompt is the only large object on the home screen
- Abstract gradient tiles stand in for location photos, because the catalog stores no images
- Status is a small pill, never a colored banner
- Thin line icons, no illustrations, no page-wide gradients

## 2. Color Palette & Roles

Every color is a token in the `@theme` block of `frontend/src/index.css`, and code uses it through a role class such as `bg-surface-container` or `text-on-surface-variant`. The names below are the design names; the role in brackets is the class to use. The hex value is the dark theme's value. The light theme, switched on by `data-theme="light"` on the `<html>` element, gives each role a light value from the same color families in the `:root[data-theme="light"]` block of `index.css`. Each person picks System, Light, or Dark in the Appearance section of their profile settings, saved as `planner.person.theme_preference`; System follows the operating system. The landing and onboarding screens always use the dark theme and the built-in colors.

Each person can also choose their own primary, secondary, tertiary and neutral colors below Font in the same section, with a Preview under them (`ThemeColorsPreview.tsx`): a mockup of a plan Overview with the session panel open and a session going, drawn with the same color roles as the real screens so it repaints as a swatch changes. They are saved as `planner.person.theme_primary_color`, `theme_secondary_color`, `theme_tertiary_color` and `theme_neutral_color` (a `#rrggbb` value, or null to keep the built-in color). `frontend/src/theme/buildThemeColorsCss.ts` works out the dark and light value of every role that belongs to a chosen color from a Material Design 3 tonal palette, so text stays readable on every background, and `useAppliedThemeColors` writes them into one `<style>` element that overrides the values in `index.css`. A role whose color was not chosen keeps its built-in value. The colors that carry a meaning (`error`, `info`, the chart phases, `on-photo`, the thumbnail tiles, the metallic border, `scrim`, and `recovery`) are never changed. The last look is cached in `localStorage` (`appearance:<person id>`) and painted by a script in `index.html` before the first paint, so the page does not flash the built-in look on load.

### Foundation
- **Near Black** (`surface-container-lowest`, #0E0E12) — Page background. The default surface behind every screen.
- **Ink** (`surface`, #131317) — Left sidebar background and the onboarding screens. A step lighter than the page so the rail reads as its own column.
- **Charcoal** (`surface-container-low`, #1B1B1F) — Cards, prompt field, plan rows, session bubbles, and the active segment of a toggle.
- **Row Hover** (`surface-container`, #1F1F23) — Background of a plan row while the pointer is over it.
- **Graphite** (`surface-container-high`, #2A292E) — 1px borders and row dividers. The only line used to separate surfaces.

### Accent
- **Golden Hour Amber** (`primary-container`, #F5A524) — Primary button fill, focus ring, active nav icon and label, and the prompt card border while the field is focused.
- **Light Amber** (`primary-fixed-dim`, #FFB957) — Hover color for the primary button.
- **Amber Glow** (`shadow-glow-sm`, `-md`, `-lg`) — A soft amber glow around a selected or primary element. A thin amber outline is `ring-1 ring-primary-container/25`.

### Text
- **Warm White** (`on-surface`, #E4E1E7) — Headlines, location names, and the user's own words.
- **Fog** (`on-surface-variant`, #D7C3AE) — Supporting lines: shoot criteria, inactive nav labels, subtext.
- **Slate** (`outline`, #9F8E7A) — Placeholders, timestamps, and the small eyebrow above the home headline.

### Status chips
Each chip is a pill. The label is 12px medium. The background is the text color at 15% opacity.

- **Planning Amber** (`primary`) — Screen steps `started` and `schedule_collected`. The row is stored, or the schedule is complete and cards are not built yet.
- **Answer Sky** (`info`, #5EB1FF) — Label "Needs answer". Screen step `gathering_schedule`. A required detail is still missing.
- **Draft Fog** (`on-surface-variant`) — Screen steps `gathering_draft` and `draft_submitted`. Location cards are being built, or they are ready.
- **Approved Mint** (`tertiary`) — Status `approved`.
- **Failed Coral** (`error`) — Status `failed`. Also the color of error text.

### Charts and decoration
- **Chart phases** (`chart-blue-hour`, `chart-daylight`, `chart-night`, `chart-sun-event`) — The sun chart's phases of the day and its sunrise and sunset markers. Golden hour uses `primary-container`; cloud cover uses `info`.
- **Thumbnail tiles** (`thumbnail-plum`, `thumbnail-teal`, `thumbnail-rose`) — The gradient tiles that stand in for a location photo.
- **On photo** (`on-photo`) — Text and hairlines drawn over a photo or a thumbnail tile, white in every theme.
- **Scrim** (`scrim`) — The dark layer behind a dialog.
- **Recovery** (`recovery`, `on-recovery`) — The Reset to default button on the Appearance page. A person's chosen colors never change these two, so the button stays readable whatever palette was picked.

## 3. Typography Rules

**Primary Font Family:** Nunito. Each person can pick another font for all page text on the Appearance settings page: Geist, Inter, IBM Plex Sans, Atkinson Hyperlegible Next, Space Grotesk, Lexend, Nunito, Quicksand (rounded), Josefin Sans, Bricolage Grotesque, DM Mono (monospace), Geist Mono (monospace), Playfair Display (serif), Fraunces (serif), Lora (serif), Roboto Slab (slab serif), Shantell Sans (handwriting), Playpen Sans (handwriting), Caveat (handwriting), or System (the operating system's own font), saved as `planner.person.font_preference`. The pick sets `data-font` on the `<html>` element, which points `--font-sans` at that font's token in `frontend/src/index.css`. Monospace readouts (`font-mono`) and icons keep their own fonts. The landing and onboarding screens always use Nunito.
**Character:** Neutral geometric sans. Tight headlines, quiet body text. Nothing decorative.

### Type scale
The app uses the Material Design 3 type scale. Each role is a Tailwind class (`text-<role>`) defined in `frontend/src/index.css`, in `rem` so text follows the browser's default font size. Text never uses a pixel size such as `text-[11px]`. The smallest text on a page is 12px.

| Role | Size / line height | Weight | Used for |
|---|---|---|---|
| `display-lg` / `md` / `sm` | 57/64, 45/52, 36/44 | 600, tight | Onboarding and landing headlines; settings page title and plan title (`display-sm`) |
| `headline-lg` / `md` / `sm` | 32/40, 28/36, 24/32 | 600, tight | Page titles such as "Plans" (`headline-md`); dialog titles (`headline-sm`) |
| `title-lg` / `md` / `sm` | 22/28, 16/24, 14/20 | 500 | Section and panel headings (`title-lg`); card titles such as a location or agent name (`title-md`) |
| `body-lg` / `md` / `sm` | 16/24, 14/20, 12/16 | 400 | Reading text and descriptions (`body-lg`); default UI text (`body-md`); timestamps and fine print (`body-sm`) |
| `label-lg` / `md` / `sm` | 14/20, 12/16, 11/16 | 500 | Buttons and chips (`label-lg`); status chips, badges, eyebrows (`label-md`); `label-sm` is unused |

### Hierarchy & Weights
- **Page title:** `headline-md`, tight tracking. Used for "Plans", with a muted count beside it in Slate.
- **Location name:** `title-md`.
- **Body and criteria:** `body-lg` for body text, `body-md` for the criteria line and the footer.
- **Eyebrow:** `label-md`, uppercase, wide tracking, Slate. Example: "PLAN A SHOOT".
- **Buttons and chips:** `label-lg` for buttons, `label-md` for status chips.

### Spacing Principles
- Headlines use tight letter-spacing so they feel set, not stretched.
- Body line-height stays near 1.5. Criteria lines stay on one line and truncate. Any cut-off text shows its full text on hover.
- Related text stacks with 8px between a name and its criteria line.

## 4. Component Stylings

### Buttons
- **Shape:** Subtly rounded corners (8px).
- **Primary:** Golden Hour Amber fill, `on-primary-container` label, label "Start planning" or "Send", with a small arrow icon on the home screen. Hover shifts the fill to Light Amber.
- **Ghost:** Transparent fill, Fog label, Graphite 1px border. Used for "Start a shoot" in the empty plans state.
- **Focus:** 2px Golden Hour Amber ring, offset from the control.

### Sidebar
- **Width:** 240px, full viewport height, Ink. Collapses to a 64px icon rail.
- **Brand:** Wordmark "GoodLight" with a camera-aperture line icon, Warm White, at the top.
- **Items:** Two only. "New shoot" and "Plans". Each is a line icon plus a label.
- **Active item:** Amber icon and label on a pill whose fill is Golden Hour Amber at about 12% opacity.
- **Inactive item:** Fog icon and label.
- **Collapse control:** Sits at the bottom of the rail. No settings, no catalog, no user block.

### Prompt card
- **Shape:** Gently rounded corners (12px), Charcoal fill, 1px Graphite border.
- **Field:** At least 140px tall. Placeholder in Slate: "Architecture in Miami tomorrow at sunset".
- **Focus:** Border becomes Golden Hour Amber. The amber glow sits behind the card, not on the page.
- **Actions inside the card:** "Start planning" at the bottom right. A Slate hint at the bottom left: "Return to send · Shift+Return for a new line".
- **Example chips:** Under the card. Pill shape, Charcoal fill, Graphite border, Fog text. Hover border turns Amber.

### Follow-up session
- **Composer:** The prompt card docks to the bottom of the main area at 72px tall. Placeholder "Answer the question…". Button label "Send".
- **User bubble:** Right aligned, Charcoal, gently rounded (12px), Warm White text.
- **Assistant message:** Left aligned, small amber aperture avatar, Warm White question text.
- **Quick replies:** Pills under the question. Charcoal, Graphite border, Fog text, Amber border on hover. The five labels are Morning, Afternoon, Golden hour, Sunset, and Night.

### Plan rows and cards
- **List row:** 72px tall, full width, inside one Charcoal container. Rows are separated by 1px Graphite dividers. Hover fill is Row Hover.
- **Row contents, left to right:** 48×48 thumbnail, location name, one criteria line, then the created date in Slate and the status chip at the right.
- **Card:** Charcoal, gently rounded (12px), 1px Graphite border. Thumbnail is 16:10 across the top. Status chip sits on the thumbnail, top right. Body holds the location name, the criteria line, and the date.
- **View toggle:** Two icon buttons, "List" and "Cards", in a segmented control. The active segment is Charcoal with an Amber icon.
- **Empty state:** Centered aperture icon, "No plans yet", ghost button "Start a shoot".

### Thumbnails
- **Treatment:** Abstract two-tone gradient with faint grain. No photograph. Hues rotate per plan (amber into plum, teal into ink, rose into charcoal).
- **Icon:** A small white line icon in the corner for the subject: a building, a person, or a landmark.
- **Radius:** Subtly rounded (8px) in a row. The card thumbnail follows the card's top corners.
- **Missing plan:** The title is the city name, such as "Miami", because no catalog location has been chosen yet.

### Inputs
- **Stroke:** 1px Graphite, shifting to Golden Hour Amber on focus.
- **Fill:** Charcoal.
- **Radius:** 8px (`rounded-shape-sm`) when the field is not the full prompt card.
- **Height:** 40px (`h-control-md`).
- **Placeholder:** Slate.

### Status chip
- **Shape:** Pill.
- **Labels:** "Started", "Needs answer", "Schedule collected", "Drafting", "Draft", "Approved", "Failed". These words are what the user reads. The screen derives one step from the plan's stored stage, its schedule status, and whether a card search is running (`planStepOf` in `frontend/src/api/planStep.ts`): `started`, `gathering_schedule`, `schedule_collected`, `schedule_confirmed`, `gathering_draft`, `draft_submitted`, `approved`, and `failed`.

## 5. Layout Principles

### Shell
- **Frame:** Desktop first at 1440px. From 840px the sidebar stays on the left and the session drawer sits beside the page, unless that would leave the page under 360px, and then the drawer opens over it. From 600px to 840px the sidebar is the 64px icon rail and the session drawer opens over the page. Under 600px the sidebar is a menu opened from a top bar, and the session drawer is a round button in the corner that opens a full screen sheet.
- **Main column, home:** Centered, max width 760px, content vertically centered.
- **Main column, plans:** Full width of the remaining area, with 32px padding from the sidebar and the window edge.
- **Plan cards:** On the grid, one card per row on 4 columns, two on 8 columns, three on 12 columns, and four once the page is 1200px wide. The gap is the grid gutter.

### Grid
- **Columns:** Page sections sit on a grid of 4, 8 or 12 equal columns, picked by the width of the page area (the space left after the sidebar and the session drawer), not by the browser window. Under 600px the page has 4 columns, from 600px it has 8, and from 840px it has 12. These are the Material Design 3 window size classes: compact, medium, and expanded (large from 1200px and xlarge from 1600px keep 12 columns).
- **Gutter:** 16px between columns on 4 columns, 24px on 8 and 12 columns.
- **Window margin:** 16px when compact, 24px when medium, 32px from expanded.
- **Page width cap:** 1280px for Plans, Plan, and Gear. 1024px for settings. 768px for a centered text column.
- **Cards:** A card takes `col-span-4`, which is the full row on 4 columns, a half on 8, and a third on 12.
- **Implementation:** `layout-grid` and the `page-*` variants in `frontend/src/index.css`. The rule is "Frontend layout grid and scales" in `CLAUDE.md`.

### Whitespace
- **Base unit:** 4px. Spacing moves in whole 4px steps.
- **Inside a card or row:** 16px.
- **Between the headline and the prompt:** 24px.
- **Page padding:** The window margin above (16, 24, or 32px).

### Shape and size
- **Corner radius:** 4px for badges, 8px for buttons, inputs, and rows, 12px for cards and menus, 16px for dialogs and the session composer. Pills and circles are fully round.
- **Control height:** 32px for an icon button in a dense row, 40px for a button, input, or select, 48px for a main call to action.
- **Touch target:** 48px on a touch screen. A smaller control keeps its look and gets an invisible 48px tap area.
- **Home screen:** Large empty areas above and below the prompt. The footer is one muted line at the bottom: "Locations are chosen from a curated Miami catalog."

### Alignment
- **Home:** Centered column. Headline and prompt are left-aligned inside that column.
- **Plans:** Left-aligned rows. Dates and status chips align to the right edge of the row.
- **Depth:** Mostly flat. Surfaces change color and borders are 1px Graphite. A surface that floats above the page gets one of three named shadows: raised for a card, floating for a menu or tooltip, overlay for a dialog or a panel that slides over the page. A selected element gets the amber glow, such as the one behind the prompt card.
- **Layers, lowest to highest:** base (a background canvas), raised, sticky, drawer, sidebar, dialog, menu, snackbar, tooltip.
- **Motion:** 150ms for a small change, 250ms for a card or menu, 350ms for a side panel.
