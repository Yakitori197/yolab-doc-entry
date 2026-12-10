"use strict";
const $ = id => document.getElementById(id);
let doc = null,
    selected = "",
    pageNo = 1,
    zoomed = false,
    generation = 0;
let dirty = new Map(),
    timer, saving = null;
const states = {
    green: "可信",
    yellow: "請確認",
    red: "規則不符"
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
    const res = await fetch(path, options);
    const data = await res.json();
    if (!res.ok) throw Error(typeof data.detail === "string" ? data.detail : "請重新開啟單據再試。");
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
        const a = node("a", ext === "xlsx" ? "匯出 Excel" : "ERP CSV", "download");
        a.href = "/api/docs/" + d.id + "/export/" + ext;
        a.download = "";
        return a;
    });
}
async function openFile(fn) {
    if (document.body.dataset.busy) return;
    document.body.dataset.busy = "1";
    message("辨識中，請稍候…");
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
    $("credential").textContent = options.claude ? "Claude 會將單據送至 Anthropic API。" : "未設定 Claude 憑證，目前使用離線模式";
    $("samples").replaceChildren(...options.samples.map(s => {
        const b = button("", () => openFile(() => post("/api/samples/" + s.id + "?mode=" + mode(), {})), "sample");
        const tray = node("div", undefined, "tray"),
            img = node("img");
        img.alt = s.name + "範例";
        img.src = "/api/samples/" + s.id + "/thumb";
        img.onerror = () => {
            tray.replaceChildren(node("p", "無法載入範例預覽"));
        };
        tray.append(img);
        const cap = node("div", undefined, "caption");
        cap.append(node("strong", s.name), node("small", s.id === "invoice" ? "含金額異常" : s.file.endsWith("jpg") ? "翻拍照片" : "文字 PDF"));
        b.append(tray, cap);
        return b;
    }));
    const records = $("records");
    records.replaceChildren();
    if (!docs.length) {
        const empty = node("p", "尚無處理紀錄。開啟範例或上傳第一張單據後，紀錄會出現在這裡。");
        empty.id = "empty";
        records.append(empty);
    }
    for (const d of docs) {
        const row = node("div", undefined, "record"),
            left = node("div"),
            right = node("div");
        left.append(node("b", d.number || d.name), node("span", d.party || d.kind));
        right.append(node("small", d.seconds === null ? "待核對 " + (d.yellow + d.red) + " 格" : "已確認入帳"));
        if (d.seconds !== null) right.append(...downloads(d));
        right.append(button("開啟", () => location.hash = "doc/" + d.id));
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
    $("zoom").textContent = zoomed ? "還原" : "放大";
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
    panel.replaceChildren(node("b", key.includes(".") ? "第 " + (+key.split(".")[0] + 1) + " 列 · " + key.split(".")[1] : key), node("p", c.reason + (c.source_reason ? " · " + c.source_reason : "") + (c.note ? " · " + c.note : "")));
    if (c.handled || doc.seconds !== null || c.status === "green") return;
    if (c.status === "red") {
        const note = node("input");
        note.id = "note";
        note.placeholder = "填寫保留原值的原因";
        note.setAttribute("aria-label", "保留原值註記");
        note.onkeydown = e => {
            if (e.key === "Enter") {
                e.preventDefault();
                accept(key).catch(err => message(err.message));
            }
        };
        panel.append(note);
    }
    panel.append(button(c.status === "red" ? "保留原值並註記" : "確認此格", () => accept(key)));
}

function buildCells() {
    const panel = $("fields");
    panel.replaceChildren();

    function control(key) {
        const label = node("label", undefined, "cell"),
            caption = node("span"),
            input = node("input");
        input.dataset.key = key;
        input.setAttribute("aria-label", key);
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
    group("表頭", ["種類", "單號", "日期", "對象", "統一編號"]);
    panel.append(node("h3", "品項明細 · " + doc.rows.length + " 列"));
    doc.rows.forEach((row, n) => {
        const line = node("div", undefined, "item");
        line.append(...Object.keys(row).map(k => control(n + "." + k)));
        panel.append(line);
    });
    group("金額合計", ["小計", "稅額", "總計"]);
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
        label.firstElementChild.textContent = key.split(".").pop() + " · " + (c.handled ? "已核對" : states[c.status]);
    }
    $("title").textContent = (doc.kind || "單據") + "核對";
    $("subtitle").textContent = [doc.name, doc.number, doc.mode === "claude" ? "Claude 模式" : "離線模式：OCR＋規則抽取"].join("　·　");
    $("counts").replaceChildren(node("span", "需確認 " + doc.yellow + " 格", "chip yellow"), node("span", "規則不符 " + doc.red + " 格", "chip red"));
    const finish = $("finish");
    finish.replaceChildren();
    if (doc.seconds !== null) {
        $("status").textContent = "已確認入帳 · 核對用時 " + doc.seconds + " 秒";
        finish.append(...downloads(doc));
    } else {
        const b = button("確認入帳", confirmDoc, "primary");
        b.id = "confirm";
        b.disabled = !!(doc.red + doc.yellow || dirty.size);
        finish.append(b);
        $("status").textContent = doc.red + doc.yellow ? "請逐格核對標記欄位。" : "欄位已核對，可確認入帳。";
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
        }, (_, i) => new Option("第 " + (i + 1) + " 頁", i + 1)));
        zoomed = false;
        $("paper").classList.remove("enlarged");
        $("zoom").textContent = "放大";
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
