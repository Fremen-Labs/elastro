# Elastro Vue GUI UX/UI Uplift Backlog

| Field | Value |
|---|---|
| Date | 2026-11-30 |
| Scope | In-repo Vue GUI at `packages/gui` only (build output `elastro/gui/`). Marketing site `elastro.fremenlabs.com` is out of scope. |
| Bar | Hawkins **Professional** density with selective **Consumer** dark-shell cues. SpaceX/FAANG ops-console: honest loading, semantic health, keyboard-complete destructive flows, no blank walls. |
| Constraint | Incremental PRs. Do not rewrite the GUI. Do not hide or skip `gold-*`, `.` system indices, or leftover snapshot repositories in any list or fix path — warn, then still show them. |

---

## 1. Executive verdict

The shell is a real ops console, not a prototype: dark-first tokens in `style.css`, shared `PageHeader` / `StatusBadge` / `AlertBanner` / `EmptyState`, Dashboard browse-cards, and a Health tab that actually runs assess/fix. It is **not** yet at the SpaceX/FAANG ops-console bar. Cluster Detail mega-stats are clipped to an undefined `--gradient-accent` (numbers can render invisible); ES green is wired to a non-existent `--teal` in several legends; destructive fix/CLI paths still use `window.confirm` / `alert` with no focus trap; Mapping Builder is a Tailwind-class dump on a no-Tailwind codebase and deploys to `state.clusters[0]` without a picker. **Current grade: C+.** Close the P0s and primary-surface P1s and this becomes a B / B+ professional console without a rewrite.

---

## 2. Method

**Skills applied (in order):**

1. `.grok/skills/elastro-gui-netflix-ux/SKILL.md` + `references/netflix-hawkins-synthesis.md`
2. `.grok/skills/elastro-gui-design-tokens/SKILL.md`
3. `.grok/skills/elastro-gui-vue/SKILL.md`
4. `~/.grok/skills/vue-netflix-patterns/SKILL.md` + `references/netflix-frontend-principles.md`

**Files read:**

- Shell: `packages/gui/src/App.vue`, `store.ts`, `router/index.ts`, `style.css`, `main.ts`, `env.d.ts`
- Views: `Dashboard.vue`, `ClusterDetail.vue`, `Settings.vue`, `Documentation.vue`, `MappingBuilder.vue`
- UI: `components/ui/{PageHeader,StatusBadge,AlertBanner,EmptyState}.vue`
- Health: `components/health/{HealthPanel,HealthScore,FindingDetailPanel}.vue`, `utils/health.ts`, `types/health.ts`
- Docs: `components/docs/{CLIDocs,APIDocs}.vue`, `components/CodeBlock.vue`
- Composable: `composables/useMappingSchema.ts`
- Auth context (read-only, not in scope to change): `elastro/server/__init__.py` (`/auth/claim` cookie), `tests/unit/server/test_gui_auth.py`

Auth note: production GUI auth is an HttpOnly cookie from `/auth/claim`, with `axios.defaults.withCredentials = true`. Do **not** put the session token back on `?token=` (the Vue skill is stale vs `test_gui_claim_url_does_not_embed_session_token`).

---

## 3. Prioritized backlog

