// AI decision-support UI: site-readiness recommendation, supervisor sign-off,
// personalised coach and cohort insights. All agent output arrives as codes +
// parameters and is translated here, so it works in every UI language with or
// without a language model.
import { api, get, post } from "../../api/client";
import type {
  AiItem, AiNarrative, AiStatus, CoachFeedback, CohortInsights, DemoStatus, MyReadiness, ReadinessAssessment, ReadinessRow, StoredAssessment, Verdict,
} from "../../api/types";
import { currentLanguage, exists, t } from "../../i18n";
import { h, toast } from "../dom";
import type { Screen } from "../router";
import { errorText, formatDate, outcomeLabel, page, pageHeader } from "./common";

const VERDICTS: Verdict[] = ["ready", "supervised", "not_ready", "insufficient_evidence"];
const tx = (k: string, o?: Record<string, unknown>) => (exists(k) ? t(k, o) : k);
const concept = (c: string) => tx(`concept.${c}`);
const variantName = (v: unknown) => (v ? t("ai.variantName", { id: String(v) }) : "—");
const list = (xs: string[]) => xs.join(", ");

/** replaceChildren() that skips optional (null) sections. */
function setChildren(el: Element, ...kids: (Node | string | null)[]): void {
  el.replaceChildren(...kids.filter((k): k is Node | string => k !== null));
}

/** Turn raw agent parameters into display-ready interpolation values. */
function displayParams(p: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = { ...p };
  if (Array.isArray(p.concepts)) out.concepts = list((p.concepts as string[]).map(concept));
  if (typeof p.concept === "string") out.concept = concept(p.concept);
  if (typeof p.titleKey === "string") out.mission = tx(p.titleKey);
  if ("variant" in p) out.variant = variantName(p.variant);
  if (Array.isArray(p.variants)) out.variants = list((p.variants as string[]).map(variantName));
  return out;
}

export function aiItemText(group: string, item: AiItem): string {
  return tx(`ai.${group}.${item.code}`, displayParams(item.params));
}

export const VERDICT_ICON: Record<Verdict, string> = { ready: "✅", supervised: "⚠️", not_ready: "⛔", insufficient_evidence: "⏳" };

export function verdictBadge(v: Verdict | null | undefined, id?: string): HTMLElement {
  return h("span", { class: `badge verdict ${v ?? "none"}`, "data-verdict": v ?? "", id }, v ? `${VERDICT_ICON[v]} ${t(`ai.verdict.${v}`)}` : "—");
}

function meter(score: number, cls = ""): HTMLElement {
  const bar = h("span", { class: `meter-fill ${cls}` });
  bar.style.width = `${Math.max(0, Math.min(100, score))}%`;
  return h("span", { class: "meter", role: "meter", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(score) }, bar);
}

function bullets(items: string[], cls = ""): HTMLElement {
  return h("ul", { class: `ai-list ${cls}` }, ...items.map((s) => h("li", {}, s)));
}

export function narrativePanel(n: AiNarrative | null | undefined): HTMLElement | null {
  if (!n) return null;
  return h(
    "section",
    { class: "panel ai-narrative", "data-testid": "ai-narrative" },
    h("h3", {}, "✦ ", t("ai.narrative.title")),
    h("p", {}, n.summary),
    n.points.length ? bullets(n.points) : null,
    h("p", { class: "muted small" }, t("ai.narrative.note", { model: n.model })),
  );
}

function trendBars(trend: ReadinessAssessment["evidence"]["trend"]): HTMLElement | null {
  if (!trend.length) return null;
  return h(
    "div",
    { class: "trend-bars", "aria-label": t("ai.trend") },
    ...trend.map((p) => {
      const bar = h("span", { class: `trend-bar ${p.critical ? "crit" : p.outcome === "mastery" || p.outcome === "pass" ? "ok" : "warn"}` });
      bar.style.height = `${Math.max(4, p.score)}%`;
      return h("span", { class: "trend-col", title: `${formatDate(p.startedAt)} · ${variantName(p.variant)} · ${outcomeLabel(p.outcome)} · ${p.score}` }, bar, h("span", { class: "trend-lbl" }, String(p.score)));
    }),
  );
}

