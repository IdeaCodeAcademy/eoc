(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const data = JSON.parse(el("data").textContent);
  const tasks = data.tasks || [];
  const cal = data.calibration || {};
  const cases = cal.cases || [];
  const runtime = data.runtime || {};
  const cycles = runtime.rows || [];
  const plan = data.plan || {};
  const resources = data.resources || plan.resources || {};
  const unavailable = "NOT_AVAILABLE";
  const label = value => String(value ?? unavailable).replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
  const number = value => typeof value === "number" ? value.toLocaleString("en-US", {maximumSignificantDigits: 8}) : unavailable;
  function add(parent, tag, txt, classes) {
    const child = document.createElement(tag);
    if (txt != null) child.textContent = String(txt);
    if (classes) child.className = classes;
    parent.append(child);
    return child;
  }
  function badge(parent, status, text) {
    const value = status || "NOT_RUN";
    const style = ["PASS", "FAIL", "PARTIAL", "UNVERIFIED", "BLOCKED"].includes(value) ? value : "";
    return add(parent, "span", text || label(value), "pill " + style);
  }
  function raw(parent, title, value) {
    const details = add(parent, "details", null, "sub");
    add(details, "summary", title);
    details.addEventListener("toggle", () => {
      if (details.open && !details.querySelector("pre")) add(details, "pre", JSON.stringify(value, null, 2));
    });
  }
  function table(parent, labels, rows) {
    const table = add(parent, "table");
    const header = add(add(table, "thead"), "tr");
    for (const l of labels) add(header, "th", l).scope = "col";
    const body = add(table, "tbody");
    for (const row of rows) {
      const tr = add(body, "tr");
      row.forEach((v, i) => {
        const cell = add(tr, i ? "td" : "th", v);
        if (!i) cell.scope = "row";
      });
    }
  }
  function counts(key, rows = tasks) {
    const result = new Map();
    for (const row of rows) {
      const value = row[key] ?? unavailable;
      result.set(value, (result.get(value) || 0) + 1);
    }
    return Array.from(result);
  }
  function measure(title, value, hint) {
    const block = add(el("overview"), "div", null, "measure");
    add(block, "span", title);
    add(block, "b", value, typeof value === "string" && value.length > 7 ? "text" : "");
    add(block, "small", hint);
  }
  el("product").textContent = "Everything Odoo Code · " + (data.product || unavailable);
  const hits = cases.filter(x => x.status === "PASS" ||
    (!x.status && typeof x.expected === "boolean" && x.expected === x.success)).length;
  const passed = cycles.filter(x => x.status === "PASS").length;
  measure("Dataset", tasks.length, counts("category").length + " categories");
  measure("Held-out tasks", tasks.filter(x => x.split === "held-out").length, "Reserved for evaluation");
  measure("Control matches", cases.length ? hits + " / " + cases.length : label(cal.status || "NOT_RUN"), "Synthetic grading");
  measure("Runtime passes", cycles.length ? passed + " / " + cycles.length : label(runtime.status || "NOT_RUN"), "Community cycles");

  const filters = {category: "All categories", difficulty: "All levels", version: "All versions", split: "All splits"};
  const orders = {difficulty: ["easy", "medium", "hard", "expert"], split: ["development", "validation", "held-out"]};
  function compare(key, a, b) {
    if (orders[key]) return orders[key].indexOf(a) - orders[key].indexOf(b);
    return String(a).localeCompare(String(b), "en", {numeric:true});
  }
  function buckets(key) {
    return counts(key).sort(([a], [b]) => compare(key, a, b));
  }
  function choose(key, value) {
    reset();
    el(key).value = value;
    refresh();
    el("inventory").scrollIntoView({block:"start"});
    el(key).focus({preventScroll:true});
  }
  for (const [key, name] of Object.entries(filters)) {
    const menu = el(key);
    menu.add(new Option(name, ""));
    for (const [value] of buckets(key)) menu.add(new Option(label(value), value));
    menu.addEventListener("change", refresh);
  }
  const categories = buckets("category").sort((a,b) => b[1] - a[1]);
  for (const [name, n] of categories) {
    const button = add(el("categories"), "button");
    const line = add(button, "span", null, "line");
    add(line, "span", label(name));
    add(line, "em", n);
    const track = add(button, "span", null, "track");
    add(track, "i").style.width = (n / categories[0][1] * 100) + "%";
    button.onclick = () => choose("category", name);
  }
  const colors = ["--blue", "--sea", "--plum", "--gold", "--soft"];
  for (const [target, key, title] of [["levels","difficulty","Difficulty"],["versions","version","Odoo version"],["splits","split","Split"]]) {
    const region = el(target);
    add(region, "h3", title);
    const bar = add(region, "div", null, "stack");
    const legend = add(region, "div", null, "legend");
    buckets(key).forEach(([name, n], i) => {
      const color = "var(" + colors[i % colors.length] + ")";
      const segment = add(bar, "i");
      segment.style.flex = String(n);
      segment.style.background = color;
      const keyButton = add(legend, "button", label(name) + " · " + n);
      keyButton.style.setProperty("--dot", color);
      keyButton.onclick = () => choose(key, name);
    });
  }
  table(el("coverage"), ["Evaluator assigned", "Tasks"], counts("evaluator").map(([k,v]) => [label(k),v]));
  raw(el("coverage"), "Dataset manifest", data.dataset || {});
  function record(parent, kind, key, title) {
    const item = add(parent, "details", null, "record " + kind);
    const summary = add(item, "summary");
    add(summary, "span", key, "mono");
    if (title != null) add(summary, "strong", title, "title");
    return [summary, add(item, "div", null, "content")];
  }
  function field(parent, name, value, status) {
    const span = add(parent, "span", null, "field");
    span.dataset.label = name;
    if (status) badge(span, status, value);
    else span.textContent = String(value ?? unavailable);
  }
  function renderTask(task) {
    const [summary, body] = record(el("rows"), "task", task.id, task.title);
    for (const key of ["category","difficulty","version","split"]) field(summary, label(key), label(task[key]));
    const description = add(body, "p", task.requirement);
    description.lang = task.language === "my" ? "my" : "en";
    const tags = add(body, "div", null, "tags");
    badge(tags, "", "Evaluator · " + label(task.evaluator));
    badge(tags, "", "Language · " + (task.language || unavailable));
    const references = cycles.filter(x => x.task_id === task.id);
    for (const x of references) badge(tags, x.status, "Reference · " + label(x.status));
    const linked = cases.filter(x => x.task_id === task.id);
    if (linked.length) badge(tags, "", "Controls · " + linked.length);
    if (Array.isArray(task.criteria) && task.criteria.length) {
      add(body, "h3", "Acceptance criteria");
      const ul = add(body, "ul");
      for (const criterion of task.criteria) add(ul, "li", typeof criterion === "string" ? criterion : JSON.stringify(criterion));
    }
    raw(body, "Task specification", task);
    if (references.length) raw(body, "Runtime evidence", references);
    if (linked.length) raw(body, "Calibration evidence", linked);
  }
  let visible = [];
  function refresh() {
    const q = el("search").value.trim().toLocaleLowerCase();
    const sort = el("sort").value;
    visible = tasks.filter(t => Object.keys(filters).every(k => !el(k).value || String(t[k]) === el(k).value) &&
      [t.id, t.title, t.requirement, t.version, t.evaluator, t.category, label(t.category), ...(t.modules || [])]
        .join(" ").toLocaleLowerCase().includes(q));
    visible.sort((a, b) => compare(sort, a[sort], b[sort]) || compare("id", a.id, b.id));
    el("rows").replaceChildren();
    el("rows").scrollTop = 0;
    el("count").textContent = visible.length + " of " + tasks.length + " tasks";
    visible.forEach(renderTask);
    if (!visible.length) add(el("rows"), "p", "No matching tasks. Reset the filters or shorten your search.", "empty");
  }
  function reset() {
    for (const k of Object.keys(filters)) el(k).value = "";
    el("search").value = "";
    el("sort").value = "id";
  }
  el("search").oninput = refresh;
  el("sort").onchange = refresh;
  el("reset").onclick = () => {reset(); refresh();};
  refresh();

  badge(el("calStatus"), cal.status);
  if (cases.length) {
    badge(el("calTotals"), "", hits + " of " + cases.length + " matched");
    for (const [title, key] of [["False positives","false_positives"], ["False negatives","false_negatives"]]) {
      const n = cal[key];
      badge(el("calTotals"), n > 0 ? "FAIL" : "", title + " · " + number(n));
    }
  } else add(el("calibration"), "p", "No synthetic control observations are attached.", "empty");
  const decision = value => value === true ? "Accept" : value === false ? "Reject" : "Unknown";
  for (const x of cases) {
    const [summary, body] = record(el("calibration"), "case", x.id, x.title || x.task_id);
    field(summary, "Expected", decision(x.expected));
    field(summary, "Observed", decision(x.success));
    field(summary, "Score", number(x.score));
    const state = x.status || (typeof x.success === "boolean" && x.expected === x.success ? "PASS" : "FAIL");
    field(summary, "Detection", label(state), state);
    add(body, "p", "Odoo " + x.version + " · " + x.task_id);
    if (x.failures?.length) add(body, "p", "Observed failures · " + x.failures.map(label).join(", "), "note");
    raw(body, "Control evidence", x);
  }
  badge(el("runStatus"), runtime.status);
  if (!cycles.length) add(el("runtime"), "p", "No live runtime evidence is attached. Check the separate calibration report.", "empty");
  for (const r of [...cycles].sort((a, b) => compare("version", b.version, a.version))) {
    const [summary, body] = record(el("runtime"), "cycle", r.version);
    field(summary, "Install", number(r.install_named));
    field(summary, "Upgrade", number(r.upgrade_named));
    field(summary, "Browser", label(r.browser), r.browser);
    field(summary, "Elapsed", typeof r.seconds === "number" ? r.seconds.toFixed(2) + " s" : unavailable);
    field(summary, "Cleanup", label(r.cleanup), r.cleanup);
    field(summary, "Overall", label(r.status), r.status);
    add(body, "p", "Reference · " + r.task_id + " · " + (r.run_id || unavailable));
    const tags = add(body, "div", null, "tags");
    badge(tags, "", "Addon errors · " + number(r.addon_errors));
    badge(tags, "", "Page errors · " + number(r.page_errors));
    if (r.console && typeof r.console === "object") {
      for (const [k, n] of Object.entries(r.console)) badge(tags, "", label(k) + " console · " + number(n));
      if (!Object.keys(r.console).length) badge(tags, "", "No console errors recorded");
    } else badge(tags, "", "Console · " + number(r.console));
    if (r.risk) add(body, "p", r.risk, "note");
    for (const [k, ok] of Object.entries(r.checks || {})) {
      if (ok === false) badge(body, "FAIL", label(k));
    }
    raw(body, "Runtime checks and timings", r);
  }

  table(el("plan"), ["Plan field", "Setting"], [
    ["Mode",label(plan.mode)], ["Memory",label(plan.configuration?.project_mode)], ["Seed",plan.seed ?? unavailable],
    ["Repetitions",number(plan.repetitions)], ["Planned executions",number(plan.executions)],
    ["Isolation",label(data.isolation?.status || "NOT_RUN")], ["Learning",label(plan.configuration?.learning)]
  ]);
  raw(el("protocol"), "Configuration and budget limits", {configuration:plan.configuration, maximum:plan.maximum});
  raw(el("protocol"), "Isolation evidence", data.isolation || {});
  table(el("comparison"), ["Outcome","A · Codex","B · Codex + EOC"],
    ["Task success","First attempt","Installation","Functional coverage","Security","Elapsed time","Provider tokens",
     "Cost","Rework","Human intervention"].map(name => [name,"NOT RUN","NOT RUN"]));
  raw(el("comparison"), "Telemetry and paired analysis", {metrics:data.metrics, comparison:data.comparison});
  const plans = resources.plans || [];
  if (plans.length) {
    table(el("planning"), ["Tasks","Executions","Input tokens","Output tokens","Tool calls","Docker s","API equivalent"],
      plans.map(row => ["tasks","executions","input_tokens","output_tokens","tools","docker_s","api_equivalent_cost"].map(k => number(row[k]))));
    raw(el("planning"), "Planning assumptions and estimated totals", resources);
  } else add(el("planning"), "p", "No planning estimates are attached.", "empty");

  function save(name, text, mime) {
    const url = URL.createObjectURL(new Blob([text], {type:mime}));
    const a = add(document.body, "a");
    a.href = url;
    a.download = name;
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function quote(value) {
    let text = String(value ?? "");
    if (/^\s*[=+\-@]/u.test(text)) text = "'" + text;
    return '"' + text.replaceAll('"','""') + '"';
  }
  el("csv").onclick = () => {
    const fields = ["id","title","category","difficulty","version","split","language","requirement","evaluator"];
    const rows = [fields, ...visible.map(t => fields.map(k => t[k]))];
    save("benchmark-tasks.csv", "\ufeff" + rows.map(r => r.map(quote).join(",")).join("\r\n") + "\r\n", "text/csv;charset=utf-8");
  };
  el("json").onclick = () => save("benchmark-report.json", JSON.stringify(data,null,2) + "\n", "application/json");
  el("print").onclick = () => window.print();
  el("theme").onclick = () => {
    const dark = document.body.classList.toggle("dark");
    el("theme").setAttribute("aria-pressed", String(dark));
    el("theme").querySelector("span").textContent = dark ? "Light mode" : "Dark mode";
  };
})();