| ID | Pri | Surface | Item | Suggested PR slice |
|---|---|---|---|---|
| UX-1 | P0 | ClusterDetail, HealthPanel, CLI proxy | Replace native `confirm()` / `alert()` with an in-app ConfirmDialog; warn on `.` **and** `gold-*` without hiding them | `components/ui/ConfirmDialog.vue` + wire three call sites |
| UX-2 | P0 | App.vue, all API views | Unauthenticated / 401 is optimistic (`authenticated: true`) and non-blocking | App-level session gate + 401 copy/retry |
| UX-3 | P0 | `style.css`, ClusterDetail, Settings, Docs, MappingBuilder | Undefined `--teal` / `--gradient-accent`; ES green mapped off-token; brand red on non-CTA chrome | Token aliases + replace call sites; no health→`--primary` |
| UX-4 | P0 | ClusterDetail modal, MappingBuilder modal | No `role="dialog"`, Escape, focus trap, or `focus-visible` on metric cards | Shared dialog behavior on existing overlays |
| UX-5 | P1 | ClusterDetail `/cluster/:name` | PageHeader missing on load/error/Health tab; 0-index `NaN%` bar; swallowed unhealthy-index errors | Cluster chrome + safe bar + AlertBanner |
| UX-6 | P1 | Dashboard `/` | Unstable table reads `idx.status` (API sends `docs`); health-dot vs StatusBadge; error has no retry | Table schema + StatusBadge + retry action |
| UX-7 | P1 | HealthPanel | Error vs empty vs loading; ad-hoc empty copy; sparkline uses `--primary`; Apply Fix always hits `affected_resources[0]` | EmptyState + finding-row skeletons + index picker |
| UX-8 | P1 | App.vue nav | `<button>` nav (no cmd-click); cluster routes un-highlighted; no skip-link | `router-link` + cluster-active + skip-link |
| UX-9 | P1 | MappingBuilder deploy | Deploys to `state.clusters[0]`; no fetch if Dashboard was never opened; no AlertBanner / confirm | Cluster select + `apiBase` + ConfirmDialog |
| UX-10 | P2 | MappingBuilder | Fake Tailwind classes, gradient title, custom empty, hex type colors | PageHeader + real scoped layout + tokens |
| UX-11 | P2 | Settings `/settings` | Dead “Map Connection”; “Pinging clusters…” not skeleton; leftover `--teal` CSS; generic 401 | Wire CTA, skeleton, delete dead CSS |
| UX-12 | P2 | Documentation `/docs` | No PageHeader; nested `<main class="main-content">`; `--teal` glow/gradient | PageHeader + one scroll root + tokens |
| UX-13 | P2 | ClusterDetail terminal | 75vh terminal, wrong “indices list” copy, `v-html`, no reduced-motion | Density, copy, motion, ANSI sanitization |
| UX-14 | P2 | store.ts + views | `clusters: any[]`; duplicate `.page-header` / `.error-banner` CSS | Typed `Cluster` + delete unused scoped copies |
| UX-15 | P3 | ClusterDetail, MappingBuilder, Docs, CodeBlock | Remaining motion ignores `prefers-reduced-motion` | Global reduce + drop bounce on chips |
| UX-16 | P3 | CodeBlock, docs heroes | Hardcoded hex syntax colors; mac-window dots; gradient titles | Tokenize highlighter; keep dots optional |

---

## 4. Item details

### UX-1 — ConfirmDialog for destructive mutations (P0)

**Current evidence**

- `packages/gui/src/views/ClusterDetail.vue` `executeFix` (lines 71–78, 86–93, 105–108): `window.confirm` for reduce-replicas / generic mutate; `alert()` for dry-run, failure, and thrown errors. System warning only if `indexName.startsWith('.')` — **`gold-*` gets the generic one-liner**.
- Same file `executeCommand` (lines 230–233): CLI 409 uses `window.confirm` for destructive argv.
- `packages/gui/src/components/health/HealthPanel.vue` `applyFix` (lines 316–343): `window.confirm(\`Apply ${action}${target}?\`)` then `alert()` for dry-run/failure. No `.` / `gold-*` warning at all. Apply/Preview always pass `finding.affected_resources[0]` (lines 510–519).
- Skill (`elastro-gui-netflix-ux` §6) allows native `confirm()` *until a modal exists*. That modal does not exist under `components/ui/`.

**Target UX**

- Shared `ConfirmDialog` (Hawkins professional): title, body, resource chip (`value-chip` + mono), safety tone (`warning` vs `destructive`), Cancel / Confirm. Preview/dry-run results go to `AlertBanner`, not `alert()`.
- Copy must name the index/repo. If the name starts with `.` **or** `gold-`, extra caution paragraph (auto_expand_replicas / system data). **Do not filter those rows out of the unhealthy list, findings, or snapshot repo list.** Leftover snapshot repos stay visible; if a future action targets a repo, the dialog shows its name/type.

**Acceptance criteria**

