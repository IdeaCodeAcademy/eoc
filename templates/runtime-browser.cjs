"use strict";
// The harness supplies a private loopback origin and disposable credentials on stdin.
// Only fixed labels, synthetic references, counts and bounded observations leave this process.
const fs = require("node:fs");
const {base, password, info, identity, iteration, delay} = JSON.parse(fs.readFileSync(0, "utf8"));
const model = "eoc.matrix.asset";
const ref = "UI-" + identity.id + "-" + iteration;
const east = info.company_ids[0], west = info.company_ids[1];
const checks = {};
const result = {status:"BLOCKED", checks, console_errors:0, addon_errors:0, page_errors:0,
    error_categories:{}, worker_activations:0, iteration, reference:ref, states:[], saves:[], actions:[], retries:0};
const start = performance.now();
const ms = () => Math.round(performance.now() - start);
let step = "engine", phase = "start", armed = null;
function requireCheck(value, reason) {
    if (!value) {
        result.problem = reason;
        throw Error("assertion");
    }
}
function ok(name, value=true) {
    checks[name] = value === true;
    requireCheck(checks[name], name);
}
function params(req) {
    if (req.method() !== "POST" || !req.url().startsWith(base+"/web/dataset/")) return {};
    try {return req.postDataJSON()?.params || {};} catch {return {};}
}
function target(req) {
    const data = params(req);
    return data.model === model ? data : {};
}
async function signIn(browser, login, actor=false) {
    const context = await browser.newContext({viewport:{width:1380, height:820}, serviceWorkers:"allow"});
    const p = await context.newPage();
    // Activate the real Odoo worker but keep page requests observable by
    // Playwright's one-shot mutation guard, including after navigation.
    const session = await context.newCDPSession(p);
    await session.send("Network.setBypassServiceWorker", {bypass:true});
    await context.route("**/*", route => {
        const req = route.request();
        if (!req.url().startsWith(base + "/") || !["GET","HEAD"].includes(req.method())) {
            return route.abort();
        }
        return route.continue();
    });
    p.setDefaultTimeout(16000);
    await p.route("**/*", async route => {
        const req = route.request();
        if (!req.url().startsWith(base + "/")) return route.abort();
        const {method, args} = target(req);
        if (actor && ["action_activate","action_retire"].includes(method)) {
            const item = armed;
            if (!item || method !== item.method || item.intercepted_ms != null ||
                !Array.isArray(args?.[0]) || args[0].length !== 1 || args[0][0] !== item.record_id) {
                result.blocked_duplicate_or_wrong_target = true;
                return route.abort();
            }
            item.intercepted_ms = ms();
            if (["17.0","18.0"].includes(identity.version)) {
                // Let the button's pending state and status bar layout finish painting before dispatch.
                item.frames = await p.evaluate(previous => new Promise(resolve => {
                    let frames = 0, width;
                    let pending;
                    const limit = setTimeout(() => { cancelAnimationFrame(pending); resolve(0); }, 2500);
                    function sample() {
                        const bar = document.querySelector(".o_form_view .o_arrow_button_current");
                        const current = bar?.getBoundingClientRect().width;
                        if (current && current === width && bar.textContent.trim().toLowerCase() === previous) {
                            frames++;
                        } else frames = 0;
                        width = current;
                        if (frames < 4) { pending = requestAnimationFrame(sample); return; }
                        clearTimeout(limit);
                        resolve(frames);
                    }
                    sample();
                }), item.previous).catch(() => 0);
                if (!item.frames) {
                    result.timeout = true;
                    return route.abort();
                }
            }
            item.sent_ms = ms();
            result.actions.push(method);
            if (delay && method === "action_activate") {
                // Hold a single response, never re-submit a mutation on timeout or redirect.
                const reply = await route.fetch({maxRedirects:0,maxRetries:0,timeout:12000});
                item.held_ms = ms();
                await new Promise(resolve => setTimeout(resolve, 350));
                item.released_ms = ms();
                return route.fulfill({response:reply});
            }
        }
        return route.continue();
    });
    p.on("pageerror", () => result.page_errors++);
    context.on("console", event => {
        if (event.type() !== "error") return;
        result.console_errors++;
        const msg = event.text();
        const category = /websocket/i.test(msg) ? "websocket" :
            /failed to load resource/i.test(msg) ? "resource" :
            /content security policy/i.test(msg) ? "CSP" :
            /push|service.worker/i.test(msg) ? "worker" :
            /indexeddb/i.test(msg) ? "storage" : /bus_service/i.test(msg) ? "bus" : "other";
        if (category === "resource") {
            const url = event.location().url || "";
            const resource = ["favicon", "websocket", "assets", "image", "font", "bus", "manifest",
                "offline", "web/dataset", "web/static", "web/bundle", "service-worker", "mail"].find(s => url.includes(s));
            result.resource_error = {phase, resource:resource || "other",
                code:msg.match(/net::ERR_[A-Z_]+|[45][0-9]{2}/)?.[0] || "unknown"};
        }
        result.error_categories[category] = (result.error_categories[category] || 0) + 1;
        if (/matrix.asset|matrix assets/i.test(msg + event.location().url)) result.addon_errors++;
    });
    for (let i = 0; i < 15; i++) {
        try {
            const reply = await p.goto(base + "/web/login", {waitUntil:"domcontentloaded", timeout:8000});
            if (reply.ok()) break;
        } catch { /* cold HTTP service */ }
        if (i === 14) throw Error("startup");
        await p.waitForTimeout(400);
    }
    await p.fill("input[name=login]", login);
    await p.fill("input[name=password]", password);
    await p.locator("form.oe_login_form button[type=submit]").first().click();
    await p.locator(".o_main_navbar").waitFor();
    if (identity.version !== "16.0") {
        phase = "worker_activation";
        await p.waitForFunction(async () => {
            const registration = await navigator.serviceWorker.getRegistration();
            return registration?.active?.state === "activated" &&
                registration.active.scriptURL === location.origin + "/web/service-worker.js";
        }, null, {timeout:10000});
        result.worker_activations++;
    }
    return p;
}
const apps = p => p.locator(".o_navbar_apps_menu button,.o_navbar_apps_menu .dropdown-toggle").first().click();
const menu = p => p.locator(".dropdown-menu:visible,.o-dropdown--menu:visible").getByText("Matrix Assets", {exact:true});
const field = (p, key) => p.locator('.o_form_view [name="'+key+'"] input').first();
async function rpc(observer, method, args, options={}, company=east) {
    const res = await observer.request.post(base + "/web/dataset/call_kw/" + model + "/" + method, {
        data:{jsonrpc:"2.0", method:"call", id:1, params:{model,method,args,
            kwargs:{...options,context:{allowed_company_ids:[company],lang:"en_US"}}}},
        timeout:10000,maxRedirects:0
    });
    requireCheck(res.ok(), "orm_http");
    const data = await res.json();
    await res.dispose();
    return data;
}
async function read(observer, reference, company=east) {
    const answer = await rpc(observer,"search_read",[[["reference","=",reference]]],
        {fields:["id","reference","company_id","state","responsible_id","name"],limit:2},company);
    requireCheck(!answer.error && Array.isArray(answer.result), "orm_read");
    return answer.result;
}
async function record(observer, expected, id, name="Browser edited") {
    const rows = await read(observer,ref);
    const row = rows[0];
    requireCheck(rows.length === 1 && Number.isSafeInteger(row.id) && row.id > 0 &&
        (!id || id === row.id) && row.reference === ref && row.company_id[0] === east &&
        row.responsible_id[0] === info.user_id && row.name === name, "orm_identity");
    const observation = {id:row.id, state:row.state, company:east, ms:ms()};
    requireCheck(["draft","active","retired"].includes(row.state), "orm_unknown");
    if (expected) requireCheck(row.state === expected, "orm_state");
    return observation;
}
async function response(p, methods, click, item) {
    const [res] = await Promise.all([
        p.waitForResponse(r => methods.includes(target(r.request()).method),{timeout:16000}),
        click()
    ]);
    const payload = await res.json();
    item.response_ms = ms();
    item.method = target(res.request()).method;
    item.outcome = res.ok() && !payload.error && Object.hasOwn(payload,"result") ? "PASS" : "FAIL";
    requireCheck(item.outcome === "PASS","rpc_rejected");
}
function badge() {
    const nodes = document.querySelectorAll('.o_form_view .o_arrow_button_current,.o_form_view .o_statusbar_status [aria-checked="true"]');
    const selected = Array.from(nodes).filter(n => n.offsetWidth && n.offsetHeight);
    if (selected.length !== 1) return "unresolved";
    const label = selected[0].textContent.trim().toLowerCase();
    const code = selected[0].getAttribute("data-value");
    if (code && code !== label) return "inconsistent";
    return ["draft","active","retired"].includes(label) ? label : "unresolved";
}
async function rendered(p, expected, item, key) {
    phase = key;
    const input = field(p,"reference");
    await input.waitFor();
    await p.locator('.o_form_view .o_arrow_button_current,.o_form_view .o_statusbar_status [aria-checked="true"]').first().waitFor({state:"attached"});
    const sample = item[key] = {initial:await p.evaluate(badge), first_ms:ms()};
    const until = performance.now() + 5500;
    let consecutive = 0;
    do {
        const same = (await input.inputValue()) === ref && (await field(p,"name").inputValue()) === "Browser edited";
        sample.value = await p.evaluate(badge);
        sample.ms = ms();
        if (same && sample.value === expected) {
            if (++consecutive === 3) return sample.value;
        } else consecutive = 0;
        await p.evaluate(() => new Promise(resolve => requestAnimationFrame(() => resolve())));
    } while (performance.now() < until);
    result.timeout = true;
    return "unresolved";
}
async function openList(p) {
    await apps(p);
    await menu(p).last().click();
    await p.locator(".o_data_row").filter({hasText:"Matrix Drill"}).first().waitFor();
}
async function reopen(p) {
    phase = "navigate_list";
    await openList(p);
    const row = p.locator('.o_data_row').filter({has:p.getByText(ref,{exact:true})});
    // The seed row may paint before the saved record. Wait only for the
    // exact reference, without repeating navigation or a state transition.
    phase = "reopen_reference";
    await row.waitFor({state:"visible", timeout:5500});
    requireCheck(await row.count() === 1, "reopen_reference");
    await row.locator('td[name="reference"]').click();
}
async function transition(p, observer, id, action, previous, expected) {
    step = action;
    phase = "before";
    const method = "action_"+action;
    const item = {...identity, role:"operator", company:east, model, reference:ref, record_id:id,
        previous, action, method, expected, start_ms:ms(), result:"FAIL"};
    result.states.push(item);
    item.prior_orm = await record(observer,previous,id);
    const button = p.locator('button[name="'+method+'"]:visible');
    await button.waitFor();
    requireCheck(await field(p,"reference").inputValue() === ref, "action_record");
    phase = "rpc";
    armed = item;
    try {
        await response(p,[method],()=>button.click(),item);
    } finally {
        armed = null;
        // An unknown RPC outcome must be reconciled before the attempt ends. Never click again.
        item.orm = await record(observer,null,id);
    }
    requireCheck(item.orm.state === expected,"orm_state");
    phase = "buttons";
    await button.waitFor({state:"hidden"});
    await p.locator('button[name="action_retire"]:visible').waitFor({state:action==="activate"?"visible":"hidden"});
    item.beforeReload = await rendered(p,expected,item,"rendered");
    phase = "reload";
    await p.reload({waitUntil:"domcontentloaded"});
    item.persisted = await rendered(p,expected,item,"reload");
    await reopen(p);
    item.reopened = await rendered(p,expected,item,"reopen");
    item.final_orm = await record(observer,expected,id);
    if (iteration === 1) {
        const target = p.locator('.o_form_view .o_arrow_button_current:visible').first();
        if (await target.count() && (await target.textContent()).trim().toLowerCase() === expected) {
            item.image = (await target.screenshot({timeout:3000,animations:"disabled"})).toString("base64");
        }
    }
    item.end_ms=ms();
    ok(step, item.beforeReload === expected && item.persisted === expected && item.reopened === expected);
    item.result = "PASS";
}

