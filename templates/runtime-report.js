"use strict";
(() => {
  const el = id => document.getElementById(id);
  const data = JSON.parse(el("data").textContent);
  const add = (parent, tag, text, className) => {
    const child = document.createElement(tag);
    if (text != null) child.textContent = text;
    if (className) child.className = className;
    parent.append(child);
    return child;
  };
  const title = s => s.charAt(0).toUpperCase() + s.slice(1);
  const human = s => s.replaceAll("_", " ");
  const chip = (parent, value, label) => {
    const status = data.statuses.includes(value) ? value : "UNVERIFIED";
    return add(parent, "span", label || human(status), "chip " + status);
  };
  const raw = (parent, obj) => {
    const more = add(parent, "details");
    add(more, "summary", "Review structured evidence", "code");
    add(more, "pre", JSON.stringify(obj, null, 2)).tabIndex = 0;
  };
  const bar = (parent, count, total, type = "") => {
    const meter = add(parent, "div", null, "meter " + type);
    meter.setAttribute("aria-hidden", "true");
    add(meter, "i").style.width = (total ? count / total * 100 : 0) + "%";
  };
  function record(parent, name, subtitle) {
    const item = add(parent, "details", null, "record");
    const summary = add(item, "summary");
    const label = add(add(summary, "div", null, "release"), "div");
    add(label, "strong", name);
    add(label, "small", subtitle, "tagline");
    return [summary, add(item, "div", null, "content")];
  }
  function field(parent, label) {
    const block = add(parent, "div", null, "field");
    block.dataset.label = label;
    block.setAttribute("aria-label", label);
    return block;
  }
  function stability(body, s) {
    if (!s || !(s.attempted || s.legacy_runs || s.unverified)) return;
    const block = add(body, "div", null, "stability");
    add(block, "strong", "Browser stability across recorded runs");
    if (s.legacy_runs) add(block, "p", s.legacy_runs + " earlier summaries lack individual attempts.", "muted");
    if (s.unverified) add(block, "p", s.unverified + " results are incomplete or inconsistent.", "message");
    if (!s.attempted) return;
    const duration = n => n == null ? "—" : n.toFixed(3) + " s";
    const stats = add(block, "div", null, "checks");
    for (const [label, value] of [
      ["First passes / attempts", s.first_passes + " / " + s.attempted],
      ["Final consecutive passes", s.final_consecutive],
      ["Databases", s.database_count], ["Failures", s.failures], ["Timeouts", s.timeouts], ["Retries", s.retries],
      ["Median", duration(s.median_s)], ["p95", duration(s.p95_s)],
      ["ORM mismatches", s.orm_samples || s.backend_inconsistencies ? s.backend_inconsistencies : "—"],
      ["Settled UI mismatches", s.frontend_samples ? s.frontend_inconsistencies : "—"],
      ["Stale initial readings", s.initial_samples ? s.initial_stale_samples + " / " + s.initial_samples : "—"],
    ]) {
      const line = add(stats, "div", null, "line");
      add(line, "span", label);
      add(line, "strong", value);
    }
    add(block, "p", "Nearest-rank durations cover " + s.timed + " timed attempts. " +
      "Mismatches count affected attempts once per layer. Initial readings count individual badge samples.", "muted");
  }
  function release(row) {
    const [summary, body] = record(el("rows"), "Odoo " + row.version, title(row.edition));
    const versions = field(summary, "Python / PG");
    const pg = row.postgres ? String(row.postgres).split(" ")[0] : "—";
    add(versions, "strong", (row.python || "—") + " / " + pg);
    add(versions, "small", row.cpu || "Unobserved");
    for (const key of ["static", "install", "upgrade", "security", "browser", "overall"]) {
      const label = key === "overall" ? "Overall" : data.stages[key];
      const cell = field(summary, label);
      const badge = chip(cell, key === "overall" ? row.status : row.checks[key]);
      badge.setAttribute("aria-label", label + " " + badge.textContent);
      if (key === "browser" && row.stability?.attempted) {
        add(cell, "small", row.stability.first_passes + "/" + row.stability.attempted + " first try");
      }
    }
    const run = row.evidence;
    const env = run.identity || {};
    const blockers = new Set([row.reason, ...(Array.isArray(run.blockers) ? run.blockers : [])]);
    for (const [key, stage] of Object.entries(run.stages || {})) {
      const reason = stage?.reason || stage?.blocker || stage?.error;
      if (reason) blockers.add((data.stages[key] || key) + " · " + reason);
    }
    for (const blocker of blockers) if (blocker) add(body, "p", blocker, "message");
    const metadata = add(body, "div", null, "summary");
    add(metadata, "span", "Host · " + (row.host || "Unknown") + " · Python " + (env.host_python || "unknown"));
    add(metadata, "span", "CPU mode · " + (env.cpu_mode || "Unknown"));
    if (row.postgres) add(metadata, "span", "PostgreSQL · " + row.postgres);
    add(metadata, "span", "Latest run · " + (run.id || "Unavailable") + " · " + row.run_count + " recorded");
    if (row.minimum_python || row.minimum_postgres) {
      add(body, "p", "Registry minimums · Python " + (row.minimum_python || "unknown") +
        " · PostgreSQL " + (row.minimum_postgres || "unknown"), "muted");
    }
    add(body, "p", "Expected revision · " + (row.expected_revision || "Unavailable"), "muted");
    add(body, "p", "Observed revision · " + (row.revision || "Unverified"), "muted");
    stability(body, row.stability);
    const checks = add(body, "div", null, "checks");
    for (const [key, label] of Object.entries(data.stages)) {
      const line = add(checks, "div", null, "line");
      add(line, "span", label);
      chip(line, row.checks[key]);
    }
    if (row.run_count) raw(body, run);
  }
  function platform(item) {
    const [summary, body] = record(el("platforms"), item.name, item.mode || "Unspecified mode");
    chip(summary, item.status);
    if (item.reason) add(body, "p", item.reason, "message");
    raw(body, item);
  }
  const community = data.rows.filter(row => row.edition === "community");
  for (const key of ["install", "upgrade", "companies", "browser"]) {
    const card = add(el("metrics"), "div", null, "metric");
    add(card, "span", data.stages[key], "label");
    const passed = community.filter(row => row.checks[key] === "PASS").length;
    add(card, "strong", passed + " / " + community.length);
    add(card, "div", "Community series passed", "muted");
    bar(card, passed, community.length);
  }
  for (const row of data.coverage) {
    const head = add(el("pairs"), "div", null, "barhead");
    add(head, "strong", row.source + " → " + row.target);
    add(head, "span", row.resolved + " of " + row.before + " paired · " + row.after + " unresolved");
    bar(el("pairs"), row.resolved, row.before, "split");
  }
  if (data.coverage.length) raw(el("pairs"), data.coverage);
  else add(el("pairs"), "p", "No comparison data.", "empty");
  const colors = {
    CONTRADICTED: "FAIL", UNRESOLVED: "UNVERIFIED", PARTIALLY_CONFIRMED: "PARTIAL",
    CONFIRMED: "PASS", NOT_APPLICABLE: "NOT_RUN"
  };
  for (const [result, count] of Object.entries(data.reconciliation.counts || {})) {
    chip(el("facts"), colors[result], count + " " + human(result).toLowerCase());
  }
  const findings = data.reconciliation.findings || [];
  if (findings.length) {
    add(el("facts"), "p", "These counts include each database cycle. Repeated observations of a series share the same source pin when the revision is unchanged.", "muted");
  }
  for (const item of findings) {
    const [head, body] = record(el("findings"), item.id, item.version + " · " + title(item.edition));
    chip(head, colors[item.status], human(item.status));
    if (item.prediction) add(body, "p", "Prediction · " + item.prediction);
    for (const obs of item.observations || []) add(body, "p", obs.test + " · " + obs.value, "muted");
    add(body, "p", item.required_correction);
    raw(body, item);
  }
  if (!findings.length) {
    el("reconciliation").hidden = true;
    add(el("facts"), "p", "No runtime findings to reconcile.", "muted");
  }

  function options(id, label, values) {
    add(el(id), "option", label).value = "";
    for (const value of new Set(values.filter(Boolean))) {
      add(el(id), "option", title(human(value))).value = value;
    }
    el(id).addEventListener("change", update);
  }
  function update() {
    const version = el("version").value;
    const edition = el("edition").value;
    const platformName = el("platform").value;
    const result = el("result").value;
    const query = el("search").value.trim().toLowerCase();
    const matches = row => !query || JSON.stringify(row).toLowerCase().includes(query);
    const releases = data.rows.filter(row =>
      (!version || row.version === version || row.version.includes("–")) &&
      (!edition || row.edition === edition) &&
      (!platformName || row.host === platformName) &&
      (!result || row.status === result) && matches(row));
    const platforms = data.platforms.filter(item =>
      (!platformName || item.name === platformName) && (!result || item.status === result) && matches(item));
    el("rows").replaceChildren();
    el("platforms").replaceChildren();
    releases.forEach(release);
    platforms.forEach(platform);
    el("count").textContent = releases.length + " of " + data.rows.length + " rows";
    if (!releases.length) add(el("rows"), "p", "No runtime matches these filters.", "empty");
    if (!platforms.length) add(el("platforms"), "p", data.platforms.length ?
      "No platform matches these filters." : "No platform checks recorded.", "empty");
  }
  options("version", "All versions", community.map(row => row.version));
  options("edition", "All editions", data.rows.map(row => row.edition));
  options("platform", "All platforms", [...data.rows.map(row => row.host), ...data.platforms.map(p => p.name)]);
  options("result", "All results", data.statuses);
  el("search").addEventListener("input", update);
  el("reset").addEventListener("click", () => {
    for (const key of ["version", "edition", "platform", "result", "search"]) el(key).value = "";
    update();
  });
  function theme(dark) {
    document.body.classList.toggle("dark", dark);
    el("theme").querySelector("span").textContent = dark ? "Light mode" : "Dark mode";
  }
  theme(matchMedia("(prefers-color-scheme: dark)").matches);
  el("theme").addEventListener("click", () => theme(!document.body.classList.contains("dark")));
  el("print").addEventListener("click", () => window.print());
  el("product").textContent = "Everything Odoo Code";
  el("eyebrow").textContent = "EOC " + data.product + " · Runtime validation";
  update();
})();