- Zero `window.confirm` / `alert` in `packages/gui/src`.
- Keyboard: initial focus on Cancel (destructive) or Confirm (preview); Escape and overlay click dismiss without mutating; `role="dialog"` `aria-modal="true"`.
- Confirming `reduce_replicas` on `.kibana*` and on `gold-metrics-*` both show the extra warning and still allow proceed.
- Dry-run preview renders in an `AlertBanner variant="info"` (or dialog body), not a browser alert.

**Risk**

- Low. Overlay already exists in ClusterDetail/MappingBuilder; this is a primitive + three call sites. Do not change HTTP `force` / `dry_run` contracts in this PR.

---

### UX-2 — Session / 401 operator gate (P0)

**Current evidence**

- `packages/gui/src/store.ts`: `authenticated: true` by default.
- `packages/gui/src/main.ts`: 401 interceptor flips `authenticated` to `false` but does not stop the view.
- `packages/gui/src/App.vue` lines 45–48: token warning is a sidebar `role="status"` only after that flip. Main `router-view` stays interactive.
- Dashboard maps 401 to a usable string (`Dashboard.vue` line 28). Settings maps *all* failures to `"Failed to load cluster details."` (`Settings.vue` line 33). HealthPanel surfaces `detail` or a generic assess error; after failure `hasLoaded` is false so the findings card is a blank title (`HealthPanel.vue` 452–461). MappingBuilder deploy 401 becomes `"Network error occurred."`

**Target UX**

- Treat missing/invalid session as a first-class empty/error path (Hawkins “never a blank wall”).
- On `!state.authenticated`, replace main content with `EmptyState` + `AlertBanner variant="error"`: “No GUI session. Launch via `elastro gui`.” Do not keep forms/fix buttons enabled.
- Keep cookie auth. Do not serialize the session token into the hash URL.

**Acceptance criteria**

- Cold open of `http://127.0.0.1:<port>/` without claiming shows the gate on first 401, not a Dashboard of zeroes plus a tiny sidebar note.
- Settings / Mapping Builder / Health use the same 401 sentence as Dashboard.
- Retry control re-runs the failed fetch after the operator launches a session (cookie present).
- Sidebar warning can remain as a persistent cue; it is not the only cue.

**Risk**

- Medium: first-paint race (child `onMounted` fetch vs interceptor). Gate on interceptor + `v-if` around `router-view`, not on a guessed initial `authenticated: false` that would flash the gate on every legitimate load.

---

### UX-3 — Undefined tokens and health vs brand (P0)

**Current evidence**

- `packages/gui/src/style.css` `:root` defines `--health-green/yellow/red/offline`, `--success`, `--warning`, `--destructive`. It does **not** define `--teal` or `--gradient-accent`.
- `ClusterDetail.vue` `.mega-stat` (lines 682–691): `background: var(--gradient-accent); -webkit-text-fill-color: transparent` — invalid background + transparent fill **hides the node/index/ILM counts**.
- `.dot.green` and `.status-good` use `hsl(var(--teal))` (lines 742–759). Index health *bar* correctly uses `--health-green` (line 345) while the legend dots do not — green looks missing next to yellow/red.
- Settings leftover `.health-green` / `.success-banner` (`Settings.vue` 355–432) and docs/mapping titles (`CLIDocs.vue` 567–579, `APIDocs.vue` 467–479, `MappingBuilder.vue` 250–254, `Documentation.vue` 65) all reference `--teal`.
- Health trend sparkline uses brand red: `HealthPanel.vue` `.sparkline { color: hsl(var(--primary)); }` (line 665). Skill: `--primary` is CTAs/nav only.
- `StatusBadge.vue` pulse keyframes always use `--health-red`, including `offline`.

**Target UX**

- Single token source in `style.css`. Alias `--teal` → `--success` / `--health-green` **or** delete `--teal` and replace every call site.
- Mega-stats: solid `--foreground` (professional density). No gradient text on metrics.
- ES health: only `--health-*`. Brand `--primary` only on primary buttons and nav active bar.

**Acceptance criteria**

- `rg --teal|--gradient-accent` under `packages/gui/src` is empty (or both exist in `:root` and light override).
- Cluster Detail metric numbers are visible in dark and light.
- Green legend dots match the health bar (`--health-green`).
- Sparkline and status pulse use health/success tokens, not `--primary`, except actual CTAs.

**Risk**

