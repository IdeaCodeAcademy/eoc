import { spawn } from "node:child_process";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { finished } from "node:stream/promises";

const pause = (ms) => new Promise(resolve => setTimeout(resolve, ms));
const check = (ok, message) => { if (!ok) throw Error(message); };
async function wait(label, op, ms = 45000) {
    const end = Date.now() + ms;
    let last;
    while (Date.now() < end) {
        try { const result = await op(); if (result) return result; }
        catch (error) { last = error.message; }
        await pause(125);
    }
    throw Error(label + " timed out" + (last ? ": " + last : ""));
}
async function browser(label, task) {
    const profile = await mkdtemp(join(tmpdir(), "eoc-p61f-chrome-" + label + "-"));
    const process = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", [
        "--headless=new", "--window-size=1400,1000", "--remote-debugging-port=0",
        "--remote-debugging-address=127.0.0.1", "--user-data-dir=" + profile,
        "--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-extensions",
        "--no-proxy-server", "--disable-background-networking", "--disable-component-update",
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", "about:blank",
    ], { stdio: "ignore" });
    let socket;
    try {
        const port = await wait("fresh Chrome DevTools port", async () => {
            const [port] = (await readFile(join(profile, "DevToolsActivePort"), "utf8")).split("\n");
            return /^[1-9]\d{1,4}$/.test(port) && port;
        }, 12000);
        const pages = await (await fetch("http://127.0.0.1:" + port + "/json/list")).json();
        const ws = new URL(pages.find(page => page.type === "page").webSocketDebuggerUrl);
        check(ws.protocol === "ws:" && ws.hostname === "127.0.0.1", "Non-loopback Chrome endpoint");
        socket = new WebSocket(ws);
        await new Promise((resolve, reject) => {
            socket.addEventListener("open", resolve, { once: true });
            socket.addEventListener("error", () => reject(Error("Chrome connection failed")), { once: true });
        });
        const requests = new Map();
        let sequence = 0;
        socket.onmessage = ({ data }) => {
            const reply = JSON.parse(data);
            const notify = requests.get(reply.id);
            if (notify) { requests.delete(reply.id); notify(reply); }
        };
        async function cdp(method, params = {}) {
            const id = ++sequence;
            return new Promise((resolve, reject) => {
                const expire = setTimeout(() => { requests.delete(id); reject(Error(method + " timed out")); }, 10000);
                requests.set(id, rsp => {
                    clearTimeout(expire);
                    rsp.error ? reject(Error(rsp.error.message)) : resolve(rsp.result);
                });
                socket.send(JSON.stringify({ id, method, params }));
            });
        }
        async function js(fn, ...args) {
            const result = await cdp("Runtime.evaluate", {
                expression: "(" + fn.toString() + ")(..." + JSON.stringify(args) + ")",
                awaitPromise: true, returnByValue: true,
            });
            if (result.exceptionDetails) throw Error("Browser evaluation failed: " + result.exceptionDetails.text);
            return result.result.value;
        }
        await task({ cdp, js });
    } finally {
        socket?.close();
        process.kill("SIGTERM");
        for (let i = 0; i < 35 && process.exitCode === null && process.signalCode === null; i++) await pause(100);
        if (process.exitCode === null && process.signalCode === null) process.kill("SIGKILL");
        await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 150 });
    }
}
async function login({ cdp, js }, origin, db, user) {
    const auth = await fetch(new URL("/web/session/authenticate", origin), {
        method: "POST", headers: { "content-type": "application/json" }, signal: AbortSignal.timeout(18000),
        body: JSON.stringify({ jsonrpc: "2.0", method: "call", params: { db, login: user.login, password: user.password }, id: 1 }),
    });
    check(auth.ok, "Odoo synthetic authentication failed with HTTP " + auth.status);
    const data = await auth.json();
    check(Boolean(data.result?.uid), "Odoo synthetic account authentication rejected (" + (data.error?.data?.name || "no user") + ")");
    const cookie = auth.headers.getSetCookie().find(header => header.startsWith("session_id="))?.split(";")[0].slice(11);
    check(/^[A-Za-z0-9_-]+$/.test(cookie ?? ""), "Missing disposable Odoo session cookie");
    const result = await cdp("Network.setCookie", {
        name: "session_id", value: cookie, httpOnly: true, path: "/", url: origin,
    });
    check(result.success, "Unable to seed the fresh browser session");
    await cdp("Page.navigate", { url: new URL("/odoo", origin).href });
    await wait("authenticated Odoo web client", () => js(origin => location.origin === origin &&
        Boolean(document.querySelector(".o_main_navbar")), origin));
}
async function appMenu({ js }, id) {
    await wait("Home Menu button", () => js(() => {
        const toggle = document.querySelector(".o_navbar_apps_menu button");
        if (!toggle) return false;
        if (toggle.getAttribute("aria-expanded") !== "true") toggle.click();
        return true;
    }));
    if (!id) return;
    await wait("Asset Register menu", () => js(id => {
        const node = [...document.querySelectorAll(".o_app[data-menu-xmlid]")]
            .find(n => n.dataset.menuXmlid === id && n.getClientRects().length);
        if (!node) return false;
        node.click();
        return true;
    }, id));
}
async function list(browser) {
    await wait("asset list", () => browser.js(() => Boolean(document.querySelector(".o_list_view .o_list_renderer"))));
}
async function search({ cdp, js }, phrase, ref) {
    await js(() => document.querySelectorAll(".o_facet_remove").forEach(node => node.click()));
    await wait("asset search", () => js(() => {
        const input = document.querySelector("input.o_searchview_input");
        if (!input?.getClientRects().length) return false;
        input.click();
        input.focus();
        return true;
    }));
    await cdp("Input.insertText", { text: phrase });
    await wait("search choice", () => js(phrase => {
        const option = [...document.querySelectorAll(".o_searchview_autocomplete a")].find(n =>
            n.getClientRects().length && n.textContent.includes(phrase) && n.textContent.includes("Name or Reference"));
        if (!option) return false;
        option.click();
        return true;
    }, phrase), 19000);
    return await wait("one filtered asset result", () => js((phrase, ref) => {
        const facet = [...document.querySelectorAll(".o_facet_value")].some(n => n.textContent.includes(phrase));
        const rows = [...document.querySelectorAll(".o_list_renderer tr.o_data_row td[name='reference']")];
        return facet && rows.length === 1 && rows[0].textContent.trim() === ref;
    }, phrase, ref));
}
async function openForm({ js }, reference, state, buttons) {
    await wait("filtered list-to-form navigation", () => js(reference => {
        const row = [...document.querySelectorAll(".o_list_renderer tr.o_data_row td[name='reference']")]
            .find(n => n.textContent.trim() === reference);
        if (!row) return false;
        row.click();
        return true;
    }, reference));
    return await wait("form showing " + state + " and expected buttons", () => js((reference, state, buttons) => {
        const form = document.querySelector(".o_form_view");
        if (!form) return null;
        const field = form.querySelector(".o_field_widget[name='reference']");
        const ref = field?.querySelector("input")?.value ?? field?.textContent.trim();
        const actualState = form.querySelector(".o_statusbar_status [aria-checked='true']")?.dataset.value;
        const actualButtons = [...form.querySelectorAll("button")].filter(n => n.getClientRects().length)
            .map(n => n.textContent.trim()).filter(name => name === "Activate" || name === "Retire");
        return ref === reference && actualState === state && JSON.stringify(actualButtons) === JSON.stringify(buttons)
            ? { reference, state, visible_lifecycle_buttons: actualButtons } : null;
    }, reference, state, buttons));
}
async function back({ js }) {
    await wait("asset list breadcrumb", () => js(() => {
        const menu = document.querySelector(".o_control_panel .o_back_button");
        if (!menu) return false;
        menu.click();
        return true;
    }));
}
async function main({ origin, database, seed, operator, outsider }) {
    const url = new URL(origin);
    check(url.protocol === "http:" && url.hostname === "127.0.0.1" && url.port && url.pathname === "/" &&
          !url.username && !url.password, "Only a disposable loopback server is permitted");
    const observed = { status: "STARTED", browser: "Google Chrome Headless", isolated_profiles: true,
        loopback_host_port: Number(url.port), database, login_ui_tested: false,
        session_setup: "authenticated synthetic session using the pinned Odoo JSON-RPC route", checks: {} };
    try {
        await browser("operator", async client => {
            await login(client, origin, database, operator);
            await appMenu(client, seed.menu_xml_id);
            await list(client);
            observed.checks.authorized_menu = true;
            for (const [state, buttons] of Object.entries({ draft: ["Activate"], active: ["Retire"], retired: [] })) {
                if (state !== "draft") { await back(client); await list(client); }
                const record = seed.records[state];
                if (state === "draft") {
                    await search(client, record.name, record.reference);
                    observed.checks.search_by_name = true;
                }
                await search(client, record.reference, record.reference);
                observed.checks.search_by_reference = true;
                observed.checks[state] = await openForm(client, record.reference, state, buttons);
            }
        });
        await browser("outsider", async client => {
            await login(client, origin, database, outsider);
            if (await client.js(() => Boolean(document.querySelector(".o_navbar_apps_menu button")))) {
                await appMenu(client);
            }
            const menu = await client.js(async id => {
                const data = await odoo.loadMenusPromise;
                return {
                    loaded: Boolean(data?.root),
                    inMenuBootstrap: Object.values(data ?? {}).some(node => node.xmlid === id),
                    visible: [...document.querySelectorAll("[data-menu-xmlid]")]
                        .some(node => node.dataset.menuXmlid === id && node.getClientRects().length),
                };
            }, seed.menu_xml_id);
            check(menu.loaded && !menu.visible && !menu.inMenuBootstrap,
                "Unassigned session either exposed the app or did not load its menu tree");
            observed.checks.unassigned_menu_hidden = menu;
        });
        observed.status = "PASS";
    } catch (error) {
        observed.status = "FAIL";
        observed.failure = error.message;
        process.exitCode = 1;
    }
    console.log(JSON.stringify(observed));
}
const chunks = [];
process.stdin.on("data", chunk => chunks.push(chunk));
await finished(process.stdin);
await main(JSON.parse(Buffer.concat(chunks).toString("utf8")));
