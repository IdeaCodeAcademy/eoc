"use strict";
const el = id => document.getElementById(id);
const data = JSON.parse(el("data").textContent);
function add(parent, tag, text, cls) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (cls) node.className = cls;
    parent.append(node);
    return node;
}
function metric(title, value, detail) {
    const block = add(el("metrics"), "div", "", "metric");
    add(block, "small", title);
    add(block, "strong", value);
    add(block, "div", detail, "muted");
}
el("identity").textContent += "   /   " + data.name + "   /   " + data.status;
el("recommendation").textContent = data.recommendation;
el("caution").textContent = (data.synthetic ? "Synthetic assumptions. " : "") +
    (data.status === "OBSERVED" ? "" : "Incomplete source coverage. ") +
    "Vendor eligibility unverified. Confirm feature parity, data retention and rollback before approval.";
const estimate = data.estimate;
const risks = data.risk_distribution;
const high = (risks.HIGH || 0) + (risks.CRITICAL || 0);
metric("Scope", data.scope.length, "Selected modules");
metric("High or critical", high, (risks.UNKNOWN || 0) + " unknown risks");
metric("Blockers", data.blocks, "Dependency findings");
metric("Conditional effort", estimate.optimistic == null ? "Unknown" : estimate.optimistic + "–" + estimate.pessimistic,
    estimate.expected == null ? "Evidence needed" : "Expected " + estimate.expected + " " + estimate.unit.replaceAll("_", " ") + " · Planning only");
const note = text => add(el("decisions"), "li", text);
note("Scope · " + data.scope.join(", "));
for (const [key, source] of Object.entries(data.sources)) {
    note(key + " · " + (source.revision || "Unknown revision") + " · " + source.file_count + " files · " +
         (source.coverage.missing.join(", ") || "Check declared scope"));
}
note("Risk distribution · " + JSON.stringify(risks));
note("Declaration counts · " + JSON.stringify(data.counts));
note("Check estimation assumptions and effective capacity. Default rates are illustrative.");
data.decisions.forEach(note);
const theme = dark => {
    document.body.classList.toggle("dark", dark);
    el("theme").textContent = dark ? "Light mode" : "Dark mode";
};
theme(matchMedia("(prefers-color-scheme:dark)").matches);
el("theme").onclick = () => theme(!document.body.classList.contains("dark"));
el("print").onclick = () => window.print();
const sections = new Map();
for (const [group] of data.items) sections.set(group, (sections.get(group) || 0) + 1);
for (const [group, size] of sections) el("section").add(new Option(group + " (" + size + ")", group));
const filters = [["module", 1, "All modules"], ["risk", 4, "All risks"], ["status", 3, "All statuses"]];
let page = 0;
const size = 30;
let current = [];
function draw() {
    el("rows").replaceChildren();
    const start = page * size;
    if (!current.length) add(el("rows"), "p", "No matching records. Adjust the filters.", "muted");
    for (const [group, moduleName, title, status, risk, row] of current.slice(start, start + size)) {
        const detail = add(el("rows"), "details", "", "row");
        const summary = add(detail, "summary", "");
        add(summary, "b", moduleName || group);
        add(summary, "span", title);
        add(summary, "span", String(status).replaceAll("_", " "), "tag");
        add(summary, "span", risk || "—", ["HIGH","CRITICAL"].includes(risk) ? "tag hot" : "muted");
        detail.ontoggle = () => {
            if (!detail.open || detail.children.length > 1) return;
            const notes = row.reasons || row.factors?.map(f => f.reason) ||
                [row.purpose, row.action, row.decision, row.reason, row.acceptance].filter(Boolean);
            if (Array.isArray(notes) && notes.length) {
                const list = add(detail, "ul", "");
                for (const note of notes) add(list, "li", note);
            }
            add(detail, "pre", JSON.stringify(row, null, 2));
        };
    }
    el("prev").disabled = !page;
    el("next").disabled = start + size >= current.length;
    el("count").textContent = (current.length ? (start+1) + "–" + Math.min(current.length, start + size) + " of " : "") + current.length + " records";
}
const index = new WeakMap();
function filter() {
    page = 0;
    const term = el("search").value.trim().toLowerCase();
    current = data.items.filter(item => {
        if (item[0] !== el("section").value || filters.some(([id, i]) => el(id).value && el(id).value !== item[i])) return false;
        if (!term) return true;
        if (!index.has(item)) index.set(item, JSON.stringify(item).toLowerCase());
        return index.get(item).includes(term);
    });
    draw();
}
function selectGroup() {
    const items = data.items.filter(item => item[0] === el("section").value);
    for (const [id, col, label] of filters) {
        el(id).replaceChildren(new Option(label, ""));
        for (const v of [...new Set(items.map(item => item[col]).filter(Boolean))].sort()) el(id).add(new Option(v, v));
        el(id).onchange = filter;
    }
    el("search").value = "";
    filter();
}
el("section").onchange = selectGroup;
el("search").oninput = filter;
el("prev").onclick = () => { page--; draw(); };
el("next").onclick = () => { page++; draw(); };
selectGroup();
