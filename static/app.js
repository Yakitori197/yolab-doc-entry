"use strict";
const $ = id => document.getElementById(id);
let doc = null,
    selected = "",
    pageNo = 1,
    zoomed = false,
    generation = 0;
let dirty = new Map(),
    timer, saving = null;
const translations = {
    "單據入帳 · YoLab": "Document Entry · YoLab",
    "單據入帳": "Document Entry",
    "單據列表": "Documents",
    "選一張範例或上傳單據，開始核對欄位。": "Open a sample or upload a document to review its fields.",
    "上傳單據": "Upload document",
    "辨識方式": "Extraction",
    "離線模式：OCR＋規則抽取": "Offline · OCR and rules",
    "範例單據": "Sample documents",
    "星禾試製": "Demo Orbit Works",
    "本次處理紀錄": "Recent documents",
    "重新啟動後清除": "Cleared on server restart",
    "支援 PDF、JPG、PNG，每檔最多 10 MiB，PDF 最多 5 頁。": "PDF, JPG or PNG · Up to 10 MiB per file and 5 pages per PDF",
    "‹ 返回單據列表": "‹ Back to documents",
    "確認單據": "Review document",
    "原始單據": "Original document",
    "放大": "Zoom in",
    "還原": "Reset zoom",
    "預覽無法載入，請重新開啟單據。": "Preview unavailable. Reopen the document.",
    "欄位核對": "Review fields",
    "Tab 跳至待處理格 · Enter 確認": "Tab to next flag · Enter to accept",
    "可信": "OK",
    "請確認": "Check",
    "規則不符": "Error",
    "請重新開啟單據再試。": "Reopen the document and try again.",
    "匯出 Excel": "Export Excel",
    "辨識中，請稍候…": "Reading document…",
    "Claude 會將單據送至 Anthropic API。": "Claude sends your document to the Anthropic API.",
    "未設定 Claude 憑證，目前使用離線模式": "Claude credentials unavailable. Using offline mode.",
    "範例": " sample",
    "無法載入範例預覽": "Sample preview unavailable",
    "含金額異常": "Amount mismatch",
    "翻拍照片": "Simulated photo",
    "文字 PDF": "Text PDF",
    "尚無處理紀錄。開啟範例或上傳第一張單據後，紀錄會出現在這裡。": "Documents you open or upload will appear here.",
    "已確認入帳": "Confirmed",
    "開啟": "Open",
    "填寫保留原值的原因": "Reason to keep value",
    "保留原值註記": "Review note",
    "保留原值並註記": "Keep with note",
    "確認此格": "Accept field",
    "表頭": "Header",
    "金額合計": "Totals",
    "已核對": "Reviewed",
    "單據": "Document",
    "Claude 模式": "Claude mode",
    "確認入帳": "Confirm document",
    "請逐格核對標記欄位。": "Review each flagged field before confirming.",
    "欄位已核對，可確認入帳。": "All checks complete. Ready to confirm.",
    "預覽頁碼": "Preview page",
    "單據原稿": "Original document",
    "待核對 {n} 格": "Pending · {n}",
    "第 {n} 列 · ": "Line {n} · ",
    "品項明細 · {n} 列": "Line items · {n}",
    "{n}核對": "Review {n}",
    "需確認 {n} 格": "To check · {n}",
    "規則不符 {n} 格": "Errors · {n}",
    "已確認入帳 · 核對用時 {n} 秒": "Confirmed · Review time {n} s",
    "第 {n} 頁": "Page {n}"
};
const chineseTitles = new Map([
    ["Invoice", "發票"],
    ["Purchase Order", "採購單"],
    ["Delivery Note", "送貨單"]
]);
const requested = new URL(location.href).searchParams.get("lang");
let language = requested;
try {
    if (!["en", "zh"].includes(language)) language = localStorage.getItem("language");
    else localStorage.setItem("language", language);
} catch {
    // The URL still works when storage is disabled.
}
const english = language === "en";
const lang = english ? "en" : "zh";
const localized = path => path + (path.includes("?") ? "&" : "?") + "lang=" + lang;

function t(key, value = "") {
    return (english ? translations[key] : key).replace("{n}", () => value);
}

function fieldTitle(key) {
    const label = cells()[key].label;
    return key.includes(".") ? t("第 {n} 列 · ", Number(key.split(".")[0]) + 1) + label : label;
}