- Low. Visual-only. Do not remap yellow/red health onto `--primary`.

---

### UX-4 — Dialog keyboard and focus (P0)

**Current evidence**

- ClusterDetail overlay (`ClusterDetail.vue` 444–456): click-self to close, close button has `aria-label`, **no** `role="dialog"`, **no** Escape, **no** focus trap. Tab can leave the modal into the terminal.
- `.interactive-card` (1134–1152) has hover/active, **no** `:focus-visible` (Dashboard cluster links do).
- MappingBuilder modal (`MappingBuilder.vue` 220–245): `autofocus` on a `v-if` input (unreliable), overlay does not click-to-close, no Escape. `rg Escape|aria-modal|role="dialog"` in `packages/gui` is empty.
- Docs tab triggers and MappingBuilder icon buttons have no `:focus-visible`.

**Target UX**

- Hawkins professional: `focus-visible` 2px `--ring` offset 2px on every interactive control.
- One dialog contract (shared with UX-1): `role="dialog"` `aria-modal="true"` labelled by title, focus moves in on open, restore on close, Escape cancels.

**Acceptance criteria**

- Tab cycle stays inside an open Cluster Detail / Mapping / Confirm dialog.
- Escape closes without mutation.
- Metric cards show a ring on keyboard focus and activate with Enter/Space (they are already `<button>`s).
- `prefers-reduced-motion: reduce` disables `.animate-zoom-in`.

**Risk**

- Low if UX-1 lands the primitive first; otherwise add Escape + `role="dialog"` to the existing ClusterDetail overlay in this slice.

---

### UX-5 — ClusterDetail page anatomy (P1)

**Current evidence**

- `PageHeader` is inside `v-else-if="details"` (`ClusterDetail.vue` 310–315). Loading shows four skeleton cards with **no cluster name**. Error shows `AlertBanner` only — no header, no retry. Health tab (`v-if="activeView === 'health'"`) never shows the cluster `PageHeader`; `HealthPanel` titles the page “Cluster Health”.
- Index bar (343–354) divides by `details.indices.total` with no guard. Inventory already has `indices.green` (`types/health.ts` `ClusterInventorySummary`); the view recomputes `total - red - yellow` and can `NaN%` when total is 0.
- Unhealthy fetch (`fetchUnhealthyIndices` 64–66) `console.error`s and leaves the modal with no banner. After load, `unhealthyIndices.length === 0` renders **no** empty diagnostics copy.
- Modal `max-width: 500px` (1056) is too tight for `gold-*` / long backing-index names plus fix buttons.
- Metric card hover uses `--primary` border (1146), not `--ring` as the browse-card rule specifies.

**Target UX**

- Page anatomy on every state: `PageHeader` (title = cluster name from route, host as `value-chip` when known) → `AlertBanner` → content / skeleton / `EmptyState`.
- Health tab keeps that header; `HealthPanel` becomes a section, not a second page title.
- Bar uses `indices.green/yellow/red` with `total === 0` → empty track + “No indices” copy. Still list every unhealthy name the API returns (including `gold-*` and `.` system indices).

**Acceptance criteria**

- Loading, error, overview, and health all show the cluster title.
- Error banner includes Retry.
- Total 0 indices: no `NaN`, no divide-by-zero.
- Unhealthy fetch failure: `AlertBanner` inside the modal. Zero unhealthy: explicit empty copy, not a blank modal.
- Modal wide enough for long index names (`min(40rem, 90vw)` or similar).

**Risk**

- Medium layout churn in a 1.1k-line SFC. Do not extract the terminal in this PR.

---

### UX-6 — Dashboard unstable table, badges, retry (P1)

**Current evidence**

- `elastro/server/routes/clusters.py` unstable payload: `index`, `health`, `docs` — **no** `status`.
- `Dashboard.vue` 141–155: columns Name / Health / Status, cell `{{ idx.status }}` (always empty). Health uses `.health-dot` + `healthColor()`, not `StatusBadge`. Red text uses `--destructive` (aligned) but skips the shared badge.
- Error `AlertBanner` has no retry; `fetchClusters` exists but is only called from `onMounted`.
- Score pill uses `scoreColor` (correct health tokens). Failed score is `null` and the pill vanishes — operator cannot tell “score unavailable” from “still loading” once `loadingScores` is false.