/** Full readiness card used by both the trainee and the supervisor views. */
export function readinessCard(a: ReadinessAssessment, audience: "trainee" | "admin"): HTMLElement {
  const ev = a.evidence;
  const hero = h(
    "section",
    { class: `panel ai-hero v-${a.verdict}`, "data-verdict": a.verdict },
    h("div", { class: "row between" },
      h("div", {},
        h("div", { class: "ai-kicker" }, audience === "admin" ? t("ai.recommendation") : t("ai.myRecommendation")),
        h("div", { class: "ai-verdict-big", id: "ai-verdict", "data-verdict": a.verdict }, `${VERDICT_ICON[a.verdict]} ${t(`ai.verdict.${a.verdict}`)}`),
        h("p", { class: "ai-verdict-desc" }, t(`ai.verdictDesc.${a.verdict}`)),
      ),
      a.score !== null
        ? h("div", { class: "ai-score" }, h("div", { class: "ai-score-num", id: "ai-score" }, String(a.score)), h("div", { class: "muted small" }, t("ai.scoreLabel")))
        : null,
    ),
    h("div", { class: "row muted small" },
      h("span", {}, t("ai.confidenceLabel"), ": ", h("strong", {}, t(`ai.confidence.${a.confidence}`))),
      h("span", {}, "· ", t("ai.evidenceLine", { completed: ev.completedAttempts, checks: ev.knowledgeChecks })),
      ev.lastActivity ? h("span", {}, "· ", t("admin.lastActivity"), ": ", formatDate(ev.lastActivity)) : null,
    ),
  );

  const factors = a.factors.length
    ? h(
        "section",
        { class: "panel" },
        h("h3", {}, t("ai.factorsTitle")),
        h("div", { class: "factor-grid" },
          ...a.factors.map((f) =>
            h("div", { class: "factor", "data-factor": f.id },
              h("div", { class: "row between" }, h("span", {}, t(`ai.factor.${f.id}`)), h("span", { class: "mono" }, `${f.score}`, h("span", { class: "muted small" }, ` · ${Math.round(f.weight * 100)}%`))),
              meter(f.score, f.score >= a.thresholds.ready ? "ok" : f.score >= a.thresholds.supervised ? "warn" : "bad"),
              h("div", { class: "muted small" }, t(`ai.factorHelp.${f.id}`)),
            ),
          ),
        ),
      )
    : null;

  const gates = a.gates.length
    ? h("section", { class: "panel block-panel", id: "ai-gates" }, h("h3", {}, "⛔ ", t("ai.gatesTitle")), bullets(a.gates.map((g) => aiItemText("gate", g))))
    : null;
  const caps = a.caps.length
    ? h("section", { class: "panel ai-caps", id: "ai-caps" },
        h("h3", {}, "⚠ ", a.verdict === "supervised" ? t("ai.capsTitle") : t("ai.capsAlsoTitle")),
        bullets(a.caps.map((c) => aiItemText("cap", c))))
    : null;
  const gapItem = (g: ReadinessAssessment["gaps"][number]) => h("li", { class: g.current ? "" : "resolved" },
    concept(g.concept), " ", h("span", { class: "muted small" }, `(${t("ai.missedIn", { n: g.count, of: g.of })})`),
    g.safetyCritical ? h("span", { class: "badge crit-badge" }, t("ai.safetyCritical")) : null,
    g.current ? null : h("span", { class: "badge ok-badge" }, "✓ ", t("ai.resolved")));
  const currentGaps = a.gaps.filter((g) => g.current);
  const resolvedGaps = a.gaps.filter((g) => !g.current);
  const gaps = a.gaps.length
    ? h("section", { class: "panel", id: "ai-gaps" }, h("h3", {}, t("ai.gapsTitle")),
        currentGaps.length ? h("ul", { class: "ai-list" }, ...currentGaps.map(gapItem)) : h("p", { class: "verified small" }, "✓ ", t("ai.noCurrentGaps")),
        resolvedGaps.length ? h("div", {}, h("h4", { class: "muted small" }, t("ai.resolvedTitle")), h("ul", { class: "ai-list" }, ...resolvedGaps.map(gapItem))) : null)
    : null;
  const strengths = a.strengths.length
    ? h("section", { class: "panel" }, h("h3", {}, t("ai.strengthsTitle")), bullets(a.strengths.map((s) => `✓ ${concept(s)}`), "ok-list"))
    : null;
  const actions = a.actions.length
    ? h("section", { class: "panel", id: "ai-actions" }, h("h3", {}, t("ai.actionsTitle")), h("ol", { class: "ai-list" }, ...a.actions.map((x) => h("li", {}, aiItemText("action", x)))))
    : null;
  const trend = trendBars(ev.trend);

  return h(
    "div",
    { class: "ai-card" },
    hero,
    gates,
    caps,
    h("div", { class: "grid grid-2" }, factors, h("div", {}, actions, trend ? h("section", { class: "panel" }, h("h3", {}, t("ai.trend")), trend) : null)),
    h("div", { class: "grid grid-2" }, gaps, strengths),
    h("p", { class: "notice" }, t("ai.disclaimer")),
    h("p", { class: "muted small" }, t("ai.policyNote", { version: a.policyVersion }), " · ", a.engine),
  );
}