async function probeWorker(p) {
    // Use only the disposable observer after every business action has finished.
    const context = p.context();
    const prefix = identity.version === "17.0" ? "/web" : "/odoo";
    const tag = "eoc-" + require("node:crypto").randomUUID();
    phase = "offline_cache";
    const cached = await p.evaluate(async path => {
        const response = await caches.match(path);
        return response?.ok ? response.text() : "";
    }, prefix + "/offline");
    requireCheck(cached.length > 0, "offline_cache");
    // Keep the registration and cache, but disconnect only a fresh tab.
    // Closing the observer also removes the live mail permission listener.
    const tab = await context.newPage();
    tab.on("pageerror", () => result.page_errors++);
    await p.close();
    const cdp = await context.newCDPSession(tab);
    await context.setOffline(true);
    phase = "offline_navigation";
    await tab.waitForFunction(() => !navigator.onLine, null, {timeout:3000});
    const response = await tab.goto(base + prefix + "?debug=assets&eoc=" + tag, {waitUntil:"domcontentloaded", timeout:10000});
    requireCheck(response?.ok() && response.fromServiceWorker(), "offline_worker");
    requireCheck(await response.text() === cached, "offline_content");
    result.offline_cache = "MATCH";

    // Grant only after the offline document replaces the web client. The
    // live mail client can initiate provider subscription on permission changes.
    requireCheck(await tab.evaluate(() => !document.querySelector(".o_main_navbar")), "offline_document");
    phase = "push_registration";
    let registrationId;
    cdp.on("ServiceWorker.workerRegistrationUpdated", ({registrations}) => {
        for (const item of registrations) {
            if (!item.isDeleted && item.scopeURL === base + prefix) registrationId = item.registrationId;
        }
    });
    await cdp.send("ServiceWorker.enable");
    await context.grantPermissions(["notifications"], {origin:base});
    const title = "EOC local test";
    const payload = {title, options:{tag, body:"Disposable browser check", silent:true, data:{probe:tag}}};
    const deadline = performance.now() + 3000;
    while (!registrationId && performance.now() < deadline) await tab.waitForTimeout(50);
    requireCheck(Boolean(registrationId), "push_registration");
    phase = "push_delivery";
    requireCheck(await tab.evaluate(async tag => {
        const reg = await navigator.serviceWorker.getRegistration();
        return (await reg.getNotifications({tag})).length === 0;
    }, tag), "push_preexisting");
    await cdp.send("ServiceWorker.deliverPushMessage", {origin:base, registrationId, data:JSON.stringify(payload)});
    await tab.waitForFunction(async ({title, tag}) => {
        const reg = await navigator.serviceWorker.getRegistration();
        const items = await reg.getNotifications({tag});
        if (items.length !== 1 || items[0].title !== title || items[0].data?.probe !== tag) return false;
        items[0].close();
        return true;
    }, {title,tag}, {timeout:6000});
    result.push_delivery = "LOCAL_CDP";
    // Keep the observer offline until disposal. Odoo reloads on reconnect.
    await context.close();
}