**Target UX**

- Table: Name, Health (`StatusBadge`), Docs (`value-chip`). Keep every unstable index the API returns (`gold-*`, `.security`, leftover backing indices).
- Error banner action: Retry → `fetchClusters`.
- Score miss: muted `—` pill, not a hole.

**Acceptance criteria**

- No blank Status column.
- Keyboard: cluster card ring already exists; table is inside the link (acceptable) — do not nest buttons.
- 401 still uses the existing token sentence (complements UX-2).

**Risk**

- Low. Do not add client-side filters that drop system/gold indices to “clean up” the alert list.

---

### UX-7 — HealthPanel loading / empty / fix target (P1)

**Current evidence**

- Findings card (`HealthPanel.vue` 452–525): busy → three `.skeleton-text` lines (not finding-row geometry); `hasLoaded && openFindings.length === 0` → `<p>No open findings…</p>` not `EmptyState`; `!hasLoaded && error` → title only (blank wall).
- `finding.detail` is always printed (line 501) **and** `FindingDetailPanel` already falls back to `finding.detail` — duplicate body when expanded.
- Sparkline color `--primary` (see UX-3). Inventory warn rows always `--health-yellow` even when indices are red (626–628).
- Apply Fix / Preview always `affected_resources[0]` with no picker and no system/gold copy (owned with UX-1, but the picker belongs here).

**Target UX**

- Loading: skeleton articles matching `.finding-row` height.
- Empty healthy: `EmptyState` (“No open findings”).
- Error: `AlertBanner` is enough; do not show an empty findings list.
- Expanded finding: `FindingDetailPanel` only; drop the extra `<p class="finding-detail">`.
- If `affected_resources.length > 1`, select the resource (include `gold-*` / `.` names). Confirm copy lives in UX-1.

**Acceptance criteria**

- No blank findings card on error or first paint.
- Healthy cluster shows EmptyState, not a muted paragraph.
- Operator can apply a preview/fix to a non-first affected index.
- Disk/heap bars already use `--health-*` — keep that; sparkline follows UX-3.

**Risk**

- Low. Do not change assess API or catalog matching in this PR.

---

### UX-8 — Sidebar navigation and skip-link (P1)

**Current evidence**

- `App.vue` 32–42: nav items are `<button @click="navigate">` with `route.path === item.path`. `/cluster/:name` matches nothing — Dashboard is not active, operator loses place.
- Buttons are not `router-link`: no cmd/ctrl-click, no middle-click, no status-bar URL.
- No skip-link to `#main`. `<main>` has no `id`.
- Token warning (UX-2) is correctly pinned at the bottom; this item is navigation, not auth.

**Target UX**

- `router-link` with `aria-current="page"`. Dashboard is active for `/` **and** `/cluster/*`.
- Skip link: “Skip to main content” focusing `main#main-content`.
- Keep glass sidebar, 3px `--primary` active bar, `--nav-active-bg` (already correct).

**Acceptance criteria**

- Keyboard tab: skip-link → nav links → main.
- Cluster Detail: Dashboard item active.
- Cmd-click Dashboard/Docs/Settings/Mapping opens a new hash URL.

**Risk**

- Low. Hash router; paths stay as they are.

---

### UX-9 — Mapping Builder deploy target (P1)

**Current evidence**

- `MappingBuilder.vue` `deployTemplate` (59–91): if `state.clusters.length === 0`, status message “select a cluster first” — **there is no cluster selector** and this view never fetches clusters. Deep-link to `/#/mapping-builder` is always empty until Dashboard/Settings ran.
- Deploy always uses `state.clusters[0].name`. Multi-cluster operators silently hit the wrong cluster.
- POST `/api/cluster/${clusterName}/cli` without `apiBase` or `encodeURIComponent` (ClusterDetail uses both).
- Success/error is an ad-hoc colored div, not `AlertBanner`. No confirm before `template create`.
- Fake Tailwind on the status div (`bg-teal-900/20 text-teal-400`) does nothing (no Tailwind in `package.json`).

**Target UX**