// ================================================================= trainee: coach
export function coachPanel(sessionId: string): HTMLElement {
  const box = h("section", { class: "panel ai-coach", id: "ai-coach", "aria-live": "polite" }, h("h3", {}, "✦ ", t("ai.coach.title")), h("p", { class: "muted" }, t("app.loading")));
  void (async () => {
    try {
      const fb = await get<CoachFeedback>(`/ai/coach/${encodeURIComponent(sessionId)}?lang=${currentLanguage()}`);
      const improve = fb.improvements.map((i) => {
        const base = aiItemText("coach.improve", i);
        const tags = [i.params.safetyCritical ? ` [${t("ai.safetyCritical")}]` : "", i.params.repeated ? ` (${t("ai.coach.repeated")})` : ""].join("");
        return base + tags;
      });
      setChildren(box,
        h("h3", {}, "✦ ", t("ai.coach.title")),
        h("p", { class: `ai-headline h-${fb.headline}`, "data-headline": fb.headline }, h("strong", {}, t(`ai.coach.headline.${fb.headline}`))),
        h("div", { class: "grid grid-2" },
          fb.strengths.length ? h("div", {}, h("h4", {}, t("ai.coach.strengthsTitle")), bullets(fb.strengths.map((s) => `✓ ${aiItemText("coach.strength", s)}`), "ok-list")) : null,
          improve.length ? h("div", {}, h("h4", {}, t("ai.coach.improveTitle")), bullets(improve)) : null,
        ),
        fb.nextSteps.length ? h("div", {}, h("h4", {}, t("ai.coach.nextTitle")), h("ol", { class: "ai-list" }, ...fb.nextSteps.map((s) => h("li", {}, aiItemText("coach.next", s))))) : null,
        narrativePanel(fb.narrative),
      );
    } catch {
      box.replaceChildren(h("h3", {}, "✦ ", t("ai.coach.title")), h("p", { class: "muted small" }, t("ai.unavailable")));
    }
  })();
  return box;
}

function signoffStatus(review: StoredAssessment | null, current: boolean): HTMLElement {
  if (!review) return h("p", { class: "notice orange", id: "ai-signoff" }, t("ai.signoff.pending"));
  const name = review.reviewerName ?? "—";
  const verdict = review.finalVerdict ? t(`ai.verdict.${review.finalVerdict}`) : "—";
  return current
    ? h("p", { class: "notice", id: "ai-signoff", "data-current": "true" }, t("ai.signoff.current", { name, verdict, date: formatDate(review.reviewedAt) }), review.reviewNote ? h("span", { class: "muted" }, ` — “${review.reviewNote}”`) : null)
    : h("p", { class: "notice orange", id: "ai-signoff", "data-current": "false" }, t("ai.signoff.outdated", { verdict, date: formatDate(review.reviewedAt) }));
}

export async function readinessScreen(): Promise<Screen> {
  const data = await get<MyReadiness>("/ai/readiness/me");
  return page([
    pageHeader(t("ai.myTitle"), "/menu"),
    h("p", { class: "muted" }, t("ai.traineeIntro")),
    signoffStatus(data.review, data.reviewCurrent),
    readinessCard(data.assessment, "trainee"),
  ]);
}