if (english) {
    document.documentElement.lang = "en";
    const walker = document.createTreeWalker(document, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
        const item = walker.currentNode;
        const key = item.data.trim();
        if (Object.hasOwn(translations, key)) item.data = item.data.replace(key, t(key));
    }
    $("page").setAttribute("aria-label", t("預覽頁碼"));
    $("scan").alt = t("單據原稿");
}
for (const control of document.querySelectorAll("[data-lang]")) {
    control.setAttribute("aria-pressed", control.dataset.lang === lang);
    control.onclick = async () => {
        if (document.body.dataset.busy || control.dataset.lang === lang) return;
        try {
            await flush();
            const target = new URL(location.href);
            target.searchParams.set("lang", control.dataset.lang);
            location.replace(target);
        } catch (err) {
            message(err.message);
        }
    };
}
const states = {
    green: t("可信"),
    yellow: t("請確認"),
    red: t("規則不符")
};
const mode = () => document.querySelector('input[name=mode]:checked').value;
const cells = () => Object.assign({}, doc.fields, ...doc.rows.map((row, n) => Object.fromEntries(Object.entries(row).map(([k, c]) => [n + "." + k, c]))));

function node(tag, text, cls) {
    const e = document.createElement(tag);
    if (text !== undefined) e.textContent = text;
    if (cls) e.className = cls;
    return e;
}

function message(text = "") {
    $("message").textContent = text;
    $("message").hidden = !text;
}
async function api(path, options) {
    const res = await fetch(localized(path), options);
    const data = await res.json();
    if (!res.ok) throw Error(typeof data.detail === "string" ? data.detail : t("請重新開啟單據再試。"));
    return data;
}
const post = (path, data) => api(path, {
    method: "POST",
    headers: {
        "Content-Type": "application/json"
    },
    body: JSON.stringify(data)
});

function button(text, fn, cls) {
    const b = node("button", text, cls);
    b.onclick = () => Promise.resolve(fn()).catch(e => message(e.message));
    return b;
}

function downloads(d) {
    return ["xlsx", "csv"].map(ext => {
        const a = node("a", ext === "xlsx" ? t("匯出 Excel") : "ERP CSV", "download");
        a.href = localized("/api/docs/" + d.id + "/export/" + ext);
        a.download = "";
        return a;
    });
}
async function openFile(fn) {
    if (document.body.dataset.busy) return;
    document.body.dataset.busy = "1";
    message(t("辨識中，請稍候…"));
    try {
        const d = await fn();
        message();
        location.hash = "doc/" + d.id;
    } catch (e) {
        message(e.message);
    } finally {
        delete document.body.dataset.busy;
    }
}
async function home() {
    const [options, docs] = await Promise.all([api("/api/options"), api("/api/docs")]);
    $("ai").disabled = !options.claude;
    $("credential").textContent = options.claude ? t("Claude 會將單據送至 Anthropic API。") : t("未設定 Claude 憑證，目前使用離線模式");
    $("samples").replaceChildren(...options.samples.map(s => {
        const b = button("", () => openFile(() => post("/api/samples/" + s.id + "?mode=" + mode(), {})), "sample");
        const tray = node("div", undefined, "tray"),
            img = node("img");
        img.alt = s.name + t("範例");
        img.src = localized("/api/samples/" + s.id + "/thumb");
        img.onerror = () => {
            tray.replaceChildren(node("p", t("無法載入範例預覽")));
        };
        tray.append(img);
        const cap = node("div", undefined, "caption");
        cap.append(node("strong", s.name), node("small", s.id === "invoice" ? t("含金額異常") : s.file.endsWith("jpg") ? t("翻拍照片") : t("文字 PDF")));
        b.append(tray, cap);
        return b;
    }));
    const records = $("records");
    records.replaceChildren();
    if (!docs.length) {
        const empty = node("p", t("尚無處理紀錄。開啟範例或上傳第一張單據後，紀錄會出現在這裡。"));
        empty.id = "empty";
        records.append(empty);
    }
    for (const d of docs) {
        const row = node("div", undefined, "record"),
            left = node("div"),
            right = node("div");
        left.append(node("b", d.number || d.name), node("span", d.party || d.kind));
        right.append(node("small", d.seconds === null ? t("待核對 {n} 格", d.yellow + d.red) : t("已確認入帳")));
        if (d.seconds !== null) right.append(...downloads(d));
        right.append(button(t("開啟"), () => location.hash = "doc/" + d.id));
        row.append(left, right);
        records.append(row);
    }
}
$("file").onchange = e => {
    const file = e.target.files[0];
    e.target.value = "";
    if (file) openFile(() => api("/api/upload?name=" + encodeURIComponent(file.name) + "&mode=" + mode(), {
        method: "POST",
        body: file
    }));
};