- On mount, fetch `/api/clusters` (same as Dashboard). `<select>` of cluster names (host in `value-chip`).
- ConfirmDialog (UX-1) before deploy: cluster + template pattern. Then `AlertBanner`.
- Use `apiBase` + `encodeURIComponent`.

**Acceptance criteria**

- Deep-link to Mapping Builder lists clusters or shows EmptyState → Settings.
- Operator must choose a cluster when more than one exists; never implicitly `clusters[0]`.
- 401 uses the shared token sentence.

**Risk**

- Medium: CLI proxy `template create` is a real mutation. Confirm is mandatory. Do not add a “skip gold templates” filter.

---

### UX-10 — Mapping Builder visual contract (P2)

**Current evidence**

- Ad-hoc `<header class="page-header">` (lines 96–99), not `PageHeader`. Title is gradient `--primary` → `--teal` (250–254) with no `font-size` except missing `text-3xl`.
- Template classes `flex`, `px-6`, `text-3xl`, `bg-muted/20`, `border-border/40`, `text-teal-300/90` are **not** in `style.css` (only a handful of `w-*` / `mt-*` utilities). Field header/actions therefore do not lay out as a row.
- Empty fields: custom dashed box (166–169), not `EmptyState`.
- Type colors: `.type-date { color: #8b5cf6 }`, numeric types `#eab308` (346–347). `.type-text` uses `--destructive` (brand-adjacent red for a field type).
- Nested-field modal is a one-off (fold a11y into UX-4).

**Target UX**

- `PageHeader` + two-column scoped grid (already `.builder-layout`). Replace fake utilities with scoped flex for `.field-item-header`.
- Type chips: tokenized (e.g. `--info` / `--health-yellow` / `--muted-foreground`), never `--destructive` for `text`.
- EmptyState CTA: focus the add-field input.

**Acceptance criteria**

- No gradient text on the page title.
- Field row: name | type chip | actions on one line.
- `rg text-3xl|bg-teal|flex-1|px-6` in this file is gone or backed by real CSS.

**Risk**

- Visual-only if UX-9 already landed deploy. Ship after UX-3 so `--teal` is gone.

---

### UX-11 — Settings managed-cluster grid (P2)

**Current evidence**

- “Map Connection” (`Settings.vue` 142) is a non-submitting `<button>` with no `@click`.
- Loading: `<div class="loader mt-4">Pinging clusters...</div>` (117) — not `.skeleton*`.
- Cards are not browse-cards (no hover lift / chevron / `router-link` to `/cluster/:name`). Host is not a `value-chip`.
- Dead CSS: `.page-header`, `.error-banner`, `.success-banner`, `.health-chip`, `.health-green` using `--teal` (219–432) after the template already uses `PageHeader` / `AlertBanner` / `StatusBadge`.
- 401 copy is generic (UX-2). Success banner never dismisses.

**Target UX**

- Entire cluster card is a `router-link` to Cluster Detail (browse-card). Drop or replace “Map Connection” with “Open cluster”.
- Skeleton grid matching card geometry.
- Delete unused scoped CSS. Optional: auto-dismiss success after ~4s.

**Acceptance criteria**

- No dead button.
- Loading never shows the word “Pinging” in a blank area.
- `rg --teal` in this file is empty.

**Risk**

- Low. Do not add cluster delete in this PR (no API review here).

---

### UX-12 — Documentation pages (P2)

**Current evidence**

- `Documentation.vue`: no `PageHeader`; decorative `.bg-glow` using `--primary` and `--teal`; tab triggers have hover/active but no `:focus-visible`.
- `CLIDocs.vue` / `APIDocs.vue`: nested `<main class="main-content">` inside App’s `<main class="main-content">`. Scroll spy `querySelector('.main-content')` happens to hit App’s scroller, but nested `<main>` is invalid landmark structure. Custom 3rem gradient `h1` instead of `PageHeader`.
- `--teal` on `.text-accent` and `.gradient-text`.

**Target UX**

- Documentation view: `PageHeader` (eyebrow “Reference”, title “Documentation”) then tabs then CLI/API body.
- One `<main>` in the app. Docs inner root is a `<div>`. Keep in-page section nav.
- Drop full-viewport glow (professional density). Tokenize accent to `--info` or `--health-green`, not brand red on body titles.