// ================================================================= admin: readiness + sign-off + insights
function signoffForm(stored: StoredAssessment, onDone: () => void): HTMLElement {
  const err = h("p", { class: "form-error", role: "alert" });
  const select = h("select", { id: "signoff-verdict", "aria-label": t("ai.admin.finalVerdict") },
    ...VERDICTS.filter((v) => v !== stored.verdict).map((v) => h("option", { value: v }, t(`ai.verdict.${v}`))));
  const note = h("textarea", { id: "signoff-note", rows: 3, maxlength: 1000, placeholder: t("ai.admin.notePlaceholder") });
  const warn = h("p", { class: "notice red small", hidden: true }, t("ai.admin.upgradeWarning"));
  const rank = (v: string) => VERDICTS.length - VERDICTS.indexOf(v as Verdict);
  const syncWarn = () => (warn.hidden = !(rank(select.value) > rank(stored.verdict)));
  select.addEventListener("change", syncWarn);
  syncWarn();
  const submit = async (body: Record<string, unknown>, btn: HTMLButtonElement) => {
    btn.disabled = true;
    try {
      await post(`/admin/readiness/assessments/${stored.id}/review`, body);
      toast(t("ai.admin.signedOff"), "success");
      onDone();
    } catch (e) {
      err.textContent = errorText(e);
      btn.disabled = false;
    }
  };
  const endorse: HTMLButtonElement = h("button", { class: "btn btn-primary", id: "signoff-endorse", onclick: () => void submit({ decision: "endorsed" }, endorse) }, t("ai.admin.endorse"));
  const override: HTMLButtonElement = h("button", { class: "btn", id: "signoff-override", onclick: () => void submit({ decision: "overridden", finalVerdict: select.value, note: note.value }, override) }, t("ai.admin.override"));
  return h(
    "section",
    { class: "panel", id: "signoff-form" },
    h("h3", {}, t("ai.admin.signoffTitle")),
    h("p", {}, t("ai.admin.signoffIntro", { verdict: t(`ai.verdict.${stored.verdict}`) })),
    h("div", { class: "row" }, endorse),
    h("details", {}, h("summary", {}, t("ai.admin.overrideTitle")),
      h("div", { class: "field" }, h("label", { for: "signoff-verdict" }, t("ai.admin.finalVerdict")), select),
      warn,
      h("div", { class: "field" }, h("label", { for: "signoff-note" }, t("ai.admin.note")), note),
      h("div", { class: "row" }, override)),
    err,
  );
}

function historyTable(rows: StoredAssessment[]): HTMLElement {
  if (!rows.length) return h("p", { class: "muted" }, t("ai.admin.noHistory"));
  return h("table", {},
    h("thead", {}, h("tr", {}, ...["progress.date", "ai.admin.colAi", "ai.admin.colFinal", "ai.admin.colReviewer", "ai.admin.colNote"].map((k) => h("th", {}, t(k))))),
    h("tbody", {}, ...rows.map((r) => h("tr", {},
      h("td", {}, formatDate(r.createdAt)),
      h("td", {}, verdictBadge(r.verdict), r.score !== null ? ` ${r.score}` : ""),
      h("td", {}, r.finalVerdict ? verdictBadge(r.finalVerdict) : h("span", { class: "muted" }, t("ai.admin.awaiting")), r.reviewDecision ? h("div", { class: "muted small" }, t(`ai.admin.decision.${r.reviewDecision}`)) : null),
      h("td", {}, r.reviewerName ?? "—"),
      h("td", {}, r.reviewNote ?? "")))));
}