function paintBox() {
    const c = cells()[selected],
        box = $("box");
    box.hidden = !(c?.box && c.page === pageNo && $("scan").naturalWidth && !$("scan").hidden);
    if (box.hidden) return;
    const [x, y, r, b] = c.box;
    Object.assign(box.style, {
        left: x * 100 + "%",
        top: y * 100 + "%",
        width: (r - x) * 100 + "%",
        height: (b - y) * 100 + "%"
    });
}

function showPage(n) {
    pageNo = n;
    $("page").value = n;
    $("scan").hidden = true;
    $("box").hidden = true;
    $("imageError").hidden = true;
    $("scan").onload = () => {
        $("scan").hidden = false;
        paintBox();
    };
    $("scan").onerror = () => {
        $("scan").hidden = true;
        $("box").hidden = true;
        $("imageError").hidden = false;
    };
    $("scan").src = "/api/docs/" + doc.id + "/page/" + n;
}
$("page").onchange = e => showPage(+e.target.value);
$("zoom").onclick = () => {
    zoomed = !zoomed;
    $("paper").classList.toggle("enlarged", zoomed);
    $("zoom").textContent = zoomed ? t("還原") : t("放大");
};

function inputFor(key) {
    return [...$("fields").querySelectorAll("input")].find(i => i.dataset.key === key);
}

function select(key) {
    selected = key;
    const c = cells()[key];
    if (!c) return;
    for (const item of $("fields").querySelectorAll("label")) item.classList.toggle("selected", item.firstElementChild.nextElementSibling.dataset.key === key);
    if (c.page && c.page !== pageNo) showPage(c.page);
    else paintBox();
    const panel = $("action");
    panel.replaceChildren(node("b", fieldTitle(key)), node("p", c.reason + (c.source_reason ? " · " + c.source_reason : "") + (c.note ? " · " + c.note : "")));
    if (c.handled || doc.seconds !== null || c.status === "green") return;
    if (c.status === "red") {
        const note = node("input");
        note.id = "note";
        note.placeholder = t("填寫保留原值的原因");
        note.setAttribute("aria-label", t("保留原值註記"));
        note.onkeydown = e => {
            if (e.key === "Enter") {
                e.preventDefault();
                accept(key).catch(err => message(err.message));
            }
        };
        panel.append(note);
    }
    panel.append(button(c.status === "red" ? t("保留原值並註記") : t("確認此格"), () => accept(key)));
}

function buildCells() {
    const panel = $("fields");
    panel.replaceChildren();

    function control(key) {
        const label = node("label", undefined, "cell"),
            caption = node("span"),
            input = node("input");
        input.dataset.key = key;
        input.setAttribute("aria-label", english ? fieldTitle(key) : key);
        input.maxLength = 256;
        input.onfocus = () => select(key);
        input.oninput = () => {
            dirty.set(key, input.value);
            $("confirm")?.setAttribute("disabled", "");
            clearTimeout(timer);
            timer = setTimeout(() => flush().catch(e => message(e.message)), 280);
        };
        input.onkeydown = async e => {
            if (e.key !== "Tab" && e.key !== "Enter") return;
            if (e.key === "Tab" && !Object.values(cells()).some(c => c.status !== "green" && !c.handled)) return;
            e.preventDefault();
            try {
                await flush();
                if (e.key === "Tab") jump(key, e.shiftKey ? -1 : 1);
                else if (cells()[key].handled) jump(key, 1);
                else if (cells()[key].status === "red") $("note")?.focus();
                else if (cells()[key].status === "yellow") await accept(key);
                else jump(key, 1);
            } catch (err) {
                message(err.message);
            }
        };
        label.append(caption, input);
        return label;
    }

    function group(title, keys) {
        panel.append(node("h3", title));
        const grid = node("div", undefined, "grid");
        grid.append(...keys.map(control));
        panel.append(grid);
    }
    group(t("表頭"), ["種類", "單號", "日期", "對象", "統一編號"]);
    panel.append(node("h3", t("品項明細 · {n} 列", doc.rows.length)));
    doc.rows.forEach((row, n) => {
        const line = node("div", undefined, "item");
        line.append(...Object.keys(row).map(k => control(n + "." + k)));
        panel.append(line);
    });
    group(t("金額合計"), ["小計", "稅額", "總計"]);
}