**Acceptance criteria**

- Landmark: a single `main`.
- Keyboard-visible tab triggers.
- Version badge may stay (1.14.3); do not sync the marketing site.

**Risk**

- Scroll-spy can break if the selector changes; bind explicitly to App’s scroller or a docs ref.

---

### UX-13 — ClusterDetail embedded CLI (P2)

**Current evidence**

- `.terminal-body` height `75vh` / `min-height: 500px` (`ClusterDetail.vue` 937–938) dominates the professional layout (metrics become a preface to a full-screen terminal).
- Seed copy: `Type a command (e.g., "indices list")` (line 177) but `commandTree` root is `index`, not `indices`.
- Output: `<pre v-html="item.text">` from `AnsiUp.ansi_to_html` (188–194, 422). XSS surface on CLI output.
- Chips: large, brand-red, bounce hover (`cubic-bezier` 0.175…), no `:focus-visible`, no reduced-motion.
- Terminal canvas `hsl(240 10% 4%)` and prompt `hsl(var(--teal))`. Cursor blink (1010–1017) ignores reduced-motion.

**Target UX**

- Terminal ~320–400px default, expandable. Professional density; metrics stay the hero.
- Seed example: `index list`. Destructive chips already use `--destructive` — keep.
- ANSI: keep color, escape HTML (`ansi_up` `escape_html` / equivalent) before `v-html`, or render text if no ANSI.
- Motion: no bounce; blink off under reduced-motion. Prompt uses `--success` / `--health-green`.

**Acceptance criteria**

- First screen of Cluster Detail shows four metric cards without scrolling past a 75vh hole on a 13" laptop.
- `indices list` does not appear as the taught example.
- Reduced-motion: no blink, no chip translateY.

**Risk**

- Do not widen the CLI allowlist. Do not hide snapshot/repo commands from chips.

---

### UX-14 — Types and leftover duplicate CSS (P2)

**Current evidence**

- `store.ts`: `clusters: [] as any[]`. Vue skill: store types the Cluster shape.
- `ClusterDetail.vue` `details = ref<any>(null)`, `unhealthyIndices = ref<any[] | null>(null)` despite `ClusterInventorySummary` already living in `types/health.ts`.
- Duplicate unused rules: ClusterDetail `.page-header`, `.error-banner`, `.loader-container`; Settings `.page-header`, `.alert`, `.error-banner`, `.health-chip`; global `.card:hover` lifts **non-interactive** stat cards (skill: browse-card hover only for navigable rows).

**Target UX**

- `types/cluster.ts` (or extend `types/health.ts`): `ClusterSummary` for the Dashboard list (`name`, `host`, `health`, `index_count`, `largest_index`, `unstable_indices`).
- Hover lift only on `.cluster-link` / `.interactive-card`, not every `.card`.
- Delete CSS whose selectors are not in the template.

**Acceptance criteria**

- `vue-tsc -b` clean with `clusters` typed.
- No unused `.error-banner` / `.page-header` blocks in views that already import the primitives.
- Stat cards do not translate on hover.

**Risk**

- Low. Incremental typing; leave axios `err: any` for a later pass if it explodes the PR.

---

### UX-15 — Reduced motion leftovers (P3)

**Current evidence**

- Honored today: App route fade, `.animate-fade-in`, skeleton shimmer, StatusBadge pulse, HealthPanel spinner.
- Not honored: ClusterDetail zoom-in, health-bar `width 1s`, chip bounce, cursor blink, MappingBuilder `.fluid-hover` / `.tactile-btn`, docs `fade-in 0.5s`, CodeBlock has none.

**Target UX**

- Global `prefers-reduced-motion: reduce` in `style.css`: `animation: none`, `transition-duration: 0.01ms` on `*`, then re-enable nothing that is decorative.
- Keep health pulse **off** under reduce (already).

**Acceptance criteria**

- OS “reduce motion” on: no blink, no card bounce, no zoom-in, skeletons static (already).

**Risk**

- None. Do this after UX-4/UX-10/UX-13 so those PRs do not reintroduce motion.

---

### UX-16 — CodeBlock and docs chrome polish (P3)