async function traineeDetail(userId: number, host: HTMLElement, refreshList: () => void): Promise<void> {
  host.replaceChildren(h("p", { class: "muted" }, t("app.loading")));
  const d = await get<{ trainee: { id: number; username: string; display_name: string }; assessment: ReadinessAssessment; history: StoredAssessment[] }>(`/admin/readiness/${userId}`);
  const latest = d.history[0] ?? null;
  const pending = latest && !latest.reviewedAt && latest.fingerprint === d.assessment.fingerprint ? latest : null;
  const createBtn: HTMLButtonElement = h("button", { class: "btn btn-blue", id: "ai-create-assessment", onclick: async () => {
    createBtn.disabled = true;
    try {
      await post<StoredAssessment>(`/admin/readiness/${userId}/assess`, { language: currentLanguage(), narrative: true });
      toast(t("ai.admin.snapshotCreated"), "success");
      await traineeDetail(userId, host, refreshList);
      refreshList();
    } catch (e) {
      toast(errorText(e), "error");
      createBtn.disabled = false;
    }
  } }, pending ? t("ai.admin.regenerate") : t("ai.admin.createSnapshot"));
  const done = () => { void traineeDetail(userId, host, refreshList); refreshList(); };
  setChildren(host,
    h("div", { class: "row between" }, h("h2", { tabindex: "-1" }, `${d.trainee.display_name} (${d.trainee.username})`), createBtn),
    pending ? narrativePanel(pending.narrative) : null,
    pending ? signoffForm(pending, done) : h("p", { class: "muted small" }, t("ai.admin.createHint")),
    readinessCard(d.assessment, "admin"),
    h("section", { class: "panel table-wrap" }, h("h3", {}, t("ai.admin.history")), historyTable(d.history)),
  );
  host.querySelector<HTMLElement>("h2")?.focus({ preventScroll: true });
  host.scrollIntoView({ behavior: "smooth" });
}

function insightsPanel(status: AiStatus): HTMLElement {
  const box = h("section", { class: "panel", id: "ai-insights" }, h("h2", {}, t("ai.insights.title")), h("p", { class: "muted" }, t("app.loading")));
  const load = async (narrative: boolean) => {
    const ins = await get<CohortInsights>(`/admin/insights?lang=${currentLanguage()}&narrative=${narrative ? 1 : 0}`);
    const gaps = ins.conceptGaps.length
      ? h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, t("ai.insights.colConcept")), h("th", {}, t("ai.insights.colTrainees")))),
          h("tbody", {}, ...ins.conceptGaps.map((g) => h("tr", {}, h("td", {}, concept(g.concept), g.safetyCritical ? h("span", { class: "badge crit-badge" }, t("ai.safetyCritical")) : null), h("td", {}, `${g.trainees} (${g.pct}%)`, meter(g.pct, "bad"))))))
      : h("p", { class: "muted" }, t("admin.noData"));
    const variants = ins.variants.length
      ? h("table", {}, h("thead", {}, h("tr", {}, ...["ai.insights.colVariant", "ai.insights.colAttempts", "ai.insights.colUnsafe", "ai.insights.colAvg"].map((k) => h("th", {}, t(k))))),
          h("tbody", {}, ...ins.variants.map((v) => h("tr", {}, h("td", {}, v.titleKey ? h("div", { class: "muted small" }, tx(v.titleKey)) : null, variantName(v.variant)), h("td", {}, String(v.attempts)), h("td", {}, `${v.critical} (${v.criticalRate}%)`), h("td", {}, String(v.avgScore))))))
      : h("p", { class: "muted" }, t("admin.noData"));
    const explain: HTMLButtonElement = h("button", { class: "btn", id: "ai-insights-explain", disabled: !status.narrativeEnabled, onclick: async () => {
      explain.disabled = true;
      try { await load(true); } catch (e) { toast(errorText(e), "error"); explain.disabled = false; }
    } }, "✦ ", t("ai.insights.explain"));
    setChildren(box,
      h("div", { class: "row between" }, h("h2", {}, t("ai.insights.title")), explain),
      ins.recommendations.length ? h("div", { class: "panel ai-caps", style: "margin-top:12px" }, h("h3", {}, t("ai.insights.recommendations")), bullets(ins.recommendations.map((r) => aiItemText("insight", r)))) : null,
      narrativePanel(ins.narrative),
      h("div", { class: "grid grid-2", style: "margin-top:12px" },
        h("div", { class: "table-wrap" }, h("h3", {}, t("ai.insights.conceptGaps")), gaps),
        h("div", { class: "table-wrap" }, h("h3", {}, t("ai.insights.variants")), variants)),
    );
  };
  void load(false).catch((e) => box.replaceChildren(h("h2", {}, t("ai.insights.title")), h("p", { class: "form-error" }, errorText(e))));
  return box;
}

/** Admin screen section: cohort insights + readiness table + per-trainee review.
 *  Never throws, so a problem in the AI layer cannot break the rest of the admin screen. */