function refresh() {
    const all = cells();
    for (const input of $("fields").querySelectorAll("input")) {
        const key = input.dataset.key,
            c = all[key],
            label = input.parentElement;
        if (!dirty.has(key) && input.value !== c.value) input.value = c.value;
        input.readOnly = doc.seconds !== null;
        label.className = "cell " + c.status;
        label.firstElementChild.textContent = c.label + " · " + (c.handled ? t("已核對") : states[c.status]);
    }
    const kind = english ? doc.kind : chineseTitles.get(doc.kind) ?? doc.kind;
    $("title").textContent = t("{n}核對", kind || t("單據"));
    $("subtitle").textContent = [doc.name, doc.number, doc.mode === "claude" ? t("Claude 模式") : t("離線模式：OCR＋規則抽取")].join("　·　");
    $("counts").replaceChildren(node("span", t("需確認 {n} 格", doc.yellow), "chip yellow"), node("span", t("規則不符 {n} 格", doc.red), "chip red"));
    const finish = $("finish");
    finish.replaceChildren();
    if (doc.seconds !== null) {
        $("status").textContent = t("已確認入帳 · 核對用時 {n} 秒", doc.seconds);
        finish.append(...downloads(doc));
    } else {
        const b = button(t("確認入帳"), confirmDoc, "primary");
        b.id = "confirm";
        b.disabled = !!(doc.red + doc.yellow || dirty.size);
        finish.append(b);
        $("status").textContent = doc.red + doc.yellow ? t("請逐格核對標記欄位。") : t("欄位已核對，可確認入帳。");
    }
    if (selected) select(selected);
}
async function flush() {
    clearTimeout(timer);
    if (saving) {
        await saving;
        if (dirty.size) return flush();
        return;
    }
    if (!dirty.size) return;
    const id = doc.id;
    saving = (async () => {
        while (dirty.size && doc?.id === id) {
            const [key, value] = dirty.entries().next().value;
            const updated = await post("/api/docs/" + id + "/field", {
                version: doc.version,
                key,
                value,
                action: "edit"
            });
            if (doc?.id !== id) return;
            if (dirty.get(key) === value) dirty.delete(key);
            doc = updated;
            refresh();
        }
    })();
    try {
        await saving;
    } finally {
        saving = null;
    }
}

function jump(key, direction) {
    const all = Object.keys(cells()),
        start = all.indexOf(key);
    for (let i = 1; i <= all.length; i++) {
        const k = all[(start + i * direction + all.length) % all.length],
            c = cells()[k];
        if (c.status !== "green" && !c.handled) {
            inputFor(k)?.focus();
            return;
        }
    }
    $("confirm")?.focus();
}
async function accept(key) {
    const note = $("note")?.value || "";
    await flush();
    doc = await post("/api/docs/" + doc.id + "/field", {
        version: doc.version,
        key,
        action: "accept",
        note
    });
    message();
    refresh();
    jump(key, 1);
}
async function confirmDoc() {
    await flush();
    doc = await post("/api/docs/" + doc.id + "/confirm", {
        version: doc.version
    });
    message();
    refresh();
}
async function route() {
    const g = ++generation;
    message();
    try {
        if (dirty.size || saving) await flush();
        const id = location.hash.match(/^#doc\/([a-f0-9]+)$/)?.[1];
        $("home").hidden = !!id;
        $("review").hidden = !id;
        if (!id) {
            doc = null;
            await home();
            return;
        }
        const data = await api("/api/docs/" + id);
        if (g !== generation) return;
        doc = data;
        selected = "";
        dirty.clear();
        $("page").replaceChildren(...Array.from({
            length: doc.pages
        }, (_, i) => new Option(t("第 {n} 頁", i + 1), i + 1)));
        zoomed = false;
        $("paper").classList.remove("enlarged");
        $("zoom").textContent = t("放大");
        buildCells();
        showPage(1);
        refresh();
        const first = Object.keys(cells()).find(k => cells()[k].status === "red" && !cells()[k].handled) || Object.keys(cells()).find(k => cells()[k].status === "yellow") || "單號";
        inputFor(first)?.focus({
            preventScroll: true
        });
        inputFor(first)?.scrollIntoView({
            block: "nearest"
        });
        window.scrollTo(0, 0);
    } catch (e) {
        message(e.message);
    }
}
window.addEventListener("hashchange", route);
route();