**Current evidence**

- `CodeBlock.vue` window dots: `rgba(239, 68, 68, 0.8)` etc. (188–190). Highlighter: `#2dd4bf`, `#f472b6`, `#60a5fa`, … (261–271). Font `'JetBrains Mono'` is not loaded (global `--font-mono` is).
- Docs heroes: 3rem gradient titles, consumer glow (UX-12). Copy button has no `:focus-visible`.

**Target UX**

- Highlighter colors as CSS variables on `.code-block` (dark-first). Dots may stay as a restrained consumer cue, but map to `--health-red/yellow/green` so they are not a third palette.
- `font-family: var(--font-mono)`. Copy control uses `.focus-ring` / `:focus-visible`.

**Acceptance criteria**

- No raw `#rrggbb` in `CodeBlock.vue` scoped CSS.
- Copy is keyboard-visible.

**Risk**

- None. Docs content (CLI flags, TTY notes) stays as-is.

---

## 5. Suggested PR DAG

```
UX-3 tokens ─────────────────────────────────┐
  │                                           │
  ├─ UX-1 ConfirmDialog ─ UX-4 dialog a11y ─┤
  │         │                                 │
  │         ├─ UX-5 ClusterDetail anatomy     │
  │         ├─ UX-7 HealthPanel empty/fix     │
  │         └─ UX-9 Mapping deploy            │
  │                                           │
  ├─ UX-10 Mapping visual                     │
  ├─ UX-11 Settings                           │
  ├─ UX-12 Docs                               │
  └─ UX-13 Terminal ── UX-15 motion ── UX-16
UX-2 401 gate          (independent)
UX-6 Dashboard table   (independent)
UX-8 Nav / skip-link   (independent)
UX-14 types / dead CSS (independent; after UX-11 if it deletes Settings CSS)
```

**Can ship in parallel on day one:** UX-3, UX-2, UX-6, UX-8, UX-14 (types only).

**Must sequence:** UX-1 before UX-4/5/7/9 (shared dialog). UX-3 before any PR that still references `--teal`. UX-15 last among motion-touching slices.

**Suggested PR titles (one concern each):**

1. `gui(tokens): define health aliases; stop invisible mega-stats` (UX-3)
2. `gui(ui): add ConfirmDialog; retire window.confirm/alert` (UX-1)
3. `gui(a11y): dialog focus trap, Escape, card focus-visible` (UX-4)
4. `gui(session): block main chrome on 401` (UX-2)
5. `gui(cluster): PageHeader on all ClusterDetail states; safe health bar` (UX-5)
6. `gui(dashboard): unstable table schema + retry` (UX-6)
7. `gui(health): EmptyState, skeletons, resource picker` (UX-7)
8. `gui(nav): router-link, cluster-active, skip-link` (UX-8)
9. `gui(mapping): cluster picker + confirm deploy` (UX-9)
10. `gui(mapping): PageHeader and real layout CSS` (UX-10)
11. `gui(settings): wire cluster cards; delete dead CSS` (UX-11)
12. `gui(docs): PageHeader, single main, drop glow` (UX-12)
13. `gui(cli): denser terminal, index list copy, sanitize ANSI` (UX-13)
14. `gui(types): ClusterSummary; scoped hover` (UX-14)
15. `gui(motion): global reduced-motion` (UX-15) + CodeBlock tokens (UX-16) if still small

Build for every GUI PR: `cd packages/gui && npm run build` (writes `elastro/gui/`). Commit hashed assets with source.

---

## 6. Out of scope

- Marketing site `elastro.fremenlabs.com` (not updated by `packages/gui` builds).
- CLI command behavior, PyPI, pipx packaging.
- Lima / live cluster state, health rule thresholds, remediation catalog membership.
- Re-introducing `?token=` in the GUI URL (cookie claim is the auth contract).
- Rewriting ClusterDetail into multiple routes, replacing Vuex/Pinia (there is none), adding Tailwind, or hiding `gold-*` / `.` / leftover snapshot repos to make dashboards “cleaner”.
- Backend force/dry-run policy changes (already enforced in `elastro/server/routes/indices.py` / health routes). GUI PRs consume that contract; they do not relax it.