export async function adminAiSection(): Promise<HTMLElement> {
  try {
    return await buildAdminAiSection();
  } catch (e) {
    return h("section", { class: "panel" }, h("h2", {}, "✦ ", t("ai.admin.title")), h("p", { class: "form-error" }, errorText(e)));
  }
}

type Filter = "all" | Verdict | "awaiting";

async function buildAdminAiSection(): Promise<HTMLElement> {
  const [status, demoInfo] = await Promise.all([get<AiStatus>("/ai/status"), get<DemoStatus>("/admin/demo")]);
  const detail = h("div", { id: "ai-detail" });
  const kpis = h("div", { class: "kpi-row", id: "ai-kpis" });
  const chips = h("div", { class: "chip-row", role: "group", "aria-label": t("ai.admin.filter") });
  const tableHost = h("div", { class: "table-wrap" });
  const demoBox = h("div", { class: "row muted small", id: "ai-demo" });
  let rows: ReadinessRow[] = [];
  let filter: Filter = "all";
  let showDemo = true;
  const order: Record<Verdict, number> = { not_ready: 0, supervised: 1, ready: 2, insufficient_evidence: 3 };
  const awaiting = (r: ReadinessRow) => (r.verdict === "ready" || r.verdict === "supervised") && !r.reviewCurrent;

  const decisionCell = (r: ReadinessRow) => {
    if (r.review && r.reviewCurrent) return h("span", {}, verdictBadge(r.review.finalVerdict), h("div", { class: "muted small" }, t(`ai.admin.decision.${r.review.reviewDecision}`), r.review.reviewerName ? ` · ${r.review.reviewerName}` : ""));
    if (r.review) return h("span", { class: "muted" }, t("ai.admin.outdated"));
    if (r.verdict === "ready" || r.verdict === "supervised") return h("span", { class: "pending-dot" }, t("ai.admin.awaiting"));
    return h("span", { class: "muted" }, "—");
  };

  const render = () => {
    const visible = rows.filter((r) => showDemo || !r.isDemo);
    const count = (f: Filter) => visible.filter((r) => (f === "all" ? true : f === "awaiting" ? awaiting(r) : r.verdict === f)).length;
    const kpi = (f: Filter, label: string, icon: string, cls: string) =>
      h("button", { class: `kpi ${cls} ${filter === f ? "on" : ""}`, "data-filter": f, "aria-pressed": String(filter === f), onclick: () => { filter = filter === f ? "all" : f; render(); } },
        h("span", { class: "kpi-num" }, String(count(f))), h("span", { class: "kpi-lbl" }, `${icon} ${label}`));
    kpis.replaceChildren(
      kpi("all", t("ai.admin.kpiTotal"), "👥", "k-all"),
      kpi("ready", t("ai.verdict.ready"), VERDICT_ICON.ready, "k-ready"),
      kpi("supervised", t("ai.verdict.supervised"), VERDICT_ICON.supervised, "k-supervised"),
      kpi("not_ready", t("ai.verdict.not_ready"), VERDICT_ICON.not_ready, "k-not_ready"),
      kpi("insufficient_evidence", t("ai.verdict.insufficient_evidence"), VERDICT_ICON.insufficient_evidence, "k-insufficient_evidence"),
      kpi("awaiting", t("ai.admin.awaiting"), "✍️", "k-awaiting"),
    );
    const demoToggle = h("input", { type: "checkbox", id: "ai-show-demo" });
    demoToggle.checked = showDemo;
    demoToggle.addEventListener("change", () => { showDemo = demoToggle.checked; render(); });
    setChildren(chips,
      h("span", { class: "muted small" }, filter === "all" ? t("ai.admin.showingAll") : t("ai.admin.showingFiltered", { n: count(filter) })),
      filter !== "all" ? h("button", { class: "btn btn-ghost small", onclick: () => { filter = "all"; render(); } }, "✕ ", t("ai.admin.clearFilter")) : null,
      rows.some((r) => r.isDemo) ? h("label", { class: "small chip-toggle" }, demoToggle, " ", t("ai.admin.showDemo")) : null,
    );
    const list = visible
      .filter((r) => (filter === "all" ? true : filter === "awaiting" ? awaiting(r) : r.verdict === filter))
      .sort((a, b) => order[a.verdict] - order[b.verdict] || (a.score ?? -1) - (b.score ?? -1) || a.username.localeCompare(b.username));
    tableHost.replaceChildren(
      list.length
        ? h("table", { id: "ai-readiness-table", class: "ai-table" },
            h("thead", {}, h("tr", {}, ...["ai.admin.colTrainee", "admin.experience", "ai.admin.colAi", "ai.scoreLabel", "ai.admin.colReason", "ai.admin.colFinal", ""].map((k) => h("th", {}, k ? t(k) : "")))),
            h("tbody", {}, ...list.map((r) =>
              h("tr", { "data-user": r.username, "data-verdict": r.verdict, class: `row-${r.verdict}` },
                h("td", {}, h("div", { class: "strong" }, r.displayName),
                  h("div", { class: "muted small" }, r.username, r.isDemo ? h("span", { class: "badge demo" }, t("ai.admin.demoBadge")) : null, r.isDevAccount ? h("span", { class: "badge dev" }, "dev") : null)),
                h("td", {}, r.experience ? t(`experience.${r.experience}.name`) : "—"),
                h("td", {}, verdictBadge(r.verdict), h("div", { class: "muted small" }, t("ai.confidenceLabel"), ": ", t(`ai.confidence.${r.confidence}`))),
                h("td", { class: "score-cell" }, r.score !== null ? h("span", {}, h("span", { class: "mono" }, String(r.score)), meter(r.score, r.verdict === "ready" ? "ok" : r.verdict === "supervised" ? "warn" : "bad")) : "—"),
                h("td", { class: "reason-cell" }, r.topReason ? aiItemText(r.topReason.group, r.topReason) : r.verdict === "ready" ? t("ai.admin.allClear") : "—",
                  r.gates.length + r.caps.length > 1 ? h("div", { class: "muted small" }, t("ai.admin.moreReasons", { n: r.gates.length + r.caps.length - 1 })) : null),
                h("td", {}, decisionCell(r)),
                h("td", {}, h("button", { class: "btn btn-ghost", "data-review": r.username, onclick: () => void traineeDetail(r.userId, detail, () => void load()) }, t("ai.admin.review"))),
              ))))
        : h("p", { class: "muted" }, t("admin.noData")),
    );
  };

  const demoControls = (n: number) => {
    const reset: HTMLButtonElement = h("button", { class: "btn btn-ghost small", id: "ai-demo-reset", onclick: async () => {
      reset.disabled = true;
      try { await post("/admin/demo/reset"); toast(t("ai.admin.demoResetDone"), "success"); await load(); } catch (e) { toast(errorText(e), "error"); }
      reset.disabled = false;
    } }, n ? t("ai.admin.demoReset") : t("ai.admin.demoLoad"));
    const remove: HTMLButtonElement = h("button", { class: "btn btn-ghost small", id: "ai-demo-remove", onclick: async () => {
      remove.disabled = true;
      try { await api("DELETE", "/admin/demo"); toast(t("ai.admin.demoRemoved"), "success"); await load(); } catch (e) { toast(errorText(e), "error"); }
      remove.disabled = false;
    } }, t("ai.admin.demoRemove"));
    setChildren(demoBox,
      h("span", {}, n ? t("ai.admin.demoInfo", { n, password: demoInfo.password ?? "Demo#2026" }) : t("ai.admin.demoNone")),
      reset,
      n ? remove : null,
    );
  };

  const load = async () => {
    rows = await get<ReadinessRow[]>("/admin/readiness");
    demoControls(rows.filter((r) => r.isDemo).length);
    render();
  };
  await load();
  return h(
    "div",
    { class: "ai-admin" },
    h("section", { class: "panel" },
      h("div", { class: "row between" }, h("h2", {}, "✦ ", t("ai.admin.title")),
        h("span", { class: "muted small", id: "ai-provider" }, status.narrativeEnabled ? t("ai.narrative.on", { model: status.model ?? "" }) : t("ai.narrative.off"))),
      h("p", { class: "muted small" }, t("ai.admin.intro")),
      kpis,
      chips,
      tableHost,
      demoBox),
    detail,
    insightsPanel(status),
  );
}