async function exercise(browser) {
    step = "login";
    const p = await signIn(browser, info.login, true);
    const observer = await signIn(browser, info.login);
    requireCheck((await read(observer,ref)).length === 0, "duplicate_identity");
    ok(step);
    step = "menu";
    await apps(p);
    await menu(p).last().click();
    ok(step);
    step = "action_list";
    const rows = p.locator(".o_data_row");
    await rows.filter({hasText:"Matrix Press"}).first().waitFor();
    ok(step, await rows.filter({hasText:"Matrix Gauge"}).count() === 0);
    step = "search";
    const search = p.locator(".o_searchview_input").first();
    await search.fill("MAT-01");
    await p.getByText(/Search.*Reference.*MAT-01/i).first().waitFor();
    await search.press("Enter");
    await rows.filter({hasText:"Matrix Press"}).first().waitFor({state:"detached"});
    // Reference search is a substring match. A transfer keeps the display
    // name and prefixes the reference, so compare the complete set of keys.
    const keys = await rows.locator('td[name="reference"]').allTextContents();
    const expectedKeys = ["MAT-01", ...info.mappedReferences].sort();
    const actualKeys = keys.map(text => text.trim()).sort();
    result.search = {expected:expectedKeys.length, observed:actualKeys.length,
        original:actualKeys.filter(key => key === "MAT-01").length};
    ok(step, actualKeys.length === expectedKeys.length &&
        actualKeys.every((key, i) => key === expectedKeys[i]) &&
        await rows.count() === expectedKeys.length &&
        await rows.filter({hasText:"Matrix Drill"}).count() === expectedKeys.length);
    step = "form";
    await p.locator(".o_list_button_add:visible").first().click();
    result.form_progress = "new_clicked";

    await field(p,"reference").fill(ref);
    result.form_progress = "reference_entered";
    ok(step);
    step = "required";
    const save = p.locator(".o_form_button_save:visible").first();
    await save.click();
    await p.locator('.o_field_invalid[name="name"],[name="name"] .o_field_invalid').first().waitFor();
    ok(step);
    const persist = async (kind, methods, name, id) => {
        step=kind;
        phase="save";
        const saved={kind,start_ms:ms()};
        result.saves.push(saved);
        await field(p,"name").fill(name);
        await response(p,methods,()=>save.click(),saved);
        await save.waitFor({state:"hidden"});
        saved.orm = await record(observer,"draft",id,name);
        ok(step, await field(p,"reference").inputValue() === ref && await field(p,"name").inputValue() === name);
        return saved.orm.id;
    };
    const id = await persist("create",["create","web_save"],"Browser asset");
    await persist("edit",["write","web_save"],"Browser edited",id);
    phase="draft";
    await p.reload({waitUntil:"domcontentloaded"});
    requireCheck(await rendered(p,"draft",result,"draft") === "draft","draft_not_visible");
    await transition(p,observer,id,"activate","draft","active");
    await transition(p,observer,id,"retire","active","retired");
    step = "terminal";
    phase = "negative";
    const negative = await rpc(observer,"action_activate",[[id]]);
    result.negative = {denied:negative.error?.data?.name === "odoo.exceptions.ValidationError",
        orm:await record(observer,"retired",id)};
    ok(step, result.negative.denied && await p.locator('button[name="action_activate"]:visible').count() === 0);

    step = "company";
    // Switch from a list. Reloading an East-only form in West may raise a
    // record-rule error before the user can reach the West list.
    await apps(p);
    await menu(p).last().click();
    await rows.filter({hasText:"Matrix Drill"}).first().waitFor();
    result.company_progress = "east_list";
    const company = p.locator(".o_switch_company_menu .oe_topbar_name:visible");
    await company.filter({hasText:info.companies[0]}).first().click();
    await p.getByText(info.companies[1],{exact:true}).last().click();
    result.company_progress = "west_selected";
    await company.filter({hasText:info.companies[1]}).first().waitFor();
    result.company_progress = "west_active";
    await rows.filter({hasText:"Matrix Gauge"}).first().waitFor();
    const westRows = await read(observer,"WEB-WEST",west);
    result.company = {east,west,west_visible:westRows.length===1 && westRows[0].company_id[0]===west,
        east_hidden:(await read(observer,ref,west)).length===0};
    ok(step, result.company.west_visible && result.company.east_hidden &&
        await rows.filter({hasText:"Matrix Drill"}).count() === 0);
    phase = "permissions";
    step = "access";
    const other = await signIn(browser, info.denied_login);
    await apps(other);
    await other.locator(".dropdown-menu:visible,.o-dropdown--menu:visible").first().waitFor();
    ok(step, await menu(other).count() === 0);
    if (identity.version === "16.0") {
        result.push_delivery = result.offline_cache = "NOT_APPLICABLE";
    } else {
        await probeWorker(observer);
    }
    ok("frontend", !result.blocked_duplicate_or_wrong_target && result.console_errors === 0 && result.addon_errors === 0 && result.page_errors === 0);
}
(async () => {
    let browser;
    try {
        if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) throw Error();
        const {chromium} = require("playwright-core");
        browser = await chromium.launch({channel:"chrome"}).catch(() => chromium.launch());
        result.engine = "Chromium " + browser.version();
        result.status = "FAIL";
        await exercise(browser);
        result.status = "PASS";
    } catch (err) {
        result.timeout = Boolean(result.timeout || err.name === "TimeoutError");
        result.phase = phase;
        result.incomplete = step;
        checks[step] = false;
    } finally {
        if (browser) await browser.close();
        result.elapsed_ms = ms();
        console.log("EOC_BROWSER " + JSON.stringify(result));
    }
})();
