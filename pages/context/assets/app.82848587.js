/* AUTO-GENERATED from pages/context/source.html — DO NOT EDIT! Edit pages/context/source.html and run: python3 scripts/build_context_assets.py */
(function () {
"use strict";
var PAGE = 200;
var COMPRESS_AT = 0.82;
var REMINDER_RE = /<system[-_\s]*reminder>[\s\S]*?<\/system[-_\s]*reminder>/gi;
var ICONS = {
x: '<path d="M6 6l12 12M18 6 6 18"/>',
refresh: '<path d="M20 11.5a8 8 0 1 1-2.4-5.7"/><path d="M20 4.5v5h-5"/>',
undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
plus: '<path d="M12 5v14M5 12h14"/>',
left: '<path d="m15 18-6-6 6-6"/>',
right: '<path d="m9 18 6-6-6-6"/>',
chev: '<path d="m9 6 6 6-6 6"/>',
menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>',
edit: '<path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="m13.5 6.5 4 4"/>',
copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/>',
globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.4 2.5 3.6 5.3 3.6 8.5s-1.2 6-3.6 8.5c-2.4-2.5-3.6-5.3-3.6-8.5s1.2-6 3.6-8.5z"/>',
tool: '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.1L4 16.7 7.3 20l5.3-5.3a4 4 0 0 0 5.1-5.4l-2.5 2.5-2.7-.7-.7-2.7z"/>',
clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
image: '<rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="m20 16-4.5-4.5L7 19"/>',
insert: '<path d="M4 12h10M10 8l4 4-4 4M19 5v14"/>',
spark: '<path d="M12 3.5l2.1 5.4 5.4 2.1-5.4 2.1L12 18.5l-2.1-5.4L4.5 11l5.4-2.1z"/>',
cal: '<rect x="4" y="5.5" width="16" height="14.5" rx="2"/><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4"/>',
bowl: '<path d="M3.5 11.5h17a8.5 8.5 0 0 1-17 0z"/><path d="M8.5 8c0-1.3 1-1.7 1-3M12.5 8c0-1.3 1-1.7 1-3"/>',
box: '<path d="M4 8.5 12 4.5l8 4v7l-8 4-8-4z"/><path d="m4 8.5 8 4 8-4M12 12.5v7"/>'
, filter: '<path d="M4 6h16M7 12h10M10 18h4"/>'
, coin: '<circle cx="12" cy="12" r="8.5"/><path d="M9 9.5h6M9 12.5h6M12 12.5v4.5M9.5 7l2.5 2.5L14.5 7"/>'
, flame: '<path d="M12 3.5c1.5 2.8 5 4.9 5 9a5 5 0 0 1-10 0c0-2 1-3.9 2.4-5.2-.1 1.4.6 2.4 1.6 2.7-.4-2.1 0-4.4 1-6.5z"/>'
};
var _ICON_CACHE = {};
function icon(name) {
var tpl = _ICON_CACHE[name];
if (!tpl) {
var wrap = document.createElement("span");
wrap.innerHTML = '<svg class="i" viewBox="0 0 24 24" aria-hidden="true">' + (ICONS[name] || "") + "</svg>";
tpl = wrap.firstChild;
_ICON_CACHE[name] = tpl;
}
return tpl.cloneNode(true);
}
var PROPS = { value: 1, checked: 1, disabled: 1, hidden: 1, open: 1, rows: 1, placeholder: 1, title: 1, type: 1, selected: 1 };
function h(tag, props) {
var e = document.createElement(tag);
if (props) {
Object.keys(props).forEach(function (k) {
var v = props[k];
if (v === null || v === undefined || v === false) { return; }
if (k === "class") { e.className = v; }
else if (k === "text") { e.textContent = v; }
else if (k === "style") { e.style.cssText = v; }
else if (k === "data") { Object.keys(v).forEach(function (d) { e.dataset[d] = v[d]; }); }
else if (k.slice(0, 2) === "on") { e.addEventListener(k.slice(2), v); }
else if (PROPS[k]) { e[k] = v; }
else { e.setAttribute(k, v === true ? "" : v); }
});
}
for (var i = 2; i < arguments.length; i++) { add(e, arguments[i]); }
if (tag === "button" && e.childNodes.length === 1 && String(e.firstChild.nodeName).toLowerCase() === "svg" && /(^|\s)btn(\s|$)/.test(e.className)) { e.classList.add("ibtn"); }
return e;
}
function add(e, kid) {
if (kid === null || kid === undefined || kid === false) { return; }
if (Array.isArray(kid)) { kid.forEach(function (k) { add(e, k); }); return; }
e.appendChild(typeof kid === "object" ? kid : document.createTextNode(String(kid)));
}
function $(id) { return document.getElementById(id); }
function clear(e) { while (e.firstChild) { e.removeChild(e.firstChild); } return e; }
var store = {
get: function (k, d) {
try { var v = window.localStorage.getItem("se_ctx_" + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; }
},
set: function (k, v) {
try { window.localStorage.setItem("se_ctx_" + k, JSON.stringify(v)); } catch (e) {   }
}
};
var swr = {
get: function (k, maxAgeMs) {
try {
var raw = window.localStorage.getItem("se_swr_" + k);
if (!raw) { return null; }
var pack = JSON.parse(raw);
if (!pack || !pack.d) { return null; }
if (maxAgeMs && pack.at && (Date.now() - pack.at) > maxAgeMs) { return null; }
return pack.d;
} catch (e) { return null; }
},
set: function (k, d) {
try {
var s = JSON.stringify({ at: Date.now(), d: d });
if (s.length > 260000) { return; }
window.localStorage.setItem("se_swr_" + k, s);
} catch (e) {   }
}
};
function bridge() { return window.AstrBotPluginPage; }
function api(path, params) {
var b = bridge();
return b ? b.apiGet(path, params || {}) : Promise.reject(new Error("页面桥接未就绪"));
}
function post(path, body) {
var b = bridge();
return b ? b.apiPost(path, body || {}) : Promise.reject(new Error("页面桥接未就绪"));
}
function errMsg(e) { return (e && e.message) ? e.message : String(e); }
function fmtN(n) { return Number(n || 0).toLocaleString("zh-CN"); }
function fmtK(n) {
n = Number(n || 0);
if (n < 1000) { return String(Math.round(n)); }
return (n / 1000).toFixed(n >= 100000 ? 0 : 1) + "k";
}
function pad(n) { n = +n; return (n < 10 ? "0" : "") + n; }
function fmtTs(ts, withSec) {
var t = Number(ts);
if (!t) { return ""; }
var d = new Date(t * 1000);
return (d.getMonth() + 1) + "月" + d.getDate() + "日 " + pad(d.getHours()) + ":" + pad(d.getMinutes()) + (withSec ? ":" + pad(d.getSeconds()) : "");
}
function relAgo(ts) {
var t = Number(ts);
if (!t) { return ""; }
var s = Date.now() / 1000 - t;
if (s < 60) { return "刚刚"; }
if (s < 3600) { return Math.floor(s / 60) + " 分钟前"; }
if (s < 86400) { return Math.floor(s / 3600) + " 小时前"; }
return Math.floor(s / 86400) + " 天前";
}
function firstChar(s) {
var a = Array.from(String(s || "").trim());
return a.length ? a[0].toUpperCase() : "?";
}
var HUES = ["h0", "h4", "h2", "h3", "h1", "h5"];
function hueOf(key) {
key = String(key || "");
var order = Object.keys(S.labels);
S.convs.map(function (c) { return String(c.umo || "").split(":")[0]; }).sort().forEach(function (p) {
if (p && order.indexOf(p) < 0) { order.push(p); }
});
var k = order.indexOf(key);
if (k < 0) {
k = order.length;
for (var i = 0; i < key.length; i++) { k += key.charCodeAt(i); }
}
return HUES[k % HUES.length];
}
function avatar(label, hue, size) {
return h("span", { class: "av " + (hue || "h5") + (size ? " " + size : ""), text: firstChar(label) });
}
function splitReminder(text) {
var s = String(text || "");
var tags = s.match(REMINDER_RE) || [];
return { body: s.replace(REMINDER_RE, "").replace(/^\s+|\s+$/g, ""), tags: tags };
}
function joinReminder(body, tags) {
return tags.length ? body + "\n" + tags.join("\n") : body;
}
function dayLabel(stamp) {
var m = /^(\d{2})-(\d{2})/.exec(stamp || "");
return m ? (+m[1]) + "月" + (+m[2]) + "日" : "";
}
function setHL(el, text, q) {
clear(el);
text = String(text || "");
if (!q) { el.textContent = text; return el; }
var low = text.toLowerCase(), ql = q.toLowerCase(), pos = 0, k;
while ((k = low.indexOf(ql, pos)) >= 0) {
if (k > pos) { el.appendChild(document.createTextNode(text.slice(pos, k))); }
el.appendChild(h("mark", { text: text.slice(k, k + ql.length) }));
pos = k + ql.length;
}
if (pos < text.length) { el.appendChild(document.createTextNode(text.slice(pos))); }
return el;
}
function autosize(ta, max) {
var fit = function () {
ta.style.height = "auto";
ta.style.height = Math.min(ta.scrollHeight + 2, max || 480) + "px";
};
ta.addEventListener("input", fit);
requestAnimationFrame(fit);
return ta;
}
function isNarrow() { return window.matchMedia("(max-width: 640px)").matches; }
function insOverlay() { return window.matchMedia("(max-width: 1199px)").matches; }
var toastTimer = null;
function toast(msg, opt) {
opt = opt || {};
var t = clear($("toast"));
t.className = "toast" + (opt.err ? " err" : "");
t.appendChild(h("span", { text: msg }));
if (opt.action) {
t.appendChild(h("button", {
class: "act", type: "button", text: opt.action.label,
onclick: function () { t.hidden = true; opt.action.run(); }
}));
}
t.hidden = false;
clearTimeout(toastTimer);
toastTimer = setTimeout(function () { t.hidden = true; }, opt.ms || (opt.action ? 8000 : opt.err ? 6000 : 2600));
}
var modalDone = null;
function confirmDlg(o) {
return new Promise(function (resolve) {
$("mTitle").textContent = o.title || "确认";
$("mBody").textContent = o.body || "";
$("mBody").hidden = !o.body;
var ok = $("mOk");
ok.textContent = o.ok || "确定";
ok.className = "btn " + (o.danger ? "danger armed" : "pri");
$("modal").hidden = false;
modalDone = function (v) { $("modal").hidden = true; modalDone = null; resolve(v); };
setTimeout(function () { ok.focus(); }, 0);
});
}
$("mOk").addEventListener("click", function () { if (modalDone) { modalDone(true); } });
$("mCancel").addEventListener("click", function () { if (modalDone) { modalDone(false); } });
$("modal").addEventListener("click", function (ev) { if (ev.target === $("modal") && modalDone) { modalDone(false); } });
function armed(btn, label, run, reset) {
var t = null, orig = [];
function restore() {
clearTimeout(t);
if (!btn.classList.contains("armed")) { return; }
btn.classList.remove("armed");
clear(btn);
orig.forEach(function (n) { btn.appendChild(n); });
if (reset) { reset(); }
}
btn.addEventListener("click", function () {
if (btn.classList.contains("armed")) { restore(); run(); return; }
orig = Array.prototype.slice.call(btn.childNodes);
btn.classList.add("armed");
btn.textContent = label;
t = setTimeout(restore, 3000);
});
return btn;
}
function copyText(text) {
var done = function (ok) { toast(ok ? "已复制" : "复制失败：面板不允许访问剪贴板", { err: !ok }); };
function fallback() {
try {
var ta = h("textarea", { style: "position:fixed;left:-9999px;top:0;opacity:0" });
ta.value = text;
document.body.appendChild(ta);
ta.select();
var ok = document.execCommand("copy");
ta.remove();
done(ok);
} catch (e) { done(false); }
}
if (navigator.clipboard && navigator.clipboard.writeText) {
navigator.clipboard.writeText(text).then(function () { done(true); }, fallback);
} else { fallback(); }
}
var S = {
convs: [], convErr: "", convSig: "", labels: {}, sideRest: store.get("sideRest", null),
view: "conv", cid: "", tab: store.get("tab", "history") === "requests" ? "requests" : "history",
items: [], range: null, histErr: "", histLoading: false,
q: "", showThink: false, flips: {}, openText: {},
multi: false, multiAuto: false, sel: {}, anchor: null,
insp: null,
req: { list: [], idx: 0, data: null, err: "", disabled: false, tab: store.get("reqTab", "inject"), all: false, raw: false, loading: false },
edits: {}, auto: true,
heat: null, heatErr: "", heatLoading: false, heatBusy: false, heatWoodPick: "", heatCharPick: "", heatWoodAmt: null, heatCharAmt: null, heatPop: "", heatTab: "curve", heatBatchOpen: "",
money: null, moneyErr: "", moneyLoading: false, moneyBalEdit: {}, moneyAccEdit: {}, moneyRecForm: null, moneyDebtForm: null, moneySettle: null,
moneyAccFilter: "all", moneyKindFilter: "all", moneyQ: "", moneyShowAll: false, moneyShowSettled: false, moneyGuideOpen: false,
ledger: null, ledgerErr: "", ledgerLoading: false, ledEdit: {}, ledShowPast: false, trEdit: {},
pools: null, poolsErr: "", poolsLoading: false, poolEdit: {}, poolQ: "",
poolWho: "", poolKind: "all", poolSort: store.get("poolSort", "chance"), poolZero: false, poolFlash: "", poolOpen: {},
world: null, worldErr: "", worldLoading: false, worldDate: "", worldWho: "", worldBusy: "", stepHours: 2, worldShowLifted: false, worldShowOldDecs: false, worldShowStatus: false,
wEdit: {}, cEdit: {}, iEdit: {}, rEdit: {}, nEdit: {}, mEdit: {}, wOpen: {},
things: null, thingsErr: "", thingsLoading: false, thingsHasEnded: false, thingsFilter: "now", thingsQ: "", thingsOpen: {}, thingsVoid: {}, tEdit: {}, thingsFocus: "",
tPick: { where: "here", cat: "", state: "", kind: "", sort: "new" },
tPanel: false,
convCache: {}, worldCache: {}, snapCache: {}, snapOrder: [],
vAt: {}, vSig: {}, vDom: {}, vDirty: {}, vRenderedSig: {},
swrBooted: false, iconsReady: false
};
function dataSig(obj) {
if (obj && typeof obj._ver === "string" && obj._ver) { return obj._ver; }
try { return JSON.stringify(obj); } catch (e) { return String(Date.now()); }
}
function markViewDirty() {
for (var i = 0; i < arguments.length; i++) { S.vDirty[arguments[i]] = true; }
}
function needFetchView(view, key, ttlMs) {
if (!S[key]) { return true; }
if (S.vDirty[view]) { return true; }
var at = S.vAt[view] || 0;
if (!at) { return true; }
if (!LIVE.on && Date.now() - at > 10000) { return true; }
return (Date.now() - at) > (ttlMs || 60000);
}
function saveCurConvCache() {
if (!S.cid || !S.range) { return; }
var sc = $("histScroll");
S.convCache[S.cid] = {
items: S.items,
range: S.range,
lastSig: S.lastSig || "",
total: S.total,
reqList: S.req.list,
reqIdx: S.req.idx,
reqData: S.req.data,
reqDisabled: S.req.disabled,
reqVer: S.requestVersion || 0,
scrollTop: sc ? sc.scrollTop : 0,
at: Date.now()
};
}
function putSnapCache(id, snap) {
if (!id || !snap) { return; }
if (!S.snapCache[id]) { S.snapOrder.push(id); }
S.snapCache[id] = snap;
while (S.snapOrder.length > 32) {
var dropId = S.snapOrder.shift();
delete S.snapCache[dropId];
}
}
function curConv() {
for (var i = 0; i < S.convs.length; i++) { if (S.convs[i].cid === S.cid) { return S.convs[i]; } }
return null;
}
function convInfo(c) {
var parts = String(c.umo || "").split(":");
var plat = parts[0] || c.platform || "";
var kind = parts[1] === "FriendMessage" ? "私聊" : parts[1] === "GroupMessage" ? "群聊" : (parts[1] || "");
var peer = parts.slice(2).join(":");
var label = S.labels[plat] || c.persona_id || plat || "会话";
return { plat: plat, label: label, sub: [kind, peer].filter(Boolean).join(" · "), hue: hueOf(plat || c.cid) };
}
function curInfo() {
var c = curConv();
return c ? convInfo(c) : { label: "她", hue: "h5", sub: "" };
}
function roleName(role) {
if (role === "user") { return "用户"; }
if (role === "assistant") { return curInfo().label; }
if (role === "tool") { return "工具回包"; }
return role || "?";
}
function itemByIndex(i) {
for (var k = 0; k < S.items.length; k++) { if (S.items[k].i === i) { return S.items[k]; } }
return null;
}
function renderSide() {
var nav = clear($("convNav"));
if (!S.convs.length) {
nav.appendChild(h("div", { class: "side-empty", text: S.convErr ? "加载失败：" + S.convErr : "还没有会话" }));
}
var mainConvs = [], restConvs = [];
S.convs.forEach(function (c) { (S.labels[convInfo(c).plat] ? mainConvs : restConvs).push(c); });
if (!mainConvs.length) { mainConvs = restConvs; restConvs = []; }
function convItem(c) {
var info = convInfo(c);
var on = S.view === "conv" && c.cid === S.cid;
return h("button", {
class: "nav-item" + (on ? " on" : ""), type: "button", title: c.umo + "\n" + fmtN(c.items) + " 条",
onclick: function () { selectConv(c.cid); }
},
avatar(info.label, info.hue),
h("span", { class: "nav-t" }, h("span", { class: "nav-n", text: info.label }), h("span", { class: "nav-s", text: info.sub })),
h("span", { class: "nav-r", text: fmtK(c.estimate_tokens) })
);
}
mainConvs.forEach(function (c) { nav.appendChild(convItem(c)); });
if (restConvs.length) {
var restOn = S.view === "conv" && restConvs.some(function (c) { return c.cid === S.cid; });
var restOpen = S.sideRest === null ? restOn : !!S.sideRest;
nav.appendChild(h("button", {
class: "nav-fold" + (restOpen ? " on" : ""), type: "button", "aria-expanded": restOpen ? "true" : "false",
onclick: function () { S.sideRest = !restOpen; store.set("sideRest", S.sideRest); renderSide(); }
}, icon("right"), h("span", { class: "nav-fold-t", text: "其他会话" }), h("span", { class: "nav-r", text: String(restConvs.length) })));
if (restOpen) { restConvs.forEach(function (c) { nav.appendChild(convItem(c)); }); }
}
var world = clear($("worldNav"));
var side = S.side || {};
var wst = S.world ? (S.world.status || {}) : side.world;
var wg = h("span", { class: "av hm" });
wg.appendChild(icon("clock"));
var wsub = "读取中…";
if (S.worldErr && !S.world) { wsub = "不可用"; }
else if (wst) {
wsub = wst.mode === "off" ? "已关闭" : (wst.mode === "shadow" ? "影子运行" : "live") +
(wst.last_step ? " · 上次补写 " + String(wst.last_step).slice(11, 16) : "");
}
world.appendChild(h("button", {
class: "nav-item" + (S.view === "world" ? " on" : ""), type: "button",
onclick: function () { openWorld(); }
}, wg, h("span", { class: "nav-t" }, h("span", { class: "nav-n", text: "世界线" }), h("span", { class: "nav-s", text: wsub }))));
var hg = h("span", { class: "av hm" });
hg.appendChild(icon("flame"));
var hsub = "查看温度 · 手动点火", hside = S.heat ? {
mid: S.heat.thermal && S.heat.thermal.mid,
kang: S.heat.thermal && S.heat.thermal.kang,
mode: S.heat.thermal && S.heat.thermal.mode,
stove: S.heat.thermal && S.heat.thermal.stove
} : side.heat;
if (S.heatErr && !S.heat) { hsub = "不可用"; }
else if (hside && hside.mid !== undefined && hside.mid !== null) {
var hTag = hside.mode === "burning" ? (hside.stove === "charcoal" ? "炭炉烧着" : "柴炉烧着")
: (hside.mode === "cooling" ? "余温未散" : "未生火");
hsub = "舱内 " + Math.round(Number(hside.mid)) + "° · 炕 " + Math.round(Number(hside.kang)) + "° · " + hTag;
}
world.appendChild(h("button", {
class: "nav-item" + (S.view === "heat" ? " on" : ""), type: "button",
onclick: function () { openHeat(); }
}, hg, h("span", { class: "nav-t" }, h("span", { class: "nav-n", text: "家里热源" }), h("span", { class: "nav-s", text: hsub }))));
var tg = h("span", { class: "av hm" });
tg.appendChild(icon("box"));
var tsub = "读取中…", food = side.food, objs = side.items;
if (S.things) {
food = { n: (S.things.items || []).filter(function (x) { return !x.ended && tPassWhere(x, "here"); }).length };
objs = { n: (S.things.objects || []).filter(function (x) { return !x.ended && tPassWhere(x, "here"); }).length };
}
if (S.thingsErr && !S.things) { tsub = "不可用"; }
else if (food || objs) {
var fn = (food && food.n) || 0, on = (objs && objs.n) || 0;
tsub = (fn || on) ? ("吃的 " + fn + " · 东西 " + on) : "还没有记着的";
}
world.appendChild(h("button", {
class: "nav-item" + (S.view === "things" ? " on" : ""), type: "button",
onclick: function () { openThings(null); }
}, tg, h("span", { class: "nav-t" }, h("span", { class: "nav-n", text: "吃的和东西" }), h("span", { class: "nav-s", text: tsub }))));
var mg = h("span", { class: "av hm" });
mg.appendChild(icon("coin"));
var msub = "读取中…", mside = side.money;
if (S.money) {
var ma = {};
(S.money.accounts || []).forEach(function (a) { ma[a.id] = a.balance; });
mside = {
accounts: ma,
open_debts: (S.money.debts || []).filter(function (x) { return x.status === "open"; }).length
};
}
if (S.moneyErr && !S.money) { msub = "不可用"; }
else if (mside && mside.accounts) {
var ac = mside.accounts;
var homeCash = Math.round(((Number(ac.tin_box) || 0) + (Number(ac.napcat2) || 0) + (Number(ac.napcat) || 0)) * 100) / 100;
var totCash = Math.round((homeCash + (Number(ac.master) || 0)) * 100) / 100;
msub = "日常 ¥" + homeCash + " · 总 ¥" + totCash + (mside.open_debts ? " · " + mside.open_debts + " 笔账" : "");
}
world.appendChild(h("button", {
class: "nav-item" + (S.view === "money" ? " on" : ""), type: "button",
onclick: function () { openMoney(); }
}, mg, h("span", { class: "nav-t" }, h("span", { class: "nav-n", text: "钱匣与账本" }), h("span", { class: "nav-s", text: msub }))));
var lg = h("span", { class: "av hm" });
lg.appendChild(icon("spark"));
var lsub = "能力清单 · 约定", led = side.ledger;
if (S.ledger) {
var nAb = 0;
(S.ledger.bots || []).forEach(function (b) { nAb += (b.abilities || []).length; });
led = {
abilities: nAb,
promises: (S.ledger.promises || []).filter(function (x) { return x.status === "open" && x.date >= S.ledger.today; }).length,
trainings: (S.ledger.trainings || []).filter(function (x) { return x.status === "open"; }).length
};
}
if (led) { lsub = led.abilities + " 项能力 · " + (led.trainings ? led.trainings + " 件在练 · " : "") + led.promises + " 个约定"; }
world.appendChild(h("button", {
class: "nav-item" + (S.view === "ledger" ? " on" : ""), type: "button",
onclick: function () { openLedger(); }
}, lg, h("span", { class: "nav-t" }, h("span", { class: "nav-n", text: "能力与约定" }), h("span", { class: "nav-s", text: lsub }))));
var pg = h("span", { class: "av hm" });
pg.appendChild(icon("cal"));
var psub = "地点框架 · 活动子项", pc = side.pools;
if (S.pools && Array.isArray(S.pools.frames)) {
var fCnt = S.pools.frames.length;
var iCnt = S.pools.frames.reduce(function (s, fr) { return s + ((fr.items || []).length); }, 0);
pc = { n: iCnt, frames: fCnt };
}
if (pc) { psub = pc.frames ? (pc.frames + " 框架 · " + pc.n + " 子项") : (pc.n + " 条"); }
world.appendChild(h("button", {
class: "nav-item" + (S.view === "pool" ? " on" : ""), type: "button",
onclick: function () { openPools(); }
}, pg, h("span", { class: "nav-t" }, h("span", { class: "nav-n", text: "活动框架" }), h("span", { class: "nav-s", text: psub }))));
var sg = h("span", { class: "av hm" });
sg.appendChild(icon("tool"));
world.appendChild(h("button", {
class: "nav-item" + (S.view === "set" ? " on" : ""), type: "button",
onclick: function () { openSettings(); }
}, sg, h("span", { class: "nav-t" }, h("span", { class: "nav-n", text: "设置" }), h("span", { class: "nav-s", text: "世界设定 · 台词 · 运行参数" }))));
}
function setSideOpen(open) {
$("app").classList.toggle("side-open", !!open);
syncScrim();
}
function syncScrim() {
var show = (isNarrow() && $("app").classList.contains("side-open")) ||
(insOverlay() && !!S.insp);
$("scrim").hidden = !show;
}
$("scrim").addEventListener("click", function () {
if (S.insp && insOverlay()) { closeInsp(); return; }
setSideOpen(false);
});
Array.prototype.forEach.call(document.querySelectorAll("[data-open-side]"), function (b) {
b.addEventListener("click", function () { setSideOpen(true); });
});
function poolEditing() { return Object.keys(S.poolEdit).length > 0; }
function ledgerEditing() { return Object.keys(S.ledEdit).length > 0 || Object.keys(S.trEdit).length > 0; }
function thingsEditing() { return Object.keys(S.tEdit).length > 0; }
function worldFormHasDirty() {
return worldOpenForms().some(function (x) { return x.f && (x.f._init === undefined || worldDirty(x.f)); });
}
function thingsFormHasDirty() {
return Object.keys(S.tEdit).some(function (k) { var f = S.tEdit[k]; return f && (f._init === undefined || worldDirty(f)); });
}
function clearWorldEdits() {
Object.keys(W_MAPS).forEach(function (kind) { S[W_MAPS[kind]] = {}; });
}
function clearMoneyEdits() {
S.moneyBalEdit = {}; S.moneyAccEdit = {}; S.moneyRecForm = null; S.moneyDebtForm = null; S.moneySettle = null;
}
function guardDirty() {
if (S.view === "set" && setDirty()) {
return confirmDlg({ title: "放弃未保存的设置？", body: "「设置」页还有修改没保存。", ok: "放弃修改", danger: true }).then(function (ok) {
if (ok) { S.setDraft = {}; }
return ok;
});
}
if (S.view === "world" && worldFormHasDirty()) {
return confirmDlg({ title: "放弃未保存的修改？", body: "「世界线」页还有编辑没保存。", ok: "放弃修改", danger: true }).then(function (ok) {
if (ok) { clearWorldEdits(); }
return ok;
});
}
if (S.view === "world" && worldEditing()) {
clearWorldEdits();
}
if (S.view === "things" && thingsFormHasDirty()) {
return confirmDlg({ title: "放弃未保存的修改？", body: "「家里的吃的 / 东西」页还有修改没保存。", ok: "放弃修改", danger: true }).then(function (ok) {
if (ok) { S.tEdit = {}; }
return ok;
});
}
if (S.view === "things" && thingsEditing()) {
S.tEdit = {};
}
if (S.view === "money" && moneyEditing()) {
return confirmDlg({ title: "放弃未保存的修改？", body: "「钱匣与账本」页还有编辑表单没保存。", ok: "放弃修改", danger: true }).then(function (ok) {
if (ok) { clearMoneyEdits(); }
return ok;
});
}
if (S.view === "pool" && poolEditing()) {
return confirmDlg({ title: "放弃未保存的修改？", body: "「活动框架」页还有编辑内容没保存。", ok: "放弃修改", danger: true }).then(function (ok) {
if (ok) { S.poolEdit = {}; }
return ok;
});
}
if (S.view === "ledger" && ledgerEditing()) {
return confirmDlg({ title: "放弃未保存的修改？", body: "「能力与约定」页还有编辑内容没保存。", ok: "放弃修改", danger: true }).then(function (ok) {
if (ok) { S.ledEdit = {}; S.trEdit = {}; }
return ok;
});
}
if (!S.insp || !S.insp.dirty) { return Promise.resolve(true); }
return confirmDlg({ title: "放弃未保存的修改？", body: "右侧面板里的修改还没保存。", ok: "放弃修改", danger: true }).then(function (ok) {
if (ok && S.insp) { S.insp.dirty = false; }
return ok;
});
}
function selectConv(cid, initialHistory) {
guardDirty().then(function (ok) {
if (!ok) { return; }
setSideOpen(false);
var same = S.view === "conv" && S.cid === cid;
if (!same && S.cid) { saveCurConvCache(); }
S.view = "conv";
S.cid = cid;
store.set("cid", cid);
var cached = (!same && !initialHistory) ? S.convCache[cid] : null;
if (!same) {
S.histErr = ""; S.sel = {}; S.anchor = null; S.multi = false; S.flips = {}; S.openText = {};
S.q = ""; $("q").value = ""; $("qClear").hidden = true;
if (cached) {
S.items = cached.items || [];
S.range = cached.range || null;
S.lastSig = cached.lastSig || "";
S.total = cached.total || 0;
S.req.list = cached.reqList || [];
S.req.idx = cached.reqIdx || 0;
S.req.data = cached.reqData || null;
S.req.disabled = !!cached.reqDisabled;
S.req.err = "";
S.requestVersion = cached.reqVer || 0;
} else {
S.items = []; S.range = null;
S.req.list = []; S.req.data = null; S.req.err = ""; S.req.idx = 0;
}
}
closeInsp(true);
showView();
if (S.tab === "history") {
if (cached && S.items.length) {
renderStream();
renderHead();
var sc = $("histScroll");
if (sc) { sc.scrollTop = cached.scrollTop || sc.scrollHeight; }
if (S.vDirty.conv || !LIVE.on || Date.now() - (cached.at || 0) > 15000) {
delete S.vDirty.conv;
loadHistory("poll");
}
} else if (!same || !S.items.length) {
loadHistory("fresh", 0, initialHistory);
}
} else {
if (cached && S.req.list.length && S.req.data) {
renderReqBar();
renderReq();
if (S.vDirty.conv || !LIVE.on || Date.now() - (cached.at || 0) > 15000) {
delete S.vDirty.conv;
loadRequests(true);
}
} else {
loadRequests();
}
}
});
}
function openAuxPage(view, key, render, load, ttlMs) {
guardDirty().then(function (ok) {
if (!ok) { return; }
if (S.view === "conv" && S.cid) { saveCurConvCache(); }
setSideOpen(false);
closeInsp(true);
S.view = view;
showView();
var sigNow = S.vSig[view] || "";
if (!S.vDom[view] || S.vRenderedSig[view] !== sigNow || !S[key]) {
render();
if (S[key]) { S.vDom[view] = true; S.vRenderedSig[view] = sigNow; }
}
if (needFetchView(view, key, ttlMs)) {
load(!!S[key]);
}
});
}
function openHeat() { openAuxPage("heat", "heat", renderHeat, loadHeat, 60000); }
function openMoney() { openAuxPage("money", "money", renderMoney, loadMoney, 300000); }
function openLedger() { openAuxPage("ledger", "ledger", renderLedger, loadLedger, 300000); }
function openPools() { openAuxPage("pool", "pools", renderPools, loadPools, 300000); }
function openSettings() { openAuxPage("set", "settings", renderSettings, loadSettings, 300000); }
function openWorld() {
guardDirty().then(function (ok) {
if (!ok) { return; }
if (S.view === "conv" && S.cid) { saveCurConvCache(); }
setSideOpen(false);
closeInsp(true);
var switchingDate = false;
if (!S.worldFocus) {
S.worldToNow = true;
if (S.world && S.worldDate && S.worldDate !== S.world.today) {
S.worldDate = S.world.today;
var todayHit = S.worldCache[S.worldDate];
if (todayHit && todayHit.data) {
S.world = todayHit.data;
S.vSig.world = todayHit.sig || "";
} else {
S.world = null;
}
switchingDate = true;
}
}
S.view = "world";
if (!S.world) {
var swrDay = S.worldDate || (function () {
var dt = new Date();
return dt.getFullYear() + "-" + pad(dt.getMonth() + 1) + "-" + pad(dt.getDate());
})();
var swrW = swr.get("world_" + swrDay, 86400000);
if (swrW && swrW.days) {
S.world = swrW;
S.vSig.world = dataSig(Object.assign({}, swrW, { now: "" }));
}
}
showView();
var sigNow = S.vSig.world || "";
if (switchingDate || !S.vDom.world || S.vRenderedSig.world !== sigNow || !S.world) {
renderWorld();
if (S.world) { S.vDom.world = true; S.vRenderedSig.world = sigNow; }
}
if (switchingDate || needFetchView("world", "world", 60000)) {
loadWorld(!!S.world);
}
});
}
function openThings(focusId) {
guardDirty().then(function (ok) {
if (!ok) { return; }
if (S.view === "conv" && S.cid) { saveCurConvCache(); }
setSideOpen(false);
closeInsp(true);
var wasThings = S.view === "things", saved = !wasThings ? S.thingsSaved : null;
S.view = "things";
if (focusId) {
S.thingsOpen[focusId] = true;
S.thingsFocus = focusId;
var obj = objFind(focusId), hit = obj || thingFind(focusId);
if (hit) {
if (hit.ended && S.thingsFilter === "now") { S.thingsFilter = "all"; }
if (S.thingsFilter === "future") { S.thingsFilter = hit.ended ? "all" : "now"; }
tReveal(!!obj, hit);
}
S.thingsQ = "";
if (futureFind(focusId)) { S.thingsFilter = "future"; }
}
showView();
var sigNow = S.vSig.things || "";
if (focusId || !S.vDom.things || S.vRenderedSig.things !== sigNow || !S.things) {
if (!focusId && saved) { renderThings({ anchor: saved.a }); }
else { renderThings({}); }
if (S.things) { S.vDom.things = true; S.vRenderedSig.things = sigNow; }
}
var missEnded = !!(focusId && S.things && !S.things.has_ended && !objFind(focusId) && !thingFind(focusId) && !futureFind(focusId));
if (missEnded) {
loadThings(false, { includeEnded: true });
} else if (needFetchView("things", "things", 60000)) {
loadThings(!!S.things);
}
});
}
function openWorldEntry(date, entryId, who) {
guardDirty().then(function (ok) {
if (!ok) { return; }
if (date) { S.worldDate = date; }
if (who && who !== "master") { S.worldWho = who; }
S.worldFocus = { from: "e:" + entryId, to: "e:" + entryId, at: Date.now(), reveal: true };
setSideOpen(false);
closeInsp(true);
S.view = "world";
if (!S.world) {
var swrDay = S.worldDate || (function () {
var dt = new Date();
return dt.getFullYear() + "-" + pad(dt.getMonth() + 1) + "-" + pad(dt.getDate());
})();
var swrW = swr.get("world_" + swrDay, 86400000);
if (swrW && swrW.days) {
S.world = swrW;
S.vSig.world = dataSig(Object.assign({}, swrW, { now: "" }));
}
}
showView();
renderWorld();
loadWorld();
});
}
function showView() {
if (S.view !== "things" && !$("thingsView").hidden && S.things) { S.thingsSaved = { a: thingsAnchor() }; }
var isConv = S.view === "conv";
$("convView").hidden = !isConv;
$("heatView").hidden = S.view !== "heat";
$("moneyView").hidden = S.view !== "money";
$("ledgerView").hidden = S.view !== "ledger";
$("poolView").hidden = S.view !== "pool";
$("setView").hidden = S.view !== "set";
$("worldView").hidden = S.view !== "world";
$("thingsView").hidden = S.view !== "things";
if (isConv) {
$("histPane").hidden = S.tab !== "history";
$("reqPane").hidden = S.tab !== "requests";
Array.prototype.forEach.call($("convTabs").children, function (b) {
b.classList.toggle("on", b.getAttribute("data-tab") === S.tab);
});
$("undoBtn").hidden = S.tab !== "history";
renderHead();
}
updateSelBar();
renderSide();
}
function setTab(tab) {
if (tab === S.tab) { return; }
guardDirty().then(function (ok) {
if (!ok) { return; }
S.tab = tab;
store.set("tab", tab);
hideNewPill();
closeInsp(true);
setMulti(false);
showView();
if (tab === "requests") { loadRequests(); }
else if (!S.items.length) { loadHistory("fresh"); }
});
}
Array.prototype.forEach.call($("convTabs").children, function (b) {
b.addEventListener("click", function () { setTab(b.getAttribute("data-tab")); });
});
function renderHead() {
var c = curConv();
var who = clear($("convWho"));
var g = clear($("gauge"));
if (!c) { return; }
var info = convInfo(c);
var sub = [info.sub];
if (c.persona_id && c.persona_id !== info.label) { sub.push("人格 " + c.persona_id); }
who.appendChild(avatar(info.label, info.hue));
who.appendChild(h("div", { class: "who-t" }, h("span", { class: "who-n", text: info.label }), h("span", { class: "who-s", text: sub.join(" · "), title: c.umo })));
var r = S.range;
var est = r ? r.estimate_tokens : c.estimate_tokens;
var max = r ? r.content_max : 0;
if (max > 0) {
var bar = h("span", { class: "bar" });
bar.appendChild(h("span", { class: "fill" + (est >= max * COMPRESS_AT ? " hot" : ""), style: "width:" + Math.min(100, est / max * 100).toFixed(1) + "%" }));
bar.appendChild(h("span", { class: "tick", style: "left:" + (COMPRESS_AT * 100) + "%" }));
g.appendChild(h("span", { class: "lbl", text: "上下文" }));
g.appendChild(bar);
g.appendChild(h("span", null, h("b", { text: fmtK(est) }), " / " + fmtK(max)));
g.title = "历史估算 " + fmtN(est) + " tokens\n上限 " + fmtN(max) + "，到 " + fmtN(Math.round(max * COMPRESS_AT)) + "（竖线）会触发压缩\n上次请求实际 " + fmtN(r.token_usage) + " tokens";
} else {
g.appendChild(h("span", null, "估算 ", h("b", { text: fmtK(est) })));
g.title = "";
}
}
function loadHistory(mode, added, preloaded) {
var cid = S.cid;
if (!cid) { return Promise.resolve(); }
var params = { cid: cid, limit: PAGE };
if (mode === "older" && S.range) { params.end = S.range.start; }
if ((mode === "keep" || mode === "poll") && S.items.length) { params.limit = Math.min(2000, Math.max(PAGE, S.items.length + Math.max(0, added || 0))); }
if (mode === "fresh") { S.histLoading = true; S.histErr = ""; hideNewPill(); renderStream(); }
var sc = $("histScroll");
var oldH = sc.scrollHeight, oldTop = sc.scrollTop, wasBottom = nearBottom();
var pending = preloaded ? Promise.resolve(preloaded) : api("ctx/history", params);
return pending.then(function (d) {
if (cid !== S.cid) { return; }
S.histLoading = false;
var items = (d && d.items) || [];
if (mode === "older") {
var tail = S.items.filter(function (it) { return it.i >= d.end; });
S.items = items.concat(tail);
S.range = Object.assign({}, d, { end: S.range ? S.range.end : d.end });
} else {
S.items = items;
S.range = d;
}
S.lastSig = d.last_sig || "";
S.total = d.total;
var c = curConv();
if (c) { c.items = d.total; c.estimate_tokens = d.estimate_tokens; c.token_usage = d.token_usage; }
Object.keys(S.sel).forEach(function (k) { if (!itemByIndex(+k)) { delete S.sel[k]; } });
if (S.insp && S.insp.kind === "msg" && !itemByIndex(S.insp.i)) { closeInsp(true); }
if (mode === "keep" || mode === "poll") { keepScroll(renderStream); } else { renderStream(); }
renderHead();
renderSide();
if (S.insp && !(mode === "poll" && (S.insp.dirty || $("insp").contains(document.activeElement)))) { renderInsp(); }
if (mode === "fresh") { sc.scrollTop = sc.scrollHeight; }
else if (mode === "older") { sc.scrollTop = oldTop + (sc.scrollHeight - oldH); }
else if (mode === "poll") {
if (wasBottom) { sc.scrollTop = sc.scrollHeight; }
else if (added > 0) { showNewPill(added); }
}
}).catch(function (e) {
if (cid !== S.cid) { return; }
S.histLoading = false;
if (mode === "poll") { return; }
if (mode === "fresh") { S.histErr = errMsg(e); renderStream(); }
else { toast("加载失败：" + errMsg(e), { err: true }); renderStream(); }
});
}
function matchItem(it, q) {
q = q.toLowerCase();
var hay = [splitReminder(it.text).body, it.think, it.tool_name, it.stamp];
(it.tool_calls || []).forEach(function (c) { hay.push(c.name, c.arguments); });
return hay.some(function (s) { return String(s || "").toLowerCase().indexOf(q) >= 0; });
}
function visibleItems() {
if (!S.q) { return S.items; }
return S.items.filter(function (it) { return matchItem(it, S.q); });
}
function renderStream() {
var box = clear($("stream"));
box.className = "stream" + (S.multi ? " multi" : "") + (S.q ? " filtering" : "");
$("multiBtn").classList.toggle("on", S.multi);
$("qHint").textContent = "";
if (S.histLoading) {
[62, 38, 70, 30, 54].forEach(function (w, k) {
box.appendChild(h("div", { class: "row" + (k % 2 ? " me" : "") }, h("div", { class: "sk", style: "width:" + w + "%;height:" + (k % 2 ? 44 : 72) + "px" })));
});
updateSelBar();
return;
}
if (S.histErr) {
box.appendChild(errState("历史读取失败", S.histErr, function () { loadHistory("fresh"); }));
updateSelBar();
return;
}
if (!S.cid) {
box.appendChild(h("div", { class: "empty-state" }, h("div", { class: "big", text: S.convs.length ? "选一个会话" : "还没有会话" }), h("div", { text: "左边列出的是 AstrBot 里各个会话的落盘历史" })));
updateSelBar();
return;
}
var r = S.range || { total: 0, start: 0, has_more: false };
if (r.has_more) {
box.appendChild(h("div", { class: "loadmore" },
h("button", { class: "btn sm", type: "button", text: "加载更早的消息", onclick: function (ev) { ev.currentTarget.disabled = true; loadHistory("older"); } }),
h("span", { class: "hint", text: "已加载 " + fmtN(S.items.length) + " / " + fmtN(r.total) + " 条" })));
}
var vis = visibleItems();
if (S.q) { $("qHint").textContent = vis.length ? vis.length + " 条匹配" : ""; }
if (!vis.length) {
box.appendChild(h("div", { class: "empty-state" },
h("div", { class: "big", text: S.q ? "没有找到「" + S.q + "」" : "这个会话还没有历史" }),
S.q && r.has_more ? h("div", { text: "只搜了已加载的 " + fmtN(S.items.length) + " 条，可以先加载更早的消息" }) : null));
updateSelBar();
return;
}
buildStream(box, vis, { interactive: true, ns: "h", q: S.q, gap: true });
updateSelBar();
}
function buildStream(box, items, opt) {
var frag = document.createDocumentFragment();
var prevRole = null, prevDay = "";
items.forEach(function (it) {
var day = dayLabel(it.stamp);
if (day && day !== prevDay) {
frag.appendChild(h("div", { class: "day", text: day }));
prevDay = day;
prevRole = null;
}
var cont = prevRole === it.role && it.role !== "tool";
frag.appendChild(renderMsg(it, cont, opt));
frag.appendChild(opt.gap ? gapEl(it.i) : h("div", { class: "gap" }));
prevRole = it.role;
});
box.appendChild(frag);
}
function thinkOpen(ns, i) { return S.showThink !== !!S.flips[ns + i]; }
function renderMsg(it, cont, opt) {
var role = it.role;
var cls = role === "user" ? "me" : role === "assistant" ? "ai" : "tl";
var row = h("div", { class: "row " + cls + (cont ? " cont" : "") + (opt.interactive ? " clickable" : ""), data: { i: it.i } });
if (opt.interactive) {
if (S.sel[it.i]) { row.classList.add("sel"); }
if (S.insp && S.insp.kind === "msg" && S.insp.i === it.i) { row.classList.add("focus"); }
var mark = h("span", { class: "selmark" });
mark.appendChild(icon("check"));
row.appendChild(mark);
}
var info = curInfo();
var body = splitReminder(it.text).body;
var col = h("div", { class: "col" });
if (role === "tool") {
var pre = h("div", { class: "code" });
setHL(pre, body || "（空）", opt.q);
col.appendChild(h("div", { class: "tres" },
h("div", { class: "tres-h" }, icon("tool"), "回包", it.tool_name ? h("b", { text: it.tool_name }) : null),
pre));
col.appendChild(metaEl(it));
row.appendChild(col);
return wireRow(row, it, opt);
}
if (role !== "user") { row.appendChild(avatar(info.label, info.hue)); }
if (!cont && role !== "user" && role !== "assistant") { col.appendChild(h("div", { class: "name", text: roleName(role) })); }
if (it.think) {
var open = thinkOpen(opt.ns, it.i);
var tb = h("button", { class: "think-t" + (open ? " open" : ""), type: "button" }, icon("chev"), "思考 · " + fmtN(it.think.length) + " 字");
var block = h("div", { class: "think", hidden: !open });
if (open) { setHL(block, it.think, opt.q); }
tb.addEventListener("click", function () {
S.flips[opt.ns + it.i] = !S.flips[opt.ns + it.i];
var o = thinkOpen(opt.ns, it.i);
tb.classList.toggle("open", o);
if (o && !block.firstChild) { setHL(block, it.think, opt.q); }
block.hidden = !o;
});
col.appendChild(tb);
col.appendChild(block);
}
var calls = it.tool_calls || [];
if (body || !calls.length) {
var bub = h("div", { class: "bub" + (body ? "" : " empty") });
setHL(bub, body || "（空内容）", opt.q);
col.appendChild(bub);
if (body.length > 520 || body.split("\n").length > 11) {
var key = opt.ns + it.i;
if (!S.openText[key]) { bub.classList.add("clamp"); }
var more = h("button", { class: "linkbtn", type: "button", text: S.openText[key] ? "收起" : "展开全文" });
more.addEventListener("click", function () {
S.openText[key] = !S.openText[key];
bub.classList.toggle("clamp", !S.openText[key]);
more.textContent = S.openText[key] ? "收起" : "展开全文";
});
col.appendChild(more);
}
}
var pw = picsEl(it);
if (pw) { col.appendChild(pw); }
if (calls.length) {
var cw = h("div", { class: "calls" });
calls.forEach(function (c) { cw.appendChild(callEl(c, opt.q)); });
col.appendChild(cw);
}
col.appendChild(metaEl(it));
row.appendChild(col);
return wireRow(row, it, opt);
}
var PIC_CACHE = {};
function loadPic(img) {
var id = img.getAttribute("data-pic-id") || "";
if (!id) { return; }
var src = PIC_CACHE[id];
if (src) { img.src = src; img.removeAttribute("data-pic-id"); return; }
api("ctx/pic", { id: id }).then(function (d) {
var url = d && d.url;
if (!url) { return; }
PIC_CACHE[id] = url;
img.src = url;
img.removeAttribute("data-pic-id");
}).catch(function () {});
}
var picObserver = typeof IntersectionObserver === "function" ? new IntersectionObserver(function (rows) {
rows.forEach(function (row) {
if (!row.isIntersecting) { return; }
picObserver.unobserve(row.target);
loadPic(row.target);
});
}, { rootMargin: "300px" }) : null;
function paintPic(img, ref) {
if (typeof ref === "string") { img.src = ref; return; }
var id = ref && ref.id;
if (!id) { return; }
if (PIC_CACHE[id]) { img.src = PIC_CACHE[id]; return; }
img.setAttribute("data-pic-id", id);
if (picObserver) { picObserver.observe(img); } else { loadPic(img); }
}
function picsEl(it) {
var drawn = it.drawn || [];
var pics = (it.pictures || []).concat(drawn.filter(function (d) { return !d.deleted; }).map(function (d) { return d.url || { id: d.pic || "drawn:" + d.id }; }));
var gone = drawn.filter(function (d) { return d.deleted; });
if (!pics.length && !gone.length) { return null; }
var w = h("div", { class: "pics" });
pics.forEach(function (ref) { var img = h("img", { alt: "图片", loading: "lazy" }); paintPic(img, ref); w.appendChild(img); });
gone.forEach(function (d) { w.appendChild(h("span", { class: "tag", text: d.id + " 已删掉" })); });
return w;
}
function callEl(c, q) {
var args = c.arguments || "";
try { args = JSON.stringify(JSON.parse(args), null, 2); } catch (e) {   }
var pre = h("pre", { class: "code" });
setHL(pre, args || "{}", q);
return h("details", { class: "call" }, h("summary", null, icon("tool"), "调用", h("b", { text: c.name || "?" })), pre);
}
function metaEl(it) {
var m = h("div", { class: "meta" });
if (it.stamp) { m.appendChild(h("span", { text: it.stamp.slice(6) })); }
if (it.images) { m.appendChild(h("span", { class: "tag" }, icon("image"), String(it.images))); }
if (it.noSave) { m.appendChild(h("span", { class: "tag acc", text: "仅本次请求" })); }
m.appendChild(h("span", { class: "x", text: "#" + it.i + " · " + fmtN(it.chars) + " 字" }));
return m;
}
function wireRow(row, it, opt) {
if (!opt.interactive) { return row; }
row.addEventListener("click", function (ev) {
if (ev.target.closest("button:not(.selmark), summary, details, .think, a, input, textarea")) { return; }
if (!S.multi && window.getSelection && String(window.getSelection()).length > 0) { return; }
onRowClick(it.i, ev);
});
return row;
}
function gapEl(i) {
var b = h("button", { class: "gap-btn", type: "button", title: "在 #" + i + " 后面插入一条" }, icon("plus"), "插入");
b.addEventListener("click", function (ev) { ev.stopPropagation(); startCompose(i); });
return h("div", { class: "gap" }, b);
}
function onRowClick(i, ev) {
var additive = ev.metaKey || ev.ctrlKey, range = ev.shiftKey;
if (S.multi || additive || range) {
var begin = Promise.resolve(true);
if (!S.multi) {
begin = guardDirty().then(function (ok) {
if (!ok) { return false; }
S.multi = true;
S.multiAuto = true;
if (S.insp && S.insp.kind === "msg") { S.sel[S.insp.i] = true; S.anchor = S.insp.i; }
closeInsp(true);
return true;
});
}
begin.then(function (ok) {
if (!ok) { return; }
if (range && S.anchor !== null) {
var vis = visibleItems().map(function (x) { return x.i; });
var a = vis.indexOf(S.anchor), b = vis.indexOf(i);
if (a >= 0 && b >= 0) {
for (var k = Math.min(a, b); k <= Math.max(a, b); k++) { S.sel[vis[k]] = true; }
} else { S.sel[i] = true; }
} else {
if (S.sel[i]) { delete S.sel[i]; } else { S.sel[i] = true; }
S.anchor = i;
}
if (!Object.keys(S.sel).length && S.multiAuto) { S.multi = false; S.multiAuto = false; }
paintSelection();
});
return;
}
if (S.insp && S.insp.kind === "msg" && S.insp.i === i) { return; }
guardDirty().then(function (ok) { if (ok) { openMsg(i); } });
}
function paintSelection() {
var box = $("stream");
box.classList.toggle("multi", S.multi);
$("multiBtn").classList.toggle("on", S.multi);
Array.prototype.forEach.call(box.querySelectorAll(".row[data-i]"), function (row) {
var i = +row.getAttribute("data-i");
row.classList.toggle("sel", !!S.sel[i]);
row.classList.toggle("focus", !!(S.insp && S.insp.kind === "msg" && S.insp.i === i));
});
updateSelBar();
}
function setMulti(on) {
S.multi = !!on;
S.multiAuto = false;
if (!on) { S.sel = {}; S.anchor = null; }
paintSelection();
}
function updateSelBar() {
var n = Object.keys(S.sel).length;
$("selN").textContent = n;
$("selBar").hidden = !(S.multi && S.view === "conv" && S.tab === "history");
var del = $("selDel");
del.disabled = n === 0;
if (!del.classList.contains("armed")) { del.textContent = n ? "删除 " + n + " 条" : "删除"; }
$("selThink").disabled = n === 0;
}
function clearThink(indexes, done) {
var body = { cid: S.cid };
if (indexes) { body.indexes = indexes; }
return post("ctx/clear_think", body).then(function (r) {
if (done) { done(); }
toast("已清空 " + fmtN(r.cleared) + " 条的思考链", { action: { label: "撤销", run: function () { doUndo(true); } } });
return loadHistory("keep");
}).catch(function (e) {
toast("没清空：" + errMsg(e), { err: true });
});
}
function scrollToItem(i, flash) {
var row = $("stream").querySelector('.row[data-i="' + i + '"]');
if (!row) { return; }
row.scrollIntoView({ block: "nearest" });
if (flash) {
row.classList.add("flash");
setTimeout(function () { row.classList.remove("flash"); }, 1700);
}
}
function fmtDurationShort(sec) {
sec = Math.max(0, Math.round(Number(sec) || 0));
var h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
if (h > 0) { return h + "小时" + (m ? m + "分" : ""); }
if (m > 0) { return m + "分钟"; }
return sec + "秒";
}
$("multiBtn").addEventListener("click", function () {
if (S.multi) { setMulti(false); return; }
guardDirty().then(function (ok) {
if (!ok) { return; }
closeInsp(true);
S.multi = true;
S.multiAuto = false;
paintSelection();
});
});
$("selAll").addEventListener("click", function () {
visibleItems().forEach(function (it) { S.sel[it.i] = true; });
paintSelection();
});
$("selClear").addEventListener("click", function () { setMulti(false); });
$("selThink").addEventListener("click", function () {
var idx = Object.keys(S.sel).map(Number).sort(function (a, b) { return a - b; });
if (idx.length) { clearThink(idx, function () { setMulti(false); }); }
});
armed($("selDel"), "确认删除", function () {
var idx = Object.keys(S.sel).map(Number).sort(function (a, b) { return a - b; });
if (idx.length) { doDelete(idx); }
}, updateSelBar);
function keepScroll(fn) {
var sc = $("histScroll");
var rows = $("stream").querySelectorAll(".row[data-i]");
var anchor = null, offset = 0, top = sc.getBoundingClientRect().top;
for (var k = 0; k < rows.length; k++) {
var rr = rows[k].getBoundingClientRect();
if (rr.bottom > top) { anchor = rows[k].getAttribute("data-i"); offset = rr.top - top; break; }
}
fn();
if (anchor !== null) {
var row = $("stream").querySelector('.row[data-i="' + anchor + '"]');
if (row) { sc.scrollTop += row.getBoundingClientRect().top - top - offset; }
}
}
var qTimer = null;
$("q").addEventListener("input", function () {
clearTimeout(qTimer);
$("qClear").hidden = !$("q").value;
qTimer = setTimeout(function () {
var before = S.q;
S.q = $("q").value.trim();
if (before === S.q) { return; }
renderStream();
if (before && !S.q && S.insp && S.insp.kind === "msg") { scrollToItem(S.insp.i, true); }
else { $("histScroll").scrollTop = $("histScroll").scrollHeight; }
}, 160);
});
$("q").addEventListener("keydown", function (ev) {
if (ev.key === "Escape" && $("q").value) { ev.stopPropagation(); setQuery(""); }
});
$("qClear").appendChild(icon("x"));
$("qClear").addEventListener("click", function () { setQuery(""); $("q").focus(); });
function setQuery(v) {
$("q").value = v;
$("q").dispatchEvent(new Event("input"));
}
function openMsg(i) {
S.insp = { kind: "msg", i: i, dirty: false };
renderInsp();
paintSelection();
scrollToItem(i, false);
}
function startCompose(after) {
guardDirty().then(function (ok) {
if (!ok) { return; }
if (S.multi) { setMulti(false); }
S.insp = {
kind: "new", after: after, role: "assistant", text: "", think: "", tout: "", target: "", showThink: false, showTool: false, dirty: false,
tools: null, toolsErr: "", tool: "", params: {}, custom: false, tname: "", targs: "{}"
};
renderInsp();
paintSelection();
});
}
function closeInsp(force) {
if (!force && S.insp && S.insp.dirty) {
guardDirty().then(function (ok) { if (ok) { closeInsp(true); } });
return;
}
S.insp = null;
$("insp").hidden = true;
clear($("insp"));
paintSelection();
syncScrim();
}
function renderInsp() {
var box = clear($("insp"));
if (!S.insp) { box.hidden = true; syncScrim(); return; }
box.hidden = false;
if (S.insp.kind === "msg") { renderInspMsg(box); }
else { renderCompose(box); }
syncScrim();
}
function panelHead(avatarEl, title, sub, onClose) {
var close = h("button", { class: "btn quiet ibtn", type: "button", title: "关闭（Esc）", onclick: onClose || function () { closeInsp(); } });
close.appendChild(icon("x"));
return h("div", { class: "ph" }, avatarEl, h("div", { class: "ph-t" }, h("span", { class: "ph-n", text: title }), sub ? h("span", { class: "ph-s", text: sub }) : null), close);
}
function renderInspMsg(box) {
var it = itemByIndex(S.insp.i);
if (!it) { closeInsp(true); return; }
var st = S.insp;
var info = curInfo();
var av = it.role === "assistant" ? avatar(info.label, info.hue) : it.role === "user" ? avatar("用", "h5") : h("span", { class: "av h5" }, icon("tool"));
box.appendChild(panelHead(av, roleName(it.role), "#" + it.i + (it.stamp ? " · " + it.stamp : "")));
var body = h("div", { class: "pb scroll" });
var parts = splitReminder(it.text);
var tags = h("div", { class: "tags" }, h("span", { class: "tag", text: fmtN(it.chars) + " 字" }));
if (it.images) { tags.appendChild(h("span", { class: "tag" }, icon("image"), it.images + " 张图片")); }
if (it.role === "tool" && it.tool_name) { tags.appendChild(h("span", { class: "tag", text: "回包给 " + it.tool_name })); }
(it.tool_calls || []).forEach(function (c) { tags.appendChild(h("span", { class: "tag" }, icon("tool"), c.name || "?")); });
body.appendChild(tags);
var canPic = it.role === "user" || it.role === "assistant";
var save = h("button", { class: "btn pri", type: "button", text: "保存", disabled: true, title: "⌘/Ctrl + Enter" });
var taText = null, taThink = null;
var imgs = { orig: (it.pictures || []).slice(), list: (it.pictures || []).slice() };
var draws = { list: (it.drawn || []).map(function (d) { return { id: d.id, url: d.url || "", pic: d.pic || "drawn:" + d.id, deleted: !!d.deleted, change: null }; }) };
var markDirty = function () {
var d = (taText && taText.value !== parts.body) || (taThink && taThink.value !== (it.think || "")) || JSON.stringify(imgs.list) !== JSON.stringify(imgs.orig)
|| draws.list.some(function (x) { return !!x.change; });
st.dirty = !!d;
save.disabled = !d;
};
if (draws.list.length) {
var fDraw = h("div", { class: "fld" });
var drawDraws = function () {
clear(fDraw);
fDraw.appendChild(h("div", { class: "fld-l" }, h("span", { text: "她画的图" })));
var row = h("div", { class: "imged" });
draws.list.forEach(function (d) {
var gone = d.change ? !!d.change.delete : d.deleted;
var src = d.change && d.change.image ? d.change.image : (d.url || { id: d.pic });
var cell = h("div", { class: "one" });
if (!gone && src) {
var shown = h("img", { alt: d.id });
paintPic(shown, src);
cell.appendChild(shown);
} else {
cell.appendChild(h("div", { class: "ph-img", text: "已删掉" }));
}
var pick = h("input", { type: "file", accept: "image/*", style: "display:none" });
pick.addEventListener("change", function () {
var f = pick.files && pick.files[0];
pick.value = "";
if (!f) { return; }
readImage(f).then(function (url) { d.change = { image: url }; drawDraws(); markDirty(); })
.catch(function (e) { toast("图片没换上：" + errMsg(e), { err: true }); });
});
var swap = h("button", { class: "btn quiet sm", type: "button", text: "换一张" });
swap.addEventListener("click", function () { pick.click(); });
cell.appendChild(h("div", { class: "cap" }, h("span", { text: d.id + (d.change ? (d.change.delete ? " · 要删" : " · 要换") : "") }), swap));
if (!gone) {
var rm = h("button", { class: "rm", type: "button", title: "删掉这张（保存后生效）", text: "×" });
rm.addEventListener("click", function () { d.change = { delete: true }; drawDraws(); markDirty(); });
cell.appendChild(rm);
}
cell.appendChild(pick);
row.appendChild(cell);
});
fDraw.appendChild(row);
fDraw.appendChild(h("div", { class: "fld-n", text: "换一张：之后网页上和给她回看的都是新图（QQ 上已经发出去的那张撤不回）。删掉：不再显示、不再带给她，也发不了。原来的图挪进图片文件夹的 old/ 里留着。" }));
};
drawDraws();
body.appendChild(fDraw);
} else if (!canPic) {
var pics = picsEl(it);
if (pics) { body.appendChild(pics); }
}
var f1 = h("div", { class: "fld" }, h("div", { class: "fld-l" }, h("span", { text: it.role === "tool" ? "回包内容" : "正文" })));
if (it.editable) {
taText = autosize(h("textarea", { class: "ta" + (it.role === "tool" ? " mono" : ""), rows: 4, oninput: markDirty }), 520);
taText.value = parts.body;
f1.appendChild(taText);
if (parts.tags.length) { f1.appendChild(h("div", { class: "fld-n", text: "末尾的系统时间戳会原样保留，不用管它。" })); }
} else {
f1.appendChild(h("div", { class: "ro", text: parts.body || "（这条没有可编辑的正文）" }));
}
body.appendChild(f1);
if (canPic) {
var fImg = h("div", { class: "fld" });
var addImages = function (files) {
var picked = Array.prototype.filter.call(files || [], function (f) { return f && /^image\//.test(f.type || ""); });
if (!picked.length) { return false; }
Promise.all(picked.map(readImage)).then(function (urls) {
imgs.list = imgs.list.concat(urls).slice(0, 8);
drawImgs();
markDirty();
}).catch(function (e) { toast("图片没加上：" + errMsg(e), { err: true }); });
return true;
};
var drawImgs = function () {
clear(fImg);
var pick = h("input", { type: "file", accept: "image/*", multiple: true, style: "display:none" });
pick.addEventListener("change", function () { addImages(pick.files); pick.value = ""; });
var addI = h("button", { class: "addlink", type: "button" }, icon("plus"), "添加图片");
addI.addEventListener("click", function () { pick.click(); });
fImg.appendChild(h("div", { class: "fld-l" }, h("span", { text: "图片" }), h("span", { class: "grow" }), h("span", { class: "muted", text: imgs.list.length ? imgs.list.length + " 张" : "" })));
if (imgs.list.length) {
var row = h("div", { class: "imged" });
imgs.list.forEach(function (src, n) {
var img = h("img", { alt: "图片" }); paintPic(img, src);
var rm = h("button", { class: "rm", type: "button", title: "去掉这张（保存后生效）", text: "×" });
rm.addEventListener("click", function () { imgs.list.splice(n, 1); drawImgs(); markDirty(); });
row.appendChild(h("div", { class: "one" }, img, rm));
});
fImg.appendChild(row);
}
if (imgs.list.length < 8) { fImg.appendChild(addI); }
fImg.appendChild(pick);
fImg.appendChild(h("div", { class: "fld-n", text: (it.role === "user" ? "当成主人发给她的图" : "当成她发给主人的图") + "；保存后她之后每轮都看得到（最近 6 张）。也能在正文框里直接粘贴图片。" }));
};
drawImgs();
if (taText) {
taText.addEventListener("paste", function (ev) {
var files = ev.clipboardData && ev.clipboardData.files;
if (files && files.length && addImages(files)) { ev.preventDefault(); }
});
}
body.appendChild(fImg);
}
if (it.think_editable) {
var f2 = h("div", { class: "fld" });
var showThinkArea = function () {
clear(f2);
var clr = null;
if (it.think) {
clr = h("button", { class: "btn quiet sm danger", type: "button", title: "只删这一条的思考链（可撤销）" }, icon("trash"), "清空");
armed(clr, "确认清空", function () { clearThink([it.i]); });
}
f2.appendChild(h("div", { class: "fld-l" }, h("span", { text: "思考链" }), h("span", { class: "grow" }), h("span", { class: "muted", text: it.think ? fmtN(it.think.length) + " 字" : "" }), clr));
taThink = autosize(h("textarea", { class: "ta", rows: 4, oninput: markDirty }), 420);
taThink.value = it.think || "";
f2.appendChild(taThink);
f2.appendChild(h("div", { class: "fld-n", text: "改动后会丢掉服务商的思考签名，按新文字发；清空 = 删掉这段思考。" }));
};
if (it.think) { showThinkArea(); }
else {
var addT = h("button", { class: "addlink", type: "button" }, icon("plus"), "添加思考链");
addT.addEventListener("click", function () { showThinkArea(); taThink.focus(); });
f2.appendChild(addT);
}
body.appendChild(f2);
}
if ((it.tool_calls || []).length) {
var f3 = h("div", { class: "fld" }, h("div", { class: "fld-l" }, h("span", { text: "工具调用（只读）" })));
it.tool_calls.forEach(function (c) {
var d = callEl(c, "");
d.open = true;
f3.appendChild(d);
});
f3.appendChild(h("div", { class: "fld-n", text: "删除这条时，它对应的工具回包会一起删掉。" }));
body.appendChild(f3);
}
if (it.role === "tool") {
body.appendChild(h("div", { class: "fld-n", text: "删除这条回包时，对应的工具调用也会一并去掉，避免上游报错。" }));
}
box.appendChild(body);
var del = h("button", { class: "btn danger", type: "button" }, icon("trash"), "删除");
armed(del, "确认删除", function () { doDelete([it.i]); });
var ins = h("button", { class: "btn quiet", type: "button", title: "在这条后面插入一条" }, icon("insert"), "在下方插入");
ins.addEventListener("click", function () { startCompose(it.i); });
save.addEventListener("click", function () { doSave(it, parts, taText, taThink, save, imgs, draws); });
box.appendChild(h("div", { class: "pf" }, del, h("span", { class: "grow" }), ins, save));
}
function readImage(file) {
return new Promise(function (resolve, reject) {
var fr = new FileReader();
fr.onerror = function () { reject(new Error("读不出这张图")); };
fr.onload = function () {
var src = String(fr.result || "");
var img = new Image();
img.onerror = function () { reject(new Error("不是能用的图片")); };
img.onload = function () {
var side = Math.max(img.naturalWidth, img.naturalHeight);
if (side <= 1280 && src.length < 540000 && /^data:image\/(jpeg|png|webp);/.test(src)) { resolve(src); return; }
var k = Math.min(1, 1280 / side);
var c = document.createElement("canvas");
c.width = Math.max(1, Math.round(img.naturalWidth * k));
c.height = Math.max(1, Math.round(img.naturalHeight * k));
c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
resolve(c.toDataURL("image/jpeg", 0.85));
};
img.src = src;
};
fr.readAsDataURL(file);
});
}
function doSave(it, parts, taText, taThink, btn, imgs, draws) {
var payload = { cid: S.cid, index: it.i };
if (taText && taText.value !== parts.body) { payload.text = joinReminder(taText.value, parts.tags); }
if (taThink && taThink.value !== (it.think || "")) { payload.think = taThink.value; }
if (imgs && JSON.stringify(imgs.list) !== JSON.stringify(imgs.orig)) { payload.images = imgs.list.slice(); }
var edits = payload.text !== undefined || payload.think !== undefined || payload.images !== undefined;
var changes = (draws ? draws.list : []).filter(function (d) { return d.change; }).map(function (d) { return Object.assign({ id: d.id }, d.change); });
if (!edits && !changes.length) { return; }
btn.disabled = true;
var prevTotal = S.total;
var editResult = null;
(edits ? post("ctx/edit", payload) : Promise.resolve(null)).then(function (saved) {
editResult = saved;
return changes.length ? post("ctx/drawn", { changes: changes }) : null;
}).then(function (r) {
changes.forEach(function (c) { delete PIC_CACHE["drawn:" + c.id]; });
if (S.insp) { S.insp.dirty = false; }
var failed = r && r.failed && r.failed.length ? "；没改成：" + r.failed.join("；") : "";
toast("已保存 #" + it.i + failed, edits ? { action: { label: "撤销", run: function () { doUndo(true); } } } : {});
if (editResult && editResult.item && !changes.length && typeof editResult.total === "number" && editResult.total === prevTotal) {
S.items.forEach(function (row, k) { if (row.i === it.i) { S.items[k] = editResult.item; } });
applyCounts(editResult);
openMsg(it.i);
return;
}
var added = (editResult && typeof editResult.total === "number") ? Math.max(0, editResult.total - prevTotal) : 0;
return loadHistory("keep", added);
}).catch(function (e) {
btn.disabled = false;
toast("保存失败：" + errMsg(e), { err: true });
});
}
function applyCounts(r) {
S.total = r.total;
if (S.range) {
S.range.total = S.range.end = r.total;
if (Array.isArray(r.open_tool_calls)) { S.range.open_tool_calls = r.open_tool_calls; }
}
if (typeof r.last_sig === "string") { S.lastSig = r.last_sig; }
var conv = curConv();
if (conv) { conv.items = r.total; conv.estimate_tokens = r.estimate_tokens; conv.token_usage = r.token_usage; }
renderStream();
renderHead();
renderSide();
}
function doDelete(indexes) {
var prevTotal = S.total;
post("ctx/delete", { cid: S.cid, indexes: indexes }).then(function (r) {
var msg = "已删除 " + r.removed + " 条";
if (r.removed_extra) { msg += "，连带清理 " + r.removed_extra + " 条工具消息"; }
S.sel = {};
S.multi = false;
if (S.insp && S.insp.kind === "msg" && indexes.indexOf(S.insp.i) >= 0) { closeInsp(true); }
toast(msg, { action: { label: "撤销", run: function () { doUndo(true); } } });
var expectedTotal = prevTotal - r.removed;
if (!r.removed_extra && typeof r.total === "number" && r.total === expectedTotal) {
var gone = {};
indexes.forEach(function (i) { gone[i] = 1; });
S.items = S.items.filter(function (row) { return !gone[row.i]; }).map(function (row) {
row.i -= indexes.filter(function (i) { return i < row.i; }).length;
return row;
});
applyCounts(r);
return;
}
var added = typeof r.total === "number" ? Math.max(0, r.total - expectedTotal) : 0;
return loadHistory("keep", added);
}).catch(function (e) {
toast("删除失败：" + errMsg(e), { err: true });
});
}
function doUndo(skipConfirm) {
if (!S.cid) { return; }
var go = skipConfirm ? Promise.resolve(true) : confirmDlg({
title: "撤销上一次修改？",
body: "会把这段对话恢复到上一次删除 / 编辑 / 插入之前的样子。\n那之后机器人新聊的内容也会一起退回去，所以最好改完马上撤销。",
ok: "撤销"
});
go.then(function (ok) {
if (!ok) { return; }
return post("ctx/undo", { cid: S.cid }).then(function (r) {
closeInsp(true);
toast("已撤销，现在共 " + fmtN(r.total) + " 条" + (r.remaining_undo ? "（还能再撤销 " + r.remaining_undo + " 次）" : ""));
return loadHistory("keep");
}).catch(function (e) {
toast("撤销失败：" + errMsg(e), { err: true });
});
});
}
$("undoBtn").addEventListener("click", function () { doUndo(false); });
var toolCache = {};
function loadToolDefs() {
var c = curConv();
if (!c) { return Promise.resolve([]); }
var umo = c.umo;
var cacheKey = umo + ":" + (S.requestVersion || 0);
if (toolCache[cacheKey]) { return Promise.resolve(toolCache[cacheKey]); }
var got = S.req.data && S.req.data.umo === umo ? Promise.resolve(S.req.data.tools || []) :
api("ctx/request_tools", { umo: umo }).then(function (d) { return (d && d.tools) || []; });
return got.then(function (list) {
var seen = {};
list = list.filter(function (t) {
if (!t || !t.name || t.name === "?" || t.active === false || seen[t.name]) { return false; }
seen[t.name] = 1;
return true;
});
S.items.forEach(function (it) {
(it.tool_calls || []).forEach(function (cl) {
if (cl.name && !seen[cl.name]) { seen[cl.name] = 1; list.push({ name: cl.name, description: "（历史里用过的工具，没有参数说明）", parameters: null }); }
});
});
list.sort(function (a, b) { return a.name < b.name ? -1 : 1; });
if (list.length) { toolCache[cacheKey] = list; }
return list;
});
}
function toolDef(list, name) {
for (var k = 0; k < (list || []).length; k++) { if (list[k].name === name) { return list[k]; } }
return null;
}
function toolName(st) {
if (!st.showTool) { return ""; }
return st.custom ? st.tname.trim() : st.tool;
}
function schemaOf(def) {
var p = def && def.parameters;
if (!p || typeof p !== "object") { return { props: {}, req: [], known: false }; }
return { props: p.properties || {}, req: p.required || [], known: true };
}
function typeOf(sch) {
var t = sch && sch.type;
if (Array.isArray(t)) { t = t.filter(function (x) { return x !== "null"; })[0]; }
return t || "string";
}
var TYPE_CN = { string: "文本", integer: "整数", number: "数字", boolean: "是/否", array: "列表", object: "对象" };
function enumOf(sch) {
if (Array.isArray(sch["enum"])) { return sch["enum"]; }
var m = /one of:?\s*([A-Za-z0-9_]+(?:\s*[,，、]\s*[A-Za-z0-9_]+)+)/i.exec(String(sch.description || ""));
return m ? m[1].split(/\s*[,，、]\s*/) : null;
}
function isObjList(sch) {
return typeOf(sch) === "array" && sch.items && typeOf(sch.items) === "object" && sch.items.properties;
}
function fieldInput(sch, val, set, required) {
var type = typeOf(sch), opts = enumOf(sch), input;
if (opts) {
input = h("select", { class: "inp" });
input.appendChild(h("option", { value: "", text: required ? "请选择" : "不填" }));
opts.forEach(function (v) { input.appendChild(h("option", { value: String(v), text: String(v) })); });
input.value = val;
input.addEventListener("change", function () { set(input.value); });
} else if (type === "boolean") {
input = h("select", { class: "inp" },
h("option", { value: "", text: required ? "请选择" : "不填" }), h("option", { value: "true", text: "是" }), h("option", { value: "false", text: "否" }));
input.value = val;
input.addEventListener("change", function () { set(input.value); });
} else if (type === "integer" || type === "number") {
input = h("input", { class: "inp", type: "number", step: type === "integer" ? "1" : "any", placeholder: sch["default"] !== undefined ? "默认 " + sch["default"] : "" });
input.value = val;
input.addEventListener("input", function () { set(input.value); });
} else {
var ph = type === "array" ? "每行一项" : type === "object" ? "JSON 对象，例如 {\"KEY\": \"值\"}" : (sch["default"] !== undefined ? "默认 " + sch["default"] : "");
input = autosize(h("textarea", { class: "ta" + (type === "object" ? " mono" : ""), rows: 1, placeholder: ph }), 220);
input.value = val;
input.addEventListener("input", function () { set(input.value); });
}
input.style.width = "100%";
return input;
}
function fieldBlock(key, sch, required, control) {
var type = typeOf(sch);
return h("div", { class: "param" },
h("div", { class: "fld-l" }, h("b", { class: "pkey", text: key }), required ? h("span", { class: "reqmark", text: "必填" }) : null,
h("span", { class: "muted", text: isObjList(sch) ? "列表" : (TYPE_CN[type] || type) })),
control,
sch.description ? h("div", { class: "fld-n", text: String(sch.description) }) : null);
}
function paramForm(def, st, onChange) {
var box = h("div", { class: "params" });
var s = schemaOf(def);
var keys = Object.keys(s.props);
if (!s.known) {
var ta = autosize(h("textarea", { class: "ta mono", rows: 2, placeholder: "{}" }), 260);
ta.value = st.params.__raw__ || "{}";
ta.addEventListener("input", function () { st.params.__raw__ = ta.value; onChange(); });
box.appendChild(h("div", { class: "fld-l", text: "参数（JSON，这个工具没有参数说明）" }));
box.appendChild(ta);
return box;
}
if (!keys.length) { box.appendChild(h("div", { class: "fld-n", text: "这个工具不需要参数。" })); return box; }
keys.forEach(function (key) {
var sch = s.props[key] || {};
var required = s.req.indexOf(key) >= 0;
if (isObjList(sch)) {
if (!Array.isArray(st.params[key])) { st.params[key] = required ? [{}] : []; }
box.appendChild(fieldBlock(key, sch, required, objListEditor(sch.items, st.params[key], onChange)));
return;
}
var val = st.params[key] === undefined ? "" : st.params[key];
box.appendChild(fieldBlock(key, sch, required, fieldInput(sch, val, function (v) { st.params[key] = v; onChange(); }, required)));
});
return box;
}
function objListEditor(itemSch, list, onChange) {
var wrap = h("div", { class: "objlist" });
var props = itemSch.properties || {}, req = itemSch.required || [];
var paint = function () {
clear(wrap);
list.forEach(function (obj, idx) {
var del = h("button", { class: "btn quiet sm", type: "button", title: "删除这一项" }, icon("x"));
del.addEventListener("click", function () { list.splice(idx, 1); paint(); onChange(); });
var card = h("div", { class: "objitem" }, h("div", { class: "objhead" }, h("span", { text: "第 " + (idx + 1) + " 项" }), h("span", { class: "grow" }), del));
Object.keys(props).forEach(function (k) {
var sub = props[k] || {}, r = req.indexOf(k) >= 0;
var ctl = fieldInput(sub, obj[k] === undefined ? "" : obj[k], function (v) { obj[k] = v; onChange(); }, r);
card.appendChild(h("div", { class: "objfield" },
h("div", { class: "fld-l" }, h("b", { class: "pkey", text: k }), r ? h("span", { class: "reqmark", text: "必填" }) : null),
ctl,
sub.description ? h("div", { class: "fld-n", text: String(sub.description) }) : null));
});
wrap.appendChild(card);
});
var addBtn = h("button", { class: "addlink", type: "button" }, icon("plus"), "添加一项");
addBtn.addEventListener("click", function () { list.push({}); paint(); onChange(); });
wrap.appendChild(addBtn);
};
paint();
return wrap;
}
function convertValue(sch, v) {
var type = typeOf(sch);
v = String(v);
if (type === "boolean") { return { ok: true, value: v === "true" }; }
if (type === "integer" || type === "number") {
var n = Number(v);
if (isNaN(n) || (type === "integer" && Math.floor(n) !== n)) { return { ok: false }; }
return { ok: true, value: n };
}
if (type === "array") {
var itemType = typeOf(sch.items || {});
var arr = v.split("\n").map(function (x) { return x.trim(); }).filter(Boolean);
if (itemType === "integer" || itemType === "number") {
arr = arr.map(Number);
if (arr.some(isNaN)) { return { ok: false }; }
}
return { ok: true, value: arr };
}
if (type === "object") {
try { return { ok: true, value: JSON.parse(v) }; } catch (e) { return { ok: false }; }
}
return { ok: true, value: v };
}
function buildArgs(st) {
if (st.custom) {
try { JSON.parse(st.targs || "{}"); return { ok: true, json: st.targs || "{}" }; } catch (e) { return { ok: false, err: "参数不是合法的 JSON" }; }
}
var def = toolDef(st.tools, st.tool);
var s = schemaOf(def);
if (!s.known) {
var raw = st.params.__raw__ || "{}";
try { JSON.parse(raw); return { ok: true, json: raw }; } catch (e) { return { ok: false, err: "参数不是合法的 JSON" }; }
}
var out = {}, missing = [], bad = [];
var blank = function (v) { return v === undefined || String(v).trim() === ""; };
Object.keys(s.props).forEach(function (key) {
var sch = s.props[key] || {};
var v = st.params[key];
if (isObjList(sch)) {
var props = sch.items.properties || {}, req = sch.items.required || [], arr = [];
(Array.isArray(v) ? v : []).forEach(function (obj, idx) {
var item = {}, any = false;
Object.keys(props).forEach(function (k) {
if (blank(obj[k])) { if (req.indexOf(k) >= 0) { missing.push(key + " 第" + (idx + 1) + "项的 " + k); } return; }
var c = convertValue(props[k] || {}, obj[k]);
if (c.ok) { item[k] = c.value; any = true; } else { bad.push(key + " 第" + (idx + 1) + "项的 " + k); }
});
if (any) { arr.push(item); }
});
if (arr.length) { out[key] = arr; }
else if (s.req.indexOf(key) >= 0 && !missing.length) { missing.push(key); }
return;
}
if (blank(v)) { if (s.req.indexOf(key) >= 0) { missing.push(key); } return; }
var c = convertValue(sch, v);
if (c.ok) { out[key] = c.value; } else { bad.push(key); }
});
if (missing.length) { return { ok: false, err: "还没填必填参数：" + missing.join("、") }; }
if (bad.length) { return { ok: false, err: "格式不对：" + bad.join("、") }; }
return { ok: true, json: JSON.stringify(out) };
}
function renderCompose(box) {
var st = S.insp;
var label = curInfo().label;
var where = st.after >= 0 ? "插入到 #" + st.after + " 后面" : "添加到最后";
var addIcon = h("span", { class: "av hm" });
addIcon.appendChild(icon("plus"));
box.appendChild(panelHead(addIcon, "新条目", where));
var body = h("div", { class: "pb scroll" });
var submit = h("button", { class: "btn pri", type: "button", text: "插入", title: "⌘/Ctrl + Enter" });
var setDirty = function () { st.dirty = !!(st.text || st.think || st.tname || st.tout || st.tool); validate(); };
var seg = h("div", { class: "seg", style: "margin-bottom:18px" });
[["user", "用户"], ["assistant", label], ["tool", "工具回包"]].forEach(function (r) {
seg.appendChild(h("button", {
type: "button", class: st.role === r[0] ? "on" : "", text: r[1],
onclick: function () { st.role = r[0]; renderInsp(); }
}));
});
body.appendChild(seg);
var main = autosize(h("textarea", { class: "ta" + (st.role === "tool" ? " mono" : ""), rows: 4, placeholder: st.role === "tool" ? "工具返回的内容" : st.role === "user" ? "用户说的话" : label + "说的话" }), 420);
main.value = st.text;
main.addEventListener("input", function () { st.text = main.value; setDirty(); });
body.appendChild(h("div", { class: "fld" }, h("div", { class: "fld-l" }, h("span", { text: st.role === "tool" ? "回包内容" : "正文" })), main));
var argsNote = null;
if (st.role === "assistant") {
var ft = h("div", { class: "fld" });
if (st.showThink) {
var tt = autosize(h("textarea", { class: "ta", rows: 3, placeholder: "可留空" }), 320);
tt.value = st.think;
tt.addEventListener("input", function () { st.think = tt.value; setDirty(); });
ft.appendChild(h("div", { class: "fld-l" }, h("span", { text: "思考链" })));
ft.appendChild(tt);
} else {
ft.appendChild(h("button", { class: "addlink", type: "button", onclick: function () { st.showThink = true; renderInsp(); } }, icon("plus"), "添加思考链"));
}
body.appendChild(ft);
var fc = h("div", { class: "fld" });
if (st.showTool) {
fc.appendChild(h("div", { class: "fld-l" }, h("span", { text: "工具调用" })));
if (st.tools === null) {
fc.appendChild(h("div", { class: "ro", text: "正在读取这个会话能用的工具…" }));
var forInsp = st;
loadToolDefs().then(function (list) {
forInsp.tools = list;
if (S.insp === forInsp) { renderInsp(); }
}, function (e) {
forInsp.tools = [];
forInsp.toolsErr = errMsg(e);
if (S.insp === forInsp) { renderInsp(); }
});
} else {
var pickSel = h("select", { class: "inp", style: "width:100%" });
pickSel.appendChild(h("option", { value: "", text: st.tools.length ? "选择工具…" : "（没读到工具列表）" }));
st.tools.forEach(function (t) {
var d1 = String(t.description || "").trim().split("\n")[0];
pickSel.appendChild(h("option", { value: t.name, text: t.name + (d1 ? " — " + d1.slice(0, 28) : "") }));
});
pickSel.appendChild(h("option", { value: "__custom__", text: "其他（手写工具名）" }));
pickSel.value = st.custom ? "__custom__" : st.tool;
pickSel.addEventListener("change", function () {
st.custom = pickSel.value === "__custom__";
st.tool = st.custom ? "" : pickSel.value;
st.params = {};
setDirty();
renderInsp();
});
fc.appendChild(pickSel);
if (st.toolsErr) { fc.appendChild(h("div", { class: "fld-n", text: "工具列表读取失败：" + st.toolsErr })); }
else if (!st.tools.length) { fc.appendChild(h("div", { class: "fld-n", text: "这个会话还没有请求快照，读不到工具列表；可以选「其他」手写。" })); }
if (st.custom) {
var tn = h("input", { class: "inp", type: "text", placeholder: "工具名", style: "width:100%;margin-top:10px" });
tn.value = st.tname;
tn.addEventListener("input", function () { st.tname = tn.value; setDirty(); });
var ta = autosize(h("textarea", { class: "ta mono", rows: 2, placeholder: "{}" }), 260);
ta.value = st.targs;
ta.addEventListener("input", function () { st.targs = ta.value; validate(); });
fc.appendChild(tn);
fc.appendChild(h("div", { class: "fld-l", style: "margin-top:12px" }, h("span", { text: "参数（JSON）" })));
fc.appendChild(ta);
} else if (st.tool) {
var def = toolDef(st.tools, st.tool);
var desc = String((def && def.description) || "").trim();
if (desc) { fc.appendChild(h("div", { class: "fld-n", text: desc.split("\n").slice(0, 3).join("\n") })); }
fc.appendChild(paramForm(def, st, validate));
}
var to = autosize(h("textarea", { class: "ta", rows: 2, placeholder: "留空 = 只加调用，不加回包" }), 260);
to.value = st.tout;
to.addEventListener("input", function () { st.tout = to.value; setDirty(); });
fc.appendChild(h("div", { class: "fld-l", style: "margin-top:14px" }, h("span", { text: "工具回包" })));
fc.appendChild(to);
argsNote = h("div", { class: "fld-n" });
fc.appendChild(argsNote);
}
} else {
fc.appendChild(h("button", { class: "addlink", type: "button", onclick: function () { st.showTool = true; renderInsp(); } }, icon("plus"), "附带一次工具调用"));
}
body.appendChild(fc);
}
var open = (S.range && S.range.open_tool_calls) || [];
if (st.role === "tool") {
var fs = h("div", { class: "fld" }, h("div", { class: "fld-l" }, h("span", { text: "回给哪个工具调用" })));
if (!open.length) {
fs.appendChild(h("div", { class: "ro", text: "现在没有等待回包的工具调用。先插入一条带工具调用的「" + label + "」消息。" }));
} else {
var sel = h("select", { class: "inp", style: "width:100%" });
open.forEach(function (c) { sel.appendChild(h("option", { value: c.id, text: (c.name || "?") + " · " + c.id })); });
if (!st.target || !open.some(function (c) { return c.id === st.target; })) { st.target = open[0].id; }
sel.value = st.target;
sel.addEventListener("change", function () { st.target = sel.value; });
fs.appendChild(sel);
}
body.appendChild(fs);
}
box.appendChild(body);
function validate() {
var ok;
if (st.role === "user") { ok = !!st.text.trim(); }
else if (st.role === "tool") { ok = !!st.text.trim() && open.length > 0; }
else { ok = !!(st.text.trim() || st.think.trim() || toolName(st)); }
if (argsNote) {
var built = toolName(st) ? buildArgs(st) : { ok: true };
argsNote.textContent = built.ok ? "" : built.err;
argsNote.style.color = built.ok ? "" : "var(--danger)";
ok = ok && built.ok;
}
submit.disabled = !ok;
}
validate();
submit.addEventListener("click", function () { doAppend(submit); });
var cancel = h("button", { class: "btn", type: "button", text: "取消", onclick: function () { closeInsp(); } });
box.appendChild(h("div", { class: "pf" }, h("span", { class: "grow" }), cancel, submit));
setTimeout(function () { main.focus(); }, 0);
}
function doAppend(btn) {
var st = S.insp;
var payload = { cid: S.cid, role: st.role, after: st.after, text: st.text };
if (st.role === "assistant") {
payload.think = st.think;
if (toolName(st)) {
var built = buildArgs(st);
if (!built.ok) { toast(built.err, { err: true }); return; }
payload.tool_calls = [{ name: toolName(st), arguments: built.json }];
payload.tool_output = st.tout;
}
} else if (st.role === "tool") {
payload.tool_call_id = st.target || "";
}
btn.disabled = true;
var prevTotal = S.total;
post("ctx/append", payload).then(function (r) {
st.dirty = false;
var at = r && typeof r.start === "number" ? r.start : null;
toast("已插入 " + ((r && r.added) || 1) + " 条", { action: { label: "撤销", run: function () { doUndo(true); } } });
closeInsp(true);
if (r && r.items && typeof r.start === "number" && typeof r.total === "number" && r.total === prevTotal + r.items.length) {
S.items.forEach(function (row) { if (row.i >= r.start) { row.i += r.items.length; } });
var start = (S.range && S.range.start) || 0;
S.items = S.items.slice(0, Math.max(0, r.start - start)).concat(r.items, S.items.slice(Math.max(0, r.start - start)));
applyCounts(r);
openMsg(at);
scrollToItem(at, true);
return;
}
var added = (r && typeof r.total === "number") ? Math.max(0, r.total - prevTotal) : 1;
return loadHistory("keep", added).then(function () {
if (at !== null && itemByIndex(at)) { openMsg(at); scrollToItem(at, true); }
});
}).catch(function (e) {
btn.disabled = false;
toast("插入失败：" + errMsg(e), { err: true });
});
}
$("newBtn").addEventListener("click", function () { startCompose(-1); });
function loadRequests(quiet) {
var c = curConv();
if (!c) { renderReq(); return; }
if (!quiet) {
S.req.loading = true;
S.req.err = "";
renderReq();
}
var keepId = S.req.list[S.req.idx] ? S.req.list[S.req.idx].id : "";
api("ctx/requests", { umo: c.umo, limit: 30 }).then(function (d) {
if (!curConv() || curConv().umo !== c.umo) { return; }
S.requestVersion = d && d.version || 0;
S.req.list = (d && d.items) || [];
S.req.disabled = !!(d && d.disabled);
var idx = 0;
S.req.list.forEach(function (x, k) { if (x.id === keepId) { idx = k; } });
S.req.idx = idx;
renderReqBar();
if (S.req.list.length) { loadSnap(!!quiet); }
else { S.req.loading = false; S.req.data = null; renderReq(); }
}).catch(function (e) {
S.req.loading = false;
S.req.err = errMsg(e);
renderReqBar();
renderReq();
});
}
function prefetchSnap(idx) {
var it = S.req.list[idx];
if (!it || !it.id || S.snapCache[it.id]) { return; }
api("ctx/request", { id: it.id }).then(function (snap) {
if (snap) { putSnapCache(it.id, snap); }
}).catch(function () {});
}
function loadSnap(quiet) {
var item = S.req.list[S.req.idx];
if (!item) { return; }
var hit = S.snapCache[item.id];
if (hit) {
S.req.loading = false;
S.req.err = "";
var sameSnap = S.req.data === hit;
S.req.data = hit;
renderReqBar();
if (!sameSnap || !quiet) { renderReq(); }
if (!quiet) { $("reqScroll").scrollTop = 0; }
prefetchSnap(S.req.idx + 1);
return;
}
S.req.loading = true;
S.req.err = "";
if (!quiet) {
S.req.data = null;
renderReqBar();
renderReq();
}
var top = $("reqScroll").scrollTop;
api("ctx/request", { id: item.id }).then(function (snap) {
if (snap) { putSnapCache(item.id, snap); }
if (S.req.list[S.req.idx] !== item) { return; }
S.req.loading = false;
S.req.data = snap;
renderReq();
$("reqScroll").scrollTop = quiet ? top : 0;
prefetchSnap(S.req.idx + 1);
}).catch(function (e) {
if (S.req.list[S.req.idx] !== item) { return; }
S.req.loading = false;
S.req.err = errMsg(e);
renderReq();
});
}
function renderReqBar() {
var sel = clear($("reqSel"));
S.req.list.forEach(function (it, k) {
var st = it.stats || {};
sel.appendChild(h("option", { value: String(k), text: fmtTs(it.ts, true) + " · " + fmtN(st.context_messages) + " 条消息" + (k === 0 ? "（最新）" : "") }));
});
sel.value = String(S.req.idx);
sel.disabled = !S.req.list.length;
$("reqOlder").disabled = S.req.idx >= S.req.list.length - 1;
$("reqNewer").disabled = S.req.idx <= 0;
$("reqHint").textContent = S.req.list.length ? "第 " + (S.req.idx + 1) + " / " + S.req.list.length + " 份" : "";
}
$("reqSel").addEventListener("change", function () { S.req.idx = +$("reqSel").value; loadSnap(); });
$("reqOlder").addEventListener("click", function () { if (S.req.idx < S.req.list.length - 1) { S.req.idx++; loadSnap(); } });
$("reqNewer").addEventListener("click", function () { if (S.req.idx > 0) { S.req.idx--; loadSnap(); } });
function blockName(text) {
var s = String(text || "").trim();
if (/^<system[-_\s]*reminder>/i.test(s)) { return "系统提醒（用户信息与时间）"; }
var m = /^(【[^】]{1,20}】|<[A-Za-z][\w-]{1,40}>)/.exec(s);
if (m) { return m[1]; }
return s.split("\n")[0].slice(0, 30) || "文本";
}
function docEl(text, raw) {
var d = h("div", { class: "doc" + (raw ? " raw" : "") });
if (raw) { d.textContent = text; return d; }
var segs = [];
String(text || "").split("\n").forEach(function (ln) {
var t = ln.replace(/^[ \t]+/, "");
var m = /^#{1,6}\s+(.*)$/.exec(t);
if (m) { segs.push({ hd: m[1] }); return; }
var last = segs[segs.length - 1];
if (!last || last.hd !== undefined) { last = { lines: [] }; segs.push(last); }
last.lines.push(t);
});
segs.forEach(function (s) {
if (s.hd !== undefined) { d.appendChild(inlineMd(h("div", { class: "hd" }), s.hd)); return; }
var out = [], blank = false;
s.lines.forEach(function (l) {
if (!l.trim()) { if (out.length && !blank) { out.push(""); } blank = true; }
else { out.push(l); blank = false; }
});
while (out.length && !out[out.length - 1].trim()) { out.pop(); }
if (out.length) { d.appendChild(inlineMd(h("div", { class: "para" }), out.join("\n"))); }
});
return d;
}
function inlineMd(el, text) {
String(text).split(/\*\*([^*\n]+)\*\*/).forEach(function (p, k) {
if (p) { el.appendChild(k % 2 ? h("b", { text: p }) : document.createTextNode(p)); }
});
return el;
}
var REQ_TABS = [["inject", "临时注入"], ["system", "系统提示"], ["input", "本次输入"], ["tools", "工具"]];
function renderReq() {
var box = clear($("reqBody"));
var r = S.req;
if (!REQ_TABS.some(function (t) { return t[0] === r.tab; })) { r.tab = "inject"; }
if (!curConv()) { box.appendChild(h("div", { class: "empty-state" }, h("div", { class: "big", text: "选一个会话" }))); return; }
if (r.err) {
box.appendChild(errState("读取失败", r.err, loadRequests));
return;
}
if (r.loading && !r.data) {
box.appendChild(h("div", { class: "sk", style: "height:28px;width:40%;margin:6px 0 20px" }));
box.appendChild(h("div", { class: "sk", style: "height:10px;margin-bottom:28px" }));
box.appendChild(h("div", { class: "sk", style: "height:220px" }));
return;
}
if (!r.list.length) {
box.appendChild(h("div", { class: "empty-state" },
h("div", { class: "big", text: r.disabled ? "请求快照没有开启" : "还没有快照" }),
h("div", { text: r.disabled ? "在插件配置「⑪ 真实请求快照」里打开后，每次请求都会留一份。" : "等她下一次回复以后，这里就能看到那次真正发给模型的内容。" })));
return;
}
var snap = r.data;
if (!snap) { return; }
var st = snap.stats || {};
var listItem = r.list[r.idx] || {};
var ts = snap.ts || listItem.ts;
box.appendChild(h("div", { class: "req-title" },
h("span", { class: "req-time", text: fmtTs(ts, true) || snap.time || "" }),
h("span", { class: "req-sub", text: [relAgo(ts), snap.model ? "模型 " + snap.model : "默认模型"].filter(Boolean).join(" · ") })));
var segs = [
["system", "系统提示", st.system_chars || 0, "--c1"],
["inject", "临时注入", st.extra_chars || 0, "--c2"],
["msgs", "历史消息", st.context_chars || 0, "--c3"],
["input", "本次输入", st.prompt_chars || 0, "--c4"]
];
var total = segs.reduce(function (a, s) { return a + s[2]; }, 0) || 1;
var comp = h("div", { class: "comp", title: "这次请求的字符构成" });
segs.forEach(function (s) { if (s[2] > 0) { comp.appendChild(h("i", { style: "flex:" + (s[2] / total) + " 1 0;background:var(" + s[3] + ")", title: s[1] + " " + fmtN(s[2]) + " 字" })); } });
var lg = h("div", { class: "legend" });
segs.forEach(function (s) {
var inner = [h("span", { class: "lg-k" }, h("span", { class: "dot", style: "background:var(" + s[3] + ")" }), s[1]), h("span", { class: "lg-v" }, h("b", { text: fmtK(s[2]) }), "字")];
lg.appendChild(s[0] === "msgs"
? h("span", { title: "就是这个会话的落盘历史，在「历史」页看" }, inner)
: h("button", { type: "button", onclick: function () { setReqTab(s[0]); } }, inner));
});
lg.appendChild(h("button", { type: "button", onclick: function () { setReqTab("tools"); } },
h("span", { class: "lg-k" }, h("span", { class: "dot none" }), "工具"), h("span", { class: "lg-v" }, h("b", { text: String(st.tool_count || 0) }), "个")));
if (st.image_count) {
lg.appendChild(h("span", null, h("span", { class: "lg-k" }, h("span", { class: "dot none" }), "图片"), h("span", { class: "lg-v" }, h("b", { text: String(st.image_count) }), "张")));
}
box.appendChild(h("div", { class: "req-stat" }, comp, lg));
var parts = snap.extra_user_content_parts || [];
var counts = { inject: parts.length, system: null, input: null, tools: (snap.tools || []).length };
var tabs = h("div", { class: "tabs2" });
REQ_TABS.forEach(function (t) {
tabs.appendChild(h("button", { type: "button", class: r.tab === t[0] ? "on" : "", onclick: function () { setReqTab(t[0]); } },
t[1], counts[t[0]] !== null ? h("span", { class: "n", text: String(counts[t[0]]) }) : null));
});
box.appendChild(tabs);
var pane = h("div");
box.appendChild(pane);
if (r.tab === "system") { tabSystem(pane, snap); }
else if (r.tab === "input") { tabInput(pane, snap); }
else if (r.tab === "tools") { tabTools(pane, snap.tools || []); }
else { tabInject(pane, parts); }
}
function setReqTab(t) {
S.req.tab = t;
store.set("reqTab", t);
renderReq();
}
function rawToggle() {
var b = h("button", { class: "chip-t" + (S.req.raw ? " on" : ""), type: "button", text: "原始格式", title: "按原样显示空格与缩进" });
b.addEventListener("click", function () { S.req.raw = !S.req.raw; renderReq(); });
return b;
}
function copyBtn(text) {
var b = h("button", { class: "btn quiet sm", type: "button" }, icon("copy"), "复制");
b.addEventListener("click", function () { copyText(text); });
return b;
}
function tabSystem(pane, snap) {
var text = snap.system_prompt || "";
pane.appendChild(h("div", { class: "tabhead" }, h("span", { class: "hint", text: fmtN(text.length) + " 字 · 人格 + 系统提醒 + 插件声明" }), h("span", { class: "grow" }), rawToggle(), copyBtn(text)));
pane.appendChild(text ? docEl(text, S.req.raw) : h("div", { class: "muted", text: "（空）" }));
}
function tabInject(pane, parts) {
if (!parts.length) { pane.appendChild(h("div", { class: "empty-state" }, h("div", { class: "big", text: "这次没有临时注入" }))); return; }
pane.appendChild(h("div", { class: "tabhead" }, h("span", { class: "hint", text: "插件在这次请求里临时加进去的内容，不写进历史" }), h("span", { class: "grow" }), rawToggle()));
parts.forEach(function (p) {
var text = typeof p === "string" ? p : (p && p.text);
if (!text) { text = JSON.stringify(p, null, 2); }
var preview = String(text).replace(REMINDER_RE, " ").replace(/\s+/g, " ").trim().slice(0, 90);
var d = h("details", { class: "card", open: parts.length <= 1 },
h("summary", null,
h("span", { class: "ct" }, h("span", { class: "cn", text: blockName(text) }), h("span", { class: "cp", text: preview })),
p && p._no_save ? h("span", { class: "tag", text: "不落盘" }) : null,
h("span", { class: "hint", text: fmtN(String(text).length) + " 字" }),
h("span", { class: "chev" }, icon("chev"))));
d.appendChild(h("div", { class: "cb" }, docEl(text, S.req.raw), h("div", { class: "cb-f" }, copyBtn(text))));
pane.appendChild(d);
});
}
function tabInput(pane, snap) {
var text = splitReminder(snap.prompt || "").body;
var imgs = snap.image_urls || [], auds = snap.audio_urls || [];
pane.appendChild(h("div", { class: "tabhead" },
h("span", { class: "hint", text: fmtN(text.length) + " 字 · 这一轮用户发来的消息，排在所有历史之后" }),
h("span", { class: "grow" }), text ? copyBtn(text) : null));
pane.appendChild(text ? h("div", { class: "quote", text: text }) : h("div", { class: "muted", text: "（这一轮没有文字输入）" }));
if (imgs.length) {
pane.appendChild(h("div", { class: "fld-l", style: "margin-top:20px", text: "附带图片 " + imgs.length + " 张" }));
pane.appendChild(h("pre", { class: "code", text: imgs.join("\n") }));
}
if (auds.length) {
pane.appendChild(h("div", { class: "fld-l", style: "margin-top:20px", text: "附带音频 " + auds.length + " 个" }));
pane.appendChild(h("pre", { class: "code", text: auds.join("\n") }));
}
}
function tabTools(pane, tools) {
if (!tools.length) { pane.appendChild(h("div", { class: "empty-state" }, h("div", { class: "big", text: "这次没有带工具" }))); return; }
tools.forEach(function (t) {
var params = t.parameters;
try { params = JSON.stringify(params, null, 2); } catch (e) { params = String(params); }
var desc = String(t.description || "").trim();
var d = h("details", { class: "card" },
h("summary", null,
h("span", { class: "ct" },
h("span", { class: "trow" }, h("b", { text: t.name || "?" }), t.active === false ? h("span", { class: "tag", text: "已停用" }) : null),
h("span", { class: "cp", text: desc.split("\n")[0] || "（无描述）" })),
t.origin ? h("span", { class: "hint", text: t.origin }) : null,
h("span", { class: "chev" }, icon("chev"))));
d.appendChild(h("div", { class: "cb" },
h("div", { class: "doc", style: "font-size:14px;margin-bottom:10px", text: desc || "（无描述）" }),
h("div", { class: "fld-l", text: "参数" }),
h("pre", { class: "code", text: params || "{}" })));
pane.appendChild(d);
});
}
var POOL_SORTS = [["chance", "按抽中概率"], ["base", "按外层权重"], ["order", "原顺序"]];
function errState(title, why, retry) {
return h("div", { class: "empty-state" }, h("div", { class: "big", text: title }), h("div", { text: why }),
h("button", { class: "btn sm", type: "button", text: "重试", onclick: retry }));
}
function skeleton(wrap, styles) {
return h("div", { class: wrap }, styles.map(function (s) { return h("div", { class: "sk", style: s }); }));
}
function loadAuxPage(path, key, view, render, silent, errHead) {
var loading = key + "Loading", err = key + "Err";
if (S[loading]) { return Promise.resolve(); }
S[loading] = true;
return api(path).then(function (d) {
S[loading] = false;
var sig = dataSig(d);
var changed = (sig !== S.vSig[view]);
S[key] = d;
S[err] = "";
S.vAt[view] = Date.now();
S.vSig[view] = sig;
delete S.vDirty[view];
if (changed) { renderSide(); }
if (S.view === view && (changed || !S.vDom[view] || S.vRenderedSig[view] !== sig)) {
render();
S.vDom[view] = true;
S.vRenderedSig[view] = sig;
}
}).catch(function (e) {
S[loading] = false;
S[err] = errMsg(e);
renderSide();
if (S.view === view) { render(); }
if (!silent && S.view === view) { toast((errHead || "读取失败：") + S[err], { err: true }); }
});
}
function loadPools(silent) { return loadAuxPage("ctx/pools", "pools", "pool", renderPools, silent); }
function resourcePost(path, reload, body, okMsg, done) {
return post(path, body).then(function () {
if (done) { done(); }
if (okMsg) { toast(okMsg); }
return reload(true);
}).catch(function (e) {
toast("没保存：" + errMsg(e), { err: true });
});
}
function poolPost(body, okMsg, done) { return resourcePost("ctx/pools/edit", loadPools, body, okMsg, done); }
function catLabel(cat) {
if (cat === "all") { return "全部"; }
var cs = (S.pools && S.pools.categories) || [];
for (var i = 0; i < cs.length; i++) { if (cs[i].id === cat) { return cs[i].label; } }
return cat;
}
function fmtW(w) {
var v = Number(w || 0);
if (!v) { return "0"; }
if (v < 0.1) { return String(Number(v.toPrecision(1))); }
return String(Math.round(v * 100) / 100);
}
function fmtChance(c) {
var v = Number(c || 0) * 100;
if (!v) { return "—"; }
if (v < 1) { return "<1%"; }
return Math.round(v) + "%";
}
function groupHue(g) {
var k = 0;
for (var i = 0; i < g.length; i++) { k += g.charCodeAt(i); }
return ["h0", "h4", "h2", "h3", "h1"][k % 5];
}
function poolWho(d) {
var bots = d.bots || [];
if (!bots.some(function (b) { return b.id === S.poolWho; })) { S.poolWho = bots.length ? bots[0].id : ""; }
return S.poolWho;
}
function poolDay(text) {
var t = String(text || "");
return t ? +t.slice(5, 7) + "月" + +t.slice(8, 10) + "日" : "";
}
function frameForm(fr) {
var people = (S.pools && S.pools.people) || [];
var w = {};
people.forEach(function (n) { w[n] = fr ? fmtW((fr.w || {})[n]) : "0.8"; });
return {
name: fr ? fr.name : "",
category: fr ? (fr.category || "place") : (S.poolKind && S.poolKind !== "all" ? S.poolKind : "place"),
w: w,
hard_cool: fr ? String(fr.hard_cool != null ? fr.hard_cool : 2) : "2",
full_cool: fr ? String(fr.full_cool != null ? fr.full_cool : 8) : "8",
shared: fr ? (fr.shared !== false) : true,
track_progress: fr ? !!fr.track_progress : true,
foilable: fr ? !!fr.foilable : false,
home: fr ? (fr.home !== undefined && fr.home !== null ? String(fr.home) : "海边小镇") : "海边小镇",
place_keywords: fr ? (fr.place_keywords || []).join("、") : ""
};
}
function itemForm(fr, it) {
var people = (S.pools && S.pools.people) || [];
var w = {};
people.forEach(function (n) { w[n] = it ? fmtW((it.w || {})[n]) : "1"; });
return {
text: it ? it.text : "",
w: w,
mode: it ? (it.mode || "solo") : "solo",
time_slot: it ? (it.time_slot || "any") : "any",
hard_cool: it ? String(it.hard_cool != null ? it.hard_cool : 14) : "14",
full_cool: it ? String(it.full_cool != null ? it.full_cool : 28) : "28",
once: !!(it && it.once),
wx: it ? (it.wx || "") : "",
link: it ? (it.link || "") : "",
causal: it ? (it.causal || "") : "",
min_temp: (it && it.min_temp !== null && it.min_temp !== undefined) ? String(it.min_temp) : "",
min_water: (it && it.min_water !== null && it.min_water !== undefined) ? String(it.min_water) : "",
low_tide: !!(it && it.low_tide),
playful: String(it && it.playful != null ? it.playful : 0),
outdoor: !!(it && it.outdoor),
size: (it && it.big) ? "big" : ((it && it.short) ? "short" : "normal")
};
}
function renderPools() {
var box = clear($("poolBody"));
var d = S.pools;
if (!d) {
if (S.poolsErr) {
box.appendChild(errState("读取失败", S.poolsErr, function () { loadPools(); }));
} else {
box.appendChild(skeleton("plw", ["height:90px;margin-bottom:16px", "height:360px"]));
}
return;
}
$("poolSub").textContent = "双层「地点/活动框架 + 内部子项」引擎 · 冷却与位置进度实时从世界线现算";
var who = poolWho(d);
var wrap = h("div", { class: "plw" });
var top = h("div", { class: "pl-top" });
var seg = h("div", { class: "seg pl-who" });
(d.bots || []).forEach(function (b) {
seg.appendChild(h("button", { type: "button", class: b.id === who ? "on" : "", onclick: function () {
if (b.id === S.poolWho) { return; }
S.poolWho = b.id; S.poolEdit = {}; renderPools();
} }, h("span", { class: "av pl-av " + hueOf(b.id), text: firstChar(b.label) }), b.label));
});
top.appendChild(seg);
var right = h("div", { class: "r" });
var q = h("input", { class: "inp", type: "search", placeholder: "搜索框架名、子项内容或标签…" });
q.value = S.poolQ;
q.addEventListener("input", function () { S.poolQ = q.value; renderPoolList(); });
right.appendChild(q);
if (d.custom) {
var reset = h("button", { class: "btn sm", type: "button", title: "恢复代码里的默认框架配置（不丢失世界线与归档进度）" }, icon("undo"), "恢复默认");
armed(reset, "确认恢复默认", function () { S.poolEdit = {}; poolPost({ action: "reset" }, "已恢复默认（进度已保留）"); });
right.appendChild(reset);
}
top.appendChild(right);
wrap.appendChild(top);
wrap.appendChild(poolToday(d, who));
var cats = [{ id: "all", label: "全部" }].concat(d.categories || []);
if (!cats.some(function (c) { return c.id === S.poolKind; })) { S.poolKind = "all"; }
var frames = d.frames || [];
var tabs = h("div", { class: "seg pl-tabs" });
cats.forEach(function (c) {
var n = c.id === "all" ? frames.length : frames.filter(function (f) { return f.category === c.id; }).length;
tabs.appendChild(h("button", { type: "button", class: c.id === S.poolKind ? "on" : "", onclick: function () {
if (c.id === S.poolKind) { return; }
S.poolKind = c.id; S.poolEdit = {}; renderPools();
} }, c.label, h("span", { class: "wcount", text: String(n) })));
});
wrap.appendChild(tabs);
var sortSeg = h("div", { class: "seg" });
POOL_SORTS.forEach(function (x) {
sortSeg.appendChild(h("button", { type: "button", class: S.poolSort === x[0] ? "on" : "", text: x[1], onclick: function () {
S.poolSort = x[0]; store.set("poolSort", x[0]); renderPools();
} }));
});
var addFrameBtn = h("button", { class: "btn sm", type: "button", onclick: function () {
if (S.poolEdit["frame:new"]) { delete S.poolEdit["frame:new"]; }
else { S.poolEdit["frame:new"] = frameForm(null); }
renderPoolList();
} }, icon("plus"), "新增框架");
wrap.appendChild(h("div", { class: "pl-note" },
h("div", { class: "t", text: "先按外层框架抽（不受子项多少影响），再在框架内按子项长冷却/一次性/因果门禁抽具体一件事；点击框架卡片展开全部子项。" }),
h("div", { style: "display:flex;gap:8px;align-items:center;flex-wrap:wrap" }, addFrameBtn, sortSeg)));
wrap.appendChild(h("div", { id: "poolList" }));
box.appendChild(wrap);
renderPoolList();
}
function poolToday(d, who) {
var todayList = (((d.view || {})[who] || {}).today) || [];
var label = ((d.bots || []).filter(function (b) { return b.id === who; })[0] || {}).label || who;
var card = h("div", { class: "pl-today" }, h("div", { class: "pl-today-h", text: "今天（" + poolDay(d.today) + "）" + label + "已发生的框架活动" }));
if (todayList.length) {
var v = h("div", { class: "pl-today-v" });
todayList.forEach(function (row) {
var chipTxt = (row.frame_name ? "【" + row.frame_name + "】" : "") + (row.text || "");
v.appendChild(h("button", { class: "pl-chip", type: "button", text: chipTxt, title: "展开并定位该条", onclick: function () {
S.poolKind = "all";
S.poolQ = "";
if (row.frame_id) { S.poolOpen[row.frame_id] = true; }
S.poolFlash = row.item_id || row.text || "";
renderPools();
} }));
});
card.appendChild(v);
} else {
card.appendChild(h("div", { class: "muted", style: "font-size:13px", text: "今天世界线还没记录框架活动。" }));
}
var cc = d.causal_counts || {};
var ct = d.causal_thresholds || {};
var thSea = ct.sea_work_trips != null ? ct.sea_work_trips : 2;
var thStorm = ct.bad_weather_storms != null ? ct.bad_weather_storms : 2;
var thStove = ct.stove_hours != null ? ct.stove_hours : 36;
var thRough = ct.rough_outings != null ? ct.rough_outings : 3;
var parts = [];
if (cc.net_work_trips !== undefined || cc.gear_work_trips !== undefined || cc.sea_work_trips !== undefined) {
var nt = cc.net_work_trips !== undefined ? cc.net_work_trips : cc.sea_work_trips;
var gt = cc.gear_work_trips !== undefined ? cc.gear_work_trips : cc.sea_work_trips;
if (nt === gt) {
parts.push("出海打捞累计：" + nt + "/" + thSea + " 趟（满 " + thSea + " 趟触发补网/保养）");
} else {
parts.push("出海打捞累计：补网 " + nt + "/" + thSea + " 趟 · 滑轮保养 " + gt + "/" + thSea + " 趟");
}
}
if (cc.bad_weather_storms !== undefined) { parts.push("大风大雨累计：" + cc.bad_weather_storms + "/" + thStorm + " 场（满 " + thStorm + " 场触发补船篷）"); }
if (cc.stove_hours !== undefined) { parts.push("柴炉连烧：" + cc.stove_hours + "/" + thStove + " 小时（满 " + thStove + "h 触发通烟管）"); }
if (cc.rough_outing_by_name && typeof cc.rough_outing_by_name === "object") {
var peopleSet = {};
((d.people) || []).forEach(function (n) { peopleSet[n] = 1; });
var rPairs = Object.keys(cc.rough_outing_by_name)
.filter(function (k) { return !Object.keys(peopleSet).length || peopleSet[k]; })
.map(function (k) { return k + " " + cc.rough_outing_by_name[k] + "/" + thRough + " 次"; });
if (rPairs.length) { parts.push("穿冬衣粗活：" + rPairs.join(" / ") + "（满 " + thRough + " 次触发缝补）"); }
}
if (cc.clutter && typeof cc.clutter === "object") {
var fullC = cc.clutter.full_containers || [];
if (fullC.length) {
parts.push("容器已满：" + fullC.map(function (c) { return c.name + " " + c.count + "/" + c.capacity; }).join("、"));
} else if (cc.clutter.needs_declutter) {
parts.push("船舱待整理（明面 " + (cc.clutter.surface_count || 0) + " 件）");
}
}
if (parts.length) {
card.appendChild(h("div", { class: "pl-causal-bar" }, parts.map(function (p) { return h("span", { text: p }); })));
}
return card;
}
function renderPoolList() {
var box = $("poolList");
if (!box || !S.pools) { return; }
clear(box);
var d = S.pools, who = poolWho(d), cat = S.poolKind;
var frames = d.frames || [];
var fViews = (((d.view || {})[who] || {}).frames) || [];
var fvMap = {};
fViews.forEach(function (fv) { fvMap[fv.id] = fv; });
var kw = String(S.poolQ || "").trim().toLowerCase();
var wrap = h("div", { class: "pl-fr-list" });
if (S.poolEdit["frame:new"]) {
wrap.appendChild(h("div", { class: "pl-card" }, h("div", { class: "pl-ed", style: "padding-top:14px" }, frameEditor(null))));
}
var rows = frames.map(function (fr, idx) {
return { idx: idx, fr: fr, fv: fvMap[fr.id] || { base: 0, now: 0, cool: 1, fatigue: 1, chance: 0, cnt14: 0, notes: [], items: [] } };
}).filter(function (x) {
if (cat !== "all" && x.fr.category !== cat) { return false; }
if (!kw) { return true; }
if (String(x.fr.name || "").toLowerCase().indexOf(kw) >= 0 || String(x.fr.id || "").toLowerCase().indexOf(kw) >= 0) { return true; }
if (S.poolEdit["frame:" + x.fr.id]) { return true; }
return (x.fr.items || []).some(function (it) {
return String(it.text || "").toLowerCase().indexOf(kw) >= 0 || String(it.id || "").toLowerCase().indexOf(kw) >= 0 || S.poolEdit["item:" + x.fr.id + ":" + it.id];
});
});
if (S.poolSort === "chance") { rows.sort(function (a, b) { return (b.fv.chance || 0) - (a.fv.chance || 0) || (b.fv.now || 0) - (a.fv.now || 0) || a.idx - b.idx; }); }
else if (S.poolSort === "base") { rows.sort(function (a, b) { return (b.fv.base || 0) - (a.fv.base || 0) || a.idx - b.idx; }); }
var fScale = 0;
rows.forEach(function (x) { fScale = Math.max(fScale, x.fv.base || 0, x.fv.now || 0); });
if (!rows.length) {
wrap.appendChild(h("div", { class: "pl-card" }, h("div", { class: "pl-empty", text: kw ? "没有匹配的活动框架或子项。" : "这个分类下还没有框架。" })));
box.appendChild(wrap);
return;
}
rows.forEach(function (x) {
var fr = x.fr, fv = x.fv;
var isOpen = !!S.poolOpen[fr.id] || !!kw || !!S.poolEdit["item:" + fr.id + ":new"] || (fr.items || []).some(function (it) { return !!S.poolEdit["item:" + fr.id + ":" + it.id]; });
var editingFr = !!S.poolEdit["frame:" + fr.id];
var card = h("div", { class: "pl-card pl-fr" + (isOpen ? " open" : "") });
var head = h("div", { class: "pl-fr-h" + (editingFr ? " on" : "") });
var meta = h("div", { class: "pl-m" });
meta.appendChild(h("span", { class: "tag grp " + groupHue(fr.category || ""), text: catLabel(fr.category || "") }));
meta.appendChild(h("span", { class: "tag", text: (fr.items || []).length + " 项" }));
meta.appendChild(h("span", { class: "tag", text: "硬冷 " + (fr.hard_cool || 0) + "天 / 恢复 " + (fr.full_cool || 0) + "天" }));
if (fr.shared === false) { meta.appendChild(h("span", { class: "tag", text: "个人独立冷却" })); }
if (fv.hard_blocked) {
meta.appendChild(h("span", { class: "tag warn", text: "外层硬冷中（" + (fv.days === 0 ? "今天" : fv.days + "天前") + "去过）" }));
} else if (fv.days !== null && fv.days !== undefined) {
var dTxt = fv.days === 0 ? "今天" : fv.days === 1 ? "昨天" : fv.days + "天前";
meta.appendChild(h("span", { class: "tag" + (fv.cool < 0.99 ? " warn" : ""), text: dTxt + " · 14天内 " + (fv.cnt14 || 0) + " 次" }));
}
var tx = h("div", { class: "pl-tx" },
h("div", { class: "pl-fr-title" }, icon("chev"), fr.name),
meta);
head.appendChild(tx);
var wBox = h("div", { class: "pl-w" });
if (!(fv.base > 0)) {
wBox.appendChild(h("div", { class: "pl-wt", text: "0 · 此角色不抽" }));
} else {
var st = fv.now < fv.base - 0.001 ? "down" : fv.now > fv.base + 0.001 ? "up" : "";
var pct = function (v) { return (fScale ? Math.min(100, v / fScale * 100) : 0) + "%"; };
var track = h("div", { class: "pl-track", title: "外层初始 " + fmtW(fv.base) + " → 现在 " + fmtW(fv.now) });
track.appendChild(h("span", { class: "b", style: "width:" + pct(fv.base) }));
track.appendChild(h("span", { class: "n" + (st === "down" ? " down" : st === "up" ? " cut" : ""), style: "width:" + pct(Math.min(fv.base, fv.now)) }));
if (st === "up") { track.appendChild(h("span", { class: "x", style: "left:" + pct(fv.base) + ";width:" + pct(fv.now - fv.base) })); }
wBox.appendChild(track);
wBox.appendChild(h("div", { class: "pl-wt" }, "外层 " + fmtW(fv.base), st ? [" → ", h("b", { class: st, text: fmtW(fv.now) })] : h("span", { text: " 满血" })));
}
head.appendChild(wBox);
var ch = Number(fv.chance || 0);
head.appendChild(h("div", { class: "pl-c" + (ch >= 0.1 ? "" : ch >= 0.01 ? " mid" : " lo"), text: fv.base > 0 ? fmtChance(ch) : "—" }));
var editF = h("button", { class: "btn quiet sm", type: "button", title: "编辑框架参数" }, icon("edit"));
var delF = h("button", { class: "btn quiet sm danger", type: "button", title: "删除框架" }, icon("trash"));
armed(delF, "确认删除", function () {
delete S.poolEdit["frame:" + fr.id];
poolPost({ action: "delete_frame", frame_id: fr.id }, "已删除框架「" + fr.name + "」");
});
var acts = h("div", { class: "pl-a" }, editF, delF);
acts.addEventListener("click", function (ev) { ev.stopPropagation(); });
editF.addEventListener("click", function () {
if (S.poolEdit["frame:" + fr.id]) { delete S.poolEdit["frame:" + fr.id]; }
else { S.poolEdit["frame:" + fr.id] = frameForm(fr); }
renderPoolList();
});
head.appendChild(acts);
head.addEventListener("click", function (ev) {
if (ev.target.closest && ev.target.closest("button,input,select,a")) { return; }
S.poolOpen[fr.id] = !isOpen;
renderPoolList();
});
card.appendChild(head);
if (fv.notes && fv.notes.length) {
var nbox = h("div", { class: "pl-fr-notes" });
fv.notes.forEach(function (n) {
nbox.appendChild(h("div", { text: "进度 · " + String(n.date || "").slice(5) + " " + (n.who || "") + "：" + (n.text || "") }));
});
card.appendChild(nbox);
}
if (editingFr) {
card.appendChild(h("div", { class: "pl-ed" }, frameEditor(fr)));
}
if (isOpen) {
var body = h("div", { class: "pl-fr-b" });
body.appendChild(h("div", { class: "pl-head" }, h("span", { text: "内部子项（冷却与一次性退休均独立计算）" }),
h("span", { class: "pl-legend" }, h("i", { class: "lg-b" }), "初始", h("i", { class: "lg-n" }), "现在", h("i", { class: "lg-d" }), "压低"),
h("span", { class: "c", title: "两层综合模拟 " + (d.sims || 0) + " 次的抽中机会", text: "综合概率" }), h("span")));
var ivMap = {};
(fv.items || []).forEach(function (iv) { ivMap[iv.id] = iv; });
var iScale = 0;
(fv.items || []).forEach(function (iv) { iScale = Math.max(iScale, iv.base || 0, iv.now || 0); });
var list = h("div", { class: "pl-rows" });
var itemsToShow = (fr.items || []).filter(function (it) {
if (!kw || String(fr.name || "").toLowerCase().indexOf(kw) >= 0) { return true; }
return String(it.text || "").toLowerCase().indexOf(kw) >= 0 || String(it.id || "").toLowerCase().indexOf(kw) >= 0 || S.poolEdit["item:" + fr.id + ":" + it.id];
});
itemsToShow.forEach(function (it) {
itemRowInto(list, fr, it, ivMap[it.id] || { base: 0, now: 0, cool: 1, chance: 0 }, iScale);
});
if (!itemsToShow.length) {
list.appendChild(h("div", { class: "pl-empty", text: "这个框架里还没有子项。" }));
}
body.appendChild(list);
var foot = h("div", { class: "pl-foot" });
var nk = "item:" + fr.id + ":new";
if (S.poolEdit[nk]) {
foot.appendChild(itemEditor(fr, null));
} else {
foot.appendChild(h("button", { class: "addlink", type: "button", onclick: function () {
S.poolEdit[nk] = itemForm(fr, null); renderPoolList();
} }, icon("plus"), "在这个框架里加一条子项"));
}
body.appendChild(foot);
card.appendChild(body);
}
wrap.appendChild(card);
});
box.appendChild(wrap);
if (S.poolFlash) {
var target = S.poolFlash;
S.poolFlash = "";
var hit = Array.prototype.filter.call(box.querySelectorAll(".pl-row"), function (e) {
return e.getAttribute("data-id") === target || e.getAttribute("data-text") === target;
})[0];
if (hit) {
hit.classList.add("wflash");
setTimeout(function () { hit.scrollIntoView({ block: "center", behavior: "smooth" }); }, 30);
}
}
}
function itemRowInto(list, fr, it, iv, scale) {
var key = "item:" + fr.id + ":" + it.id;
var editing = !!S.poolEdit[key];
var off = !(iv.base > 0);
var row = h("div", { class: "pl-row" + (editing ? " on" : "") + ((off || iv.retired) ? " pl-off" : ""), "data-id": it.id, "data-text": it.text });
var meta = h("div", { class: "pl-m" });
var d = S.pools || {};
if (it.mode && it.mode !== "solo") {
meta.appendChild(h("span", { class: "tag acc", text: (d.mode_labels && d.mode_labels[it.mode]) || it.mode }));
}
if (it.time_slot && it.time_slot !== "any") {
meta.appendChild(h("span", { class: "tag", text: (d.time_slot_labels && d.time_slot_labels[it.time_slot]) || it.time_slot }));
}
if (it.once) {
meta.appendChild(h("span", { class: "tag" + (iv.retired ? " warn" : " up"), text: iv.retired ? "一次性·已完结退休" : "一次性剧情" }));
} else {
meta.appendChild(h("span", { class: "tag", text: "冷 " + (it.hard_cool || 0) + "/" + (it.full_cool || 0) + "天" }));
}
if (it.big) { meta.appendChild(h("span", { class: "tag up", text: "大活" })); }
else if (it.short) { meta.appendChild(h("span", { class: "tag", text: "短事" })); }
if (it.wx && d.wx_labels && d.wx_labels[it.wx]) { meta.appendChild(h("span", { class: "tag", text: d.wx_labels[it.wx] })); }
if (it.low_tide) { meta.appendChild(h("span", { class: "tag", text: "退潮" })); }
if (it.min_temp !== null && it.min_temp !== undefined) { meta.appendChild(h("span", { class: "tag", text: "≥" + it.min_temp + "℃" })); }
if (it.min_water !== null && it.min_water !== undefined) { meta.appendChild(h("span", { class: "tag", text: "水温≥" + it.min_water + "℃" })); }
if (it.link && d.link_labels && d.link_labels[it.link]) { meta.appendChild(h("span", { class: "tag", text: d.link_labels[it.link] })); }
if (it.causal && d.causal_labels && d.causal_labels[it.causal]) { meta.appendChild(h("span", { class: "tag acc", text: "因果：" + d.causal_labels[it.causal] })); }
if (!off && iv.blocked) {
meta.appendChild(h("span", { class: "tag warn", text: iv.blocked }));
} else if (!off && iv.boost) {
meta.appendChild(h("span", { class: "tag up", text: iv.boost }));
}
if (!off && !iv.retired && iv.days !== null && iv.days !== undefined) {
var when = iv.days === 0 ? "今天" : iv.days === 1 ? "昨天" : iv.days + "天前";
meta.appendChild(h("span", { class: "tag" + (iv.cool < 0.99 ? " warn" : ""), text: when + "发生 · ×" + fmtW(iv.cool) }));
}
if (it.once) {
var revBtn = h("button", { class: "btn sm", type: "button", style: "height:22px;padding:0 8px;font-size:11px",
text: iv.retired ? "取消已完" : "标为已完",
onclick: function (ev) {
ev.stopPropagation();
poolPost({ action: "toggle_retired", item_id: it.id, retired: !iv.retired }, iv.retired ? "已恢复可抽" : "已标为一次性完结");
}
});
meta.appendChild(revBtn);
}
row.appendChild(h("div", { class: "pl-tx" }, h("div", { class: "pl-t", text: it.text }), meta));
var w = h("div", { class: "pl-w" });
if (off) {
w.appendChild(h("div", { class: "pl-wt", text: "0 · 不给此角色" }));
} else if (iv.retired) {
w.appendChild(h("div", { class: "pl-wt", text: "已退休" }));
} else {
var st = iv.now < iv.base - 0.001 ? "down" : iv.now > iv.base + 0.001 ? "up" : "";
var pct = function (v) { return (scale ? Math.min(100, v / scale * 100) : 0) + "%"; };
var track = h("div", { class: "pl-track", title: "初始 " + fmtW(iv.base) + " → 现在 " + fmtW(iv.now) });
track.appendChild(h("span", { class: "b", style: "width:" + pct(iv.base) }));
track.appendChild(h("span", { class: "n" + (st === "down" ? " down" : st === "up" ? " cut" : ""), style: "width:" + pct(Math.min(iv.base, iv.now)) }));
if (st === "up") { track.appendChild(h("span", { class: "x", style: "left:" + pct(iv.base) + ";width:" + pct(iv.now - iv.base) })); }
w.appendChild(track);
w.appendChild(h("div", { class: "pl-wt" }, fmtW(iv.base), st ? [" → ", h("b", { class: st, text: fmtW(iv.now) })] : h("span", { text: " 满血" })));
}
row.appendChild(w);
var c = Number(iv.chance || 0);
row.appendChild(h("div", { class: "pl-c" + (c >= 0.05 ? "" : c >= 0.01 ? " mid" : " lo"), text: (off || iv.retired) ? "—" : fmtChance(c) }));
var edit = h("button", { class: "btn quiet sm", type: "button", title: "编辑子项" }, icon("edit"));
var del = h("button", { class: "btn quiet sm danger", type: "button", title: "删除子项" }, icon("trash"));
armed(del, "确认删除", function () { delete S.poolEdit[key]; poolPost({ action: "delete_item", frame_id: fr.id, item_id: it.id }, "已删除子项"); });
var acts = h("div", { class: "pl-a" }, edit, del);
acts.addEventListener("click", function (ev) { ev.stopPropagation(); });
edit.addEventListener("click", function () { toggle(); });
row.appendChild(acts);
function toggle() {
if (S.poolEdit[key]) { delete S.poolEdit[key]; } else { S.poolEdit[key] = itemForm(fr, it); }
renderPoolList();
}
row.addEventListener("click", function (ev) {
if (ev.target.closest && ev.target.closest("button,input,select,a")) { return; }
toggle();
});
list.appendChild(row);
if (editing) { list.appendChild(h("div", { class: "pl-ed" }, itemEditor(fr, it))); }
}
function frameEditor(fr) {
var key = fr ? ("frame:" + fr.id) : "frame:new";
var f = S.poolEdit[key];
var d = S.pools || {};
var form = h("div", { class: "wform" });
form.appendChild(h("div", { class: "wform-h" }, h("span", { class: "t", text: fr ? "编辑框架：" + fr.name : "新增活动框架" })));
var cols1 = h("div", { class: "wcols" });
var nameInp = h("input", { class: "inp", type: "text", maxlength: "24", placeholder: "例如：山丘旧灯塔" });
nameInp.value = f.name;
nameInp.addEventListener("input", function () { f.name = nameInp.value; });
cols1.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "框架名" }), nameInp));
var catSel = h("select", { class: "inp" });
(d.categories || []).forEach(function (c) {
catSel.appendChild(h("option", { value: c.id, text: c.label, selected: c.id === f.category }));
});
catSel.addEventListener("change", function () { f.category = catSel.value; });
cols1.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "分类" }), catSel));
var kwInp = h("input", { class: "inp", type: "text", placeholder: "顿号分隔，如：灯塔、山丘灯塔" });
kwInp.value = f.place_keywords;
kwInp.addEventListener("input", function () { f.place_keywords = kwInp.value; });
cols1.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l" }, "地点关键词", h("span", { class: "n", text: "用于自动归拢该地世界线进度" })), kwInp));
form.appendChild(cols1);
var cols2 = h("div", { class: "wcols" });
Object.keys(f.w).forEach(function (nm) {
var inp = h("input", { class: "inp", type: "number", min: "0", max: "5", step: "0.1" });
inp.value = f.w[nm];
inp.addEventListener("input", function () { f.w[nm] = inp.value; });
cols2.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: nm + " 外层权重" }), inp));
});
var hc = h("input", { class: "inp", type: "number", min: "0", max: "90", step: "1" });
hc.value = f.hard_cool;
hc.addEventListener("input", function () { f.hard_cool = hc.value; });
cols2.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "外层硬冷(天)" }), hc));
var fc = h("input", { class: "inp", type: "number", min: "0", max: "120", step: "1" });
fc.value = f.full_cool;
fc.addEventListener("input", function () { f.full_cool = fc.value; });
cols2.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "外层满恢复(天)" }), fc));
form.appendChild(cols2);
var cols3 = h("div", { class: "wcols" });
var shSel = h("select", { class: "inp" });
[["true", "全家共享冷却"], ["false", "按人独立冷却"]].forEach(function (p) {
shSel.appendChild(h("option", { value: p[0], text: p[1], selected: String(!!f.shared) === p[0] }));
});
shSel.addEventListener("change", function () { f.shared = shSel.value === "true"; });
cols3.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "冷却共享" }), shSel));
var tpSel = h("select", { class: "inp" });
[["true", "自动记录进度笔记"], ["false", "不记进度"]].forEach(function (p) {
tpSel.appendChild(h("option", { value: p[0], text: p[1], selected: String(!!f.track_progress) === p[0] }));
});
tpSel.addEventListener("change", function () { f.track_progress = tpSel.value === "true"; });
cols3.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "位置进度追踪" }), tpSel));
var foilSel = h("select", { class: "inp" });
[["false", "常规（不变卦）"], ["true", "可触发临时变卦"]].forEach(function (p) {
foilSel.appendChild(h("option", { value: p[0], text: p[1], selected: String(!!f.foilable) === p[0] }));
});
foilSel.addEventListener("change", function () { f.foilable = foilSel.value === "true"; });
cols3.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "临时变卦" }), foilSel));
var homeSel = h("select", { class: "inp" });
[["海边小镇", "海边小镇"], ["穗织", "穗织"], ["", "通用（不限场景）"]].forEach(function (p) {
homeSel.appendChild(h("option", { value: p[0], text: p[1], selected: String(f.home || "") === p[0] }));
});
homeSel.addEventListener("change", function () { f.home = homeSel.value; });
cols3.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "所属场景" }), homeSel));
form.appendChild(cols3);
var stop = function () { delete S.poolEdit[key]; };
var cancel = h("button", { class: "btn sm", type: "button", text: "取消", onclick: function () { stop(); renderPoolList(); } });
var save = h("button", { class: "btn pri sm", type: "button", text: "保存" });
save.addEventListener("click", function () {
var nm = String(f.name || "").trim();
if (!nm) { toast("框架名不能空", { err: true }); return; }
var kws = String(f.place_keywords || "").split(/[、,，\s]+/).map(function (s) { return s.trim(); }).filter(Boolean);
var payload = {
name: nm,
category: f.category,
home: String(f.home || ""),
w: f.w,
hard_cool: Number(f.hard_cool || 0),
full_cool: Number(f.full_cool || 0),
shared: !!f.shared,
track_progress: !!f.track_progress,
foilable: !!f.foilable,
place_keywords: kws
};
save.disabled = true;
var body = fr ? { action: "update_frame", frame_id: fr.id, frame: payload } : { action: "add_frame", frame: payload };
poolPost(body, fr ? "已保存框架" : "已新增框架", stop).then(function () { save.disabled = false; });
});
form.appendChild(h("div", { class: "wform-f" }, h("span"), cancel, save));
return form;
}
function itemEditor(fr, it) {
var key = "item:" + fr.id + ":" + (it ? it.id : "new");
var f = S.poolEdit[key];
var d = S.pools || {};
var form = h("div", { class: "wform" });
if (!it) {
form.appendChild(h("div", { class: "wform-h" }, h("span", { class: "t", text: "新增子项" }), h("span", { class: "m", text: "归属框架「" + fr.name + "」" })));
}
var text = h("input", { class: "inp", type: "text", maxlength: "120", placeholder: "写一件独立具体的小事、探索节点或课程…" });
text.value = f.text;
text.addEventListener("input", function () { f.text = text.value; });
form.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "子项内容" }), text));
var cols = h("div", { class: "wcols" });
Object.keys(f.w).forEach(function (nm) {
var inp = h("input", { class: "inp", type: "number", min: "0", max: "5", step: "0.1" });
inp.value = f.w[nm];
inp.addEventListener("input", function () { f.w[nm] = inp.value; });
cols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l" }, nm + " 权重", h("span", { class: "n", text: "0 表示不给此角色" })), inp));
});
var modeSel = h("select", { class: "inp" });
var modeMap = d.mode_labels || { solo: "单人", together: "双人", either: "单双皆可" };
Object.keys(modeMap).forEach(function (k) { modeSel.appendChild(h("option", { value: k, text: modeMap[k], selected: k === f.mode })); });
modeSel.addEventListener("change", function () { f.mode = modeSel.value; });
cols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "参与模式" }), modeSel));
var tsSel = h("select", { class: "inp" });
var tsMap = d.time_slot_labels || { any: "全天", day: "白天", night: "夜间", late: "深夜" };
Object.keys(tsMap).forEach(function (k) { tsSel.appendChild(h("option", { value: k, text: tsMap[k], selected: k === f.time_slot })); });
tsSel.addEventListener("change", function () { f.time_slot = tsSel.value; });
cols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "时段限制" }), tsSel));
form.appendChild(cols);
var coolCols = h("div", { class: "wcols" });
var hc = h("input", { class: "inp", type: "number", min: "0", max: "999", step: "1" });
hc.value = f.hard_cool;
hc.addEventListener("input", function () { f.hard_cool = hc.value; });
coolCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "内层硬冷(天)" }), hc));
var fc = h("input", { class: "inp", type: "number", min: "0", max: "999", step: "1" });
fc.value = f.full_cool;
fc.addEventListener("input", function () { f.full_cool = fc.value; });
coolCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "内层满恢复(天)" }), fc));
var onceSel = h("select", { class: "inp" });
[["false", "可循环（按冷却）"], ["true", "一次性（做完自动退休）"]].forEach(function (p) {
onceSel.appendChild(h("option", { value: p[0], text: p[1], selected: String(!!f.once) === p[0] }));
});
onceSel.addEventListener("change", function () { f.once = onceSel.value === "true"; });
coolCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "重复性" }), onceSel));
var sizeSel = h("select", { class: "inp" });
[["normal", "正常事（15~60m）"], ["short", "短事（5~15m）"], ["big", "大活（半天~整天）"]].forEach(function (p) {
sizeSel.appendChild(h("option", { value: p[0], text: p[1], selected: f.size === p[0] }));
});
sizeSel.addEventListener("change", function () { f.size = sizeSel.value; });
coolCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "时长档位" }), sizeSel));
form.appendChild(coolCols);
var condCols = h("div", { class: "wcols" });
var wxSel = h("select", { class: "inp" });
var wxMap = d.wx_labels || { "": "不限天气" };
Object.keys(wxMap).forEach(function (k) { wxSel.appendChild(h("option", { value: k, text: wxMap[k], selected: k === (f.wx || "") })); });
wxSel.addEventListener("change", function () { f.wx = wxSel.value; });
condCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "天气条件" }), wxSel));
var linkSel = h("select", { class: "inp" });
var linkMap = d.link_labels || { "": "无特殊联动" };
Object.keys(linkMap).forEach(function (k) { linkSel.appendChild(h("option", { value: k, text: linkMap[k], selected: k === (f.link || "") })); });
linkSel.addEventListener("change", function () { f.link = linkSel.value; });
condCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "库存/事件联动" }), linkSel));
var cauSel = h("select", { class: "inp" });
var cauMap = d.causal_labels || { "": "无因果门禁" };
Object.keys(cauMap).forEach(function (k) { cauSel.appendChild(h("option", { value: k, text: cauMap[k], selected: k === (f.causal || "") })); });
cauSel.addEventListener("change", function () { f.causal = cauSel.value; });
condCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "因果维护门禁" }), cauSel));
var outSel = h("select", { class: "inp" });
[["false", "舱内/室内"], ["true", "外出/甲板露天"]].forEach(function (p) {
outSel.appendChild(h("option", { value: p[0], text: p[1], selected: String(!!f.outdoor) === p[0] }));
});
outSel.addEventListener("change", function () { f.outdoor = outSel.value === "true"; });
condCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "场所" }), outSel));
var mtInp = h("input", { class: "inp", type: "number", min: "-30", max: "45", step: "0.5", placeholder: "可空，如 5" });
mtInp.value = f.min_temp;
mtInp.addEventListener("input", function () { f.min_temp = mtInp.value; });
condCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "最低气温℃" }), mtInp));
form.appendChild(condCols);
var extraCols = h("div", { class: "wcols" });
var mwInp = h("input", { class: "inp", type: "number", min: "-5", max: "40", step: "0.5", placeholder: "可空，如 12" });
mwInp.value = f.min_water;
mwInp.addEventListener("input", function () { f.min_water = mwInp.value; });
extraCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "最低水温℃" }), mwInp));
var ltSel = h("select", { class: "inp" });
[["false", "不限潮汐"], ["true", "需退潮"]].forEach(function (p) {
ltSel.appendChild(h("option", { value: p[0], text: p[1], selected: String(!!f.low_tide) === p[0] }));
});
ltSel.addEventListener("change", function () { f.low_tide = ltSel.value === "true"; });
extraCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "潮汐条件" }), ltSel));
var pfSel = h("select", { class: "inp" });
[["0", "0 · 常规正经"], ["1", "1 · 轻松玩乐"], ["2", "2 · 热闹胡闹"]].forEach(function (p) {
pfSel.appendChild(h("option", { value: p[0], text: p[1], selected: String(f.playful || "0") === p[0] }));
});
pfSel.addEventListener("change", function () { f.playful = pfSel.value; });
extraCols.appendChild(h("div", { class: "wfld" }, h("div", { class: "wfld-l", text: "玩乐程度" }), pfSel));
form.appendChild(extraCols);
var stop = function () { delete S.poolEdit[key]; };
var cancel = h("button", { class: "btn sm", type: "button", text: "取消", onclick: function () { stop(); renderPoolList(); } });
var save = h("button", { class: "btn pri sm", type: "button", text: "保存" });
save.addEventListener("click", function () {
var t = String(f.text || "").trim();
if (!t) { toast("子项内容不能空", { err: true }); return; }
var mtRaw = String(f.min_temp || "").trim();
var mtVal = mtRaw === "" ? null : Number(mtRaw);
if (mtVal !== null && (!isFinite(mtVal) || mtVal < -30 || mtVal > 45)) {
toast("最低气温要在 -30 到 45 之间，或留空", { err: true });
return;
}
var mwRaw = String(f.min_water || "").trim();
var mwVal = mwRaw === "" ? null : Number(mwRaw);
if (mwVal !== null && (!isFinite(mwVal) || mwVal < -5 || mwVal > 40)) {
toast("最低水温要在 -5 到 40 之间，或留空", { err: true });
return;
}
var item = {
text: t,
w: f.w,
mode: f.mode,
time_slot: f.time_slot,
hard_cool: Number(f.hard_cool || 0),
full_cool: Number(f.full_cool || 0),
once: !!f.once,
wx: String(f.wx || ""),
link: String(f.link || ""),
causal: String(f.causal || ""),
min_temp: mtVal,
min_water: mwVal,
low_tide: !!f.low_tide,
playful: Number(f.playful || 0),
outdoor: !!f.outdoor,
short: f.size === "short",
big: f.size === "big"
};
save.disabled = true;
var body = it
? { action: "update_item", frame_id: fr.id, item_id: it.id, item: item }
: { action: "add_item", frame_id: fr.id, item: item };
poolPost(body, it ? "已保存子项" : "已添加子项", stop).then(function () { save.disabled = false; });
});
form.appendChild(h("div", { class: "wform-f" }, h("span"), cancel, save));
return form;
}
$("poolRefresh").addEventListener("click", function () { loadPools().then(function () { if (!S.poolsErr) { toast("已刷新"); } }); });
function loadSettings(silent) { return loadAuxPage("ctx/settings", "settings", "set", renderSettings, silent); }
function setKey(f) { return f.section + "." + f.key; }
function setHas(k) { return !!S.setDraft && Object.prototype.hasOwnProperty.call(S.setDraft, k); }
function setValue(f) { var k = setKey(f); return setHas(k) ? S.setDraft[k] : f.value; }
function setSame(a, b) { return JSON.stringify(a) === JSON.stringify(b); }
function setChanges() {
var out = [];
((S.settings || {}).fields || []).forEach(function (f) {
var k = setKey(f);
if (setHas(k) && !setSame(S.setDraft[k], f.value)) { out.push({ section: f.section, key: f.key, value: S.setDraft[k] }); }
});
return out;
}
function setDirty() { return setChanges().length > 0; }
function setPut(f, v) {
S.setDraft = S.setDraft || {};
S.setDraft[setKey(f)] = v;
setBar();
}
function setBar() {
var n = setChanges().length;
$("setSave").disabled = !n;
$("setUndo").disabled = !n;
$("setSub").textContent = n ? "有 " + n + " 项未保存" : "保存后从下一次请求起生效";
}
function renderSettings() {
var box = clear($("setBody"));
var jump = clear($("setJump"));
var d = S.settings;
if (!d) {
if (S.settingsErr) {
box.appendChild(errState("读取失败", S.settingsErr, function () { loadSettings(); }));
} else {
box.appendChild(skeleton("st", ["height:160px;margin-bottom:16px", "height:320px"]));
}
return;
}
var wrap = h("div", { class: "st" });
(d.groups || []).forEach(function (g) {
var fields = (d.fields || []).filter(function (f) { return f.group === g.key; });
if (!fields.length) { return; }
var card = h("div", { class: "pc" });
fields.forEach(function (f) { card.appendChild(setField(d, f)); });
var sec = h("div", { class: "lsec" }, lsecHead(g.title, g.hint || ""), card);
wrap.appendChild(sec);
jump.appendChild(h("button", { class: "chip-t", type: "button", text: g.title,
onclick: function () { sec.scrollIntoView({ behavior: "smooth", block: "start" }); } }));
});
box.appendChild(wrap);
var fitAll = function () { Array.prototype.forEach.call(wrap.querySelectorAll("textarea.st-in"), setFit); };
wrap.addEventListener("input", function (ev) { if (ev.target.tagName === "TEXTAREA") { setFit(ev.target); } });
wrap.addEventListener("focusin", function (ev) { if (ev.target.tagName === "TEXTAREA") { setFit(ev.target); } });
fitAll();
setBar();
}
function setFit(ta) {
if (!ta.scrollHeight) { return; }
ta.style.height = "auto";
ta.style.height = (ta.scrollHeight + 2) + "px";
}
function setField(d, f) {
var v = setValue(f);
var short = f.type === "int" || f.type === "float" || f.type === "bool" || f.type === "choice" || f.type === "list";
var top = h("div", { class: "st-top" }, h("span", { class: "st-l", text: f.label }));
if (f.type === "int" || f.type === "float") { top.appendChild(h("span", { class: "st-d", text: "默认 " + f["default"] })); }
if (short && !setSame(v, f["default"])) {
top.appendChild(h("button", { class: "st-reset", type: "button", text: "恢复默认", onclick: function () {
setPut(f, JSON.parse(JSON.stringify(f["default"])));
renderSettings();
} }));
}
var inline = f.type === "int" || f.type === "float" || f.type === "bool" || (f.type === "choice" && (f.options || []).length <= 3);
return h("div", { class: "st-f" + (inline ? " st-row" : "") }, top, f.hint ? h("div", { class: "st-h", text: f.hint }) : null, setControl(d, f, v));
}
function setControl(d, f, v) {
if (f.type === "bool") {
return edChips([{ key: true, label: "开" }, { key: false, label: "关" }], !!v, function (x) { setPut(f, x); });
}
if (f.type === "choice") {
return edChips((f.options || []).map(function (o) { return { key: o, label: o }; }), v, function (x) { setPut(f, x); });
}
if (f.type === "int" || f.type === "float") {
var num = h("input", { class: "st-in st-num", type: "number", step: f.type === "int" ? "1" : "0.1", min: f.min, max: f.max });
num.value = v === null || v === undefined ? "" : String(v);
num.addEventListener("input", function () {
var t = num.value.trim();
setPut(f, t === "" ? null : (f.type === "int" ? parseInt(t, 10) : parseFloat(t)));
});
return num;
}
if (f.type === "text" || f.type === "list") {
var ta = h("textarea", { class: "st-in", rows: f.type === "text" ? 8 : 3 });
ta.value = f.type === "list" ? (v || []).join("\n") : String(v || "");
ta.addEventListener("input", function () {
setPut(f, f.type === "list" ? ta.value.split("\n").map(function (x) { return x.trim(); }).filter(Boolean) : ta.value);
});
return ta;
}
if (f.type === "lines") { return setLines(d, f, v || []); }
return h("span", { class: "muted", text: "（不支持的类型）" });
}
function setLines(d, f, rows) {
var bots = (d.bots || []).map(function (b) { return { key: b.key, label: b.label }; });
var known = {}, groups = {}, extra = [];
bots.forEach(function (b) { known[b.key] = true; });
rows.forEach(function (r) {
var s = String(r), i = s.indexOf("=");
var k = i > 0 ? s.slice(0, i).trim() : "";
if (!groups[k]) { groups[k] = []; if (!known[k]) { extra.push({ key: k, label: k || "未注明角色" }); } }
groups[k].push(i > 0 ? s.slice(i + 1).trim() : s.trim());
});
var all = bots.concat(extra);
var areas = {};
var sync = function () {
var out = [];
all.forEach(function (b) {
String(areas[b.key].value || "").split("\n").forEach(function (x) { x = x.trim(); if (x) { out.push(b.key + "=" + x); } });
});
setPut(f, out);
};
var wrap = h("div");
all.forEach(function (b) {
var ta = h("textarea", { class: "st-in", rows: Math.max(2, (groups[b.key] || []).length) });
ta.value = (groups[b.key] || []).join("\n");
ta.addEventListener("input", sync);
areas[b.key] = ta;
wrap.appendChild(h("div", { class: "st-bot", text: b.label }));
wrap.appendChild(ta);
});
return wrap;
}
function saveSettings() {
var changes = setChanges();
if (!changes.length) { return; }
$("setSave").disabled = true;
post("ctx/settings/edit", { changes: changes }).then(function (d) {
S.settings = d;
S.setDraft = {};
renderSettings();
toast("已保存 " + changes.length + " 项，下一次请求起生效");
}).catch(function (e) {
setBar();
toast("没保存：" + errMsg(e), { err: true });
});
}
$("setRefresh").addEventListener("click", function () {
guardDirty().then(function (ok) {
if (!ok) { return; }
S.setDraft = {};
loadSettings().then(function () { if (!S.settingsErr) { toast("已刷新"); } });
});
});
$("setUndo").addEventListener("click", function () { S.setDraft = {}; renderSettings(); });
$("setSave").addEventListener("click", saveSettings);
function loadLedger(silent) { return loadAuxPage("ctx/ledger", "ledger", "ledger", renderLedger, silent); }
function ledgerPost(body, okMsg, done) { return resourcePost("ctx/ledger/edit", loadLedger, body, okMsg, done); }
function labelOfBot(id) {
var bots = (S.ledger && S.ledger.bots) || [];
for (var i = 0; i < bots.length; i++) { if (bots[i].id === id) { return bots[i].label; } }
return (S.labels && S.labels[id]) || id;
}
function dayWord(date) {
var today = S.ledger ? S.ledger.today : "";
if (!date || !today) { return date || ""; }
var diff = Math.round((new Date(date + "T00:00:00") - new Date(today + "T00:00:00")) / 86400000);
if (diff === 0) { return "今天"; }
if (diff === 1) { return "明天"; }
if (diff === 2) { return "后天"; }
if (diff === -1) { return "昨天"; }
return +date.slice(5, 7) + "月" + +date.slice(8, 10) + "日";
}
function lsecHead(title, sub, right) {
return h("div", { class: "lsec-h" },
h("div", { class: "lsec-ht" }, h("span", { class: "lsec-t", text: title }), h("span", { class: "lsec-s", text: sub })),
right ? h("div", { class: "lsec-ha" }, right) : null);
}
function renderLedger() {
var box = clear($("ledgerBody"));
var d = S.ledger;
if (!d) {
if (S.ledgerErr) {
box.appendChild(errState("读取失败", S.ledgerErr, function () { loadLedger(); }));
} else {
box.appendChild(skeleton("people", ["height:180px", "height:180px"]));
}
return;
}
$("ledgerSub").textContent = "后来学会的事 · 答应过的事 · 服务器日期 " + (d.today || "").slice(5);
var sec = h("div", { class: "lsec" }, lsecHead("能力清单", "人设是她最初的样子，这里记后来学会的；聊天、主动对话和补写都会用到"));
if (!d.abilities_enabled) {
sec.appendChild(h("div", { class: "notice" }, h("span", { class: "dot" }), "能力清单是关闭的：这里的内容现在不会注入。在插件配置里打开「能力清单」后生效。"));
}
var people = h("div", { class: "people" });
(d.bots || []).forEach(function (b) { people.appendChild(abilityCard(b)); });
if (!(d.bots || []).length) { people.appendChild(h("div", { class: "muted", text: "没有启用动态生活的角色。" })); }
sec.appendChild(people);
box.appendChild(sec);
box.appendChild(trainingSection(d));
box.appendChild(promiseSection(d));
if ((d.events || []).length) { box.appendChild(eventSection(d)); }
}
function abilityCard(b) {
var items = b.abilities || [];
var card = h("div", { class: "pc" });
card.appendChild(h("div", { class: "pc-h" }, avatar(b.label, hueOf(b.id), "lg"),
h("div", { style: "flex:1;min-width:0" }, h("div", { class: "pc-n", text: b.label }),
h("div", { class: "pc-s", text: items.length ? items.length + " 项" : "还没有记录" }))));
if (items.length) {
var rows = h("div", { class: "lrows" });
items.forEach(function (it) { rows.appendChild(abilityRow(b, it)); });
card.appendChild(rows);
}
var inp = h("input", { class: "inp", type: "text", maxlength: "120", placeholder: "新增一条，例如：能凝实手指，拿起小物件" });
var add = h("button", { class: "btn sm", type: "button" }, icon("plus"), "添加");
var go = function () {
var t = inp.value.trim();
if (!t) { inp.focus(); return; }
add.disabled = true;
ledgerPost({ kind: "ability", action: "add", bot: b.id, text: t }, "已添加").then(function () { add.disabled = false; });
};
add.addEventListener("click", go);
inp.addEventListener("keydown", function (ev) { if (ev.key === "Enter" && !ev.isComposing) { ev.preventDefault(); go(); } });
card.appendChild(h("div", { class: "ladd" }, inp, add));
return card;
}
function abilityRow(b, it) {
var key = b.id + ":" + it.id;
var row = h("div", { class: "lrow" });
if (S.ledEdit[key] !== undefined) {
var inp = h("input", { class: "inp", type: "text", maxlength: "120", style: "width:100%" });
inp.value = S.ledEdit[key];
inp.addEventListener("input", function () { S.ledEdit[key] = inp.value; });
var cancel = h("button", { class: "btn sm", type: "button", text: "取消" });
var save = h("button", { class: "btn pri sm", type: "button", text: "保存" });
var stop = function () { delete S.ledEdit[key]; };
cancel.addEventListener("click", function () { stop(); renderLedger(); });
var go = function () {
var t = String(S.ledEdit[key] || "").trim();
if (!t) { toast("内容不能空；想删掉请点删除", { err: true }); return; }
if (t === it.text) { stop(); renderLedger(); return; }
ledgerPost({ kind: "ability", action: "update", bot: b.id, id: it.id, text: t }, "已保存", stop);
};
save.addEventListener("click", go);
inp.addEventListener("keydown", function (ev) {
if (ev.key === "Enter" && !ev.isComposing) { ev.preventDefault(); go(); }
if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); stop(); renderLedger(); }
});
row.appendChild(h("div", { class: "lt" }, inp));
row.appendChild(h("div", { class: "la" }, cancel, save));
setTimeout(function () { inp.focus(); }, 0);
return row;
}
var edit = h("button", { class: "btn quiet sm", type: "button", title: "编辑" }, icon("edit"));
edit.addEventListener("click", function () { S.ledEdit[key] = it.text || ""; renderLedger(); });
var del = h("button", { class: "btn quiet sm danger", type: "button", title: "删除" }, icon("trash"));
armed(del, "确认删除", function () { ledgerPost({ kind: "ability", action: "delete", bot: b.id, id: it.id }, "已删除"); });
row.appendChild(h("div", { class: "lt" }, h("div", { text: it.text }),
h("div", { class: "lm" }, it.since ? h("span", { text: it.since + " 起" }) : null,
h("span", { text: "#" + it.id }),
h("span", { class: "tag", text: it.source === "tool" ? "她自己记的" : it.source === "training" ? "练成自动记的" : "网页添加" }))));
row.appendChild(h("div", { class: "la" }, edit, del));
return row;
}
var TR_FIELDS = [
["what", "练什么", "例如：收放自如", 60],
["standard", "练成的标准", "例如：收放像吃饭睡觉一样不用想", 120],
["arrangement", "怎么练", "主人的安排，例如：关在藏经阁里练，练成才许出来（可空）", 120],
["need_hours", "一共要练（小时）", "例如：24", 8],
["base_hours", "已经练了（小时）", "开始记之前练的，或手动补的；可空", 8],
["ability_after", "练成后能力清单写成", "一句完整的话；留空就写「已练成 + 练什么」", 120],
["replaces", "练成后替换能力清单", "旧条目编号，例如 7,8；可空", 40]
];
function trainingSection(d) {
var sec = h("div", { class: "lsec" }, lsecHead("在练的事", "要练一阵子的本事：练了多久按世界线里练它的时段算，够数就算练成，自动写进能力清单"));
if (!d.training_enabled) {
sec.appendChild(h("div", { class: "notice" }, h("span", { class: "dot" }), "跟着能力清单走：能力清单关着，这里不会注入，也不会自动练成。"));
}
var all = d.trainings || [];
var card = h("div", { class: "pc" });
if (all.length) {
var rows = h("div", { class: "lrows" });
all.forEach(function (x) { rows.appendChild(S.trEdit[x.id] ? trainingForm(d, x) : trainingRow(x)); });
card.appendChild(rows);
} else if (!S.trEdit["new"]) {
card.appendChild(h("div", { class: "muted", style: "font-size:13px", text: "还没有。主人让她练什么时，她会自己记一条；也可以在这里加。" }));
}
if (S.trEdit["new"]) {
card.appendChild(h("div", { class: "sub-sec" }, trainingForm(d, null)));
} else {
card.appendChild(h("div", { class: "sub-sec" }, h("button", { class: "addlink", type: "button",
onclick: function () { S.trEdit["new"] = { bot: ((d.bots || [])[0] || {}).id || "" }; renderLedger(); } }, icon("plus"), "新加一件")));
}
sec.appendChild(card);
return sec;
}
function trainingRow(x) {
var p = x.progress || {};
var open = x.status === "open";
var st = x.status === "done" ? "已练成" : x.status === "cancelled" ? "不练了" : "在练";
var row = h("div", { class: "lrow" + (open ? "" : " off") });
var bar = h("span", { class: "bar6" }, h("i", { style: "width:" + Math.min(100, p.percent || 0) + "%" }));
var when = "";
if (x.status === "done") { when = "练成于 " + (x.completed_at || "").slice(5); }
else if (open && p.eta) { when = "照今天的安排 " + p.eta.slice(11) + " 前后练够"; }
else if (open && +p.today_left_hours > 0) { when = "今天还排着 " + p.today_left_hours + " 小时"; }
else if (open) { when = "今天世界线里没排练这件事"; }
row.appendChild(h("div", { class: "lt" },
h("div", null, h("span", { class: "what", text: x.what })),
x.standard ? h("div", { class: "lsub", text: "标准：" + x.standard }) : null,
x.arrangement ? h("div", { class: "lsub", text: "怎么练：" + x.arrangement }) : null,
h("div", { class: "lm" },
h("span", { text: "#" + x.id }),
h("span", { text: x.label || labelOfBot(x.bot) }),
open ? bar : null,
h("span", { text: "已练 " + (p.done_hours || "0") + " / " + (p.need_hours || x.need_hours) + " 小时" }),
when ? h("span", { text: when }) : null,
h("span", { class: "tag" + (open ? " acc" : ""), text: st }),
h("span", { class: "tag", text: x.source === "tool" ? "她自己记的" : "网页添加" })),
(x.ability_after || (x.replaces || []).length) ? h("div", { class: "lm" },
x.ability_after ? h("span", { text: "练成后记成：" + x.ability_after }) : null,
(x.replaces || []).length ? h("span", { text: "替换能力 #" + x.replaces.join("、#") }) : null,
x.ability_id ? h("span", { text: "已写进能力 #" + x.ability_id }) : null) : null));
var acts = h("div", { class: "la" });
var post = function (action, msg) { return ledgerPost({ kind: "training", action: action, id: x.id }, msg); };
if (open) {
var edit = h("button", { class: "btn quiet sm", type: "button", title: "编辑" }, icon("edit"));
edit.addEventListener("click", function () {
var f = {};
TR_FIELDS.forEach(function (t) { f[t[0]] = t[0] === "replaces" ? (x.replaces || []).join(",") : (x[t[0]] === undefined ? "" : String(x[t[0]])); });
S.trEdit[x.id] = f; renderLedger();
});
var done = h("button", { class: "btn quiet sm", type: "button", title: "现在就算练成，写进能力清单" }, icon("check"), "练成");
armed(done, "确认练成", function () { post("done", "已标为练成"); });
var cancel = h("button", { class: "btn quiet sm", type: "button", title: "不练了" }, "取消");
armed(cancel, "确认取消", function () { post("cancel", "已取消"); });
acts.appendChild(edit); acts.appendChild(done); acts.appendChild(cancel);
} else {
var re = h("button", { class: "btn quiet sm", type: "button", title: "改回在练（能力清单里已写的那条不会撤）" }, icon("undo"), "恢复");
re.addEventListener("click", function () { post("reopen", "已改回在练"); });
acts.appendChild(re);
}
var del = h("button", { class: "btn quiet sm danger", type: "button", title: "删除" }, icon("trash"));
armed(del, "确认删除", function () { post("delete", "已删除"); });
acts.appendChild(del);
row.appendChild(acts);
return row;
}
function trainingForm(d, x) {
var key = x ? x.id : "new";
var f = S.trEdit[key];
var box = h("div", { class: "wform tform" },
h("div", { class: "wform-h" }, h("span", { class: "t", text: x ? "正在改" : "新加一件在练的事" }),
x ? h("span", { class: "w", text: x.what || "" }) : null,
x ? h("span", { class: "m", text: "#" + x.id + " · " + (x.label || labelOfBot(x.bot)) }) : null));
if (!x) {
var sel = h("select", { class: "inp" });
(d.bots || []).forEach(function (b) { sel.appendChild(h("option", { value: b.id, text: b.label, selected: b.id === f.bot })); });
sel.addEventListener("change", function () { f.bot = sel.value; });
box.appendChild(h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "谁在练" }), sel));
}
TR_FIELDS.forEach(function (t) {
var inp = h("input", { class: "inp", type: "text", maxlength: String(t[3]), placeholder: t[2] });
inp.value = f[t[0]] === undefined ? "" : f[t[0]];
inp.addEventListener("input", function () { f[t[0]] = inp.value; });
var wide = t[0] === "standard" || t[0] === "arrangement" || (t[0] === "what" && !!x);
box.appendChild(h("label", { class: "wfld" + (wide ? " wide" : "") }, h("span", { class: "wfld-l", text: t[1] }), inp));
});
var stop = function () { delete S.trEdit[key]; };
var cancel = h("button", { class: "btn sm", type: "button", text: "取消" });
cancel.addEventListener("click", function () { stop(); renderLedger(); });
var save = h("button", { class: "btn pri sm", type: "button", text: x ? "保存" : "添加" });
save.addEventListener("click", function () {
if (!String(f.what || "").trim()) { toast("练什么不能空", { err: true }); return; }
if (!String(f.need_hours || "").trim()) { toast("一共要练多少小时没填", { err: true }); return; }
var body = { kind: "training", action: x ? "update" : "add", id: x ? x.id : "", bot: f.bot };
TR_FIELDS.forEach(function (t) { body[t[0]] = String(f[t[0]] === undefined ? "" : f[t[0]]).trim(); });
save.disabled = true;
ledgerPost(body, x ? "已保存" : "已添加", stop).then(function () { save.disabled = false; });
});
box.appendChild(h("div", { class: "wform-f" }, cancel, save));
return box;
}
function promiseSection(d) {
var sec = h("div", { class: "lsec" }, lsecHead("约定", "答应过的事：今天的会改写那段世界线并到点提起，以后的到那天必须排进去"));
if (!d.promise_enabled) {
sec.appendChild(h("div", { class: "notice" }, h("span", { class: "dot" }), "约定功能是关闭的：她记不了新约定，已有的也不会注入。"));
}
var all = d.promises || [];
var isOpen = function (x) { return x.status === "open" && x.date >= d.today; };
var open = all.filter(isOpen);
var rest = all.filter(function (x) { return !isOpen(x); }).reverse();
var card = h("div", { class: "pc" });
card.appendChild(h("div", null, h("div", { class: "slot-l", text: "还没做完" }),
open.length ? (function () {
var rows = h("div", { class: "lrows" });
open.forEach(function (x) { rows.appendChild(promiseRow(x, true)); });
return rows;
})() : h("div", { class: "muted", style: "font-size:13px", text: "没有还没做完的约定。她答应你什么事时会自己记下来。" })));
if (rest.length) {
var sub = h("div", { class: "sub-sec" });
sub.appendChild(h("button", { class: "addlink fold" + (S.ledShowPast ? " open" : ""), type: "button", onclick: function () { S.ledShowPast = !S.ledShowPast; renderLedger(); } },
icon("chev"), S.ledShowPast ? "收起已结束的" : "已结束的 " + rest.length + " 条"));
if (S.ledShowPast) {
var rows2 = h("div", { class: "lrows", style: "margin-top:8px" });
rest.slice(0, 40).forEach(function (x) { rows2.appendChild(promiseRow(x, false)); });
sub.appendChild(rows2);
}
card.appendChild(sub);
}
sec.appendChild(card);
return sec;
}
function promiseRow(x, isOpen) {
var who = (x.bots || []).map(labelOfBot).join("、");
var st = x.status === "done" ? "已完成" : x.status === "cancelled" ? "已取消" : "过期没关";
var row = h("div", { class: "lrow" + (isOpen ? "" : " off") });
row.appendChild(h("div", { class: "lt" },
h("div", { class: "prow-h" }, h("span", { class: "when-b", text: dayWord(x.date) + (x.time ? " " + x.time : "") }), h("span", { class: "what", text: x.what })),
h("div", { class: "lm prow-m" },
h("span", { text: "#" + x.id }),
x["with"] ? h("span", { text: "和" + x["with"] }) : null,
who ? h("span", { text: "记在：" + who }) : null,
isOpen ? null : h("span", { class: "tag", text: st }),
x.note ? h("span", { text: "备注：" + x.note }) : null)));
var acts = h("div", { class: "la" });
if (isOpen) {
var done = h("button", { class: "btn quiet sm", type: "button", title: "标为完成" }, icon("check"), "完成");
done.addEventListener("click", function () { ledgerPost({ kind: "promise", action: "done", id: x.id }, "已标为完成"); });
var cancel = h("button", { class: "btn quiet sm", type: "button", title: "取消这条约定" }, "取消");
armed(cancel, "确认取消", function () { ledgerPost({ kind: "promise", action: "cancel", id: x.id }, "已取消"); });
acts.appendChild(done);
acts.appendChild(cancel);
} else if (x.status !== "open" && x.date >= d0()) {
var re = h("button", { class: "btn quiet sm", type: "button", title: "改回还没做完" }, icon("undo"), "恢复");
re.addEventListener("click", function () { ledgerPost({ kind: "promise", action: "reopen", id: x.id }, "已恢复"); });
acts.appendChild(re);
}
var del = h("button", { class: "btn quiet sm danger", type: "button", title: "删除" }, icon("trash"));
armed(del, "确认删除", function () { ledgerPost({ kind: "promise", action: "delete", id: x.id }, "已删除"); });
acts.appendChild(del);
row.appendChild(acts);
return row;
}
function d0() { return S.ledger ? S.ledger.today : ""; }
function eventSection(d) {
var list = (d.events || []).slice().sort(function (a, b) { return (b.start || "").localeCompare(a.start || ""); });
var sec = h("div", { class: "lsec" }, lsecHead("事件", "世界线里持续好几天的事；过了结束日只能当回忆，不会再被反复安排"));
var card = h("div", { class: "pc" });
if (!list.length) {
card.appendChild(h("div", { class: "muted", style: "font-size:13px", text: "还没有。记录或补写时出现持续多天的事（祭典、考试周之类）会记在这里。" }));
} else {
var rows = h("div", { class: "lrows" });
list.forEach(function (x) {
var state = x.end < d.today ? "已结束" : x.start > d.today ? "还没开始" : "进行中";
rows.appendChild(h("div", { class: "lrow" + (state === "已结束" ? " off" : "") },
h("div", { class: "lt" }, h("div", null, h("span", { class: "what", text: x.name })),
h("div", { class: "lm" }, h("span", { text: (x.start || "").slice(5) + " ~ " + (x.end || "").slice(5) }),
h("span", { class: "tag" + (state === "进行中" ? " acc" : ""), text: state })))));
});
card.appendChild(rows);
}
sec.appendChild(card);
return sec;
}
$("ledgerRefresh").addEventListener("click", function () { loadLedger().then(function () { if (!S.ledgerErr) { toast("已刷新"); } }); });
var heatSeq = 0;
function loadHeat(silent, force) {
if (S.heatLoading && !force) { return Promise.resolve(); }
var seq = ++heatSeq;
S.heatLoading = true;
return api("ctx/heat").then(function (d) {
if (seq !== heatSeq) { return; }
S.heatLoading = false;
var sig = dataSig(d);
var changed = (sig !== S.vSig.heat);
S.heat = d;
S.heatErr = "";
S.vAt.heat = Date.now();
S.vSig.heat = sig;
delete S.vDirty.heat;
if (changed) { renderSide(); }
if (S.view === "heat" && (changed || !S.vDom.heat || S.vRenderedSig.heat !== sig)) {
renderHeat();
S.vDom.heat = true;
S.vRenderedSig.heat = sig;
}
}).catch(function (e) {
if (seq !== heatSeq) { return; }
S.heatLoading = false;
S.heatErr = errMsg(e);
renderSide();
if (S.view === "heat") { renderHeat(); }
if (!silent && S.view === "heat") { toast("读取失败：" + S.heatErr, { err: true }); }
});
}
function runHeatAction(body) {
if (S.heatBusy) { return Promise.resolve(); }
S.heatBusy = true;
S.heatPop = "";
heatSeq++;
renderHeat();
return post("ctx/heat/action", body).then(function (res) {
S.heatBusy = false;
if (body && body.stove === "wood") { S.heatWoodAmt = null; }
if (body && body.stove === "charcoal") { S.heatCharAmt = null; }
toast((res && res.message) || "操作成功");
loadSide();
if (S.things) { loadThings(true); }
if (res && res.snapshot) {
heatSeq++;
S.heatLoading = false;
S.heat = res.snapshot;
S.heatErr = "";
S.vAt.heat = Date.now();
S.vSig.heat = dataSig(res.snapshot);
delete S.vDirty.heat;
renderSide();
if (S.view === "heat") { renderHeat(); S.vDom.heat = true; S.vRenderedSig.heat = S.vSig.heat; }
return res.snapshot;
}
return loadHeat(true, true);
}).catch(function (e) {
S.heatBusy = false;
renderHeat();
toast(errMsg(e), { err: true });
});
}
function escSvg(s) {
return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function fmtTemp(t) {
var v = Number(t);
if (isNaN(v)) { return "--"; }
return (Math.round(v * 10) / 10).toFixed(1) + "°";
}
function heatFmtDur(mins) {
var m = Math.max(1, Math.round(Number(mins) || 0));
if (m < 60) { return m + "分钟"; }
var hr = Math.floor(m / 60), rm = m % 60;
return rm ? (hr + "小时" + rm + "分") : (hr + "小时");
}
function heatFmtNum(v, isWood) {
if (!isWood) { return String(Math.round(Number(v) || 0)); }
var n = Math.round(Number(v) * 100) / 100;
return String(n);
}
function heatParseLocal(iso) {
var m = String(iso || "").match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/);
if (!m) { return null; }
return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4]), Number(m[5]), 0, 0);
}
function heatEndClock(baseIso, addMins, nowIso) {
var base = heatParseLocal(baseIso) || heatParseLocal(nowIso);
var nowD = heatParseLocal(nowIso) || base;
if (!base) { return ""; }
var end = new Date(base.getTime() + addMins * 60000);
var hh = String(end.getHours()).padStart(2, "0");
var mm = String(end.getMinutes()).padStart(2, "0");
var sameDay = nowD && end.getFullYear() === nowD.getFullYear() && end.getMonth() === nowD.getMonth() && end.getDate() === nowD.getDate();
return (sameDay ? "" : "次日 ") + hh + ":" + mm;
}
function heatSliderSpec(kind, d) {
var isW = kind === "wood";
var sl = (d.slider && d.slider[kind]) || (isW
? { min: 0.5, max: 12.0, step: 0.5, default: 3.0, refuel_default: 1.5, min_per_unit: 40, unit: "公斤" }
: { min: 30, max: 400, step: 10, default: 100, refuel_default: 80, min_per_unit: 0.3, unit: "克" });
var fuel = d.fuel || {};
var cur = (d.stoves && d.stoves[kind]) || {};
var avail = isW ? Number(fuel.wood_total_kg || 0) : Number(fuel.charcoal_total_g || 0);
var minV = Number(sl.min);
var step = Number(sl.step);
var cap = Math.min(Number(sl.max), avail);
var maxV = Math.floor((cap + 1e-6) / step) * step;
if (isW) { maxV = Math.round(maxV * 100) / 100; } else { maxV = Math.round(maxV); }
var canBurn = maxV + 1e-6 >= minV;
var key = isW ? "heatWoodAmt" : "heatCharAmt";
var raw = S[key];
var defV = cur.burning ? Number(sl.refuel_default) : Number(sl.default);
var val = raw === null || raw === undefined ? defV : Number(raw);
if (canBurn) {
val = Math.max(minV, Math.min(maxV, val));
val = Math.round(val / step) * step;
val = isW ? (Math.round(val * 100) / 100) : Math.round(val);
if (val < minV) { val = minV; }
if (val > maxV) { val = maxV; }
S[key] = val;
} else {
val = minV;
}
return {
isW: isW, kind: kind, min: minV, max: Math.max(minV, maxV), step: step,
rate: Number(sl.min_per_unit), unit: sl.unit || (isW ? "公斤" : "克"),
avail: avail, canBurn: canBurn, burning: !!cur.burning, cur: cur, val: val
};
}
function heatPreviewInfo(spec, val, d) {
var mins = spec.isW
? Math.max(12, Math.round(val * spec.rate))
: Math.max(9, Math.round(val * spec.rate));
var dur = heatFmtDur(mins);
var baseIso = d.now;
if (spec.burning && spec.cur.end) {
var nd = heatParseLocal(d.now), ed = heatParseLocal(spec.cur.end);
if (ed && (!nd || ed.getTime() > nd.getTime())) { baseIso = spec.cur.end; }
}
var clock = heatEndClock(baseIso, mins, d.now);
var valTxt = heatFmtNum(val, spec.isW) + " " + spec.unit;
return {
mins: mins,
amtText: (spec.burning ? "添 " : "烧 ") + valTxt,
timeText: spec.burning
? ("+" + dur + (clock ? (" · 续至 " + clock) : ""))
: ("约 " + dur + (clock ? (" · 至 " + clock + " 熄") : ""))
};
}
function heatSyncSliderUI(kind, val, d) {
var spec = heatSliderSpec(kind, d);
var v = spec.isW ? (Math.round(Number(val) * 100) / 100) : Math.round(Number(val));
if (spec.isW) { S.heatWoodAmt = v; } else { S.heatCharAmt = v; }
var info = heatPreviewInfo(spec, v, d);
var pct = spec.max > spec.min ? ((v - spec.min) / (spec.max - spec.min) * 100) : 100;
var pctStr = Math.max(0, Math.min(100, pct)).toFixed(1) + "%";
document.querySelectorAll('.hrange[data-hkind="' + kind + '"]').forEach(function (el) {
if (Number(el.value) !== v) { el.value = String(v); }
el.style.setProperty("--pct", pctStr);
});
document.querySelectorAll('[data-hamt="' + kind + '"]').forEach(function (el) {
el.textContent = info.amtText;
});
document.querySelectorAll('[data-htime="' + kind + '"]').forEach(function (el) {
el.textContent = info.timeText;
});
}
function buildStoveControl(kind, d, inPop) {
var spec = heatSliderSpec(kind, d);
var info = heatPreviewInfo(spec, spec.val, d);
var pct = spec.canBurn
? (spec.max > spec.min ? ((spec.val - spec.min) / (spec.max - spec.min) * 100) : 100)
: 0;
var amtEl = h("span", {
class: "hctl-amt" + (spec.canBurn ? "" : " muted"),
"data-hamt": spec.canBurn ? kind : "",
text: spec.canBurn ? info.amtText : (spec.isW ? "可用干柴不足" : "可用闷炭不足")
});
var timeEl = h("span", {
class: "hctl-time" + (spec.canBurn ? "" : " muted"),
"data-htime": spec.canBurn ? kind : "",
text: spec.canBurn ? info.timeText : ("最少需 " + heatFmtNum(spec.min, spec.isW) + " " + spec.unit)
});
var range = h("input", {
type: "range",
class: "hrange",
"data-hkind": kind,
min: String(spec.min),
max: String(spec.max),
step: String(spec.step),
value: String(spec.val),
disabled: S.heatBusy || !spec.canBurn,
style: "--pct:" + Math.max(0, Math.min(100, pct)).toFixed(1) + "%"
});
range.addEventListener("input", function () {
heatSyncSliderUI(kind, range.value, d);
});
function fireNow() {
var chosen = spec.isW ? S.heatWoodAmt : S.heatCharAmt;
var body = {
action: spec.burning ? "refuel" : "ignite",
stove: kind,
item_id: spec.isW ? S.heatWoodPick : S.heatCharPick
};
if (spec.isW) { body.kg = chosen; } else { body.grams = chosen; }
runHeatAction(body);
}
var ctl = h("div", { class: "hctl" },
h("div", { class: "hctl-top" }, amtEl, timeEl)
);
if (inPop) {
ctl.appendChild(range);
var pBtns = h("div", { class: "hpop-btns" });
pBtns.appendChild(h("button", {
type: "button", class: "hpop-btn pri", disabled: S.heatBusy || !spec.canBurn,
onclick: fireNow,
text: spec.burning ? (spec.isW ? "+ 添柴续烧" : "+ 添炭续烧") : (spec.isW ? "点燃柴炉" : "点燃炭炉")
}));
if (spec.burning && spec.cur.can_stop && spec.cur.manual_id) {
pBtns.appendChild(h("button", {
type: "button", class: "hpop-btn stop", disabled: S.heatBusy,
onclick: function () { runHeatAction({ action: "extinguish", stove: kind, manual_id: spec.cur.manual_id }); },
text: spec.isW ? "封火" : "熄炭"
}));
}
ctl.appendChild(pBtns);
return ctl;
}
var dBtns = h("div", { class: "hctl-btns" });
dBtns.appendChild(h("button", {
type: "button",
class: "hact pri",
disabled: S.heatBusy || !spec.canBurn,
onclick: fireNow,
text: spec.burning ? (spec.isW ? "+ 添柴" : "+ 添炭") : "点火"
}));
if (spec.burning && spec.cur.can_stop && spec.cur.manual_id) {
dBtns.appendChild(h("button", {
type: "button", class: "hact stop", disabled: S.heatBusy,
onclick: function () { runHeatAction({ action: "extinguish", stove: kind, manual_id: spec.cur.manual_id }); },
text: spec.isW ? "封火" : "熄炭"
}));
}
ctl.appendChild(h("div", { class: "hctl-row" }, range, dBtns));
return ctl;
}
function heatIsDark() {
var dt = document.documentElement.getAttribute("data-theme");
if (dt === "dark") { return true; }
if (dt === "light") { return false; }
return !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
}
function thermalColor(t) {
var v = Number(t);
if (isNaN(v)) { v = 10; }
var stops = [
[0,  16,  33,  74],
[6,  24,  66, 118],
[10, 34, 102, 134],
[13, 94, 112,  92],
[16, 178, 114, 48],
[19, 228, 104, 34],
[22, 248, 154, 46],
[26, 255, 224, 138]
];
if (v <= stops[0][0]) { return [stops[0][1], stops[0][2], stops[0][3]]; }
var last = stops[stops.length - 1];
if (v >= last[0]) { return [last[1], last[2], last[3]]; }
for (var i = 0; i < stops.length - 1; i++) {
var a = stops[i], b = stops[i + 1];
if (v >= a[0] && v <= b[0]) {
var f = (v - a[0]) / Math.max(0.01, b[0] - a[0]);
return [
Math.round(a[1] + (b[1] - a[1]) * f),
Math.round(a[2] + (b[2] - a[2]) * f),
Math.round(a[3] + (b[3] - a[3]) * f)
];
}
}
return [94, 112, 92];
}
var CW = 760, CH = 420;
function toX(wy) { return 380 - (wy - 0.375) * 60.5; }
function toY(wx) { return 230 - wx * 56.0; }
function fromX(px) { return 0.375 + (380 - px) / 60.5; }
function fromY(py) { return (230 - py) / 56.0; }
function hullHalfW(wy) {
if (wy < -3.6) {
return 0.65 + 2.03 * Math.sin(Math.max(0, (wy + 5.35) / 1.75) * Math.PI / 2);
}
if (wy > 4.75) {
return 0.90 + 1.78 * Math.sin(Math.max(0, (6.10 - wy) / 1.35) * Math.PI / 2);
}
return 2.68;
}
function distToSeg(px, py, x1, y1, x2, y2) {
var dx = x2 - x1, dy = y2 - y1;
var len2 = dx * dx + dy * dy;
if (len2 <= 1e-6) { return Math.hypot(px - x1, py - y1); }
var u = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / len2));
return Math.hypot(px - (x1 + u * dx), py - (y1 + u * dy));
}
function inHullRegion(px, py) {
var wy = fromX(px), wx = fromY(py);
if (wy < -5.35 || wy > 6.10) { return "sea"; }
var hw = hullHalfW(wy);
if (Math.abs(wx) > hw) { return "sea"; }
if (wy >= -3.36 && wy <= 3.24 && Math.abs(wx) <= 2.36) { return "cabin"; }
if (wy > 3.24 && wy <= 4.68 && Math.abs(wx) <= 2.36) { return "stern"; }
if (wy < -3.36) { return "deck"; }
return "aft_deck";
}
function makeThermalSampler(d) {
var th = d.thermal || {};
var wxInfo = d.weather || {};
var st = d.stoves || {};
var nearT = Number(th.near != null ? th.near : 12);
var midT = Number(th.mid != null ? th.mid : 12);
var farT = Number(th.far != null ? th.far : 10);
var kangT = Number(th.kang != null ? th.kang : 12);
var outT = Number(wxInfo.outdoor != null ? wxInfo.outdoor : 10);
var woodLit = !!(st.wood && st.wood.burning);
var charLit = !!(st.charcoal && st.charcoal.burning);
var pipeT = woodLit ? (nearT * 0.7 + kangT * 0.3) : Math.max(midT, kangT * 0.85 + midT * 0.15);
var wStoveX = 0.45, wStoveY = 0.06;
var cStoveX = -1.64, cStoveY = -2.32;
var doorX = -0.38, doorY = -3.36;
var windows = [[-2.36, 0.05], [-2.36, 2.05], [2.36, -2.05], [2.36, 0.05], [2.36, 2.05]];
return function sample(px, py) {
var reg = inHullRegion(px, py);
var wy = fromX(px), wx = fromY(py);
if (reg === "sea") {
if (wx > 2.85 && wy >= -5.6 && wy <= 6.2) {
return { region: "pier", label: "防波堤码头", temp: outT };
}
return { region: "sea", label: "防波堤港湾", temp: wxInfo.sea_temp != null ? Number(wxInfo.sea_temp) : outT };
}
if (reg === "deck" || reg === "aft_deck") {
var dDoor = Math.hypot(wx - doorX, wy - doorY);
var leak = reg === "deck" ? Math.max(0, midT - outT) * 0.14 * Math.exp(-(dDoor * dDoor) / 0.6) : 0;
return { region: reg, label: reg === "deck" ? "船头前甲板" : "船尾小甲板", temp: outT + leak };
}
if (reg === "stern") {
var dIn = Math.max(0, wy - 3.24);
return { region: "stern", label: "船尾储物舱", temp: farT - Math.min(0.5, dIn * 0.35) };
}
var t = midT;
var dDoorIn = Math.hypot(wx - doorX, wy - doorY);
var dFront = Math.max(0, wy - (-3.36));
var dBack = Math.max(0, 3.24 - wy);
var coldF = Math.max(
Math.exp(-(dDoorIn * dDoorIn) / 1.45),
Math.exp(-(dFront * dFront) / 0.85) * 0.82,
(wx < 0.4 ? Math.exp(-(dBack * dBack) / 0.9) * 0.85 : 0)
);
for (var wi = 0; wi < windows.length; wi++) {
var dw = Math.hypot(wx - windows[wi][0], wy - windows[wi][1]);
coldF = Math.max(coldF, Math.exp(-(dw * dw) / 0.95) * 0.88);
}
t = t + (farT - t) * Math.min(1, coldF);
var dWood = Math.hypot(wx - wStoveX, wy - wStoveY);
var woodR = woodLit ? 1.75 : 1.30;
var wInf = Math.exp(-(dWood * dWood) / (2 * woodR * woodR * 0.44));
var woodPeak = (charLit && !woodLit && th.mode === "burning") ? midT + (nearT - midT) * 0.22 : nearT;
if (woodPeak > t) { t = t + (woodPeak - t) * wInf; }
var dp = Math.min(
distToSeg(wx, wy, 0.68, 0.06, 0.90, 0.06),
distToSeg(wx, wy, 0.90, 0.06, 1.16, 0.78)
);
var pInf = Math.exp(-(dp * dp) / 0.14);
if (pipeT > t) { t = t + (pipeT - t) * pInf * 0.88; }
var kx = Math.max(0.50, Math.min(2.29, wx));
var ky = Math.max(0.64, Math.min(3.16, wy));
var dk = Math.hypot(wx - kx, wy - ky);
var kInf = Math.exp(-(dk * dk) / 0.28);
if (kangT > t) {
var flueD = distToSeg(wx, wy, 1.16, 0.78, 2.15, 3.04);
var boost = Math.exp(-(flueD * flueD) / 0.7) * (woodLit ? 0.85 : 0.35);
t = t + (kangT + boost - t) * kInf;
}
if (charLit) {
var dChar = Math.hypot(wx - cStoveX, wy - cStoveY);
var cPeak = Math.max(nearT, 18.8);
var cInf = Math.exp(-(dChar * dChar) / 0.72);
if (cPeak > t) { t = t + (cPeak - t) * cInf; }
}
var lbl = "船舱过道";
if (wx >= 0.47 && wx <= 2.32 && wy >= 0.60 && wy <= 3.20) {
lbl = (wx >= 1.96 && wy >= 2.84) ? "墙角直角砖烟道" : "红砖火炕";
} else if (dWood <= 0.72) {
lbl = "铁桶柴炉烤火圈";
} else if (wx <= -1.25 && wy >= -2.78 && wy <= -0.55) {
lbl = Math.hypot(wx - cStoveX, wy - cStoveY) <= 0.42 ? "灶台小炭炉" : "炊事小灶台";
} else if (wx >= -1.72 && wx <= -0.32 && wy >= -0.12 && wy <= 0.72) {
lbl = "矮桌中段";
} else if (wx >= -2.10 && wx <= -0.48 && wy >= 1.65 && wy <= 2.55) {
lbl = "海图书桌";
} else if (wx >= 1.45 && wy >= -1.65 && wy <= -0.30) {
lbl = "小几 · 干柴架";
} else if (wx >= 1.30 && wy <= -1.85) {
lbl = "铺盖卷 · 右前角";
} else if (dDoorIn <= 0.85) {
lbl = "前舱门边";
}
return { region: "cabin", label: lbl, temp: t };
};
}
function traceHullPath(ctx) {
var N = 84;
ctx.beginPath();
for (var i = 0; i <= N; i++) {
var wy = -5.35 + (i / N) * 11.45;
var hw = hullHalfW(wy);
var px = toX(wy), py = toY(hw);
if (i === 0) { ctx.moveTo(px, py); } else { ctx.lineTo(px, py); }
}
for (var j = N; j >= 0; j--) {
var wy2 = -5.35 + (j / N) * 11.45;
var hw2 = hullHalfW(wy2);
ctx.lineTo(toX(wy2), toY(-hw2));
}
ctx.closePath();
}
function drawThermalCanvas(canvas, d, sample) {
var W = CW, H = CH;
var dpr = Math.min(2, window.devicePixelRatio || 1);
canvas.width = W * dpr;
canvas.height = H * dpr;
var ctx = canvas.getContext("2d");
ctx.scale(dpr, dpr);
var dark = heatIsDark();
var th = d.thermal || {};
var wxInfo = d.weather || {};
var st = d.stoves || {};
var woodLit = !!(st.wood && st.wood.burning);
var charLit = !!(st.charcoal && st.charcoal.burning);
var kangWarm = Number(th.kang_delta || 0) >= 2;
function rRect(x, y, w, h, r) {
ctx.beginPath();
if (ctx.roundRect) { ctx.roundRect(x, y, w, h, r); }
else { ctx.rect(x, y, w, h); }
}
function wRect(x0, x1, y0, y1, r) {
var px = toX(y1), py = toY(x1);
rRect(px, py, toX(y0) - toX(y1), toY(x0) - toY(x1), r || 3);
}
var pal = dark ? {
seaTop: "#24303a", seaBot: "#1c2630", wave: "rgba(255,255,255,0.10)",
pier: "#35332f", pierEdge: "#292724", pierLine: "rgba(255,255,255,0.06)",
bollard: "#59554e", bollardStroke: "#242220", shadow: "rgba(0,0,0,0.42)",
floor: "#463b30", plank: "rgba(255,235,205,0.06)", storeTint: "rgba(0,0,0,0.18)",
deck: "#3b3630", deckPlank: "rgba(255,255,255,0.06)",
shelf: "#5e4e3c", shelfS: "#332a20", crate: "#504233",
kang: "#7c4c34", kangS: "#4d2c1c", mat: "#6a5943",
quilt: "#3f5162", quiltS: "#293642", pillow: "#8b8375", pillowS: "#5e574d",
chimney: "#6a3c27", chimneyS: "#3f2216",
table: "#6e5339", tableS: "#3d2d1e", cup1: "#d6cfc2", cup2: "#9fb0b8",
desk: "#684f38", deskS: "#3b2c1e", chart: "#998f7c", chartS: "#6e6658", chair: "#5b4430",
kitchen: "#565047", kitchenS: "#332f29",
woodRack: "#5e4833", woodRackS: "#36281c",
hammock: "rgba(180,170,152,0.28)", hammockS: "rgba(205,195,178,0.38)",
hullOuter: "#57656e", hullInner: "#887e70", wall: "#2b241d",
winFill: "#5c7d91", winStroke: "#323e46",
txtMain: "#f0e9dd", txtSub: "rgba(232,223,209,0.68)", txtDim: "rgba(218,210,198,0.48)",
pierTxt: "rgba(232,225,214,0.76)"
} : {
seaTop: "#c8d7dc", seaBot: "#b4c8d1", wave: "rgba(255,255,255,0.28)",
pier: "#ddd7ca", pierEdge: "#cbc3b3", pierLine: "rgba(95,86,74,0.18)",
bollard: "#6c6862", bollardStroke: "#3f3c38", shadow: "rgba(56,78,92,0.22)",
floor: "#e8d9c0", plank: "rgba(150,118,82,0.16)", storeTint: "rgba(110,94,76,0.12)",
deck: "#cfc2ac", deckPlank: "rgba(110,98,82,0.22)",
shelf: "#bda381", shelfS: "#7a6348", crate: "#a88d6b",
kang: "#cc855f", kangS: "#8a4b2d", mat: "#e3c99e",
quilt: "#87a0b5", quiltS: "#587085", pillow: "#f4efe4", pillowS: "#b5aa98",
chimney: "#a85d3c", chimneyS: "#753d24",
table: "#b58b5f", tableS: "#785838", cup1: "#f5f1e8", cup2: "#dce3e6",
desk: "#b08962", deskS: "#73563a", chart: "#f4eedc", chartS: "#c7bc9f", chair: "#9c7956",
kitchen: "#c9bfa8", kitchenS: "#857b68",
woodRack: "#9e7c58", woodRackS: "#6b5138",
hammock: "rgba(245,239,226,0.72)", hammockS: "rgba(155,142,122,0.65)",
hullOuter: "#4b5a63", hullInner: "#e6dfd2", wall: "#6b5d4e",
winFill: "#a6cadb", winStroke: "#4b5a63",
txtMain: "#2e2620", txtSub: "#6e6154", txtDim: "rgba(44,58,68,0.68)",
pierTxt: "#5c544b"
};
var seaG = ctx.createLinearGradient(0, 56, 0, H);
seaG.addColorStop(0, pal.seaTop);
seaG.addColorStop(1, pal.seaBot);
ctx.fillStyle = seaG;
ctx.fillRect(0, 0, W, H);
ctx.strokeStyle = pal.wave;
ctx.lineWidth = 1;
[[42,102,48],[680,118,54],[88,376,62],[620,388,70],[310,395,55],[520,76,42],[180,82,38]].forEach(function (w) {
ctx.beginPath();
ctx.moveTo(w[0], w[1]);
ctx.quadraticCurveTo(w[0] + w[2] * 0.5, w[1] - 3, w[0] + w[2], w[1]);
ctx.stroke();
});
ctx.fillStyle = pal.pier;
ctx.fillRect(0, 0, W, 56);
ctx.fillStyle = pal.pierEdge;
ctx.fillRect(0, 52, W, 5);
ctx.strokeStyle = pal.pierLine;
ctx.lineWidth = 1;
for (var sx = 48; sx < W; sx += 76) {
ctx.beginPath(); ctx.moveTo(sx, 0); ctx.lineTo(sx, 52); ctx.stroke();
}
[toX(2.4), toX(-4.0)].forEach(function (bx) {
ctx.beginPath(); ctx.arc(bx, 40, 5, 0, Math.PI * 2);
ctx.fillStyle = pal.bollard; ctx.fill();
ctx.strokeStyle = pal.bollardStroke; ctx.lineWidth = 1.2; ctx.stroke();
});
ctx.save();
ctx.translate(0, 5);
traceHullPath(ctx);
ctx.fillStyle = pal.shadow;
ctx.fill();
ctx.restore();
ctx.save();
traceHullPath(ctx);
ctx.fillStyle = pal.floor;
ctx.fill();
ctx.clip();
ctx.strokeStyle = pal.plank;
ctx.lineWidth = 1;
for (var py = 92; py <= 368; py += 14) {
ctx.beginPath(); ctx.moveTo(toX(4.7), py); ctx.lineTo(toX(-3.36), py); ctx.stroke();
}
ctx.fillStyle = pal.storeTint;
ctx.fillRect(toX(4.72), 80, toX(3.24) - toX(4.72), 300);
ctx.fillStyle = pal.deck;
ctx.fillRect(toX(-3.36), 80, toX(-5.45) - toX(-3.36), 300);
ctx.strokeStyle = pal.deckPlank;
for (var dy = 96; dy <= 364; dy += 13) {
ctx.beginPath(); ctx.moveTo(toX(-3.36), dy); ctx.lineTo(toX(-5.4), dy); ctx.stroke();
}
ctx.fillStyle = pal.shelf; ctx.strokeStyle = pal.shelfS; ctx.lineWidth = 1.1;
wRect(1.67, 2.29, 3.35, 4.49, 2); ctx.fill(); ctx.stroke();
wRect(-2.29, -1.67, 3.35, 4.49, 2); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.crate;
wRect(-2.15, -1.78, 3.55, 4.05, 2); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.kang; ctx.strokeStyle = pal.kangS; ctx.lineWidth = 1.5;
wRect(0.47, 2.32, 0.60, 3.20, 4); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.mat;
wRect(0.56, 2.24, 0.70, 3.10, 3); ctx.fill();
ctx.fillStyle = pal.quilt; ctx.strokeStyle = pal.quiltS; ctx.lineWidth = 1;
wRect(0.64, 2.16, 0.78, 2.48, 4); ctx.fill(); ctx.stroke();
ctx.strokeStyle = "rgba(255,255,255,0.18)";
ctx.beginPath(); ctx.moveTo(toX(2.42), toY(1.4)); ctx.lineTo(toX(0.84), toY(1.4)); ctx.stroke();
ctx.fillStyle = pal.pillow; ctx.strokeStyle = pal.pillowS; ctx.lineWidth = 1;
wRect(1.06, 1.72, 2.68, 3.02, 5); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.chimney; ctx.strokeStyle = pal.chimneyS;
wRect(1.94, 2.32, 2.66, 3.04, 2); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.table; ctx.strokeStyle = pal.tableS; ctx.lineWidth = 1.2;
wRect(-1.58, -0.46, -0.08, 0.68, 4); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.cup1; ctx.beginPath(); ctx.arc(toX(0.42), toY(-0.78), 3.1, 0, Math.PI * 2); ctx.fill();
ctx.fillStyle = pal.cup2; ctx.beginPath(); ctx.arc(toX(0.14), toY(-1.26), 3.1, 0, Math.PI * 2); ctx.fill();
ctx.fillStyle = pal.desk; ctx.strokeStyle = pal.deskS; ctx.lineWidth = 1.1;
wRect(-1.90, -0.66, 1.82, 2.42, 3); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.chart; ctx.strokeStyle = pal.chartS;
wRect(-1.68, -0.88, 1.92, 2.32, 1); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.chair; ctx.strokeStyle = pal.deskS;
wRect(-1.50, -1.06, 1.26, 1.62, 3); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.kitchen; ctx.strokeStyle = pal.kitchenS; ctx.lineWidth = 1.1;
wRect(-2.32, -1.16, -2.58, -0.45, 3); ctx.fill(); ctx.stroke();
var csx = toX(-2.32), csy = toY(-1.64);
if (charLit) {
var charG = ctx.createRadialGradient(csx, csy, 4, csx, csy, 68);
charG.addColorStop(0, "rgba(255,154,60,0.45)");
charG.addColorStop(1, "rgba(255,154,60,0)");
ctx.fillStyle = charG;
ctx.fillRect(csx - 75, csy - 75, 150, 150);
}
ctx.beginPath(); ctx.arc(csx, csy, 11, 0, Math.PI * 2);
ctx.fillStyle = "#5c534c"; ctx.fill(); ctx.strokeStyle = "#332e2a"; ctx.lineWidth = 1.2; ctx.stroke();
ctx.beginPath(); ctx.arc(csx, csy, 5.5, 0, Math.PI * 2);
ctx.fillStyle = charLit ? "#f59e0b" : "#3b3530"; ctx.fill();
ctx.fillStyle = pal.woodRack; ctx.strokeStyle = pal.woodRackS; ctx.lineWidth = 1;
wRect(1.68, 2.15, -1.65, -0.85, 2); ctx.fill(); ctx.stroke();
ctx.fillStyle = pal.hammock; ctx.strokeStyle = pal.hammockS; ctx.lineWidth = 1;
wRect(0.32, 1.08, -2.55, -1.05, 14); ctx.fill(); ctx.stroke();
var wsx = toX(0.06), wsy = toY(0.45);
if (woodLit || kangWarm) {
var warmG = ctx.createRadialGradient(wsx, wsy, 8, wsx, wsy, woodLit ? 220 : 115);
warmG.addColorStop(0, woodLit ? (dark ? "rgba(255,168,68,0.44)" : "rgba(255,168,68,0.40)") : "rgba(235,146,72,0.12)");
warmG.addColorStop(0.55, woodLit ? "rgba(245,152,66,0.15)" : "rgba(235,146,72,0.04)");
warmG.addColorStop(1, "rgba(245,152,66,0)");
ctx.fillStyle = warmG;
ctx.fillRect(0, 0, W, H);
var kangG = ctx.createRadialGradient(toX(1.8), toY(1.4), 12, toX(1.8), toY(1.4), 130);
kangG.addColorStop(0, woodLit ? "rgba(255,156,64,0.28)" : "rgba(235,140,68,0.14)");
kangG.addColorStop(1, "rgba(255,156,64,0)");
ctx.fillStyle = kangG;
ctx.fillRect(0, 0, W, H);
}
ctx.beginPath(); ctx.arc(wsx, wsy, 17, 0, Math.PI * 2);
ctx.fillStyle = "#3f3b37"; ctx.fill(); ctx.strokeStyle = "#24211e"; ctx.lineWidth = 1.6; ctx.stroke();
ctx.beginPath(); ctx.arc(wsx, wsy, 9, 0, Math.PI * 2);
ctx.fillStyle = woodLit ? "#f59e0b" : "#5c544d"; ctx.fill();
if (woodLit) {
ctx.beginPath(); ctx.arc(wsx, wsy, 4.5, 0, Math.PI * 2);
ctx.fillStyle = "#fef3c7"; ctx.fill();
}
ctx.restore();
traceHullPath(ctx);
ctx.strokeStyle = pal.hullOuter; ctx.lineWidth = 3.8; ctx.stroke();
traceHullPath(ctx);
ctx.strokeStyle = pal.hullInner; ctx.lineWidth = 1.1; ctx.stroke();
ctx.strokeStyle = pal.wall; ctx.lineWidth = 2.4;
ctx.beginPath();
ctx.moveTo(toX(3.24), toY(2.34)); ctx.lineTo(toX(3.24), toY(0.49));
ctx.moveTo(toX(3.24), toY(-0.49)); ctx.lineTo(toX(3.24), toY(-2.34));
ctx.moveTo(toX(-3.36), toY(2.34)); ctx.lineTo(toX(-3.36), toY(0.13));
ctx.moveTo(toX(-3.36), toY(-0.89)); ctx.lineTo(toX(-3.36), toY(-2.34));
ctx.stroke();
ctx.strokeStyle = pal.wall; ctx.lineWidth = 2;
ctx.beginPath();
ctx.moveTo(toX(-3.36), toY(-0.89));
ctx.lineTo(toX(-3.36 - 0.72), toY(-0.89 + 0.52));
ctx.stroke();
[[2.36, 2.05], [2.36, 0.05], [2.36, -2.05], [-2.36, 2.05], [-2.36, 0.05]].forEach(function (w) {
var x0 = toX(w[1] + 0.42), x1 = toX(w[1] - 0.42), y = toY(w[0]);
ctx.fillStyle = pal.winFill; ctx.fillRect(x0, y - 3, x1 - x0, 6);
ctx.strokeStyle = pal.winStroke; ctx.lineWidth = 1; ctx.strokeRect(x0, y - 3, x1 - x0, 6);
});
function badge(px, py, temp, title) {
ctx.save();
ctx.textAlign = "center";
ctx.fillStyle = pal.txtMain;
ctx.font = "600 13.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace";
ctx.fillText(fmtTemp(temp), px, py);
ctx.fillStyle = pal.txtSub;
ctx.font = "500 10px -apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif";
ctx.fillText(title, px, py + 13);
ctx.restore();
}
badge(toX(1.85), toY(1.48), th.kang, "红砖火炕");
badge(wsx + 54, wsy + 2, th.near, woodLit ? "柴炉 · 烧着" : "铁桶柴炉");
badge(toX(0.30), toY(-1.02), th.mid, "矮桌");
badge(toX(2.12), toY(-1.28), th.far, "海图书桌");
badge(toX(3.96), toY(0.0), th.far, "储物舱");
badge(toX(-4.35), toY(0.0), wxInfo.outdoor, "船头甲板");
ctx.save();
ctx.fillStyle = pal.txtSub;
ctx.font = "400 10px -apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif";
ctx.textAlign = "center";
ctx.fillText("小灶台", toX(-1.35), toY(-1.75));
ctx.fillText(charLit ? "炭炉 · 燃" : "小炭炉", csx, csy + 21);
ctx.fillText("吊床", toX(-1.82), toY(0.70) + 3);
ctx.fillText("柴架", toX(-1.25), toY(1.90) + 3);
ctx.restore();
ctx.save();
ctx.fillStyle = pal.pierTxt;
ctx.font = "500 11px -apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif";
ctx.textAlign = "left";
ctx.fillText("防波堤码头 · 屋外 " + fmtTemp(wxInfo.outdoor) + (wxInfo.sky_wind ? (" · " + wxInfo.sky_wind) : "") + (wxInfo.sea_temp != null ? (" · 海水 " + fmtTemp(wxInfo.sea_temp)) : ""), 18, 25);
ctx.fillStyle = pal.txtDim;
ctx.font = "400 10.5px -apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif";
ctx.fillText("靠海侧（左舷）", 18, H - 14);
ctx.textAlign = "right";
ctx.fillText("拖动「主人」可放船屋任意处 · 点击炉具控制炉火", W - 18, H - 14);
ctx.restore();
var spotPts = {
table:     [[toX(0.30), toY(-0.18)],  [toX(-0.52), toY(-1.02)],  [toX(1.06), toY(-1.02)]],
kang:      [[toX(1.30), toY(0.95)],   [toX(2.35), toY(0.95)],    [toX(1.30), toY(1.95)]],
stove:     [[toX(-0.35), toY(0.45)],  [toX(0.06), toY(1.05)],    [toX(0.06), toY(-0.15)]],
kitchen:   [[toX(-1.65), toY(-1.02)], [toX(-2.32), toY(-1.02)],  [toX(-0.95), toY(-1.02)]],
desk:      [[toX(1.34), toY(-1.28)],  [toX(2.12), toY(-0.32)],   [toX(2.75), toY(-1.28)]],
hammock:   [[toX(-1.80), toY(0.70)],  [toX(-1.25), toY(0.70)]],
floor_bed: [[toX(-0.25), toY(1.45)],  [toX(-0.85), toY(1.45)]],
storage:   [[toX(3.96), toY(0.55)],   [toX(3.96), toY(-0.55)]],
door:      [[toX(-2.95), toY(-0.38)], [toX(-2.95), toY(0.25)]],
deck:      [[toX(-4.00), toY(-0.85)], [toX(-4.00), toY(0.75)],   [toX(-4.65), toY(0.0)]],
cabin:     [[toX(-0.90), toY(0.05)],  [toX(-0.90), toY(-0.55)],  [toX(-0.90), toY(0.58)]]
};
var fallbackZone = { kang: "kang", near: "stove", mid: "cabin", far: "desk", deck: "deck" };
var used = {}, outside = [], masterPt = null;
function personPill(px, py, name, dotCol, isMaster) {
ctx.save();
ctx.font = (isMaster ? "600" : "500") + " 11px -apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif";
var tw = ctx.measureText(name).width;
var pw = tw + 22, ph = 20;
var x0 = Math.max(8, Math.min(W - pw - 8, px - pw / 2));
var y0 = Math.max(62, Math.min(H - ph - 22, py - ph / 2));
var cx = x0 + pw / 2, cy = y0 + ph / 2;
ctx.shadowColor = dark ? "rgba(0,0,0,0.45)" : "rgba(44,37,32,0.18)";
ctx.shadowBlur = 6; ctx.shadowOffsetY = 2;
rRect(x0, y0, pw, ph, 10);
var bg = isMaster ? (dark ? "#f3efe6" : "#2c2520") : (dark ? "#2b2723" : "#fffdf9");
var fg = isMaster ? (dark ? "#1f1c19" : "#fffdf9") : (dark ? "#f0e9dd" : "#2c2520");
var bd = isMaster ? bg : (dark ? "rgba(255,255,255,0.18)" : "rgba(95,82,68,0.28)");
ctx.fillStyle = bg; ctx.fill();
ctx.restore();
rRect(x0, y0, pw, ph, 10);
ctx.strokeStyle = bd; ctx.lineWidth = 1; ctx.stroke();
ctx.beginPath(); ctx.arc(x0 + 10, cy, 3.5, 0, Math.PI * 2);
ctx.fillStyle = dotCol; ctx.fill();
ctx.textAlign = "left"; ctx.fillStyle = fg;
ctx.font = (isMaster ? "600" : "500") + " 11px -apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif";
ctx.fillText(name, x0 + 17, cy + 4);
return { x: cx, y: cy };
}
(d.people || []).forEach(function (p) {
var spKey = p.spot || fallbackZone[p.zone] || "unknown";
var hasFreePos = p.pos && p.pos.x !== undefined && p.pos.y !== undefined && p.at_home !== false;
if (!hasFreePos && (spKey === "outside" || spKey === "unknown")) { outside.push(p); return; }
var px, py;
if (hasFreePos) {
px = toX(Number(p.pos.y));
py = toY(Number(p.pos.x));
} else {
var pts = spotPts[spKey] || spotPts.cabin;
var k = used[spKey] || 0; used[spKey] = k + 1;
var pt = pts[k % pts.length];
px = pt[0]; py = pt[1];
}
var isM = p.who === "master";
var col = p.who === "napcat2" ? "#6495c9" : (p.who === "napcat" ? "#5d9e7e" : (dark ? "#b86035" : "#e7c38a"));
var center = personPill(px, py, p.label + (p.sleeping ? " · 睡" : ""), col, isM);
if (isM) { masterPt = { x: center.x, y: center.y, spot: spKey, person: p }; }
});
if (outside.length) {
var outText = "外出：" + outside.map(function (p) {
return p.label + "（" + String(p.place || "外头").replace(/^海边小镇[·・]?/, "").slice(0, 10) + "）";
}).join(" · ");
ctx.save();
ctx.textAlign = "right";
ctx.fillStyle = pal.pierTxt;
ctx.font = "500 11px -apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif";
ctx.fillText(outText, W - 18, 25);
ctx.restore();
}
return masterPt;
}
function buildThermalStage(d) {
var st = d.stoves || {};
var fuel = d.fuel || {};
var presets = d.presets || {};
var woodLit = !!(st.wood && st.wood.burning);
var charLit = !!(st.charcoal && st.charcoal.burning);
var stage = h("div", { class: "hstage" });
var canvas = document.createElement("canvas");
canvas.className = "hcanvas";
var sample = makeThermalSampler(d);
var masterPt = drawThermalCanvas(canvas, d, sample);
stage.appendChild(canvas);
var probe = h("div", { class: "hprobe", hidden: true });
stage.appendChild(probe);
var dragActive = false;
function moveProbe(ev) {
if (dragActive) { probe.hidden = true; return; }
var rect = canvas.getBoundingClientRect();
if (!rect.width || !rect.height) { return; }
var x = (ev.clientX - rect.left) / rect.width * CW;
var y = (ev.clientY - rect.top) / rect.height * CH;
var info = sample(x, y);
probe.hidden = false;
probe.textContent = "";
probe.appendChild(document.createTextNode(fmtTemp(info.temp) + "C"));
probe.appendChild(h("small", { text: info.label }));
var px = ev.clientX - rect.left;
var py = ev.clientY - rect.top;
var flip = px > rect.width * 0.72;
probe.style.left = px + "px";
probe.style.top = py + "px";
probe.style.transform = flip ? "translate(calc(-100% - 12px), -50%)" : "translate(12px, -50%)";
}
canvas.addEventListener("mousemove", moveProbe);
canvas.addEventListener("mouseleave", function () { probe.hidden = true; });
canvas.addEventListener("click", function () {
if (S.heatPop) { S.heatPop = ""; renderHeat(); }
});
function addSpot(kind, cx, cy, sizePct, lit, title) {
var btn = h("button", {
type: "button",
class: "hspot" + (lit ? " lit" : "") + (S.heatPop === kind ? " on" : ""),
title: title,
style: "left:" + (cx / CW * 100).toFixed(2) + "%;top:" + (cy / CH * 100).toFixed(2) + "%;width:" + sizePct + "%;aspect-ratio:1/1",
onclick: function (ev) {
ev.stopPropagation();
S.heatPop = S.heatPop === kind ? "" : kind;
renderHeat();
}
}, h("span", { class: "hspot-ring" }));
stage.appendChild(btn);
}
addSpot("wood", toX(0.06), toY(0.45), 5.8, woodLit, "点击控制铁桶柴炉");
addSpot("charcoal", toX(-2.32), toY(-1.64), 4.2, charLit, "点击控制灶台小炭炉");
var masterP = (d.people || []).find(function (p) { return p.who === "master"; }) || null;
var townPlaces = d.town_places || [];
function pxToWorld(cx, cy) {
var wy = 0.375 + (380 - cx) / 60.5;
var wx = (230 - cy) / 56.0;
wy = Math.max(-5.32, Math.min(4.62, wy));
var maxX = 2.28;
if (wy < -3.36 && wy >= -4.75) {
maxX = 2.28 - (2.28 - 1.50) * ((-3.36 - wy) / (-3.36 - (-4.75)));
} else if (wy < -4.75) {
maxX = 1.50 - (1.50 - 0.72) * Math.max(0, Math.min(1, (-4.75 - wy) / (-4.75 - (-5.35))));
}
wx = Math.max(-maxX, Math.min(maxX, wx));
return { wx: Math.round(wx * 100) / 100, wy: Math.round(wy * 100) / 100, cx: toX(wy), cy: toY(wx) };
}
if (masterPt) {
var dragTip = h("div", { class: "hdrag-tip", hidden: true });
stage.appendChild(dragTip);
var mHandle = h("button", {
type: "button",
class: "hspot-master" + (S.heatPop === "master" ? " on" : ""),
title: "按住拖动到船屋任意处，或点击去别处",
style: "left:" + (masterPt.x / CW * 100).toFixed(2) + "%;top:" + (masterPt.y / CH * 100).toFixed(2) + "%"
});
mHandle.addEventListener("pointerdown", function (ev) {
if (S.heatBusy) { return; }
ev.stopPropagation();
ev.preventDefault();
var sx = ev.clientX, sy = ev.clientY;
var moved = false;
var lastPos = null;
try { mHandle.setPointerCapture(ev.pointerId); } catch (e) {}
function onMove(mv) {
var dist = Math.hypot(mv.clientX - sx, mv.clientY - sy);
if (!moved && dist > 5) {
moved = true;
dragActive = true;
probe.hidden = true;
mHandle.classList.add("dragging");
dragTip.hidden = false;
}
if (!moved) { return; }
var rect = canvas.getBoundingClientRect();
if (!rect.width || !rect.height) { return; }
var rawX = (mv.clientX - rect.left) / rect.width * CW;
var rawY = (mv.clientY - rect.top) / rect.height * CH;
lastPos = pxToWorld(rawX, rawY);
mHandle.style.left = (lastPos.cx / CW * 100).toFixed(2) + "%";
mHandle.style.top = (lastPos.cy / CH * 100).toFixed(2) + "%";
var spInfo = sample(lastPos.cx, lastPos.cy);
dragTip.textContent = spInfo.label + " · " + fmtTemp(spInfo.temp) + "C";
var px = Math.max(8, Math.min(rect.width - 8, lastPos.cx / CW * rect.width));
var py = Math.max(18, Math.min(rect.height - 18, lastPos.cy / CH * rect.height));
var flip = px > rect.width * 0.68;
dragTip.style.left = px + "px";
dragTip.style.top = py + "px";
dragTip.style.transform = flip ? "translate(calc(-100% - 14px), -50%)" : "translate(14px, -50%)";
}
function onUp(up) {
mHandle.removeEventListener("pointermove", onMove);
mHandle.removeEventListener("pointerup", onUp);
mHandle.removeEventListener("pointercancel", onUp);
try { mHandle.releasePointerCapture(up.pointerId); } catch (e) {}
mHandle.classList.remove("dragging");
dragTip.hidden = true;
dragActive = false;
if (!moved) {
S.heatPop = S.heatPop === "master" ? "" : "master";
renderHeat();
return;
}
if (lastPos) {
runHeatAction({ action: "move_master", x: lastPos.wx, y: lastPos.wy });
} else {
mHandle.style.left = (masterPt.x / CW * 100).toFixed(2) + "%";
mHandle.style.top = (masterPt.y / CH * 100).toFixed(2) + "%";
}
}
mHandle.addEventListener("pointermove", onMove);
mHandle.addEventListener("pointerup", onUp);
mHandle.addEventListener("pointercancel", onUp);
});
stage.appendChild(mHandle);
} else if (masterP) {
stage.appendChild(h("button", {
type: "button",
class: "hspot-out",
onclick: function (ev) {
ev.stopPropagation();
S.heatPop = S.heatPop === "master" ? "" : "master";
renderHeat();
},
text: "主人在外 · 点此回船屋或换地点"
}));
}
if (S.heatPop === "master") {
var sleepingM = !!(masterP && masterP.sleeping);
var curPlace = (masterP && masterP.place) || "";
var popLeft = masterPt ? Math.max(4, Math.min(58, masterPt.x / CW * 100 + 4)) : 56;
var popTop = masterPt ? Math.max(8, Math.min(42, masterPt.y / CH * 100 - 10)) : 14;
var inp = h("input", {
type: "text",
class: "hpop-inp",
placeholder: sleepingM ? "睡眠中仅可移到砖炕/地铺/吊床" : "输入任意地点（如 防波堤、船长室…）",
disabled: S.heatBusy
});
function goCustom() {
var val = String(inp.value || "").trim();
if (!val) { return; }
runHeatAction({ action: "move_master", place: val });
}
inp.addEventListener("keydown", function (ev) { if (ev.key === "Enter") { ev.preventDefault(); goCustom(); } });
var tagBox = h("div", { class: "hpop-tags" });
if (!masterPt) {
tagBox.appendChild(h("button", {
type: "button", class: "hpop-tag on", disabled: S.heatBusy,
onclick: function () { runHeatAction({ action: "move_master", x: -0.35, y: 0.30 }); },
text: "回到船屋"
}));
}
townPlaces.forEach(function (pl) {
tagBox.appendChild(h("button", {
type: "button",
class: "hpop-tag" + (curPlace === pl ? " on" : ""),
disabled: S.heatBusy || sleepingM,
onclick: function () { runHeatAction({ action: "move_master", place: pl }); },
text: pl
}));
});
var mPop = h("div", {
class: "hpop",
style: "left:" + popLeft.toFixed(1) + "%;top:" + popTop.toFixed(1) + "%",
onclick: function (ev) { ev.stopPropagation(); }
},
h("div", { class: "hpop-h" },
h("span", { class: "hpop-t", text: "主人去哪" }),
h("button", { class: "hpop-x", type: "button", onclick: function () { S.heatPop = ""; renderHeat(); } }, icon("x"))
),
h("div", {
class: "hpop-s",
text: "当前：" + (curPlace || "船屋")
+ (masterP && masterP.temp != null ? (" · " + fmtTemp(masterP.temp) + "C") : "")
+ " · 屋里直接拖圆点，出门在下方任选或输入"
}),
h("div", { class: "hpop-form" },
inp,
h("button", { type: "button", class: "hpop-go", disabled: S.heatBusy, onclick: goCustom, text: "前往" })
),
tagBox
);
stage.appendChild(mPop);
setTimeout(function () { try { inp.focus(); } catch (e) {} }, 0);
}
if (S.heatPop === "wood" || S.heatPop === "charcoal") {
var isW = S.heatPop === "wood";
var cur = isW ? (st.wood || {}) : (st.charcoal || {});
var availText = isW ? ("可用干柴 " + Number(fuel.wood_total_kg || 0) + " 公斤") : ("可用闷炭 " + Number(fuel.charcoal_total_g || 0) + " 克");
var pop = h("div", {
class: "hpop",
style: isW ? "left:58%;top:18%" : "left:34%;top:36%",
onclick: function (ev) { ev.stopPropagation(); }
},
h("div", { class: "hpop-h" },
h("span", { class: "hpop-t", text: isW ? "铁桶柴炉" : "灶台小炭炉" }),
h("button", { class: "hpop-x", type: "button", onclick: function () { S.heatPop = ""; renderHeat(); } }, icon("x"))
),
h("div", { class: "hpop-s", text: cur.burning
? ("燃烧中 · 余 " + cur.remain_min + " 分钟（至 " + String(cur.end || "").slice(11, 16) + "）· " + availText)
: ("未点燃 · " + availText + (isW ? " · 通砖炕火道" : " · 仅加热炉前")) })
);
var acts = h("div", { class: "hpop-acts" }, buildStoveControl(S.heatPop, d, true));
pop.appendChild(acts);
stage.appendChild(pop);
}
return stage;
}
function buildTempCurveSVG(points) {
if (!points || points.length < 2) { return h("div", { class: "hint", text: "暂无曲线数据" }); }
var W = 760, H = 176, padL = 34, padR = 14, padT = 18, padB = 26;
var cw = W - padL - padR, ch = H - padT - padB;
var dark = heatIsDark();
var gridCol = dark ? "rgba(255,255,255,.07)" : "rgba(0,0,0,.06)";
var txtCol = dark ? "#8a8a93" : "#6b6b63";
var futBg = dark ? "rgba(194,105,57,.05)" : "rgba(194,105,57,.035)";
var vals = [];
points.forEach(function (p) { vals.push(p.outdoor, p.near, p.mid, p.far, p.kang); });
var lo = Math.floor(Math.min.apply(null, vals) / 2) * 2 - 2;
var hi = Math.ceil(Math.max.apply(null, vals) / 2) * 2 + 2;
if (hi - lo < 8) { hi = lo + 8; }
function xOf(i) { return padL + (i / (points.length - 1)) * cw; }
function yOf(v) { return padT + (1 - (v - lo) / (hi - lo)) * ch; }
var nowIdx = -1;
for (var i = 0; i < points.length; i++) { if (!points[i].future) { nowIdx = i; } }
var svg = ['<svg class="hchart-svg" viewBox="0 0 ' + W + ' ' + H + '">'];
svg.push('<defs><linearGradient id="hcKangArea" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#c26939" stop-opacity="0.13"/><stop offset="100%" stop-color="#c26939" stop-opacity="0"/></linearGradient></defs>');
if (nowIdx >= 0 && nowIdx < points.length - 1) {
var nx = xOf(nowIdx);
svg.push('<rect x="' + nx.toFixed(1) + '" y="' + padT + '" width="' + (W - padR - nx).toFixed(1) + '" height="' + ch + '" fill="' + futBg + '"/>');
}
var stepY = (hi - lo) <= 16 ? 4 : 5;
for (var gv = Math.ceil(lo / stepY) * stepY; gv <= hi; gv += stepY) {
var gy = yOf(gv);
svg.push('<line x1="' + padL + '" y1="' + gy.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + gy.toFixed(1) + '" stroke="' + gridCol + '" stroke-width="1"/>');
svg.push('<text x="' + (padL - 6) + '" y="' + (gy + 3.5).toFixed(1) + '" text-anchor="end" font-size="10" fill="' + txtCol + '">' + gv + '°</text>');
}
var kangPts = points.map(function (p, idx) { return xOf(idx).toFixed(1) + "," + yOf(p.kang).toFixed(1); });
svg.push('<polygon fill="url(#hcKangArea)" points="' + padL + ',' + (H - padB) + ' ' + kangPts.join(" ") + ' ' + (W - padR) + ',' + (H - padB) + '"/>');
var series = [
{ key: "outdoor", col: "#a3a39b", dash: "4 3", w: 1.2 },
{ key: "far",     col: "#7aa6b8", dash: "2 3", w: 1.3 },
{ key: "mid",     col: "#64748b", dash: "",    w: 1.6 },
{ key: "near",    col: "#c49a45", dash: "",    w: 1.7 },
{ key: "kang",    col: "#c26939", dash: "",    w: 2.1 }
];
series.forEach(function (s) {
var pts = points.map(function (p, idx) { return xOf(idx).toFixed(1) + "," + yOf(p[s.key]).toFixed(1); }).join(" ");
svg.push('<polyline fill="none" stroke="' + s.col + '" stroke-width="' + s.w + '"' + (s.dash ? (' stroke-dasharray="' + s.dash + '"') : '') + ' stroke-linejoin="round" stroke-linecap="round" points="' + pts + '"/>');
});
if (nowIdx >= 0) {
var nx2 = xOf(nowIdx);
svg.push('<line x1="' + nx2.toFixed(1) + '" y1="' + padT + '" x2="' + nx2.toFixed(1) + '" y2="' + (H - padB) + '" stroke="#c26939" stroke-width="1" stroke-dasharray="3 3"/>');
svg.push('<text x="' + nx2.toFixed(1) + '" y="' + (padT - 5) + '" text-anchor="middle" font-size="10" font-weight="500" fill="#c26939">此刻 · 未来4h</text>');
}
var xStep = Math.max(2, Math.round(points.length / 8));
for (var xi = 0; xi < points.length; xi += xStep) {
svg.push('<text x="' + xOf(xi).toFixed(1) + '" y="' + (H - 7) + '" text-anchor="middle" font-size="10" fill="' + txtCol + '">' + escSvg(points[xi].hm) + '</text>');
}
svg.push('</svg>');
var wrap = document.createElement("div");
wrap.innerHTML = svg.join("");
return wrap.firstChild;
}
function renderHeat() {
var box = clear($("heatBody"));
var d = S.heat;
if (!d) {
if (S.heatErr) { box.appendChild(errState("读取失败", S.heatErr, function () { loadHeat(); })); }
else { box.appendChild(skeleton("people", ["height:56px", "height:360px", "height:96px"])); }
return;
}
var th = d.thermal || {};
var wx = d.weather || {};
var st = d.stoves || {};
var fuel = d.fuel || {};
var presets = d.presets || {};
var nowHm = String(d.now || "").slice(11, 16);
$("heatSub").textContent = (d.home || "") + " · " + nowHm + " 实时更新";
box.appendChild(h("div", { class: "htop" },
h("div", { class: "htop-main" },
h("div", { class: "htop-nums" },
h("span", { class: "htop-big" }, String(Math.round(Number(th.mid || 0) * 10) / 10), h("small", { text: "°C 舱内" })),
h("div", { class: "htop-meta" },
h("span", null, "砖炕 ", h("b", { text: fmtTemp(th.kang) })),
h("span", null, "炉边 ", h("b", { text: fmtTemp(th.near) })),
h("span", null, "角落 ", h("b", { text: fmtTemp(th.far) })),
h("span", null, "屋外 ", h("b", { text: fmtTemp(wx.outdoor) }))
)
),
h("div", { class: "htop-desc", text: th.stove_desc || th.zones_desc || "" })
)
));
if (d.seaside) {
box.appendChild(buildThermalStage(d));
}
if (d.seaside) {
var woodBatches = fuel.wood_batches || [], charBatches = fuel.charcoal_batches || [];
var woodTot = Number(fuel.wood_total_kg || 0), charTot = Number(fuel.charcoal_total_g || 0);
if (S.heatWoodPick && !woodBatches.some(function (b) { return b.id === S.heatWoodPick; })) { S.heatWoodPick = ""; }
if (S.heatCharPick && !charBatches.some(function (b) { return b.id === S.heatCharPick; })) { S.heatCharPick = ""; }
var leftItems = [
h("button", {
type: "button",
class: "hmeta-btn" + (woodTot < 15 ? " low" : ""),
title: "点击切换干柴扣减批次",
onclick: function () { S.heatBatchOpen = S.heatBatchOpen === "wood" ? "" : "wood"; renderHeat(); }
}, "干柴 ", h("b", { text: woodTot + " 公斤" }), (S.heatWoodPick ? " · 指定" : "")),
h("button", {
type: "button",
class: "hmeta-btn" + (charTot < 200 ? " low" : ""),
title: "点击切换闷炭扣减批次",
onclick: function () { S.heatBatchOpen = S.heatBatchOpen === "charcoal" ? "" : "charcoal"; renderHeat(); }
}, "闷炭 ", h("b", { text: charTot + " 克" }), (S.heatCharPick ? " · 指定" : ""))
];
if (fuel.lamp_hours !== null && fuel.lamp_hours !== undefined) {
leftItems.push(h("span", null, "煤油灯 ", h("b", { text: fuel.lamp_hours + "h" })));
}
if ((fuel.wood_unusable || []).length) {
leftItems.push(h("span", null, "另有 ", h("b", { text: fuel.wood_unusable.length + " 批" }), " 未劈/未干"));
}
var rightItems = [];
var masterRow = (d.people || []).find(function (p) { return p.who === "master"; });
if (masterRow) {
rightItems.push(h("button", {
type: "button",
class: "hmeta-btn",
title: "屋里直接拖圆点，点此去镇上或输入任意地点",
onclick: function () { S.heatPop = S.heatPop === "master" ? "" : "master"; renderHeat(); }
}, "主人：", h("b", { text: String(masterRow.place || "船舱").replace(/^船屋[·・]/, "") }), " · 去别处"));
}
box.appendChild(h("div", { class: "hmeta-bar" },
h("div", { class: "hmeta-left" }, leftItems),
rightItems.length ? h("div", { class: "hmeta-right" }, rightItems) : null
));
if (S.heatBatchOpen === "wood") {
var wSel = h("select", { class: "hbatch-sel", disabled: S.heatBusy || !woodBatches.length });
wSel.appendChild(h("option", { value: "", text: "干柴批次：自动扣最旧（默认）" }));
woodBatches.forEach(function (b) {
wSel.appendChild(h("option", { value: b.id, selected: S.heatWoodPick === b.id, text: b.id + " " + b.name + "（剩 " + b.left_text + (b.fuel_label ? " · " + b.fuel_label : "") + "）" }));
});
wSel.addEventListener("change", function () { S.heatWoodPick = wSel.value; renderHeat(); });
var wBatch = h("div", { class: "hbatch" }, wSel);
(fuel.wood_unusable || []).forEach(function (u) {
wBatch.appendChild(h("span", { text: "暂不可烧：" + u.id + " " + u.name + "（" + u.reason + "）" }));
});
box.appendChild(wBatch);
} else if (S.heatBatchOpen === "charcoal") {
var cSel = h("select", { class: "hbatch-sel", disabled: S.heatBusy || !charBatches.length });
cSel.appendChild(h("option", { value: "", text: "闷炭批次：自动扣最旧（默认）" }));
charBatches.forEach(function (b) {
cSel.appendChild(h("option", { value: b.id, selected: S.heatCharPick === b.id, text: b.id + " " + b.name + "（剩 " + b.left_text + "）" }));
});
cSel.addEventListener("change", function () { S.heatCharPick = cSel.value; renderHeat(); });
box.appendChild(h("div", { class: "hbatch" }, cSel));
}
}
var hist = d.history || [];
var tabBar = h("div", { class: "hsub-bar" },
h("div", { class: "htabs" },
h("button", { type: "button", class: "htab" + (S.heatTab !== "log" ? " on" : ""), onclick: function () { S.heatTab = "curve"; renderHeat(); } }, "温度走势"),
h("button", { type: "button", class: "htab" + (S.heatTab === "log" ? " on" : ""), onclick: function () { S.heatTab = "log"; renderHeat(); } }, "生火记录" + (hist.length ? (" (" + hist.length + ")") : ""))
),
S.heatTab !== "log" ? h("div", { class: "hchart-leg" },
h("span", null, h("i", { style: "background:#c26939" }), "砖炕"),
h("span", null, h("i", { style: "background:#c49a45" }), "炉边"),
h("span", null, h("i", { style: "background:#64748b" }), "矮桌"),
h("span", null, h("i", { style: "background:#7aa6b8" }), "角落"),
h("span", null, h("i", { style: "background:#a3a39b" }), "屋外")
) : null
);
box.appendChild(tabBar);
if (S.heatTab !== "log") {
box.appendChild(buildTempCurveSVG(d.curve || []));
} else if (!hist.length) {
box.appendChild(h("div", { class: "hint", text: "近 24 小时还没有生过火" }));
} else {
var logList = h("div", { class: "hlog-plain" });
hist.forEach(function (r) {
var fuelTxt = (r.fuel || []).map(function (f) { return f.id + " " + f.name + " -" + f.used; }).join("，");
var isWorld = r.source === "world" && r.entry_date && r.id;
logList.appendChild(h("div", {
class: "hlog-item" + (isWorld ? " click" : ""),
onclick: isWorld ? function () { openWorldEntry(r.entry_date, r.id, r.who); } : null
},
h("span", { class: "hlog-at", text: String(r.start || "").slice(5, 16) + "–" + String(r.end || "").slice(11, 16) }),
h("span", { class: "hlog-kind " + (r.stove === "wood" ? "wood" : "char"), text: r.stove_label }),
h("div", { class: "hlog-do" },
r.doing || (r.source === "manual" ? "手动点火" : "生火"),
fuelTxt ? h("small", { text: "扣库存：" + fuelTxt }) : null
),
h("span", { class: "hlog-who", text: (r.who_label || "") + (r.source === "manual" ? " · 手动" : "") + " · " + r.minutes + "m" })
));
});
box.appendChild(logList);
}
}
$("heatRefresh").addEventListener("click", function () { loadHeat().then(function () { if (!S.heatErr) { toast("已刷新"); } }); });
var MONEY_COLORS = { master: "var(--c1)", tin_box: "var(--c2)", napcat2: "var(--c4)", napcat: "var(--c3)" };
var MONEY_ROLES = { master: "船长管着", tin_box: "家用铁盒", napcat2: "随身携款", napcat: "仅可代花" };
var MONEY_WEEKS = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];
function moneyEditing() {
return !!(Object.keys(S.moneyBalEdit).length || Object.keys(S.moneyAccEdit).length || S.moneyRecForm || S.moneyDebtForm || S.moneySettle);
}
function loadMoney(silent) { return loadAuxPage("ctx/money", "money", "money", renderMoney, silent); }
function moneyPost(body, okMsg, done) { return resourcePost("ctx/money/edit", loadMoney, body, okMsg, done); }
function fmtYuan(n) {
var v = Math.round((Number(n) || 0) * 100) / 100;
return String(v);
}
function moneyDayInfo(dayStr, todayStr) {
var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dayStr || "");
if (!m) { return { main: dayStr || "未标日期", sub: "" }; }
var y = +m[1], mo = +m[2], da = +m[3];
var wk = MONEY_WEEKS[new Date(y, mo - 1, da).getDay()] || "";
var tm = /^(\d{4})-(\d{2})-(\d{2})$/.exec(todayStr || "");
var sameYear = tm ? (+tm[1] === y) : true;
var md = (sameYear ? "" : y + "年") + mo + "月" + da + "日";
if (tm) {
var d0 = Date.UTC(+tm[1], +tm[2] - 1, +tm[3]) / 86400000;
var d1 = Date.UTC(y, mo - 1, da) / 86400000;
var diff = Math.round(d0 - d1);
if (diff === 0) { return { main: "今天", sub: md + " " + wk }; }
if (diff === 1) { return { main: "昨天", sub: md + " " + wk }; }
if (diff === 2) { return { main: "前天", sub: md + " " + wk }; }
}
return { main: md, sub: wk };
}
function renderMoney() {
var box = clear($("moneyBody"));
var d = S.money;
if (!d) {
if (S.moneyErr) { box.appendChild(errState("读取失败", S.moneyErr, function () { loadMoney(); })); }
else { box.appendChild(skeleton("people", ["height:180px", "height:240px"])); }
return;
}
var accs = d.accounts || [];
var debts = d.debts || [];
var openDebts = debts.filter(function (x) { return x.status === "open"; });
$("moneySub").textContent = "日常可花 ¥" + fmtYuan(d.home_and_girls_cash) + " · 总家底 ¥" + fmtYuan(d.total_cash)
+ (openDebts.length ? " · " + openDebts.length + " 笔挂账" : "")
+ (d.today ? " · " + d.today.slice(5) : "");
var stack = h("div", { class: "mstack" });
stack.appendChild(moneyOverviewCard(d, accs));
stack.appendChild(moneyDebtSection(d, accs));
stack.appendChild(moneyRecordSection(d, accs));
stack.appendChild(moneyGuideCard());
box.appendChild(stack);
}
function moneyOverviewCard(d, accs) {
var sec = h("div", { class: "msec" });
var clearFilt = S.moneyAccFilter !== "all" ? h("button", {
class: "tlink", type: "button", text: "显示全部钱袋",
onclick: function () { S.moneyAccFilter = "all"; renderMoney(); }
}) : null;
sec.appendChild(h("div", { class: "msec-h" },
h("div", { class: "msec-t" },
h("h3", { text: "家底与钱袋" }),
h("span", { class: "sub", text: "总家底 ¥" + fmtYuan(d.total_cash) + " 元 · 点任意钱袋筛选下方流水" })),
clearFilt));
var dailyAccs = accs.filter(function (a) { return a.id !== "master"; });
var masterAccs = accs.filter(function (a) { return a.id === "master"; });
var orderedAccs = dailyAccs.concat(masterAccs);
var dailyVal = Math.max(0, Number(d.home_and_girls_cash) || 0);
var masterVal = masterAccs.reduce(function (s, a) { return s + Math.max(0, Number(a.balance) || 0); }, 0);
var rawTotal = Number(d.total_cash) || (dailyVal + masterVal);
var total = Math.max(0.01, rawTotal);
var dailyPct = rawTotal > 0 ? Math.round(dailyVal / total * 100) : 0;
var masterPct = rawTotal > 0 ? Math.max(0, 100 - dailyPct) : 0;
var card = h("div", { class: "mov" });
var bar = h("div", { class: "comp" });
orderedAccs.forEach(function (a) {
var val = Math.max(0, Number(a.balance) || 0);
var pct = rawTotal > 0 ? Math.max(val > 0 ? 1.5 : 0, Math.round(val / total * 1000) / 10) : 0;
if (val > 0) {
bar.appendChild(h("i", {
style: "width:" + pct + "%;background:" + (MONEY_COLORS[a.id] || "var(--c3)"),
title: (a.label || a.id) + " ¥" + fmtYuan(val) + " (" + Math.round(val / total * 100) + "%)"
}));
}
});
card.appendChild(h("div", { class: "mov-top" },
h("div", { class: "mov-kpis" },
h("div", { class: "mov-kpi" },
h("span", { class: "k", text: "日常随时可花（铁盒 + 口袋 · 占 " + dailyPct + "%）" }),
h("span", { class: "v" }, "¥" + fmtYuan(dailyVal), h("small", { text: "元" }))),
masterAccs.length ? h("div", { class: "mov-kpi right" },
h("span", { class: "k", text: (masterAccs[0].label || "主人钱包") + "储备（占 " + masterPct + "%）" }),
h("span", { class: "v sub" }, "¥" + fmtYuan(masterVal), h("small", { text: "元" }))) : null),
bar));
var list = h("div", { class: "maccs" });
orderedAccs.forEach(function (a) {
var isOn = S.moneyAccFilter === a.id;
var balEditing = S.moneyBalEdit[a.id] !== undefined;
var metaEditing = !!S.moneyAccEdit[a.id];
var val = Math.max(0, Number(a.balance) || 0);
var share = rawTotal > 0 ? Math.round(val / total * 100) + "%" : "0%";
var wrap = h("div", { class: "macc-wrap" + (isOn ? " on" : "") });
var btnBal = h("button", { class: "btn quiet sm" + (balEditing ? " on" : ""), type: "button", title: "直接手调该钱袋实际余额" }, icon("edit"), "调余额");
btnBal.addEventListener("click", function (ev) {
ev.stopPropagation();
delete S.moneyAccEdit[a.id];
if (balEditing) { delete S.moneyBalEdit[a.id]; }
else { S.moneyBalEdit[a.id] = { val: String(a.balance || 0), note: "" }; }
renderMoney();
});
var btnMeta = h("button", { class: "btn quiet sm" + (metaEditing ? " on" : ""), type: "button", title: "修改存放位置与用途说明" }, icon("tool"));
btnMeta.addEventListener("click", function (ev) {
ev.stopPropagation();
delete S.moneyBalEdit[a.id];
if (metaEditing) { delete S.moneyAccEdit[a.id]; }
else { S.moneyAccEdit[a.id] = { label: a.label || "", place: a.place || "", note: a.note || "" }; }
renderMoney();
});
var infoEl = h("div", { class: "macc-info", title: (a.place ? "放在 " + a.place : "") + (a.note ? " · " + a.note : "") });
if (a.place) {
infoEl.appendChild(h("span", { class: "plc", text: a.place }));
if (a.note) { infoEl.appendChild(document.createTextNode(" · " + a.note)); }
} else {
infoEl.textContent = a.note || "未填位置与说明";
}
var row = h("div", {
class: "macc",
title: isOn ? "再次点击恢复显示全部钱袋流水" : "点击只看「" + (a.label || a.id) + "」相关流水",
onclick: function () {
S.moneyAccFilter = isOn ? "all" : a.id;
renderMoney();
}
},
h("div", { class: "macc-h" },
h("div", { class: "macc-name" },
h("span", { class: "mswatch", style: "background:" + (MONEY_COLORS[a.id] || "var(--c3)") }),
h("b", { text: a.label || a.id }),
h("span", { class: "macc-role", text: isOn ? "正在筛选流水" : (MONEY_ROLES[a.id] || a.id) })),
h("div", { class: "macc-bal" },
h("b", { text: "¥" + (a.balance_text || fmtYuan(a.balance)) }),
h("span", { text: share }))),
h("div", { class: "macc-sub" },
infoEl,
h("div", { class: "macc-acts" }, btnBal, btnMeta)));
wrap.appendChild(row);
if (balEditing) {
var bState = S.moneyBalEdit[a.id];
var bInp = h("input", { class: "inp num", type: "number", step: "0.01", min: "0", placeholder: "实际余额（元）" });
bInp.value = bState.val; bInp.addEventListener("input", function () { bState.val = bInp.value; });
var bNote = h("input", { class: "inp txt", type: "text", maxlength: "80", placeholder: "校准说明（可不填，自动记一笔校准流水）" });
bNote.value = bState.note; bNote.addEventListener("input", function () { bState.note = bNote.value; });
var bCan = h("button", { class: "btn", type: "button", text: "取消" });
bCan.addEventListener("click", function () { delete S.moneyBalEdit[a.id]; renderMoney(); });
var bOk = h("button", { class: "btn pri", type: "button", text: "保存" });
bOk.addEventListener("click", function () {
var v = Number(bState.val);
if (!isFinite(v) || v < 0) { toast("填个大于等于 0 的数", { err: true }); return; }
bOk.disabled = true;
moneyPost({ action: "set_balance", account: a.id, balance: v, note: bState.note.trim() }, "余额已改好", function () {
delete S.moneyBalEdit[a.id];
}).then(function () { bOk.disabled = false; });
});
wrap.appendChild(h("div", { class: "mpane" },
h("div", { class: "mpane-h" }, h("b", { text: "校准实际余额" }), h("span", { text: "单位：元 · 保存后自动生成差额校准记录" })),
h("div", { class: "mpane-bar" }, bInp, bNote, h("div", { class: "mpane-acts" }, bCan, bOk))));
} else if (metaEditing) {
var ae = S.moneyAccEdit[a.id];
var eLbl = h("input", { class: "inp", type: "text", maxlength: "20" });
eLbl.value = ae.label; eLbl.addEventListener("input", function () { ae.label = eLbl.value; });
var ePlc = h("input", { class: "inp", type: "text", maxlength: "60" });
ePlc.value = ae.place; ePlc.addEventListener("input", function () { ae.place = ePlc.value; });
var eNot = h("input", { class: "inp", type: "text", maxlength: "160" });
eNot.value = ae.note; eNot.addEventListener("input", function () { ae.note = eNot.value; });
var aCan = h("button", { class: "btn", type: "button", text: "取消" });
aCan.addEventListener("click", function () { delete S.moneyAccEdit[a.id]; renderMoney(); });
var aSave = h("button", { class: "btn pri", type: "button", text: "保存" });
aSave.addEventListener("click", function () {
aSave.disabled = true;
moneyPost({ action: "edit_account", account: a.id, label: ae.label.trim(), place: ae.place.trim(), note: ae.note.trim() }, "说明已保存", function () {
delete S.moneyAccEdit[a.id];
}).then(function () { aSave.disabled = false; });
});
wrap.appendChild(h("div", { class: "mpane" },
h("div", { class: "mpane-h" }, h("b", { text: "修改钱袋位置与说明" })),
h("div", { class: "mpane-grid" },
h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "名字" }), eLbl),
h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "在哪放着" }), ePlc),
h("label", { class: "wfld wide" }, h("span", { class: "wfld-l", text: "用途说明" }), eNot)),
h("div", { class: "mpane-foot" }, aCan, aSave)));
}
list.appendChild(wrap);
});
card.appendChild(list);
sec.appendChild(card);
return sec;
}
function moneyGuideCard() {
var det = h("details", { class: "mguide-card", open: S.moneyGuideOpen },
h("summary", null, icon("chev"), "小镇物价与用钱规矩参考"),
h("dl", { class: "mguide-dl" },
h("dt", { text: "日常吃食" }),
h("dd", { text: "海鱼 6~15 · 蔬菜豆腐 3~8 · 五斤米面 15~25 · 食用油 20~35 · 小吃 5~15" }),
h("dt", { text: "燃料大件" }),
h("dd", { text: "干柴 10~20 · 闷炭 15~30 · 煤油 18~30 · 澡堂 6~10 · 棉衣 35~60 · 棉被 20~40" }),
h("dt", { text: "赚钱门路" }),
h("dd", { text: "零工修物 10~35 · 卖废铁铜 15~120 · 打捞委单 30~150 · 福记寄卖 200~800" }),
h("dt", { text: "携带权责" }),
h("dd", { text: "出门摸不到铁盒（须先取现），大头钱包须主人发话，50 元以上进账习惯上交" })));
det.addEventListener("toggle", function () { S.moneyGuideOpen = det.open; });
return det;
}
function moneyAccSelect(accs, val, onChange, cls) {
var sel = h("select", { class: "inp" + (cls ? " " + cls : "") });
accs.forEach(function (a) { sel.appendChild(h("option", { value: a.id, text: a.label + " (¥" + fmtYuan(a.balance) + ")", selected: a.id === val })); });
sel.addEventListener("change", function () { onChange(sel.value); });
return sel;
}
function moneyRecordForm(accs) {
var f = S.moneyRecForm;
var box = h("div", { class: "mrec-panel" },
h("div", { class: "mpane-h" }, h("b", { text: "记一笔进出或互转" }), h("span", { text: "直接写进账本并同步钱袋余额" })));
var kindSeg = h("div", { class: "seg" });
[["transfer", "存取互转"], ["spend", "花钱支出"], ["earn", "进账收入"], ["adjust", "差额调账"]].forEach(function (pair) {
kindSeg.appendChild(h("button", {
type: "button", class: f.kind === pair[0] ? "on" : "", text: pair[1],
onclick: function () { f.kind = pair[0]; renderMoney(); }
}));
});
box.appendChild(h("div", { class: "mrec-kinds" }, kindSeg));
var grid = h("div", { class: "mpane-grid" });
var amtInp = h("input", { class: "inp", type: "number", step: "0.01", placeholder: f.kind === "adjust" ? "可填正负数（元）" : "金额（元）" });
amtInp.value = f.amount; amtInp.addEventListener("input", function () { f.amount = amtInp.value; });
var atInp = h("input", { class: "inp", type: "text", maxlength: "20", placeholder: "留空取当前时间" });
atInp.value = f.at; atInp.addEventListener("input", function () { f.at = atInp.value; });
if (f.kind === "transfer") {
grid.appendChild(h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "从哪拿出" }),
moneyAccSelect(accs, f.from_account, function (v) { f.from_account = v; })));
grid.appendChild(h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "放到哪去" }),
moneyAccSelect(accs, f.to_account, function (v) { f.to_account = v; })));
grid.appendChild(h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "金额（元）" }), amtInp));
grid.appendChild(h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "时间", title: "格式 YYYY-MM-DD HH:MM，留空默认当前时间" }, h("span", { class: "n", text: "选填" })), atInp));
} else {
grid.appendChild(h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "哪个钱袋" }),
moneyAccSelect(accs, f.account, function (v) { f.account = v; })));
grid.appendChild(h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "金额（元）" }), amtInp));
var cpInp = h("input", { class: "inp", type: "text", maxlength: "40", placeholder: "摊铺或对方（可选）" });
cpInp.value = f.counterparty; cpInp.addEventListener("input", function () { f.counterparty = cpInp.value; });
grid.appendChild(h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "对方" }), cpInp));
grid.appendChild(h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "时间" }, h("span", { class: "n", text: "选填" })), atInp));
}
var wInp = h("input", { class: "inp", type: "text", maxlength: "120", placeholder: "例如：主人往铁盒补两百块家用 / 集市买两条海鱼" });
wInp.value = f.what; wInp.addEventListener("input", function () { f.what = wInp.value; });
grid.appendChild(h("label", { class: "wfld wide" }, h("span", { class: "wfld-l", text: "事由说明" }), wInp));
box.appendChild(grid);
var stop = function () { S.moneyRecForm = null; };
var can = h("button", { class: "btn", type: "button", text: "取消" });
can.addEventListener("click", function () { stop(); renderMoney(); });
var save = h("button", { class: "btn pri", type: "button", text: "记入账本" });
save.addEventListener("click", function () {
var amt = Number(f.amount);
if (!isFinite(amt) || (f.kind !== "adjust" && amt <= 0) || (f.kind === "adjust" && amt === 0)) { toast("填写合法金额", { err: true }); return; }
if (f.kind === "transfer" && f.from_account === f.to_account) { toast("转出和转入不能是同一个钱袋", { err: true }); return; }
save.disabled = true;
moneyPost({
action: "add_record", kind: f.kind, account: f.account, from_account: f.from_account, to_account: f.to_account,
amount: amt, counterparty: f.counterparty.trim(), what: f.what.trim(), at: f.at.trim()
}, "已记账", stop).then(function () { save.disabled = false; });
});
box.appendChild(h("div", { class: "mpane-foot" }, can, save));
return box;
}
function moneyDebtRow(x, accs, container) {
var open = x.status === "open";
var isPay = x.direction === "payable";
var dirTxt = isPay ? "我方赊欠" : "待收对方";
var rem = x.remaining !== undefined ? x.remaining : x.amount;
var hasAmt = Number(rem || 0) > 0;
var amtTxt = hasAmt ? ((isPay ? "-¥" : "+¥") + fmtYuan(rem)) : "待估";
var amtCls = !open ? "neu" : (!hasAmt ? "warn" : (isPay ? "neg" : "pos"));
var settling = open && S.moneySettle && S.moneySettle.id === x.id;
var item = h("div", { class: "md-item" });
var row = h("div", { class: "mdrow" + (open ? "" : " off") });
var subItems = [h("span", { text: "#" + x.id })];
if (x.about) { subItems.push(h("span", { text: x.about })); }
if (!open) { subItems.push(h("span", { text: "已结清" })); }
row.appendChild(h("div", { class: "md-main" },
h("div", { class: "md-top" },
h("span", { class: "mswatch", style: "background:" + (!open ? "var(--t4)" : (isPay ? "var(--danger)" : "var(--ok)")) }),
h("span", { class: "md-cp", text: x.counterparty || "未填对方" }),
h("span", { class: "md-dir", text: dirTxt })),
h("div", { class: "md-sub" }, subItems)));
var right = h("div", { class: "md-r" },
h("span", { class: "md-amt " + amtCls, text: amtTxt }));
if (open) {
var stBtn = h("button", { class: "btn sm" + (settling ? " armed" : ""), type: "button" }, isPay ? "还款" : "收款");
stBtn.addEventListener("click", function () {
if (settling) { S.moneySettle = null; }
else { S.moneySettle = { id: x.id, account: isPay ? "tin_box" : "master", amount: hasAmt ? String(rem) : "", what: "" }; }
renderMoney();
});
right.appendChild(stBtn);
}
var delBtn = h("button", { class: "btn quiet sm danger md-del", type: "button", title: "删除该笔挂账" }, icon("trash"));
armed(delBtn, "确认删除", function () { moneyPost({ action: "delete_debt", id: x.id }, "已删除"); });
right.appendChild(delBtn);
row.appendChild(right);
item.appendChild(row);
if (settling) {
var sf = S.moneySettle;
var accSel = moneyAccSelect(accs, sf.account, function (v) { sf.account = v; }, "sel");
var sa = h("input", { class: "inp txt", type: "number", step: "0.01", placeholder: "结算金额（元，留空全额结清）" });
sa.value = sf.amount; sa.addEventListener("input", function () { sf.amount = sa.value; });
var sc = h("button", { class: "btn", type: "button", text: "取消" });
sc.addEventListener("click", function () { S.moneySettle = null; renderMoney(); });
var sok = h("button", { class: "btn pri", type: "button", text: "确认结账" });
sok.addEventListener("click", function () {
var rawAmt = String(sf.amount == null ? "" : sf.amount).trim();
var amt = null;
if (rawAmt !== "") {
amt = Number(rawAmt);
if (!isFinite(amt) || amt <= 0) {
toast("结算金额必须大于 0（留空表示全额结清）", { err: true });
return;
}
}
sok.disabled = true;
moneyPost({ action: "settle_debt", id: x.id, account: sf.account, amount: amt }, "已结账", function () {
S.moneySettle = null;
}).then(function () { sok.disabled = false; });
});
item.appendChild(h("div", { class: "mpane" },
h("div", { class: "mpane-h" },
h("b", { text: (isPay ? "还清赊账：" : "收回待收：") + (x.counterparty || "#" + x.id) }),
h("span", { text: isPay ? "选择付款钱袋与实际金额" : "选择收款钱袋与实际金额" })),
h("div", { class: "mpane-bar" }, accSel, sa, h("div", { class: "mpane-acts" }, sc, sok))));
}
container.appendChild(item);
}
function moneyDebtSection(d, accs) {
var debts = d.debts || [];
var openDebts = debts.filter(function (x) { return x.status === "open"; });
var pastDebts = debts.filter(function (x) { return x.status !== "open"; });
var sec = h("div", { class: "msec" });
var addBtn = h("button", { class: "btn sm", type: "button" }, S.moneyDebtForm ? null : icon("plus"), S.moneyDebtForm ? "收起" : "记挂账");
addBtn.addEventListener("click", function () {
S.moneyDebtForm = S.moneyDebtForm ? null : { direction: "payable", counterparty: "", amount: "", about: "" };
renderMoney();
});
sec.appendChild(h("div", { class: "msec-h" },
h("div", { class: "msec-t" },
h("h3", { text: "赊账与待收" }),
h("span", { class: "sub" + (openDebts.length ? " warn" : ""), text: openDebts.length ? openDebts.length + " 笔未结" : "无未结挂账" })),
addBtn));
var card = h("div", { class: "mdebts" });
if (S.moneyDebtForm) {
var df = S.moneyDebtForm;
var dSel = h("select", { class: "inp" });
[["payable", "我方赊欠别人"], ["receivable", "待收对方款（如寄卖）"]].forEach(function (pair) {
dSel.appendChild(h("option", { value: pair[0], text: pair[1], selected: pair[0] === df.direction }));
});
dSel.addEventListener("change", function () { df.direction = dSel.value; });
var dcp = h("input", { class: "inp", type: "text", maxlength: "40", placeholder: "对方（杂货铺 / 福记旧物行）" });
dcp.value = df.counterparty; dcp.addEventListener("input", function () { df.counterparty = dcp.value; });
var damt = h("input", { class: "inp", type: "number", step: "0.01", placeholder: "0 表示待估" });
damt.value = df.amount; damt.addEventListener("input", function () { df.amount = damt.value; });
var dab = h("input", { class: "inp", type: "text", maxlength: "120", placeholder: "说明（如：赊了一瓶酱油）" });
dab.value = df.about; dab.addEventListener("input", function () { df.about = dab.value; });
var dcan = h("button", { class: "btn", type: "button", text: "取消" });
dcan.addEventListener("click", function () { S.moneyDebtForm = null; renderMoney(); });
var dsav = h("button", { class: "btn pri", type: "button", text: "添加" });
dsav.addEventListener("click", function () {
if (!df.counterparty.trim()) { toast("填写对方名称", { err: true }); return; }
dsav.disabled = true;
moneyPost({ action: "add_debt", direction: df.direction, counterparty: df.counterparty.trim(), amount: Number(df.amount || 0), about: df.about.trim() }, "已添加", function () {
S.moneyDebtForm = null;
}).then(function () { dsav.disabled = false; });
});
card.appendChild(h("div", { class: "mpane" },
h("div", { class: "mpane-h" }, h("b", { text: "新记挂账 / 待收" })),
h("div", { class: "mpane-grid" },
h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "类型" }), dSel),
h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "对方" }), dcp),
h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "金额（元）" }), damt),
h("label", { class: "wfld" }, h("span", { class: "wfld-l", text: "说明" }), dab)),
h("div", { class: "mpane-foot" }, dcan, dsav)));
}
if (openDebts.length) {
var openRows = h("div", { class: "md-list" });
openDebts.forEach(function (x) { moneyDebtRow(x, accs, openRows); });
card.appendChild(openRows);
} else if (!S.moneyDebtForm) {
card.appendChild(h("div", { class: "mempty", text: "眼下没有未结清的赊账或待收款。" }));
}
if (pastDebts.length) {
var pastWrap = h("div", { class: "md-past" });
var foldBtn = h("button", {
class: "addlink fold" + (S.moneyShowSettled ? " open" : ""),
type: "button",
onclick: function () { S.moneyShowSettled = !S.moneyShowSettled; renderMoney(); }
}, icon("chev"), "已结清 " + pastDebts.length + " 笔");
pastWrap.appendChild(foldBtn);
if (S.moneyShowSettled) {
var pastRows = h("div", { class: "md-list md-past-list" });
pastDebts.forEach(function (x) { moneyDebtRow(x, accs, pastRows); });
pastWrap.appendChild(pastRows);
}
card.appendChild(pastWrap);
}
sec.appendChild(card);
return sec;
}
function drawMoneyRecords(d, listHost, sumHost) {
clear(listHost);
clear(sumHost);
var all = d.records || [];
var q = (S.moneyQ || "").trim();
var ql = q.toLowerCase();
var isFiltered = S.moneyAccFilter !== "all" || S.moneyKindFilter !== "all" || !!ql;
var recs = all.filter(function (r) {
if (S.moneyAccFilter !== "all") {
if (r.account !== S.moneyAccFilter && r.from_account !== S.moneyAccFilter && r.to_account !== S.moneyAccFilter) { return false; }
}
if (S.moneyKindFilter !== "all" && r.kind !== S.moneyKindFilter) { return false; }
if (ql) {
var hay = [r.what, r.counterparty, r.account_label, r.from_label, r.to_label, r.who_label, r.at].join(" ").toLowerCase();
if (hay.indexOf(ql) < 0) { return false; }
}
return true;
});
if (isFiltered) {
sumHost.hidden = false;
var earnSum = 0, spendSum = 0, transCnt = 0;
recs.forEach(function (r) {
var amt = Math.abs(Number(r.amount) || 0);
if (r.kind === "earn") { earnSum += amt; }
else if (r.kind === "spend") { spendSum += amt; }
else if (r.kind === "transfer") { transCnt += 1; }
});
var nums = h("div", { class: "nums" }, h("span", { text: "筛选出 " + recs.length + " 笔" }));
if (earnSum > 0) { nums.appendChild(h("span", { class: "pos", text: "进账 +¥" + fmtYuan(earnSum) })); }
if (spendSum > 0) { nums.appendChild(h("span", { class: "neg", text: "花销 -¥" + fmtYuan(spendSum) })); }
if (transCnt > 0) { nums.appendChild(h("span", { text: "互转 " + transCnt + " 笔" })); }
var rst = h("button", {
class: "tlink", type: "button", text: "清除筛选",
onclick: function () { S.moneyAccFilter = "all"; S.moneyKindFilter = "all"; S.moneyQ = ""; renderMoney(); }
});
sumHost.appendChild(nums);
sumHost.appendChild(rst);
} else {
sumHost.hidden = true;
}
if (!recs.length) {
listHost.appendChild(h("div", { class: "pc" },
h("div", { class: "muted", style: "font-size:13px", text: all.length ? "当前筛选条件下没有匹配的流水记录。" : "还没有收支流水记录。" })));
return;
}
var showList = S.moneyShowAll ? recs : recs.slice(0, 60);
var dayOrder = [], dayMap = {};
showList.forEach(function (r) {
var dayKey = (r.at || "").slice(0, 10) || "未标日期";
if (!dayMap[dayKey]) {
dayMap[dayKey] = { key: dayKey, list: [], earn: 0, spend: 0, trans: 0 };
dayOrder.push(dayKey);
}
var g = dayMap[dayKey];
g.list.push(r);
var amt = Math.abs(Number(r.amount) || 0);
if (r.kind === "earn") { g.earn += amt; }
else if (r.kind === "spend") { g.spend += amt; }
else if (r.kind === "transfer") { g.trans += 1; }
});
var daysWrap = h("div", { class: "mdays" });
dayOrder.forEach(function (dk) {
var g = dayMap[dk];
var info = moneyDayInfo(dk, d.today);
var sumParts = [];
if (g.earn > 0) { sumParts.push(h("span", { class: "pos", text: "进 +¥" + fmtYuan(g.earn) })); }
if (g.spend > 0) { sumParts.push(h("span", { class: "neg", text: "支 -¥" + fmtYuan(g.spend) })); }
if (!sumParts.length && g.trans > 0) { sumParts.push(h("span", { text: "互转 " + g.trans + " 笔" })); }
if (!sumParts.length) { sumParts.push(h("span", { text: g.list.length + " 笔" })); }
var dayCard = h("div", { class: "mday-card" });
g.list.forEach(function (r) {
var k = r.kind;
var numAmt = Number(r.amount) || 0;
var sign = k === "earn" ? "+" : (k === "spend" ? "-" : (k === "adjust" && numAmt > 0 ? "+" : (k === "adjust" && numAmt < 0 ? "-" : "")));
var dispAmt = k === "adjust" ? fmtYuan(Math.abs(numAmt)) : (r.amount_text || fmtYuan(Math.abs(numAmt)));
var amtCls = (k === "earn" || (k === "adjust" && numAmt > 0)) ? "pos"
: ((k === "spend" || (k === "adjust" && numAmt < 0)) ? "neg" : (k === "transfer" ? "mid" : "neu"));
var kindNote = k === "transfer" ? "互转" : (k === "adjust" ? (r.kind_label || "校准") : "");
var isTrans = k === "transfer";
var whereAcc = isTrans ? ((r.from_label || r.from_account) + " → " + (r.to_label || r.to_account)) : (r.account_label || r.account || "");
var srcName = r.source === "web" ? "网页" : (r.source === "recorder" ? "对话" : (r.source === "world" || r.source === "step" ? "世界线" : (r.source === "init" ? "初始" : (r.source || ""))));
var whatText = r.what || r.counterparty || whereAcc || (r.kind_label || k);
var metas = [];
var addMeta = function (el) {
if (metas.length) { metas.push(h("span", { class: "sep", text: "·" })); }
metas.push(el);
};
if (whereAcc && whereAcc !== whatText) {
addMeta(h("span", { class: isTrans ? "flow" : "", text: whereAcc }));
}
if (r.counterparty && r.counterparty !== whatText) {
addMeta(h("span", { text: r.counterparty }));
}
if (r.who_label) { addMeta(h("span", { text: "经手 " + r.who_label })); }
if (srcName) { addMeta(h("span", { text: srcName })); }
if (r.wl) {
addMeta(h("button", {
class: "tlink", type: "button", text: "世界线 " + r.wl.slice(5),
onclick: function () { var p = String(r.wl).split("/"); openWorldEntry(p[0], p[1], r.who); }
}));
}
var whatEl = h("div", { class: "mrow-what" });
setHL(whatEl, whatText, q);
var timeTxt = (r.at || "").length >= 16 ? r.at.slice(11, 16) : ((r.at || "").slice(5) || "--:--");
var amtEl = h("div", { class: "mrow-amt " + amtCls },
kindNote ? h("i", { text: kindNote }) : null,
sign + "¥" + dispAmt);
var del = h("button", {
class: "btn quiet sm danger mrow-acts", type: "button",
title: r.wl_key && r.source === "world" ? "作废该世界线流水" : "删除并回退对应余额"
}, icon("trash"));
armed(del, r.wl_key && r.source === "world" ? "作废" : "回退删除", function () {
moneyPost({ action: "delete_record", id: r.id, revert: true }, "已处理");
});
dayCard.appendChild(h("div", { class: "mrow" },
h("div", { class: "mrow-at", text: timeTxt }),
h("div", { class: "mrow-body" }, whatEl, metas.length ? h("div", { class: "mrow-meta" }, metas) : null),
amtEl,
del));
});
daysWrap.appendChild(h("div", { class: "mday" },
h("div", { class: "mday-h" },
h("div", { class: "mday-d" }, info.main, info.sub ? h("small", { text: info.sub }) : null),
h("div", { class: "mday-s" }, sumParts)),
dayCard));
});
listHost.appendChild(daysWrap);
if (recs.length > 60) {
var more = h("button", {
class: "addlink", style: "margin-top:14px", type: "button",
text: S.moneyShowAll ? "收起较早流水（只显示最近 60 笔）" : "展开其余 " + (recs.length - 60) + " 笔较早流水"
});
more.addEventListener("click", function () { S.moneyShowAll = !S.moneyShowAll; drawMoneyRecords(d, listHost, sumHost); });
listHost.appendChild(more);
}
}
function moneyRecordSection(d, accs) {
var all = d.records || [];
var sec = h("div", { class: "msec" });
var addRecBtn = h("button", { class: S.moneyRecForm ? "btn sm" : "btn pri sm", type: "button" },
S.moneyRecForm ? null : icon("plus"),
S.moneyRecForm ? "收起记账" : "记一笔");
addRecBtn.addEventListener("click", function () {
S.moneyRecForm = S.moneyRecForm ? null : {
kind: "transfer", from_account: "master",
to_account: S.moneyAccFilter !== "all" && S.moneyAccFilter !== "master" ? S.moneyAccFilter : "tin_box",
account: S.moneyAccFilter !== "all" ? S.moneyAccFilter : "tin_box",
amount: "", counterparty: "", what: "", at: ""
};
renderMoney();
});
sec.appendChild(h("div", { class: "msec-h" },
h("div", { class: "msec-t" },
h("h3", { text: "收支账本" }),
h("span", { class: "sub", text: all.length ? "共 " + all.length + " 笔 · 删流水默认回退余额" : "暂无流水" })),
addRecBtn));
if (S.moneyRecForm) {
sec.appendChild(moneyRecordForm(accs));
}
var hasAdjust = S.moneyKindFilter === "adjust" || all.some(function (r) { return r.kind === "adjust"; });
var kindOpts = [["all", "全部"], ["earn", "进账"], ["spend", "花销"], ["transfer", "互转"]];
if (hasAdjust) { kindOpts.push(["adjust", "调账"]); }
var filt = h("div", { class: "mfilt" });
var kindSeg = h("div", { class: "seg" });
kindOpts.forEach(function (pair) {
kindSeg.appendChild(h("button", {
type: "button", class: S.moneyKindFilter === pair[0] ? "on" : "", text: pair[1],
onclick: function () { S.moneyKindFilter = pair[0]; renderMoney(); }
}));
});
var accSel = h("select", { class: "inp mfilt-acc", title: "按钱袋筛选流水" });
accSel.appendChild(h("option", { value: "all", text: "全部钱袋", selected: S.moneyAccFilter === "all" }));
accs.forEach(function (a) {
accSel.appendChild(h("option", { value: a.id, text: a.label || a.id, selected: S.moneyAccFilter === a.id }));
});
accSel.addEventListener("change", function () { S.moneyAccFilter = accSel.value; renderMoney(); });
var sumHost = h("div", { class: "mfilt-sum", hidden: true });
var listHost = h("div");
var sInp = h("input", { class: "inp", type: "text", placeholder: "搜事由、对方或经手人…", autocomplete: "off" });
sInp.value = S.moneyQ || "";
var sClr = h("button", { class: "clr", type: "button", title: "清除搜索", hidden: !S.moneyQ }, icon("x"));
sInp.addEventListener("input", function () {
S.moneyQ = sInp.value;
sClr.hidden = !S.moneyQ;
drawMoneyRecords(d, listHost, sumHost);
});
sClr.addEventListener("click", function () {
S.moneyQ = "";
sInp.value = "";
sClr.hidden = true;
drawMoneyRecords(d, listHost, sumHost);
sInp.focus();
});
var searchWrap = document.createElement("span");
searchWrap.innerHTML = '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/></svg>';
var searchLbl = h("label", { class: "search" }, searchWrap.firstChild, sInp, sClr);
filt.appendChild(kindSeg);
filt.appendChild(accSel);
filt.appendChild(searchLbl);
sec.appendChild(filt);
sec.appendChild(sumHost);
sec.appendChild(listHost);
drawMoneyRecords(d, listHost, sumHost);
return sec;
}
$("moneyRefresh").addEventListener("click", function () { loadMoney().then(function () { if (!S.moneyErr) { toast("已刷新"); } }); });
function edBox(wk, title, meta, right) {
return h("div", { class: "wform ed", "data-wk": wk || null },
h("div", { class: "ed-h" },
h("span", { class: "t", text: title }),
meta ? h("span", { class: "m", text: meta, title: meta }) : null,
right ? h("span", { class: "r", text: right }) : null));
}
function edSec(kids) { return h("div", { class: "ed-sec" }, kids); }
function edProps() { return h("div", { class: "ed-props" }); }
function edRow(grid, label, value, tip) {
grid.appendChild(h("div", { class: "ed-k", title: tip || null, text: label }));
grid.appendChild(h("div", { class: "ed-v" }, value));
return grid;
}
function edInput(val, ph, onInput, opt) {
opt = opt || {};
var cls = "gi" + (opt.cls ? " " + opt.cls : "");
var inp = opt.area
? h("textarea", { class: cls, rows: 1, placeholder: ph || "", "data-fit": String(opt.max || 260), "data-autofocus": opt.focus ? "1" : null })
: h("input", { class: cls, type: "text", placeholder: ph || "", "data-autofocus": opt.focus ? "1" : null });
inp.value = val === undefined || val === null ? "" : String(val);
if (!opt.auto) {
inp.addEventListener("input", function () { onInput(inp.value); if (opt.area) { worldFit(inp); } });
return inp;
}
var mir = h("span", { class: "mir" + (opt.cls ? " " + opt.cls : ""), "aria-hidden": "true" });
var sync = function () { mir.textContent = inp.value || inp.placeholder || " "; };
sync();
inp.addEventListener("input", function () { sync(); onInput(inp.value); });
return h("span", { class: "ed-auto" }, mir, inp);
}
function edChips(opts, val, onPick) {
var wrap = h("div", { class: "ed-chips", role: "radiogroup" });
var all = [];
opts.forEach(function (o) {
if (o.br) { wrap.appendChild(h("span", { class: "br", "aria-hidden": "true" })); }
var on = o.key === val;
var b = h("button", { type: "button", role: "radio", "aria-checked": on ? "true" : "false", title: o.tip || null, text: o.label,
class: "ed-chip" + (o.none ? " none" : "") + (o.end ? " end" : "") + (on ? " on" : "") });
b.addEventListener("click", function () {
all.forEach(function (x) { x.classList.toggle("on", x === b); x.setAttribute("aria-checked", x === b ? "true" : "false"); });
onPick(o.key);
});
all.push(b);
wrap.appendChild(b);
});
return wrap;
}
function edOpts(list, none) {
return (none ? [{ key: "", label: none, none: true }] : []).concat((list || []).map(function (x) { return { key: x, label: x }; }));
}
function edPeople(none) {
return [{ key: "", label: none, none: true }].concat(((S.things && S.things.people) || []).map(function (p) { return { key: p.key, label: p.label }; }));
}
function edSelect(opts, val, onchange) {
var sel = h("select", { class: "gi" + (val ? "" : " empty") });
opts.forEach(function (o) { sel.appendChild(h("option", { value: o.key, text: o.label, selected: o.key === val })); });
sel.addEventListener("change", function () { sel.classList.toggle("empty", !sel.value); onchange(sel.value); });
return sel;
}
function edPopup(wrap, cands, opt, onPick, onClose) {
opt = opt || {};
var q = h("input", { class: "inp", type: "text", placeholder: opt.ph || "搜编号、名字" });
var list = h("div", { class: "ed-pop-l", role: "listbox" });
var pop = h("div", { class: "ed-pop" }, q, list);
var rows = [], hi = 0, done = false;
wrap.appendChild(pop);
function mark() {
Array.prototype.forEach.call(list.children, function (el, i) { el.classList.toggle("hi", i === hi); });
var el = list.children[hi];
if (el && el.scrollIntoView) { el.scrollIntoView({ block: "nearest" }); }
}
function relist() {
var s = q.value.trim().toLowerCase();
rows = cands().filter(function (c) {
return !(opt.skip && opt.skip(c.id)) && !(opt.live && c.ended) && (!s || (c.id + " " + c.name + " " + (c.sub || "")).toLowerCase().indexOf(s) >= 0);
}).slice(0, 100);
list.textContent = "";
if (!rows.length) { list.appendChild(h("div", { class: "ed-pop-e", text: s ? "没有对得上的" : "没有可挑的了" })); }
hi = Math.max(0, Math.min(hi, rows.length - 1));
rows.forEach(function (c, i) {
var b = h("button", { type: "button", role: "option", class: "ed-pop-i" + (i === hi ? " hi" : "") },
h("span", { class: "id", text: c.label || c.id }), h("span", { class: "nm", text: c.name }), c.sub ? h("span", { class: "k", text: c.sub }) : null);
b.addEventListener("mousedown", function (ev) { ev.preventDefault(); });
b.addEventListener("click", function () { pick(c.id); });
list.appendChild(b);
});
}
function close() {
if (done) { return; }
done = true;
pop.remove();
document.removeEventListener("mousedown", off, true);
if (onClose) { onClose(); }
}
function pick(id) {
onPick(id);
if (opt.keep && !done) { q.value = ""; hi = 0; relist(); q.focus(); } else { close(); }
}
function off(ev) { if (!wrap.contains(ev.target)) { close(); } }
q.addEventListener("input", function () { hi = 0; relist(); });
q.addEventListener("keydown", function (ev) {
if (ev.isComposing || ev.keyCode === 229) { return; }
if (ev.key === "Escape") {
ev.preventDefault();
ev.stopPropagation();
close();
if (opt.back) { opt.back(); }
}
else if (ev.key === "ArrowDown") { ev.preventDefault(); hi = Math.min(rows.length - 1, hi + 1); mark(); }
else if (ev.key === "ArrowUp") { ev.preventDefault(); hi = Math.max(0, hi - 1); mark(); }
else if (ev.key === "Enter" && !ev.metaKey && !ev.ctrlKey) { ev.preventDefault(); if (rows[hi]) { pick(rows[hi].id); } }
});
document.addEventListener("mousedown", off, true);
relist();
try { q.focus({ preventScroll: true }); } catch (e) { q.focus(); }
return { close: close, relist: relist };
}
function edPicker(f, field, cands, opt) {
opt = opt || {};
var multi = Array.isArray(f[field]);
var wrap = h("div", { class: "ed-pick" });
var tags = h("div", { class: "ed-tags" });
wrap.appendChild(tags);
var pop = null;
function picked() { return multi ? f[field] : (f[field] ? [f[field]] : []); }
function find(id) { return cands().filter(function (c) { return c.id === id; })[0] || { id: id, name: "", ended: false }; }
function set(id, on) {
if (multi) {
var i = f[field].indexOf(id);
if (on && i < 0) { f[field].push(id); }
if (!on && i >= 0) { f[field].splice(i, 1); }
} else { f[field] = on ? id : ""; }
if (opt.onChange) { opt.onChange(); }
}
function draw() {
tags.textContent = "";
picked().forEach(function (id) {
var c = find(id);
tags.appendChild(h("span", { class: "ed-tag" + (c.ended ? " gone" : ""), title: c.sub || null },
h("span", { class: "id", text: c.label || id }), c.name ? h("span", { class: "nm", text: c.name }) : null,
h("button", { class: "x", type: "button", title: "去掉", "aria-label": "去掉 " + id, onclick: function () {
set(id, false);
draw();
if (pop) { pop.relist(); }
} }, icon("x"))));
});
if (multi || !picked().length) {
tags.appendChild(h("button", { class: "ed-add" + (pop ? " on" : ""), type: "button", "aria-expanded": pop ? "true" : "false",
onclick: function () { if (pop) { pop.close(); } else { open(); } } }, icon("plus"), opt.add || "挑一件"));
}
}
function open() {
pop = edPopup(wrap, cands, {
ph: opt.ph, live: opt.live, keep: multi,
skip: function (id) { return picked().indexOf(id) >= 0; },
back: function () { var add = tags.querySelector(".ed-add"); if (add) { add.focus(); } }
}, function (id) { set(id, true); draw(); }, function () { pop = null; draw(); });
draw();
}
draw();
return wrap;
}
function edMulti(opts, vals, onChange) {
var wrap = h("div", { class: "ed-chips", role: "group" });
var on = {}, all = opts.slice();
(vals || []).forEach(function (v) {
on[v] = true;
if (!all.some(function (o) { return o.key === v; })) { all.push({ key: v, label: v }); }
});
all.forEach(function (o) {
var b = h("button", { type: "button", "aria-pressed": on[o.key] ? "true" : "false", class: "ed-chip" + (on[o.key] ? " on" : ""), text: o.label });
b.addEventListener("click", function () {
on[o.key] = !on[o.key];
b.classList.toggle("on", !!on[o.key]);
b.setAttribute("aria-pressed", on[o.key] ? "true" : "false");
onChange(all.filter(function (x) { return on[x.key]; }).map(function (x) { return x.key; }));
});
wrap.appendChild(b);
});
return wrap;
}
function edWho() {
return ((S.things && S.things.people) || []).map(function (p) { return { key: p.key, label: p.label }; });
}
function byList(by) { return String(by || "").split(",").map(function (x) { return x.trim(); }).filter(Boolean); }
function edFold(ui, k, label, names, summary, build) {
var wrap = h("div", { class: "ed-foldw" });
function draw() {
wrap.textContent = "";
var open = !!ui[k], sum = open ? "" : summary();
wrap.appendChild(h("button", { class: "ed-fold" + (open ? " open" : ""), type: "button", "aria-expanded": open ? "true" : "false",
onclick: function () { ui[k] = !open; draw(); } },
icon("chev"), h("span", { text: label }), open ? null : h("span", { class: "sum" + (sum ? " has" : ""), text: sum || names })));
if (open) {
wrap.appendChild(build());
edFitIn(wrap);
}
}
draw();
return wrap;
}
function edState(f) {
if (!f._ui) { Object.defineProperty(f, "_ui", { value: {}, enumerable: false, configurable: true, writable: true }); }
return f._ui;
}
function edFitIn(el) {
if (el && el.isConnected) { Array.prototype.forEach.call(el.querySelectorAll("textarea[data-fit]"), worldFit); }
}
function dayShift(date, n) {
var ms = worldMs(String(date).slice(0, 10) + " 00:00");
return ms === null ? String(date).slice(0, 10) : new Date(ms + n * 86400000).toISOString().slice(0, 10);
}
var DAY_WORDS = { "前天": -2, "昨天": -1, "今天": 0, "明天": 1, "次日": 1, "第二天": 1 };
function fullTime(text, base, after) {
var s = String(text || "").trim().replace(/：/g, ":").replace("T", " ").replace(/\s+/g, " ");
if (!s) { return ""; }
var shift = null, w = /^(前天|昨天|今天|明天|次日|第二天)\s*/.exec(s);
if (w) { shift = DAY_WORDS[w[1]]; s = s.slice(w[0].length); }
var m = /^(?:(\d{4})[-/.])?(?:(\d{1,2})[-/.](\d{1,2})\s*)?(\d{1,2}):?(\d{2})$/.exec(s);
if (!m || +m[4] > 23 || +m[5] > 59) { return null; }
if (m[2] && (+m[2] < 1 || +m[2] > 12 || +m[3] < 1 || +m[3] > 31)) { return null; }
var clock = pad(m[4]) + ":" + m[5];
var date = m[2] ? (m[1] || String(base).slice(0, 4)) + "-" + pad(m[2]) + "-" + pad(m[3]) : dayShift(base, shift || 0);
var out = date + " " + clock;
if (after && !m[2] && shift === null && out < String(after).slice(0, 16)) { out = dayShift(date, 1) + " " + clock; }
return out;
}
function shortTime(full, base, after, rel) {
var s = String(full || "").slice(0, 16);
if (s.length < 16) { return s; }
var d = s.slice(0, 10), t = s.slice(11, 16);
if (d === base) { return t; }
if (after) {
var next = dayShift(after, 1) === d;
if (next && t < String(after).slice(11, 16)) { return t; }
if (next) { return "次日 " + t; }
}
if (rel && d === dayShift(base, 1)) { return "明天 " + t; }
if (rel && d === dayShift(base, -1)) { return "昨天 " + t; }
if (rel && d === dayShift(base, -2)) { return "前天 " + t; }
return d.slice(0, 4) === String(base).slice(0, 4) ? d.slice(5) + " " + t : s;
}
function rangeText(start, end, base) {
var a = shortTime(start, base);
return end ? a + " – " + shortTime(end, String(start || "").slice(0, 10), start) : a;
}
function parseRange(text, base) {
var s = String(text || "").trim().replace(/：/g, ":");
var m = /^(.*?\d{1,2}:?\d{2})\s*(?:–|—|~|～|→|->|到|至|-)\s*(\S.*)$/.exec(s);
var a = fullTime(m ? m[1] : s, base);
return { start: a, end: !m ? "" : a ? fullTime(m[2], a.slice(0, 10), a) : null };
}
function spanText(a, b) {
var m = Math.round(((worldMs(b) || 0) - (worldMs(a) || 0)) / 60000);
if (!(m > 0)) { return ""; }
return m < 60 ? m + " 分钟" : Math.floor(m / 60) + " 小时" + (m % 60 ? " " + (m % 60) + " 分钟" : "");
}
var ORIGIN_LABELS = {
frame: "活动框架", twist: "插曲", night_twist: "晚上的插曲", together: "两人一起", accident: "意外", foiled: "临时变卦",
pastime: "消遣", idle: "闲着的样子", night_idle: "晚上闲着的样子",
intent: "打算", promise: "约定", rule: "规矩", training: "在练", routine: "作息",
"continue": "接着前面", self: "自己想的", unmatched: "说是抽到的、对不上"
};
var ORIGIN_DRAWN = { frame: 1, twist: 1, night_twist: 1, together: 1, accident: 1, foiled: 1, pastime: 1, idle: 1, night_idle: 1 };
function worldOrigin(e) {
var o = e.origin;
if (e.source !== "step" || !o || !o.kind) { return null; }
var label = ORIGIN_LABELS[o.kind] || o.kind;
var text = o.text && o.kind !== "self" && o.kind !== "routine" && o.kind !== "promise" && o.kind !== "rule" ? "「" + o.text + "」" : "";
return h("span", { class: "tag" + (ORIGIN_DRAWN[o.kind] ? " acc" : ""), title: "补写说这段是照什么写的（抽到的已对照当天抽到的核过）", text: "来源：" + label + text });
}
var WORLD_SRC = { chat: "对话", step: "补写", manual: "手动" };
var WORLD_ERR = { recorder: "记录员", step: "幕间补写", review: "约束复核", loop: "后台循环" };
function worldEditing() {
return Object.keys(S.wEdit).length || Object.keys(S.cEdit).length || Object.keys(S.iEdit).length || Object.keys(S.rEdit).length || Object.keys(S.nEdit).length || Object.keys(S.mEdit).length;
}
var W_MAPS = { e: "wEdit", c: "cEdit", i: "iEdit", r: "rEdit", n: "nEdit", m: "mEdit" };
var W_MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
function worldDraft(f) {
Object.defineProperty(f, "_init", { value: JSON.stringify(f), enumerable: false, configurable: true });
return f;
}
function worldDirty(f) { return !!f && f._init !== undefined && JSON.stringify(f) !== f._init; }
function worldOpenForms() {
var out = [];
Object.keys(W_MAPS).forEach(function (kind) {
var map = S[W_MAPS[kind]];
Object.keys(map).forEach(function (key) { out.push({ kind: kind, key: key, f: map[key] }); });
});
return out;
}
function worldDirtyForm(exceptWk) {
return worldOpenForms().filter(function (x) { return x.kind + ":" + x.key !== exceptWk && worldDirty(x.f); })[0] || null;
}
function worldGuard(exceptWk) {
var dirty = worldDirtyForm(exceptWk);
if (dirty) {
toast("先保存或取消正在改的那一项", { err: true });
worldReveal(dirty.kind + ":" + dirty.key, true);
return false;
}
worldOpenForms().forEach(function (x) { if (x.kind + ":" + x.key !== exceptWk) { delete S[W_MAPS[x.kind]][x.key]; } });
return true;
}
function worldOpen(kind, key, f) {
var wk = kind + ":" + key;
if (!worldGuard(wk)) { return; }
S[W_MAPS[kind]][key] = worldDraft(f);
renderWorld({ key: wk, reveal: true, focus: true });
}
function worldClose(kind, key) {
delete S[W_MAPS[kind]][key];
renderWorld({ key: kind + ":" + key, clamp: true, flash: true });
}
function worldScroller() { return $("worldBody").parentNode; }
function worldItem(wk) {
if (!wk) { return null; }
var q = window.CSS && CSS.escape ? CSS.escape(wk) : String(wk).replace(/["\\]/g, "\\$&");
return $("worldBody").querySelector('[data-wk="' + q + '"]');
}
function worldAnchor(wk, clamp) {
var sc = worldScroller(), top0 = sc.getBoundingClientRect().top;
var el = worldItem(wk);
if (el) {
var t = el.getBoundingClientRect().top - top0;
if (clamp) { t = Math.max(12, Math.min(t, sc.clientHeight - 96)); }
return { key: wk, top: t, alt: [] };
}
if (sc.scrollTop < 2) { return null; }
var list = $("worldBody").querySelectorAll(".w-main [data-wk]");
if (!list.length) { list = $("worldBody").querySelectorAll("[data-wk]"); }
var found = [];
for (var i = 0; i < list.length && found.length < 4; i++) {
var r = list[i].getBoundingClientRect();
if (r.bottom > top0 + 4 && r.top < top0 + sc.clientHeight) { found.push({ key: list[i].getAttribute("data-wk"), top: r.top - top0 }); }
}
return found.length ? { key: found[0].key, top: found[0].top, alt: found.slice(1) } : null;
}
function worldPlace(anchor, toKey) {
if (!anchor) { return toKey ? worldItem(toKey) : null; }
var sc = worldScroller(), top0 = sc.getBoundingClientRect().top;
var tries = (toKey ? [{ key: toKey, top: anchor.top }] : []).concat([{ key: anchor.key, top: anchor.top }], anchor.alt || []);
for (var i = 0; i < tries.length; i++) {
var el = worldItem(tries[i].key);
if (el) { sc.scrollTop += el.getBoundingClientRect().top - top0 - tries[i].top; return el; }
}
return null;
}
function worldReveal(wk, flash) {
var el = worldItem(wk);
if (!el) { return; }
revealIn(worldScroller(), el);
if (flash) { worldFlash(el); }
}
function revealIn(sc, el) {
var r = el.getBoundingClientRect(), top0 = sc.getBoundingClientRect().top;
var top = r.top - top0, bottom = r.bottom - top0, pad = 12, by = 0;
if (top < pad) { by = top - pad; }
else if (bottom > sc.clientHeight - pad) { by = Math.min(bottom - (sc.clientHeight - pad), top - pad); }
if (Math.abs(by) > 1) { sc.scrollTo({ top: sc.scrollTop + by, behavior: "smooth" }); }
}
function worldFlash(el) {
if (!el) { return; }
el.classList.remove("wflash");
void el.offsetWidth;
el.classList.add("wflash");
setTimeout(function () { el.classList.remove("wflash"); }, 2000);
}
function worldFit(ta) {
var max = +ta.getAttribute("data-fit") || 260;
ta.style.height = "auto";
ta.style.height = Math.min(ta.scrollHeight + 2, max) + "px";
}
function loadWorld(silent, opts) {
opts = opts || {};
var wantLifted = !!(opts.includeLifted || S.worldShowLifted);
if (S.worldLoading && !(opts.includeLifted && S.world && !S.world.has_lifted)) { return Promise.resolve(); }
S.worldLoading = true;
var reqDate = S.worldDate || "";
var params = {};
if (reqDate) { params.date = reqDate; }
if (wantLifted) { params.include_lifted = 1; }
return api("ctx/world", params).then(function (d) {
S.worldLoading = false;
var sig = (d && typeof d._ver === "string" && d._ver) ? d._ver : dataSig(Object.assign({}, d, { now: "" }));
var changed = (sig !== S.vSig.world);
S.world = d;
var serverMs = worldMs(d.now);
S.worldOffset = serverMs === null ? 0 : serverMs - Date.now();
S.worldLoadedAt = Date.now();
S.worldErr = "";
S.vAt.world = Date.now();
S.vSig.world = sig;
delete S.vDirty.world;
if (d && d.date) {
S.worldCache[d.date] = { data: d, at: Date.now(), sig: sig };
if (d.date === d.today && !d.has_lifted) { swr.set("world_" + d.date, d); }
}
(d.bots || []).forEach(function (bot) { if (bot.key) { S.labels[bot.key] = bot.label; } });
if (!S.worldDate) { S.worldDate = d.date; }
var running = (d.status && d.status.running) || [];
if (S.worldBusy && running.indexOf(S.worldBusy) < 0) {
if (!LIVE.on) { toast((RUN_LABEL[S.worldBusy] || S.worldBusy) + "跑完了"); }
S.worldBusy = "";
clearTimeout(S.worldRunT);
} else if (!S.worldBusy && running.length) {
S.worldBusy = running[0];
worldRunWatch();
}
if (changed) { renderSide(); }
if (S.view === "world" && (changed || !S.vDom.world || S.vRenderedSig.world !== sig || S.worldFocus || S.worldToNow)) {
renderWorld({ loaded: true });
S.vDom.world = true;
S.vRenderedSig.world = sig;
}
}).catch(function (e) {
S.worldLoading = false;
S.worldErr = errMsg(e);
renderSide();
if (S.view === "world") { renderWorld({ loaded: true }); }
if (!silent && S.view === "world") { toast("世界线读取失败：" + S.worldErr, { err: true }); }
});
}
function worldPost(body, okMsg, done, focus) {
if (focus) { focus.at = Date.now(); }
return post("ctx/world/edit", body).then(function (r) {
if (r && r.ok === false) {
toast("没改成：可能这一条已经不在了，或者被更权威的记录挡住了（手动 > 对话 > 补写）", { err: true });
if (focus) { S.worldFocus = { from: focus.from, to: focus.from, at: Date.now() }; }
return loadWorld(true);
}
if (done) { done(); }
if (okMsg) { toast(okMsg); }
if (focus) { S.worldFocus = focus; }
if (S.things) { loadThings(true); }
return loadWorld(true);
}).catch(function (e) {
toast("没保存：" + errMsg(e), { err: true });
});
}
var RUN_LABEL = { recorder: "记录员", step: "幕间补写", review: "约束复核" };
function worldRun(what, opts) {
if (S.worldBusy) { return; }
var payload = { what: what };
var label = RUN_LABEL[what] || what;
if (what === "step") {
var hrs = Number((opts && opts.hours) || S.stepHours || 2);
if (!isFinite(hrs) || hrs < 1) { hrs = 2; }
payload.hours = hrs;
label = label + "（" + hrs + "h）";
}
S.worldBusy = what;
renderWorld();
return post("ctx/world/run", payload).then(function (r) {
toast(r && r.running ? label + "已经在跑了，跑完会提示" : label + "开始跑了，跑完会提示");
worldRunWatch();
}).catch(function (e) {
S.worldBusy = "";
renderWorld();
toast(label + "失败：" + errMsg(e), { err: true });
});
}
function worldRunWatch() {
clearTimeout(S.worldRunT);
if (!S.worldBusy) { return; }
S.worldRunT = setTimeout(function () {
if (!LIVE.on && !document.hidden) { loadWorld(true); }
worldRunWatch();
}, 5000);
}
function worldRunDone(r) {
if (!r || !r.what) { return; }
var label = RUN_LABEL[r.what] || r.what;
if (r.error) { toast(label + "失败：" + r.error, { err: true }); }
else if (r.what === "review") {
var lifted = r.lifted || [];
toast(lifted.length ? "约束复核：撤掉了 " + lifted.join("、") : "约束复核：没有要撤的");
} else {
toast(r.ok ? label + "跑完了" : label + "这次没写东西（没有新内容，或者出错了，看上面的错误）");
}
if (S.worldBusy === r.what) { S.worldBusy = ""; clearTimeout(S.worldRunT); }
if (S.view === "world") { renderWorld(); loadWorld(true); }
}
function worldWhoList(d) {
var list = (d.bots || []).map(function (b) { return { key: b.key, label: b.label }; });
list.push({ key: "master", label: "主人" });
return list;
}
function worldLabel(d, key) {
if (key === "master") { return "主人"; }
var hit = (d.bots || []).filter(function (b) { return b.key === key; })[0];
return hit ? hit.label : key;
}
function worldSpan(e, date) {
var s = String(e.start || ""), en = String(e.end || "");
var head = s.slice(0, 10) === date ? s.slice(11, 16) : s.slice(5, 16);
if (e.kind === "event") { return head; }
if (!en) { return head + " 起"; }
return head + "–" + (en.slice(0, 10) === s.slice(0, 10) ? en.slice(11, 16) : en.slice(5, 16));
}
function worldSpanParts(e, date) {
var s = String(e.start || ""), en = String(e.end || "");
var out = { t0: s.slice(11, 16) || s, t1: "", d: s.slice(0, 10) && s.slice(0, 10) !== date ? s.slice(5, 10) + " 起" : "" };
if (e.kind === "event") { return out; }
if (!en) { out.t1 = "起"; return out; }
out.t1 = en.slice(11, 16);
if (en.slice(0, 10) !== s.slice(0, 10)) {
var days = Math.round(((worldMs(en.slice(0, 10) + " 00:00") || 0) - (worldMs(s.slice(0, 10) + " 00:00") || 0)) / 86400000);
out.t1 = (days === 1 ? "次日 " : en.slice(5, 10) + " ") + en.slice(11, 16);
}
return out;
}
function worldFormFoot(box, onCancel, saveText, onSave, isDirty) {
var cancel = h("button", { class: "btn sm", type: "button", text: "取消" });
var save = h("button", { class: "btn pri sm", type: "button", text: saveText });
function doSave() {
if (save.disabled) { return; }
var p = onSave();
if (p && typeof p.then === "function") {
save.disabled = true;
cancel.disabled = true;
save.textContent = saveText + "中…";
p.then(function () { save.disabled = false; cancel.disabled = false; save.textContent = saveText; });
}
}
cancel.addEventListener("click", function () { if (!cancel.disabled) { onCancel(); } });
save.addEventListener("click", doSave);
box.addEventListener("keydown", function (ev) {
if (ev.isComposing || ev.keyCode === 229) { return; }
if (ev.key === "Escape") {
ev.preventDefault();
ev.stopPropagation();
if (cancel.disabled) { return; }
if (isDirty && isDirty()) {
confirmDlg({ title: "放弃这次修改？", body: "改的内容还没保存。", ok: "放弃修改", danger: true }).then(function (ok) { if (ok) { onCancel(); } });
} else { onCancel(); }
}
else if (ev.key === "Enter" && (ev.metaKey || ev.ctrlKey)) { ev.preventDefault(); ev.stopPropagation(); doSave(); }
});
box.appendChild(h("div", { class: "wform-f" },
h("span", { class: "hint" }, h("kbd", { text: "Esc" }), h("span", { text: "取消" }), h("kbd", { text: (W_MAC ? "⌘" : "Ctrl") + " Enter" }), saveText),
cancel, save));
return box;
}
function worldPerson(d) {
var list = worldWhoList(d);
if (!list.some(function (w) { return w.key === S.worldWho; })) { S.worldWho = list[0].key; }
return S.worldWho;
}
function renderWorld(opt) {
opt = opt || {};
var fx = null;
if (opt.loaded) {
if (S.worldFocus && Date.now() - S.worldFocus.at < 30000) { fx = S.worldFocus; }
S.worldFocus = null;
}
var toTop = !!(opt.toTop || S.worldToTop);
S.worldToTop = false;
if (opt.toNow) { S.worldToNow = true; }
var toNow = !!(S.world && S.worldToNow && !fx && !toTop);
if (S.world) { S.worldToNow = false; }
var anchor = S.world && !toTop && !toNow ? worldAnchor(opt.key || (fx && fx.from) || "", !!(opt.clamp || fx)) : null;
worldDraw();
if (!S.world) { return; }
Array.prototype.forEach.call($("worldBody").querySelectorAll("textarea[data-fit]"), worldFit);
worldTick(worldNowMs());
if (toNow) { worldScrollToNow(); return; }
if (toTop) { worldScroller().scrollTop = 0; return; }
var toKey = fx ? (typeof fx.to === "function" ? fx.to(S.world) : fx.to) || "" : "";
var el = worldPlace(anchor, toKey);
if (!el) { return; }
var wk = el.getAttribute("data-wk");
if (opt.reveal || (fx && fx.reveal)) { worldReveal(wk, false); }
if (opt.flash || (fx && !el.classList.contains("wform"))) { worldFlash(el); }
if (opt.focus && !window.matchMedia("(hover: none)").matches) {
var first = el.querySelector(".wform [data-autofocus]") || el.querySelector(".wform input, .wform textarea, .wform select");
if (first) {
try {
first.focus({ preventScroll: true });
if (first.setSelectionRange && first.value) { first.setSelectionRange(first.value.length, first.value.length); }
} catch (e) {   }
}
}
}
function worldDraw() {
var box = clear($("worldBody"));
var d = S.world;
if (!d) {
if (S.worldErr) {
box.appendChild(errState("世界线读取失败", S.worldErr, function () { loadWorld(); }));
} else {
box.appendChild(skeleton("people", ["height:200px", "height:320px"]));
}
return;
}
var st = d.status || {};
$("worldSub").textContent = (st.mode && st.mode !== "live" ? "模式 " + st.mode + " · " : "") +
(st.next_step ? "下次补写 " + String(st.next_step).slice(11, 16) : (st.last_step ? "上次补写 " + String(st.last_step).slice(5) : "还没补写过"));
$("worldStatusBtn").classList.toggle("on", !!S.worldShowStatus);
if (st.mode === "off") {
box.appendChild(h("div", { class: "wtop" }, h("div", { class: "notice" }, h("span", { class: "dot" }),
"世界线是关着的（插件配置「世界线（新架构）」= off）：记录员和补写都不跑，这里只能看以前的记录。")));
}
var errs = Object.keys(st.errors || {});
if (S.worldShowStatus) {
box.appendChild(h("div", { class: "wtop" }, worldStatusSection(d)));
} else if (errs.length) {
box.appendChild(h("div", { class: "wtop" }, h("button", { class: "notice wnote", type: "button", onclick: function () { S.worldShowStatus = true; renderWorld({ toTop: true }); } },
h("span", { class: "dot" }), "后台最近报过错：" + errs.map(function (k) { return WORLD_ERR[k] || k; }).join("、") + "（点这里看）")));
}
var who = worldPerson(d);
renderWorldPeople(d, who);
box.appendChild(worldToolbar(d, who));
if (who !== "master") { box.appendChild(worldJump(d, who)); }
if (who === "master") {
box.appendChild(h("div", { class: "wgrid solo" },
h("div", { class: "w-main" }, worldMasterStatusSection(d), worldTimelineSection(d, who))));
return;
}
var bot = (d.bots || []).filter(function (b) { return b.key === who; })[0] || { key: who, label: worldLabel(d, who) };
box.appendChild(h("div", { class: "wgrid" },
h("div", { class: "w-rules", "data-sec": "rules" }, worldConstraintSection(d, who)),
h("div", { class: "w-intent", "data-sec": "intent" }, worldIntentionSection(d, who), worldCompanionSection(d, who)),
h("div", { class: "w-main" }, worldTimelineSection(d, who)),
h("div", { class: "w-routine", "data-sec": "routine" }, worldSeedSection(d, who), worldRoutineSection(d, bot), worldStepNotesSection(d))));
}
function renderWorldPeople(d, who) {
var box = clear($("worldWhoSwitch"));
var seg = h("div", { class: "seg" });
worldWhoList(d).forEach(function (w) {
var rules = w.key === "master" ? 0 : (d.constraints || []).filter(function (c) { return c.who === w.key && !c.lifted; }).length;
seg.appendChild(h("button", { type: "button", class: who === w.key ? "on" : "", onclick: function () {
if (w.key === S.worldWho || !worldGuard()) { return; }
S.worldWho = w.key;
renderWorld({ toNow: true });
} }, w.label, rules ? h("span", { class: "wcount", text: String(rules) }) : null));
});
box.appendChild(seg);
var fire = h("button", { class: "btn sm" + (who === "master" ? " reserve" : ""), type: "button", title: "立刻让她主动发一条消息（跳过「刚聊过就顺延」）", text: "发主动消息" });
if (who !== "master") {
fire.addEventListener("click", function () {
if (fire.disabled) { return; }
fire.disabled = true;
post("ctx/fire_proactive", { bot: who }).then(function (r) {
toast((r && r.message) || "已排");
}).catch(function (e) {
toast("没排上：" + errMsg(e), { err: true });
}).then(function () { fire.disabled = false; });
});
} else {
fire.disabled = true;
fire.tabIndex = -1;
fire.setAttribute("aria-hidden", "true");
}
box.appendChild(fire);
}
function worldToolbar(d, who) {
var bar = h("div", { class: "wbar" });
var dates = (d.dates || []).slice();
if (dates.indexOf(d.date) < 0) { dates.push(d.date); }
dates.sort().reverse();
var dsel = h("select", { class: "inp" });
dates.forEach(function (x) { dsel.appendChild(h("option", { value: x, text: x + (x === d.today ? "（今天）" : ""), selected: x === d.date })); });
function switchWorldDay(x) {
S.worldDate = x;
S.worldToNow = true;
var hit = S.worldCache[x];
if (hit && hit.data) {
S.world = hit.data;
S.vSig.world = hit.sig || "";
renderWorld({ loaded: true });
S.vDom.world = true;
S.vRenderedSig.world = S.vSig.world;
if (x === d.today || S.vDirty.world || Date.now() - (hit.at || 0) > 300000) {
loadWorld(true);
}
return;
}
loadWorld();
}
dsel.addEventListener("change", function () {
if (!worldGuard()) { dsel.value = d.date; return; }
switchWorldDay(dsel.value);
});
var at = dates.indexOf(d.date);
var older = at >= 0 && at < dates.length - 1 ? dates[at + 1] : "", newer = at > 0 ? dates[at - 1] : "";
function goDay(x) {
if (!x || !worldGuard()) { return; }
switchWorldDay(x);
}
bar.appendChild(h("div", { class: "wdate" },
h("button", { class: "btn ibtn sm", type: "button", title: older ? "前一天（" + older + "）" : "没有更早的了", disabled: !older, onclick: function () { goDay(older); } }, icon("left")),
dsel,
h("button", { class: "btn ibtn sm", type: "button", title: newer ? "后一天（" + newer + "）" : "已经是最新的一天", disabled: !newer, onclick: function () { goDay(newer); } }, icon("right"))));
return bar;
}
function worldStatusSection(d) {
var st = d.status || {};
var sec = h("div", { class: "lsec" }, lsecHead("后台运行", "记录员在每段对话停下来一两分钟后整理；补写在手上那件事快做完时接着写下一段；规矩每天整体复核一次"));
var card = h("div", { class: "pc" });
var lines = h("div", { class: "kvl" });
function kv(k, v) {
lines.appendChild(h("div", null, h("span", { class: "when-b", text: k }), typeof v === "string" ? h("span", { text: v }) : v));
}
var modeText = { live: "live：聊天和主动消息都按世界线", shadow: "shadow：只记录，不影响她们", off: "off：关闭" }[st.mode] || String(st.mode || "");
kv("模式", h("span", { class: "tag" + (st.mode === "live" ? " acc" : ""), text: modeText }));
kv("上次补写", st.last_step ? String(st.last_step).slice(5) : "还没跑过");
kv("下次补写", st.next_step ? String(st.next_step).slice(5) : "没算出来（没人有手上的事）");
if (st.last_step_attempt && String(st.last_step_attempt) > String(st.last_step || "")) {
kv("上次补写没写成", String(st.last_step_attempt).slice(5) + "（隔一阵会从原来的地方重补）");
}
kv("规矩复核", st.last_review ? String(st.last_review).slice(5) + " 复核过" : "还没跑过");
var cur = st.cursors || {};
Object.keys(cur).sort().forEach(function (umo) {
kv("记录员 · " + worldLabel(d, umo.split(":")[0]) + "的对话", cur[umo] ? "整理到 " + String(cur[umo]).slice(5) : "还没整理过");
});
card.appendChild(lines);
var errs = st.errors || {};
var keys = Object.keys(errs);
if (keys.length) {
var eb = h("div", { class: "sub-sec" }, h("div", { class: "slot-l", text: "最近的错误（每类只留最后一次，修好之后不会自动清掉）" }));
keys.forEach(function (k) {
var e = errs[k] || {};
eb.appendChild(h("div", { style: "font-size:13px;color:var(--t2)" },
h("span", { class: "when-b", text: (WORLD_ERR[k] || k) + " " + String(e.at || "").slice(5) }), h("span", { text: e.text || "" })));
});
card.appendChild(eb);
}
var acts = h("div", { class: "pc-f", style: "flex-wrap:wrap;align-items:center" });
var bRec = h("button", { class: "btn sm", type: "button", disabled: !!S.worldBusy, text: S.worldBusy === "recorder" ? "运行中…" : "现在跑一次记录员" });
bRec.addEventListener("click", function () { worldRun("recorder"); });
acts.appendChild(bRec);
var stepGrp = h("span", { style: "display:inline-flex;align-items:center;gap:4px" });
var stepSel = h("select", { class: "inp", title: "本次补写时长", disabled: !!S.worldBusy, style: "width:auto;height:30px;padding:0 8px;font-size:12px" });
[2, 3, 4, 6, 8, 12].forEach(function (hrs) {
stepSel.appendChild(h("option", { value: String(hrs), selected: Number(S.stepHours || 2) === hrs, text: hrs + "h" }));
});
stepSel.addEventListener("change", function () { S.stepHours = Number(stepSel.value) || 2; });
var bStep = h("button", { class: "btn sm", type: "button", disabled: !!S.worldBusy, text: S.worldBusy === "step" ? "运行中…" : "现在接着往下写" });
bStep.addEventListener("click", function () { worldRun("step", { hours: S.stepHours }); });
stepGrp.appendChild(stepSel);
stepGrp.appendChild(bStep);
acts.appendChild(stepGrp);
var bRev = h("button", { class: "btn sm", type: "button", disabled: !!S.worldBusy, text: S.worldBusy === "review" ? "运行中…" : "复核规矩" });
bRev.addEventListener("click", function () { worldRun("review"); });
acts.appendChild(bRev);
acts.appendChild(h("span", { class: "muted", style: "font-size:12px", text: "每点一次都会调一次模型" }));
card.appendChild(acts);
sec.appendChild(card);
return sec;
}
function worldCompDecisions(comp) {
var out = [], seen = {};
var add = function (list) {
(Array.isArray(list) ? list : []).forEach(function (x) {
if (!x || !x.id || seen[x.id]) { return; }
seen[x.id] = true;
out.push(x);
});
};
add(comp && comp.pending_decisions);
add(comp && comp.recent_decisions);
add(comp && comp.decisions);
out.sort(function (a, b) {
var aLive = (a.status === "pending" || a.status === "idea") ? 0 : 1;
var bLive = (b.status === "pending" || b.status === "idea") ? 0 : 1;
if (aLive !== bLive) { return aLive - bLive; }
return Number(b.created_ts || 0) - Number(a.created_ts || 0);
});
return out;
}
var OWNER_SRC = { webhook: "快捷指令", chat: "对话记录", world: "世界线", manual: "手动设置" };
function worldMasterStatusSection(d) {
var owner = (d.companionship && d.companionship.owner) || {};
if (!owner.state && !owner.place && !owner.at) { return null; }
var sec = h("div", { class: "lsec" }, lsecHead("当前状态", "由快捷指令或对话记录实时同步"));
var card = h("div", { class: "pc" });
var lines = h("div", { class: "kvl" });
var kv = function (k, v) { if (v) { lines.appendChild(h("div", null, h("span", { class: "when-b", text: k }), h("span", { text: v }))); } };
var stText = owner.state === "sleeping" ? "睡着" : (owner.state === "awake" ? "醒着" : String(owner.state || ""));
kv("状态", stText);
kv("地点", owner.place || "");
var atBits = [owner.at ? String(owner.at).slice(5, 16) : "", OWNER_SRC[owner.source] || owner.source || ""].filter(Boolean);
kv("更新", atBits.join(" · "));
card.appendChild(lines);
sec.appendChild(card);
return sec;
}
function worldJump(d, who) {
var rules = (d.constraints || []).filter(function (c) { return c.who === who && !c.lifted; }).length;
var intents = (d.intentions || []).filter(function (x) { return x.who === who; }).length;
var comp = d.companionship || {};
var compCnt = worldCompDecisions(comp).filter(function (x) { return x.bot === who && (x.status === "pending" || x.status === "idea"); }).length
+ (comp.notices || []).filter(function (x) { return x.bot === who; }).length;
var bar = h("div", { class: "wjump" });
[["rules", "规矩 " + rules], ["intent", "打算 " + intents], ["comp", "拍板 " + compCnt], ["routine", "作息 · 补写"]].forEach(function (x) {
bar.appendChild(h("button", { class: "chip-t", type: "button", onclick: function () {
var el = $("worldBody").querySelector('[data-sec="' + x[0] + '"]');
if (el) { el.scrollIntoView({ behavior: "smooth", block: "start" }); }
} }, x[1]));
});
return bar;
}
function worldThingIsObj(t) { return t.cat === "item" || /^p\d/i.test(String(t["new"] || t.id || "")); }
function worldThingText(d, t) {
var names = d.thing_names || {};
var id = t["new"] || t.id || "";
var start = t["new"] ? true : false;
var text = (t.what || "") + " " + id + ((t.name || names[id]) ? " " + (t.name || names[id]) : "");
if (t.into) { text += " → " + t.into + (names[t.into] ? " " + names[t.into] : ""); }
if (worldThingIsObj(t)) {
var at = [t.holder ? "交到 " + t.holder + " 手上" : "", t.place, t.state].filter(Boolean).join("，");
if (at) { text += "（" + at + "）"; }
return text;
}
if (t.used) { text += "（用了 " + t.used + "）"; }
else if (t.amount) { text += "（一共 " + t.amount + "）"; }
else if (t.left) { var lv = String(t.left); text += "（" + ((start || lv.indexOf("剩") === 0 || lv.indexOf("还剩") === 0) ? "" : "剩") + lv + "）"; }
return text;
}
function worldThings(d, e) {
var list = e.things || [];
if (!list.length) { return null; }
var done = !!e.end && String(e.end).slice(0, 16) <= String(d.now || "").slice(0, 16);
var nObj = list.filter(worldThingIsObj).length;
var label = !nObj ? "吃的" : nObj === list.length ? "东西" : "吃的和东西";
var box = h("div", { class: "wthings" }, h("span", { class: "wthings-l", text: label }));
list.forEach(function (t) {
var id = t["new"] || t.id;
var obj = worldThingIsObj(t);
box.appendChild(h("button", { class: "tchip", type: "button", title: obj ? "到「家里的东西」看这一件" : "到「家里的吃的」看这一件",
onclick: function () { openThings(id, obj ? "item" : "food"); } }, worldThingText(d, t)));
});
if (e.stopped) { box.appendChild(h("span", { class: "tag warn", title: "做到一半停下的段：标了第几步的，做到了那一步才算；没标的，停在最后收尾那步照算", text: "停在半路，做到的才算" })); }
else if (!done) { box.appendChild(h("span", { class: "muted", text: "做完才算" })); }
return box;
}
function worldMoneyAcc(d, acc) {
var k = String(acc || "").trim();
if (!k) { return ""; }
if (k === "master") { return "主人钱包"; }
if (k === "tin_box") { return "公用铁盒"; }
return worldLabel(d, k);
}
function worldMoneyAmt(v) {
var n = Number(v);
if (!isFinite(n)) { return String(v || ""); }
return (Math.round(n * 100) / 100) + "元";
}
function worldMoneyText(d, m) {
if (!m || typeof m !== "object") { return ""; }
var kind = String(m.kind || "").trim();
var amt = worldMoneyAmt(m.amount);
var acc = worldMoneyAcc(d, m.account);
var fromAcc = worldMoneyAcc(d, m.from_account);
var toAcc = worldMoneyAcc(d, m.to_account);
var cp = String(m.counterparty || "").trim();
var what = String(m.what || "").trim();
var head = "";
if (kind === "spend") {
head = "花钱 -" + amt;
var sDetail = [acc && cp ? (acc + " → " + cp) : (acc || cp), what].filter(Boolean).join("：");
return sDetail ? (head + "（" + sDetail + "）") : head;
}
if (kind === "earn") {
head = "进账 +" + amt;
var eDetail = [cp && acc ? (cp + " → " + acc) : (acc || cp), what].filter(Boolean).join("：");
return eDetail ? (head + "（" + eDetail + "）") : head;
}
if (kind === "transfer") {
head = "存取 " + amt;
var tDetail = [fromAcc && toAcc ? (fromAcc + " → " + toAcc) : (fromAcc || toAcc), what].filter(Boolean).join("：");
return tDetail ? (head + "（" + tDetail + "）") : head;
}
if (kind === "debt_add") {
head = (m.direction === "receivable" ? "待收 " : "赊账 ") + amt;
var dDetail = [cp, what].filter(Boolean).join("：");
return dDetail ? (head + "（" + dDetail + "）") : head;
}
if (kind === "debt_settle") {
head = "结账 " + amt;
var cDetail = [[acc, cp].filter(Boolean).join(" · "), what].filter(Boolean).join("：");
return cDetail ? (head + "（" + cDetail + "）") : head;
}
return [kind || "动钱", amt, what].filter(Boolean).join(" ");
}
function worldMoney(d, e) {
var list = Array.isArray(e.money) ? e.money.filter(function (x) { return x && typeof x === "object"; }) : [];
if (!list.length) { return null; }
var done = !!e.end && String(e.end).slice(0, 16) <= String(d.now || "").slice(0, 16);
var box = h("div", { class: "wthings" }, h("span", { class: "wthings-l", text: "钱" }));
list.forEach(function (m) {
box.appendChild(h("button", { class: "tchip", type: "button", title: "到「船屋钱匣」查看账本流水",
onclick: function () { openMoney(); } }, worldMoneyText(d, m)));
});
if (e.stopped) { box.appendChild(h("span", { class: "tag warn", title: "做到一半停下的段：标了第几步的，做到了那一步才算；没标的，停在最后收尾那步照算", text: "停在半路，做到的才算" })); }
else if (!done) { box.appendChild(h("span", { class: "muted", text: "做完才算" })); }
return box;
}
function worldTimelineSection(d, who) {
var day = (d.days || [])[0] || { date: d.date, entries: [] };
var list = (day.entries || []).filter(function (e) { return e.who === who; });
var sub = who === "master"
? "主人自己说过的去向和在做的事，只从对话里记，补写不会替主人编"
: "对话 = 记录员从聊天里记的，补写 = 没人聊天时补的，手动 = 在这里写的；同一时间撞上时 手动 > 对话 > 补写";
var sec = h("div", { class: "lsec" }, lsecHead(day.date === d.today ? "今天发生的事" : String(day.date).slice(5) + " 发生的事", sub));
var card = h("div", { class: "pc" });
if (!list.length) {
card.appendChild(h("div", { class: "muted", style: "font-size:13px", text: "这一天还没有记录。" }));
} else {
var rows = h("div", { class: "lrows" });
list = list.slice().sort(function (a, b) { return String(a.start || "").localeCompare(String(b.start || "")); });
var now = worldNowMs(), today = day.date === d.today, nowAt = -1, parent = -1, owner = [];
list.forEach(function (e, i) {
var a = worldMs(e.start);
owner[i] = -1;
if (e.kind === "event" && parent >= 0) {
var pa = worldMs(list[parent].start), pb = worldMs(list[parent].end);
if (a !== null && pa !== null && a >= pa && (pb === null || a < pb)) { owner[i] = parent; }
}
if (e.kind !== "event") { parent = i; }
if (today && a !== null && a <= now && owner[i] < 0) { nowAt = i; }
});
list.forEach(function (e, i) {
var where = "";
if (i === nowAt) { where = "now"; }
else if (today && i > nowAt) { where = owner[i] >= 0 && owner[i] <= nowAt && (worldMs(e.start) || 0) <= now ? "tail" : "future"; }
var next = i === nowAt ? list.slice(i + 1).filter(function (x) { return x.kind !== "event"; })[0] || null : null;
rows.appendChild(S.wEdit[e.id] ? worldEntryForm(d, e) : worldEntryRow(d, e, day.date, where, next));
});
card.appendChild(rows);
var togs = rows.querySelectorAll(".wtog");
if (togs.length) {
var isOn = function (t) { return t.classList.contains("on"); };
var allBtn = h("button", { class: "linkbtn", type: "button", text: Array.prototype.every.call(togs, isOn) ? "全部收起" : "全部展开" });
allBtn.addEventListener("click", function () {
var open = allBtn.textContent === "全部展开";
Array.prototype.forEach.call(togs, function (t) { if (isOn(t) !== open) { t.click(); } });
allBtn.textContent = open ? "全部收起" : "全部展开";
});
sec.querySelector(".lsec-t").appendChild(allBtn);
}
}
if (S.wEdit["new"]) {
card.appendChild(worldEntryForm(d, null));
} else {
card.appendChild(h("button", { class: "addlink", type: "button", "data-wk": "e:new", onclick: function () {
worldOpen("e", "new", { who: who, when: "", place: "", doing: "", steps: [], result: "", send_msg: false, msg_at: "", msg_purpose: "", "public": "", training: "", things: [] });
} }, icon("plus"), "手动加一条"));
}
sec.appendChild(card);
return sec;
}
function worldMs(t) {
var m = /(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)(?::(\d\d))?/.exec(String(t || ""));
return m ? Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +(m[6] || 0)) : null;
}
function worldNowMs() { return Date.now() + (S.worldOffset || 0); }
function worldPct(e) {
var a = worldMs(e.start), b = worldMs(e.end);
if (a === null || b === null || b <= a) { return null; }
return Math.max(0, Math.min(100, (worldNowMs() - a) / (b - a) * 100));
}
function worldStepMins(e) {
var steps = e.steps || [], m = e.step_minutes || [];
return m.length === steps.length && m.length && m.every(function (x) { return +x > 0; }) ? m.map(Number) : null;
}
function worldStepIndex(n, pct, mins) {
if (!mins) { return Math.min(n - 1, Math.floor(pct * n / 100)); }
var left = pct / 100 * mins.reduce(function (a, b) { return a + b; }, 0);
for (var i = 0; i < mins.length; i++) { left -= mins[i]; if (left < 0) { return i; } }
return n - 1;
}
function worldGoing(row, now) {
var a = +row.getAttribute("data-a"), b = +row.getAttribute("data-b");
var out = { pct: null, li: null, frac: 1 };
if (!(a > 0 && b > a)) { return out; }
out.pct = Math.max(0, Math.min(100, (now - a) / (b - a) * 100));
out.frac = out.pct / 100;
var list = row.querySelector(".wsteps");
if (list && list.children.length) {
var n = list.children.length, dm = list.getAttribute("data-m"), mins = dm ? dm.split(",").map(Number) : null;
var at = worldStepIndex(n, out.pct, mins);
Array.prototype.forEach.call(list.children, function (li, i) { li.className = i < at ? "done" : i === at ? "now" : ""; });
var total = mins ? mins.reduce(function (x, y) { return x + y; }, 0) : n;
var done = mins ? mins.slice(0, at).reduce(function (x, y) { return x + y; }, 0) : at;
var s0 = a + (b - a) * done / total, s1 = a + (b - a) * (done + (mins ? mins[at] : 1)) / total;
out.li = list.children[at];
out.frac = s1 > s0 ? Math.max(0, Math.min(1, (now - s0) / (s1 - s0))) : 1;
}
var tag = row.querySelector(".wleft");
if (tag) {
var m = Math.ceil((b - now) / 60000);
tag.textContent = "进行中 · " + (m <= 0 ? "到点了" : m < 60 ? "还剩 " + m + " 分钟"
: "还剩 " + Math.floor(m / 60) + " 小时" + (m % 60 ? " " + (m % 60) + " 分钟" : ""));
}
return out;
}
function worldNowPlace(row, now) {
var node = row.querySelector(".wnode");
if (!node) { return; }
var g = row.classList.contains("going") ? worldGoing(row, now) : { pct: null, li: null, frac: 1 };
var target = g.li || (g.pct !== null ? row.querySelector(".wdo") || row.querySelector(".wrow-h") : row.querySelector(".lt"));
if (!target) { return; }
var nr = node.getBoundingClientRect(), tr = target.getBoundingClientRect(), half = 10;
var y0 = tr.top + half, y1 = Math.max(y0, tr.bottom - half);
var wf = Math.max(0, y0 + (y1 - y0) * g.frac - nr.top - 11);
node.style.setProperty("--wf", wf.toFixed(1) + "px");
var label = row.querySelector(".wnowt"), time = row.querySelector(".wtime");
if (label) {
var rr = row.getBoundingClientRect(), y = nr.top - rr.top + 11 + wf;
label.style.top = y.toFixed(1) + "px";
label.style.visibility = time && y - 9 < time.getBoundingClientRect().bottom - rr.top + 4 ? "hidden" : "visible";
}
}
function worldTick(now) {
var body = $("worldBody"), due = false;
Array.prototype.forEach.call(body.querySelectorAll(".wrow.going:not(.wnowin)"), function (row) {
var g = worldGoing(row, now);
if (g.pct !== null && g.pct >= 100) { due = true; }
});
Array.prototype.forEach.call(body.querySelectorAll(".wrow.wnowin"), function (row) {
worldNowPlace(row, now);
var b = +row.getAttribute("data-b");
if (row.classList.contains("going") && b > 0 && now >= b) { due = true; }
});
var next = body.querySelector(".wrow.wfuture");
if (next && +next.getAttribute("data-a") > 0 && now >= +next.getAttribute("data-a")) { due = true; }
return due;
}
function worldScrollToNow() {
var sc = worldScroller();
var dot = $("worldBody").querySelector(".wrow.wnowin .wnowdot");
if (!dot) { sc.scrollTop = 0; return; }
sc.scrollTop = Math.max(0, sc.scrollTop + dot.getBoundingClientRect().top - sc.getBoundingClientRect().top - sc.clientHeight * 0.38);
}
function worldStopNote(e) {
var steps = (e.steps && e.steps.length) ? e.steps[e.steps.length - 1] : "";
return (steps ? "但做到「" + steps + "」就停下了" : "但做到一半就停下了") + (e.stop_why ? "，因为" + e.stop_why : "");
}
function worldDoingText(e) {
if (typeof e.doing_shown === "string" && e.doing_shown) { return e.doing_shown; }
var doing = e.doing || "";
if (!doing || !e.stopped) { return doing; }
return "本来要" + doing + "，" + worldStopNote(e);
}
function worldSteps(e, pct) {
var steps = e.steps || [];
if (!steps.length) { return null; }
var mins = worldStepMins(e);
var at = pct === null ? -1 : worldStepIndex(steps.length, pct, mins);
var box = h("ol", { class: "wsteps", "data-m": mins ? mins.join(",") : "" });
steps.forEach(function (t, i) {
box.appendChild(h("li", { class: i < at ? "done" : i === at ? "now" : "", text: mins ? t + " · " + mins[i] + " 分钟" : t }));
});
return box;
}
function worldEntryRow(d, e, date, where, next) {
var going = !!(d.current && d.current[e.who] === e.id);
var future = !going && where === "future";
var isEvent = e.kind === "event";
var pct = going ? worldPct(e) : null;
var cat = e.sleep ? "s" : e.idle ? "i" : e.meal ? "m" : e.at_home === false ? "o" : "d";
var row = h("div", { class: "lrow wrow" + (future ? " wfuture" : "") + (going ? " going" : "") + (isEvent ? " wevent" : "") +
(where === "now" ? " wnowin" : where === "tail" ? " wtail" : ""),
"data-wk": "e:" + e.id, "data-a": String(worldMs(e.start) || ""), "data-b": String(worldMs(e.end) || "") });
var sp = worldSpanParts(e, date);
row.appendChild(h("div", { class: "wtime", title: worldSpan(e, date) },
h("span", { class: "w0", text: sp.t0 }), sp.t1 ? h("span", { class: "w1", text: sp.t1 }) : null, sp.d ? h("span", { class: "wd", text: sp.d }) : null));
row.appendChild(h("span", { class: "wnode wn-" + cat, "aria-hidden": "true" }, where === "now" ? h("i", { class: "wnowdot" }) : null));
if (where === "now") { row.appendChild(h("span", { class: "wnowt", "aria-hidden": "true", text: "现在" })); }
var seen = (e.seen_by || []).filter(function (x) { return x !== e.who && (x === "master" || (d.bots || []).some(function (b) { return b.key === x; })); })
.map(function (x) { return worldLabel(d, x); });
var withs = (e["with"] || []).map(function (x) { return worldLabel(d, x); });
var others = e["public"] || e.place || "";
var msgAtWord = e.msg_at === "start" ? "段头" : "段尾";
var msgTag = e.send_msg
? h("span", { class: "tag acc", title: e.msg_purpose || "这段设置了主动发消息", text: "主动说（" + msgAtWord + "）" })
: null;
var srcTag = h("span", { class: "tag" + (e.source === "manual" ? " acc" : ""), text: WORLD_SRC[e.source] || e.source || "" });
var entryDate = e.entry_date || String(e.start || "").slice(0, 10) || date;
var openKey = entryDate + ":" + e.id, pinned = going || where === "now";
if (pinned || S.wOpen[openKey]) { row.classList.add("wopen"); }
var lt = h("div", { class: "lt" },
e.doing ? h("div", { class: "wdo", text: worldDoingText(e) }) : null,
h("div", { class: "wrow-h" },
e.place ? h("span", { class: "what", text: e.place }) : null,
going ? h("span", { class: "tag acc" + (e.end && !e.idle ? " wleft" : ""), text: "进行中" }) : null,
future ? h("span", { class: "tag", text: "接下来" }) : null,
isEvent ? h("span", { class: "tag", text: "顺带" }) : null,
e.idle ? h("span", { class: "tag", text: "闲着" }) : null,
e.sleep ? h("span", { class: "tag", text: "睡觉" }) : null,
e.at_home === false ? h("span", { class: "tag", text: "在外面" }) : null,
e.meal ? h("span", { class: "tag", text: "吃饭" }) : null,
e.source !== "step" ? srcTag : null,
e.send_msg ? msgTag : null,
e.mood ? h("span", { class: "wmood", text: "心情：" + e.mood }) : null),
worldSteps(e, pct),
(!(e.stop_shown !== undefined ? e.stop_shown : e.stopped) && e.result) ? h("div", { class: "wres", text: "结果：" + e.result }) : null,
worldThings(d, e, null),
worldMoney(d, e),
h("div", { class: "lm" },
e.source === "step" ? srcTag : null,
!e.send_msg && msgTag ? msgTag : null,
e.send_msg && e.msg_purpose ? h("span", { text: "主动说起因：" + e.msg_purpose }) : null,
h("span", { text: others ? "别人看到：" + others : "别人看不到" }),
withs.length ? h("span", { text: "和" + withs.join("、") + "一起" }) : null,
seen.length ? h("span", { text: "细节也给：" + seen.join("、") }) : null,
/^#?\d+$/.test(String(e.training || "").trim()) ? h("span", { class: "tag", text: "在练 #" + String(e.training).trim().replace(/^#/, "") }) : null,
worldOrigin(e),
e.src_quote ? h("span", { text: "原话：" + e.src_quote }) : null),
where === "now" && !going && e.end ? h("div", { class: "wgap",
text: next ? "这会儿空着，下一段 " + String(next.start || "").slice(11, 16) + " 开始" : "这段做完了，接下来的还没排" }) : null);
row.appendChild(lt);
var acts = h("div", { class: "la" });
var edit = h("button", { class: "btn quiet sm", type: "button", title: "编辑" }, icon("edit"));
edit.addEventListener("click", function () {
worldOpen("e", e.id, { when: rangeText(e.start, e.end, date), place: e.place || "", doing: e.doing || "", steps: (e.steps || []).map(function (t, i) { var m = worldStepMins(e); return { text: t, minutes: m ? String(m[i]) : "" }; }),
send_msg: !!e.send_msg, msg_at: e.send_msg ? (e.msg_at === "start" ? "start" : "end") : "", msg_purpose: e.msg_purpose || "",
result: e.result || "", mood: e.mood || "", "public": e["public"] || "",
training: /^#?\d+$/.test(String(e.training || "").trim()) ? String(e.training).trim().replace(/^#/, "") : "",
things: JSON.parse(JSON.stringify(e.things || [])) });
});
var del = h("button", { class: "btn quiet sm danger", type: "button", title: "删除" }, icon("trash"));
armed(del, "确认删除", function () { worldPost({ kind: "entry", action: "delete", date: entryDate, id: e.id }, "已删除"); });
acts.appendChild(edit);
acts.appendChild(del);
if (!pinned) {
var tog = h("button", { class: "btn quiet sm wtog" + (S.wOpen[openKey] ? " on" : ""), type: "button",
"aria-expanded": S.wOpen[openKey] ? "true" : "false", title: "分步、结果、东西和来源" }, icon("right"));
var flip = function () {
var on = !row.classList.contains("wopen");
row.classList.toggle("wopen", on);
tog.classList.toggle("on", on);
tog.setAttribute("aria-expanded", on ? "true" : "false");
if (on) { S.wOpen[openKey] = 1; } else { delete S.wOpen[openKey]; }
};
tog.addEventListener("click", flip);
lt.addEventListener("click", function (ev) {
if (ev.target.closest("button,a,input,textarea,select,.tchip")) { return; }
if (window.getSelection && String(window.getSelection())) { return; }
flip();
});
acts.appendChild(tog);
}
row.appendChild(acts);
return row;
}
function worldStepsEditor(f, spanMin) {
if (!Array.isArray(f.steps)) { f.steps = []; }
var note = h("span", { class: "ed-n" });
var fix = h("button", { class: "fix", type: "button", hidden: true });
var list = h("div", { class: "ed-steps" });
var sec = edSec([h("div", { class: "ed-cap" },
h("span", { class: "l", title: "按进度只给她看到正在做的那一步，后面的不给；没有分步就把整段给她", text: "分步" }), note, fix), list]);
function refresh() {
var rows = f.steps.filter(function (x) { return String(x.text || "").trim(); });
var mins = rows.map(function (x) { return +x.minutes || 0; });
var have = mins.filter(function (m) { return m > 0; }).length;
var span = spanMin();
fix.hidden = true;
note.className = "ed-n";
if (!rows.length) { note.textContent = "没有分步，就把整段给她看"; return; }
if (!have) { note.textContent = rows.length + " 步 · 没填分钟，按步数平分"; return; }
if (have < rows.length) { note.textContent = "有 " + (rows.length - have) + " 步没填分钟：要么都填，要么都不填"; note.classList.add("warn"); return; }
var total = mins.reduce(function (a, b) { return a + b; }, 0);
if (!span || span === total) {
note.textContent = rows.length + " 步 · 共 " + total + " 分钟" + (span ? "，和这段一样长" : "");
if (span) { note.classList.add("ok"); }
return;
}
note.textContent = rows.length + " 步 · 共 " + total + " 分钟，这段 " + span + " 分钟（按比例摊开）";
var last = rows[rows.length - 1], rest = span - (total - (+last.minutes || 0));
if (rest > 0) {
fix.hidden = false;
fix.textContent = "最后一步改成 " + rest + " 分钟";
fix.onclick = function () { last.minutes = String(rest); draw(-1); };
}
}
function draw(focusAt, toEnd) {
list.textContent = "";
f.steps.forEach(function (st, i) {
var t = h("textarea", { class: "gi", rows: 1, placeholder: i ? "接着做什么" : "第一步做什么", "data-fit": "200" });
t.value = st.text || "";
t.addEventListener("input", function () { st.text = t.value; worldFit(t); refresh(); });
t.addEventListener("keydown", function (ev) {
if (ev.isComposing || ev.keyCode === 229 || ev.metaKey || ev.ctrlKey || ev.altKey) { return; }
if (ev.key === "Enter" && !ev.shiftKey) {
ev.preventDefault();
f.steps.splice(i + 1, 0, { text: "", minutes: "" });
draw(i + 1);
} else if (ev.key === "Backspace" && !t.value) {
ev.preventDefault();
f.steps.splice(i, 1);
draw(i > 0 ? i - 1 : (f.steps.length ? 0 : -1), true);
}
});
var m = h("input", { class: "gi ed-min", type: "text", inputmode: "numeric", placeholder: "—", title: "这一步几分钟", "aria-label": "第 " + (i + 1) + " 步几分钟" });
m.value = st.minutes || "";
m.addEventListener("input", function () {
var v = m.value.replace(/[^\d]/g, "").slice(0, 4);
if (m.value !== v) { m.value = v; }
st.minutes = v;
refresh();
});
var del = h("button", { class: "ed-x", type: "button", title: "删掉这一步", "aria-label": "删掉第 " + (i + 1) + " 步" }, icon("x"));
del.addEventListener("click", function () { f.steps.splice(i, 1); draw(Math.min(i, f.steps.length - 1)); });
list.appendChild(h("div", { class: "ed-step" }, h("span", { class: "no", text: String(i + 1) }), t,
h("span", { class: "ed-mins" }, m, h("span", { text: "分" })), del));
});
list.appendChild(h("button", { class: "ed-addrow", type: "button", onclick: function () { f.steps.push({ text: "", minutes: "" }); draw(f.steps.length - 1); } },
icon("plus"), f.steps.length ? "加一步" : "加分步"));
edFitIn(list);
if (focusAt >= 0) {
var ta = list.querySelectorAll("textarea")[focusAt];
if (ta) {
ta.focus();
if (toEnd) { ta.setSelectionRange(ta.value.length, ta.value.length); }
}
}
refresh();
}
draw(-1);
return { el: sec, refresh: refresh };
}
var WT_NEW = ["买回来", "收到", "做好了"];
var WT_PROC = ["腌上了", "晒上了", "熏上了"];
function wtInfo(f, id) {
var mine = (f.things || []).filter(function (t) { return t["new"] === id; })[0];
if (mine) { return { name: mine.name || "", dish: mine.what === "做好了", measured: thingMeasuredKind(mine.kind) }; }
var it = thingFind(id);
if (it) { return { name: it.name, dish: ((it.stages || [])[0] || {}).what === "做好了", measured: !!it.measured }; }
var fu = futureFind(id);
if (fu) { return { name: fu.name, dish: fu.what === "做好了", measured: thingMeasuredKind(fu.kind) }; }
return { name: ((S.world && S.world.thing_names) || {})[id] || "", dish: false, measured: false };
}
function wtStock(f, start) {
var out = [], seen = {};
function add(c) { if (!seen[c.id]) { seen[c.id] = true; out.push(c); } }
(f.things || []).forEach(function (t) {
if (t["new"] && !worldThingIsObj(t)) {
add({ id: t["new"], label: /^n\d+$/.test(t["new"]) ? "新" : t["new"], name: t.name || "（还没起名）", sub: "这一段" + (t.what === "做好了" ? "做好的" : t.what + "的") });
}
});
((S.things && S.things.items) || []).forEach(function (x) {
if (!x.ended) { add({ id: x.id, name: x.name, sub: [x.kind, String(x.left || "").replace(/，快用完了$/, "")].filter(Boolean).join(" · ") }); }
});
((S.things && S.things.future) || []).forEach(function (x) {
var at = String((x.made || {}).end || (x.made || {}).start || "").slice(0, 16);
if (x.cat === "food" && (!start || !at || at <= start)) { add({ id: x.id, name: x.name, sub: "未来 · " + futureVerb(x) + " " + futureWhen(x) }); }
});
return out;
}
function wtSum(t) {
var bits = [];
if (t["new"]) {
if (t.kind) { bits.push(t.kind); }
if (t.amount || t.left) { bits.push(t.amount || t.left); }
if ((t.from || []).length) { bits.push("用料 " + t.from.length + " 样"); }
} else {
var end = S.things && S.things.steps.end.indexOf(t.what) >= 0;
if (t.used) { bits.push("用了 " + t.used); }
if (t.amount) { bits.push("清点出 " + t.amount); }
if (t.left && !end) { bits.push((/^还?剩/.test(t.left) ? "" : "剩") + t.left); }
if (t.place) { bits.push((t.what === "挪地方" ? "挪到 " : "在 ") + t.place); }
if (thingSpotShown(t.spot)) { bits.push(t.spot); }
}
return bits.join(" · ");
}
function worldThingsEditor(d, f) {
if (!Array.isArray(f.things)) { f.things = []; }
var ready = !!S.things;
var ui = edState(f);
function stock() { return wtStock(f, parseRange(f.when, d.date).start); }
if (ui.wt === undefined) { ui.wt = -1; }
var list = h("div", { class: "wt-list" });
var adds = h("div", { class: "wt-adds" });
var objWrap = h("div");
var sec = edSec([h("div", { class: "ed-cap" },
h("span", { class: "l", text: "家里的吃的",
title: "这一段用掉、吃了家里哪些吃的，做好、买回来了什么；这段做完才算进家里的吃的。改了在做什么，原来标的看一眼还对不对" }),
h("span", { class: "ed-n", text: "这段做完才算进家里" })), list, adds, objWrap]);
function draw(focus) {
list.textContent = "";
var n = 0;
f.things.forEach(function (t) {
if (worldThingIsObj(t)) { return; }
n += 1;
list.appendChild(item(t));
});
if (!n) { list.appendChild(h("div", { class: "ed-n wt-empty", text: "这一段没动家里的吃的" })); }
drawAdds();
drawObjs();
edFitIn(sec);
if (focus) {
var inp = list.querySelector(".wt-item.open [data-wt-focus]");
if (inp) { try { inp.focus({ preventScroll: true }); } catch (e) { inp.focus(); } }
}
}
function item(t) {
var open = ui.wt === f.things.indexOf(t), isNew = !!t["new"], id = t["new"] || t.id || "";
var nm = h("span", { class: "nm" }), sum = h("span", { class: "sum" });
function head() {
nm.textContent = (isNew ? t.name : wtInfo(f, id).name) || "（还没起名）";
sum.textContent = wtSum(t);
}
head();
var del = h("button", { class: "ed-x", type: "button", title: "删掉这一条", "aria-label": "删掉这一条" }, icon("x"));
del.addEventListener("click", function (ev) {
ev.stopPropagation();
if (isNew) {
f.things = f.things.filter(function (x) { return x === t || x.id !== id; });
f.things.forEach(function (x) { if (Array.isArray(x.from)) { x.from = x.from.filter(function (y) { return y !== id; }); } });
}
f.things.splice(f.things.indexOf(t), 1);
ui.wt = -1;
draw();
});
var row = h("div", { class: "wt-row", role: "button", tabindex: "0", "aria-expanded": open ? "true" : "false" },
h("span", { class: "wt-what", text: t.what || "选一步" }),
h("span", { class: "id", text: isNew && /^n\d+$/.test(id) ? "新" : id }), nm, sum,
h("span", { class: "chev", "aria-hidden": "true" }, icon("chev")), del);
function toggle() {
if (!ready) { toast("家里的吃的还没读到，刷新一下再改", { err: true }); return; }
ui.wt = open ? -1 : f.things.indexOf(t);
draw(!open);
}
row.addEventListener("click", toggle);
row.addEventListener("keydown", function (ev) {
if (ev.target === row && (ev.key === "Enter" || ev.key === " ")) { ev.preventDefault(); toggle(); }
});
var box = h("div", { class: "wt-item" + (open ? " open" : "") + (isNew ? " new" : "") }, row);
if (open) { box.appendChild(isNew ? newBody(t, head) : useBody(t, head)); }
return box;
}
function focusMark(el) { el.setAttribute("data-wt-focus", "1"); return el; }
function useBody(t, head) {
var info = wtInfo(f, t.id);
var p = edProps();
var steps = edOpts(S.things.steps.mid).concat(S.things.steps.end.map(function (x, i) { return { key: x, label: x, end: true, br: i === 0 }; }));
edRow(p, "这一步", edChips(steps, t.what, function (v) {
if (v === t.what) { return; }
t.what = v;
if (v === "切开了" && !t.state) { t.state = "切开了"; }
draw();
}));
var set = function (k) { return function (v) { t[k] = v; head(); }; };
if (t.what === "用掉一部分" || t.what === "吃了一部分") {
if (info.measured) { edRow(p, "用了多少", focusMark(edInput(t.used, "例如 3 克、15 毫升；空着按平常一次的量扣", set("used")))); }
else { edRow(p, "还剩多少", focusMark(edInput(t.left, "例如：两个、小半锅", set("left")))); }
} else if (t.what === "清点") {
if (info.measured) { edRow(p, "清点出", focusMark(edInput(t.amount, "例如 300 克", set("amount")))); }
else { edRow(p, "还剩多少", focusMark(edInput(t.left, "例如：两个", set("left")))); }
} else if (t.what === "挪地方" || t.what === "切开了" || WT_PROC.indexOf(t.what) >= 0) {
edRow(p, "放在哪", focusMark(edInput(t.place, "没挪就空着", set("place"))));
edRow(p, "怎么放", edChips(edOpts(S.things.keeps, "照上一步"), t.keep || "", set("keep")));
edRow(p, "冷热", edChips(edOpts(S.things.spots || [], "照上一步"), t.spot || "", set("spot")));
} else if (t.what === "热了一下") {
edRow(p, "冷热", edChips(edOpts(S.things.spots || [], "照上一步"), t.spot || "", set("spot")), "热完搁在哪：灶上温着、屋里……");
}
return h("div", { class: "wt-body" }, p);
}
function newBody(t, head) {
var measured = thingMeasuredKind(t.kind);
var p = edProps();
var set = function (k) { return function (v) { t[k] = v; head(); }; };
edRow(p, "怎么来的", edChips(edOpts(WT_NEW), t.what, function (v) {
if (v === t.what) { return; }
t.what = v;
if (v === "做好了" && !Array.isArray(t.from)) { t.from = []; }
draw();
}));
edRow(p, "名字", focusMark(edInput(t.name, t.what === "做好了" ? "做的什么，例如：水煮鱼" : "买的什么，例如：嫩豆腐", set("name"))));
edRow(p, "哪一类", [edSelect([{ key: "", label: "选一类…" }].concat((S.things.kinds || []).map(function (k) { return { key: k.key, label: k.key }; })), t.kind || "", function (v) {
var was = thingMeasuredKind(t.kind);
t.kind = v;
if (was === thingMeasuredKind(v)) { head(); return; }
if (!was && !t.amount && t.left) { t.amount = t.left; t.left = ""; }
if (was && !t.left && t.amount) { t.left = t.amount; t.amount = ""; }
draw();
}), h("span", { class: "ed-n", text: "决定能放多久" })]);
if (measured) { edRow(p, "一共多少", edInput(t.amount, "例如：5 斤、500 毫升", set("amount"))); }
else { edRow(p, "有多少", edInput(t.left, t.what === "做好了" ? "例如：一盘、两碗" : "例如：两块、一袋", set("left"))); }
if (t.what === "做好了" || (t.from || []).length) {
if (!Array.isArray(t.from)) { t.from = []; }
edRow(p, "用料", edPicker(t, "from", function () { return stock().filter(function (c) { return c.id !== t["new"]; }); },
{ add: "挑用料", onChange: head }), "做这道菜用了家里哪几件；这一段没另写用了多少的，按平常一次的量扣");
}
var body = h("div", { class: "wt-body" }, p);
body.appendChild(edFold(edState(t), "more", "更多", "放在哪、怎么放、冷热", function () {
return [t.place, t.keep, thingSpotShown(t.spot)].filter(Boolean).join(" · ");
}, function () {
var q = edProps();
edRow(q, "放在哪", edInput(t.place, "例如：堂屋·矮桌", set("place")));
edRow(q, "怎么放", edChips(edOpts(S.things.keeps, "没说"), t.keep || "", set("keep")));
edRow(q, "冷热", edChips(edOpts(S.things.spots || [], "没说"), t.spot || "", set("spot")));
return q;
}));
return body;
}
function drawAdds() {
adds.textContent = "";
if (!ready) { adds.appendChild(h("span", { class: "ed-n", text: "家里的吃的还没读到，刷新一下才能加" })); return; }
var pop = null;
var useBtn = h("button", { class: "ed-add", type: "button" }, icon("plus"), "用掉 / 吃了家里的");
useBtn.addEventListener("click", function () {
if (pop) { pop.close(); return; }
useBtn.classList.add("on");
pop = edPopup(adds, stock, {
skip: function (id) { return f.things.some(function (x) { return x.id === id; }); },
back: function () { useBtn.focus(); }
}, function (id) {
f.things.push({ id: id, what: wtInfo(f, id).dish ? "吃了一部分" : "用掉一部分", left: "" });
ui.wt = f.things.length - 1;
draw(true);
}, function () { pop = null; useBtn.classList.remove("on"); });
});
var newBtn = h("button", { class: "ed-add", type: "button" }, icon("plus"), "做好 / 买回来新的");
newBtn.addEventListener("click", function () {
var k = 1;
while (f.things.some(function (x) { return x["new"] === "n" + k; })) { k += 1; }
f.things.push({ "new": "n" + k, what: "做好了", name: "", kind: "", left: "", from: [] });
ui.wt = f.things.length - 1;
draw(true);
});
adds.appendChild(useBtn);
adds.appendChild(newBtn);
}
function drawObjs() {
objWrap.textContent = "";
var objs = f.things.filter(worldThingIsObj);
if (!objs.length) { return; }
var tags = h("div", { class: "ed-tags" });
objs.forEach(function (t) {
tags.appendChild(h("span", { class: "ed-tag" }, h("span", { class: "nm", text: worldThingText(d, t) }),
h("button", { class: "x", type: "button", title: "删掉这条（标错了）", "aria-label": "删掉这条", onclick: function () {
f.things.splice(f.things.indexOf(t), 1);
draw();
} }, icon("x"))));
});
objWrap.appendChild(h("div", { class: "wt-objs" }, h("span", { class: "ed-n", text: "东西（只能删）" }), tags));
}
draw();
return { el: sec, open: function (i) { ui.wt = i; draw(true); } };
}
function worldEntryForm(d, e) {
var key = e ? e.id : "new";
var wk = "e:" + key;
var f = S.wEdit[key];
var fileDate = e ? String(e.start || "").slice(0, 10) : d.date;
var isEvent = !!e && e.kind === "event";
var who = e ? (e.who_label || worldLabel(d, e.who)) : (f.who ? worldLabel(d, f.who) : "");
var box = e
? edBox(wk, "编辑这一段", [who, e.id].filter(Boolean).join(" · "),
e.source === "manual" ? "手动写的" : (WORLD_SRC[e.source] || e.source || "") + "写的 · 存了就算手动")
: edBox(wk, "手动加一段", who, "存成手动，补写和记录员改不动");
var note = h("span", { class: "ed-n" });
var steps = null;
function span() {
var r = parseRange(f.when, d.date);
return r.start && r.end ? Math.round((worldMs(r.end) - worldMs(r.start)) / 60000) : null;
}
function whenNote() {
var r = parseRange(f.when, d.date), t = "", warn = false;
if (!r.start) { t = r.start === "" ? "写成 14:40 – 20:00" : "认不出，写成 14:40 – 20:00"; warn = r.start === null; }
else if (r.end === null) { t = "结束认不出：写 20:00、次日 08:00 或 10-22 08:00"; warn = true; }
else if (!r.end) { t = isEvent ? "顺带的事，只记一个时刻" : "没写结束 = 还在做"; }
else if (!spanText(r.start, r.end)) { t = "结束得晚于开始"; warn = true; }
else {
t = spanText(r.start, r.end);
if (r.end.slice(0, 10) !== r.start.slice(0, 10)) {
t += "，" + (r.end.slice(0, 10) === dayShift(r.start, 1) ? "第二天 " : r.end.slice(5, 10) + " ") + r.end.slice(11, 16) + " 结束";
}
}
if (r.start && r.start.slice(0, 10) !== d.date) { t = r.start.slice(5, 10) + " 开始 · " + t; }
note.textContent = t;
note.classList.toggle("warn", warn);
if (steps) { steps.refresh(); }
}
whenNote();
box.appendChild(edSec([
h("div", { class: "ed-when" },
edInput(f.when, isEvent ? "14:40" : "14:40 – 20:00", function (v) { f.when = v; whenNote(); }, { cls: "ed-range", auto: true, focus: !e }),
note),
edInput(f.place, "在哪", function (v) { f.place = v; }, { cls: "ed-title" }),
edInput(f.doing, "在做什么：她自己和在场的人看得到的细节", function (v) { f.doing = v; }, { area: true, cls: "ed-body", max: 360, focus: !!e })
]));
steps = worldStepsEditor(f, span);
box.appendChild(steps.el);
var things = (e ? e.who : f.who) === "master" ? null : worldThingsEditor(d, f);
if (things) { box.appendChild(things.el); }
var p = edProps();
if (!e && !f.who) {
edRow(p, "谁", edChips(worldWhoList(d).map(function (w) { return { key: w.key, label: w.label }; }), f.who, function (v) { f.who = v; }));
}
edRow(p, "结果", edInput(f.result, "这件事最后怎样了，做完才给她看", function (v) { f.result = v; }, { area: true }));
edRow(p, "心情", edInput(f.mood, "这段她什么心情、因为什么，可空", function (v) { f.mood = v; }),
"聊天时她看的是已经开始的最近一段写的心情；空着就往前找");
edRow(p, "别人看到", edInput(f["public"], "空着就只看到地点", function (v) { f["public"] = v; }),
"别人只看到这一句粗略的说法；细节只有她自己和在场的人知道");
var msgPurposeWrap = h("div", { style: f.send_msg ? "margin-top:6px;width:100%" : "display:none;margin-top:6px;width:100%" },
edInput(f.msg_purpose || "", "这会儿想跟主人说什么、为什么想说（上限 140 字）", function (v) { f.msg_purpose = v; }, { max: 140 }));
var curNode = f.send_msg ? (f.msg_at === "start" ? "start" : "end") : "";
edRow(p, "主动说", [
edChips([
{ key: "", label: "不主动说", none: true },
{ key: "start", label: "段头主动说", tip: "这一段刚开始时发" },
{ key: "end", label: "段尾主动说", tip: "这一段结束时发" }
], curNode, function (v) {
f.send_msg = !!v;
f.msg_at = v || "";
if (!v) { f.msg_purpose = ""; }
msgPurposeWrap.style.display = v ? "block" : "none";
}),
msgPurposeWrap]);
edRow(p, "在练的事", edInput(f.training, "编号，没有就空着", function (v) { f.training = v; }, { cls: "ed-num", auto: true }));
box.appendChild(edSec(p));
return worldFormFoot(box, function () { worldClose("e", key); }, e ? "保存" : "添加", function () {
var r = parseRange(f.when, d.date);
if (!r.start) { toast(r.start === "" ? "写一下什么时候，例如 14:40 – 20:00" : "时间写成 14:40 – 20:00（第二天写「次日 08:00」）", { err: true }); return null; }
if (r.end === null) { toast("结束时间写成 20:00、次日 08:00 或 10-22 08:00", { err: true }); return null; }
if (r.end && r.end <= r.start) { toast("结束得晚于开始", { err: true }); return null; }
if (!String(f.doing || "").trim() && !String(f.place || "").trim()) { toast("地点和在做什么至少写一个", { err: true }); return null; }
var stepList = (f.steps || []).filter(function (x) { return String(x.text || "").trim(); }).map(function (x) {
var m = Math.round(+String(x.minutes || "").trim());
return { text: String(x.text).trim(), minutes: m > 0 ? m : 0 };
});
var withMin = stepList.filter(function (x) { return x.minutes > 0; }).length;
if (withMin && withMin < stepList.length) { toast("分钟要么每步都填，要么都不填", { err: true }); return null; }
var nameless = things && (f.things || []).filter(function (t) { return t["new"] && !worldThingIsObj(t) && !String(t.name || "").trim(); })[0];
if (nameless) { things.open(f.things.indexOf(nameless)); toast("新做 / 买回来的那样写个名字", { err: true }); return null; }
var findNew = function (w) {
var hit = null;
((w.days || [])[0] || { entries: [] }).entries.forEach(function (x) {
if (x.who === f.who && x.source === "manual" && String(x.start || "").slice(0, 16) === r.start) { hit = x; }
});
return hit ? "e:" + hit.id : "";
};
return worldPost({
kind: "entry", action: e ? "update" : "add", date: e ? fileDate : r.start.slice(0, 10), id: e ? e.id : "", who: f.who,
start: r.start, end: r.end, place: f.place, doing: f.doing, steps: stepList, "public": f["public"],
send_msg: !!f.send_msg,
msg_at: f.send_msg ? (f.msg_at === "start" ? "start" : "end") : "",
msg_purpose: f.send_msg ? String(f.msg_purpose || "").trim() : "",
result: String(f.result || ""),
mood: String(f.mood || ""),
training: String(f.training || "").replace(/^#/, "").trim(),
things: things ? f.things || [] : undefined
}, e ? "已保存" : "已添加", function () { delete S.wEdit[key]; }, { from: wk, to: e ? wk : findNew });
}, function () { return worldDirty(f); });
}
function worldConstraintSection(d, who) {
var sec = h("div", { class: "lsec" }, lsecHead("规矩", "主人定的；记录员从对话里记，过时了由记录员撤，每天再整体复核一次"));
var all = (d.constraints || []).filter(function (c) { return c.who === who; });
var active = all.filter(function (c) { return !c.lifted; });
var lifted = all.filter(function (c) { return !!c.lifted; }).reverse();
var card = h("div", { class: "pc" });
if (active.length) {
var rows = h("div", { class: "lrows" });
active.forEach(function (c) { rows.appendChild(S.cEdit[c.id] ? worldConstraintForm(d, c) : worldConstraintRow(d, c, true)); });
card.appendChild(rows);
} else {
card.appendChild(h("div", { class: "muted", style: "font-size:13px", text: "现在没有生效的规矩。" }));
}
if (S.cEdit["new"]) {
card.appendChild(worldConstraintForm(d, null));
} else {
card.appendChild(h("button", { class: "addlink", type: "button", "data-wk": "c:new", onclick: function () {
worldOpen("c", "new", { who: who, text: "", "public": "", until: "", until_time: "" });
} }, icon("plus"), "加一条规矩"));
}
var liftedCnt = (d.has_lifted === false && d.lifted_counts) ? (Number(d.lifted_counts[who]) || 0) : lifted.length;
if (liftedCnt > 0) {
var sub = h("div", { class: "sub-sec" });
sub.appendChild(h("button", { class: "addlink fold" + (S.worldShowLifted ? " open" : ""), type: "button", "data-wk": "c:lifted", onclick: function () {
S.worldShowLifted = !S.worldShowLifted;
if (S.worldShowLifted && d.has_lifted === false) {
renderWorld({ key: "c:lifted" });
loadWorld(true, { includeLifted: true });
return;
}
renderWorld({ key: "c:lifted" });
} }, icon("chev"), S.worldShowLifted ? "收起已解除的" : "已解除的 " + liftedCnt + " 条"));
if (S.worldShowLifted) {
if (d.has_lifted === false) {
sub.appendChild(h("div", { class: "muted", style: "font-size:12px;margin-top:8px", text: "正在加载已解除的规矩…" }));
} else {
var rows2 = h("div", { class: "lrows", style: "margin-top:8px" });
lifted.slice(0, 80).forEach(function (c) { rows2.appendChild(worldConstraintRow(d, c, false)); });
sub.appendChild(rows2);
}
}
card.appendChild(sub);
}
sec.appendChild(card);
return sec;
}
function worldConstraintRow(d, c, isActive) {
var row = h("div", { class: "lrow" + (isActive ? "" : " off"), "data-wk": "c:" + c.id });
row.appendChild(h("div", { class: "lt" },
h("div", null, h("span", { class: "what", text: c.text })),
h("div", { class: "lm" },
h("span", { text: "#" + c.id }),
c.created ? h("span", { text: String(c.created).slice(5, 16) + " 起" }) : null,
c.until ? h("span", { text: "到：" + c.until }) : null,
c.until_time ? h("span", { text: "到 " + String(c.until_time).slice(5, 16) + " 自动解除" }) : null,
h("span", { text: c["public"] ? "别人知道：" + c["public"] : "别人不知道" }),
h("span", { class: "tag", text: WORLD_SRC[c.source] || c.source || "" }),
!isActive && c.lifted_why ? h("span", { text: "解除：" + c.lifted_why }) : null)));
var acts = h("div", { class: "la" });
if (isActive) {
var edit = h("button", { class: "btn quiet sm", type: "button", title: "编辑" }, icon("edit"));
edit.addEventListener("click", function () {
worldOpen("c", c.id, { text: c.text || "", "public": c["public"] || "", until: c.until || "", until_time: shortTime(c.until_time, d.today) });
});
var lift = h("button", { class: "btn quiet sm", type: "button", title: "解除这条规矩" }, "解除");
armed(lift, "确认解除", function () { worldPost({ kind: "constraint", action: "delete", id: c.id }, "已解除"); });
acts.appendChild(edit);
acts.appendChild(lift);
} else {
var re = h("button", { class: "btn quiet sm", type: "button", title: "改回生效" }, icon("undo"), "恢复");
re.addEventListener("click", function () { worldPost({ kind: "constraint", action: "reopen", id: c.id }, "已恢复"); });
acts.appendChild(re);
}
row.appendChild(acts);
return row;
}
function worldConstraintForm(d, c) {
var key = c ? c.id : "new";
var wk = "c:" + key;
var f = S.cEdit[key];
var box = c
? edBox(wk, "改规矩", (c.who_label || worldLabel(d, c.who)) + " · #" + c.id)
: edBox(wk, "加一条规矩", f.who ? worldLabel(d, f.who) : "", "主人定的规矩");
box.appendChild(edSec(edInput(f.text, "规矩，例如：练成收放之前不许出藏经阁", function (v) { f.text = v; }, { area: true, cls: "ed-body", focus: true })));
var p = edProps();
if (!c && !f.who) {
edRow(p, "管谁", edChips((d.bots || []).map(function (b) { return { key: b.key, label: b.label }; }), f.who, function (v) { f.who = v; }));
}
edRow(p, "别人知道", edInput(f["public"], "空着就是别人不知道", function (v) { f["public"] = v; }), "别人知道的粗略说法，例如：在藏经阁闭关练功");
edRow(p, "解除条件", edInput(f.until, "可空，例如：在练的事 #3 练成", function (v) { f.until = v; }), "到什么时候为止：一句条件，记录员看到条件成了就撤");
edRow(p, "到点解除", edInput(f.until_time, "可空，例如 10-25 23:59", function (v) { f.until_time = v; }, { cls: "ed-num", auto: true }), "到这个时刻自动解除");
box.appendChild(edSec(p));
return worldFormFoot(box, function () { worldClose("c", key); }, c ? "保存" : "添加", function () {
if (!String(f.text || "").trim()) { toast("规矩不能空", { err: true }); return null; }
if (!c && !f.who) { toast("选一下管谁", { err: true }); return null; }
var until = fullTime(f.until_time, d.today);
if (until === null) { toast("到点解除写成 23:59 或 10-25 23:59", { err: true }); return null; }
var text = String(f.text || "").trim();
var findNew = function (w) {
var hit = null;
(w.constraints || []).forEach(function (x) { if (x.who === f.who && x.status === "active" && String(x.text || "").trim() === text) { hit = x; } });
return hit ? "c:" + hit.id : "";
};
return worldPost({ kind: "constraint", action: c ? "update" : "add", id: c ? c.id : "", who: f.who,
text: f.text, "public": f["public"], until: f.until, until_time: until },
c ? "已保存" : "已添加", function () { delete S.cEdit[key]; }, { from: wk, to: c ? wk : findNew });
}, function () { return worldDirty(f); });
}
function worldIntentionSection(d, who) {
var sec = h("div", { class: "lsec" }, lsecHead("打算", "她在对话里说过的；做完或对不上，由记录员按条撤掉；补写会照着走"));
var card = h("div", { class: "pc" });
var list = (d.intentions || []).filter(function (x) { return x.who === who; });
if (S.iEdit[who]) {
var editing = S.iEdit[who].id
? (list.filter(function (x) { return x.id === S.iEdit[who].id; })[0] || { id: S.iEdit[who].id, who: who })
: null;
card.appendChild(worldIntentionForm(d, editing, who));
} else {
if (list.length) {
var rows = h("div", { class: "lrows" });
list.forEach(function (x) { rows.appendChild(worldIntentionRow(d, x)); });
card.appendChild(rows);
} else {
card.appendChild(h("div", { class: "muted", style: "font-size:13px", text: "现在没有打算。" }));
}
card.appendChild(h("button", { class: "addlink", type: "button", "data-wk": "i:" + who, onclick: function () {
worldOpen("i", who, { who: who, text: "", window: "", why: "" });
} }, icon("plus"), "替她写一条打算"));
}
sec.appendChild(card);
return sec;
}
function worldIntentionRow(d, it) {
var row = h("div", { class: "lrow", "data-wk": "i:" + it.who });
row.appendChild(h("div", { class: "lt" },
h("div", null, h("span", { class: "what", text: it.text })),
it.why ? h("div", { class: "lm" }, h("span", { text: "怎么说起的：" + it.why })) : null,
h("div", { class: "lm" },
it.window ? h("span", { text: "时间：" + it.window }) : null,
it.created ? h("span", { text: String(it.created).slice(5, 16) + " 记的" }) : null,
h("span", { class: "tag", text: WORLD_SRC[it.source] || it.source || "" }))));
var acts = h("div", { class: "la" });
var edit = h("button", { class: "btn quiet sm", type: "button", title: "编辑" }, icon("edit"));
edit.addEventListener("click", function () { worldOpen("i", it.who, { id: it.id || "", who: it.who, text: it.text || "", window: it.window || "", why: it.why || "" }); });
var del = h("button", { class: "btn quiet sm danger", type: "button", title: "删除" }, icon("trash"));
armed(del, "确认删除", function () { worldPost({ kind: "intention", action: "delete", who: it.who, id: it.id || "" }, "已删除"); });
acts.appendChild(edit);
acts.appendChild(del);
row.appendChild(acts);
return row;
}
function worldIntentionForm(d, it, who) {
var key = who || (it ? it.who : "new");
var wk = "i:" + key;
var f = S.iEdit[key];
var isEdit = !!(it || (f && f.id));
var box = edBox(wk, isEdit ? "改打算" : "替她写一条打算", worldLabel(d, f.who || key), "补写会照着排");
box.appendChild(edSec(edInput(f.text, "打算，例如：下午想去温泉街挑布", function (v) { f.text = v; }, { area: true, cls: "ed-body", focus: true })));
var p = edProps();
if (!isEdit && !who) {
edRow(p, "谁的", edChips((d.bots || []).map(function (b) { return { key: b.key, label: b.label }; }), f.who, function (v) { f.who = v; }));
}
edRow(p, "什么时候", edInput(f.window, "可空，例如 13:00~16:00", function (v) { f.window = v; }), "大概什么时候去做；写了时间段，补写会把那段时间腾出来");
edRow(p, "怎么说起的", edInput(f.why, "可空，例如 15:11 她问今晚能不能去，主人答应了", function (v) { f.why = v; }, { area: true }),
"补写、记录员看；聊天时她只看到上面那句");
box.appendChild(edSec(p));
return worldFormFoot(box, function () { worldClose("i", key); }, isEdit ? "保存" : "添加", function () {
if (!String(f.text || "").trim()) { toast("打算不能空", { err: true }); return null; }
return worldPost({ kind: "intention", action: "set", id: f.id || "", who: f.who, text: f.text, window: f.window, why: String(f.why || "") },
f.id ? "已保存" : "已添加", function () { delete S.iEdit[key]; }, { from: wk, to: wk });
}, function () { return worldDirty(f); });
}
var COMP_DEC_STATUS = {
pending: "待拍板", idea: "待提", resolved: "已拍板",
completed: "已完成", cancelled: "已取消", lapsed: "已超时"
};
function worldCompanionSection(d, who) {
var comp = d.companionship || {};
var wrap = h("div", { "data-sec": "comp" });
var decsAll = worldCompDecisions(comp).filter(function (x) { return x.bot === who; });
var decsLive = decsAll.filter(function (x) { return x.status === "pending" || x.status === "idea" || x.injected; });
var decsRest = decsAll.filter(function (x) { return !(x.status === "pending" || x.status === "idea" || x.injected); });
if (decsAll.length) {
var secD = h("div", { class: "lsec" }, lsecHead("待拍板事项", "补写问过主人、等拍板或刚拍板的事；过期的可直接取消或删除"));
var cardD = h("div", { class: "pc" });
if (decsLive.length) {
var rowsD = h("div", { class: "lrows" });
decsLive.forEach(function (dec) {
var ek = "dec:" + dec.id;
rowsD.appendChild(S.mEdit[ek] ? worldCompDecForm(d, dec) : worldCompDecRow(dec));
});
cardD.appendChild(rowsD);
} else {
cardD.appendChild(h("div", { class: "muted", style: "font-size:13px", text: "现在没有待拍板或注入中的事项。" }));
}
if (decsRest.length) {
var subD = h("div", { class: "sub-sec" });
subD.appendChild(h("button", { class: "addlink fold" + (S.worldShowOldDecs ? " open" : ""), type: "button", "data-wk": "m:olddecs", onclick: function () {
S.worldShowOldDecs = !S.worldShowOldDecs;
renderWorld({ key: "m:olddecs" });
} }, icon("chev"), S.worldShowOldDecs ? "收起历史事项" : "已处理的历史 " + decsRest.length + " 条"));
if (S.worldShowOldDecs) {
var rowsD2 = h("div", { class: "lrows", style: "margin-top:8px" });
decsRest.slice(0, 40).forEach(function (dec) {
var ek = "dec:" + dec.id;
rowsD2.appendChild(S.mEdit[ek] ? worldCompDecForm(d, dec) : worldCompDecRow(dec));
});
subD.appendChild(rowsD2);
}
cardD.appendChild(subD);
}
secD.appendChild(cardD);
wrap.appendChild(secD);
}
var notices = (comp.notices || []).filter(function (x) { return x.bot === who; });
if (notices.length) {
var secM = h("div", { class: "lsec" }, lsecHead("待说留言", "主人休息期间攒着想说的话；24 小时内最新一条会注入聊天"));
var cardM = h("div", { class: "pc" });
var rowsM = h("div", { class: "lrows" });
notices.forEach(function (nt) {
var ek = "notice:" + who + ":" + String(nt.ts);
rowsM.appendChild(S.mEdit[ek] ? worldCompNoticeForm(d, nt) : worldCompNoticeRow(nt));
});
cardM.appendChild(rowsM);
secM.appendChild(cardM);
wrap.appendChild(secM);
}
return wrap;
}
function worldCompDecRow(dec) {
var ek = "dec:" + dec.id;
var isPending = dec.status === "pending" || dec.status === "idea";
var row = h("div", { class: "lrow" + ((isPending || dec.injected) ? "" : " off"), "data-wk": "m:" + ek });
row.appendChild(h("div", { class: "lt" },
h("div", null, h("span", { class: "what", text: dec.question || "（无问题文本）" })),
dec.choice ? h("div", { class: "lm" }, h("span", { text: "决定：" + dec.choice })) : null,
h("div", { class: "lm" },
h("span", { text: "#" + dec.id }),
dec.injected ? h("span", { class: "tag acc", text: "注入中" }) : null,
h("span", { class: "tag", text: COMP_DEC_STATUS[dec.status] || dec.status }),
dec.created ? h("span", { text: String(dec.created).slice(5, 16) }) : null,
dec.intent ? h("span", { text: "绑定 #" + dec.intent }) : null)));
var acts = h("div", { class: "la" });
if (isPending) {
var cancel = h("button", { class: "btn quiet sm", type: "button", title: "标为已取消（不再提示她等拍板）" }, "取消");
armed(cancel, "确认取消", function () {
worldPost({ kind: "comp_decision", action: "cancel", id: dec.id }, "已取消");
});
acts.appendChild(cancel);
}
var edit = h("button", { class: "btn quiet sm", type: "button", title: "编辑" }, icon("edit"));
edit.addEventListener("click", function () {
worldOpen("m", ek, { id: dec.id, question: dec.question || "", choice: dec.choice || "", status: dec.status || "pending" });
});
var del = h("button", { class: "btn quiet sm danger", type: "button", title: "彻底删除" }, icon("trash"));
armed(del, "确认删除", function () {
worldPost({ kind: "comp_decision", action: "delete", id: dec.id }, "已删除");
});
acts.appendChild(edit);
acts.appendChild(del);
row.appendChild(acts);
return row;
}
function worldCompDecForm(d, dec) {
var key = "dec:" + dec.id;
var wk = "m:" + key;
var f = S.mEdit[key];
var box = edBox(wk, "改待拍板事项", worldLabel(d, dec.bot) + " · #" + dec.id);
box.appendChild(edSec(edInput(f.question, "问主人的问题", function (v) { f.question = v; }, { area: true, cls: "ed-body", focus: true })));
var p = edProps();
edRow(p, "状态", edChips([
{ key: "pending", label: "待拍板" },
{ key: "resolved", label: "已拍板" },
{ key: "completed", label: "已完成" },
{ key: "cancelled", label: "已取消" }
], f.status, function (v) { f.status = v; }));
edRow(p, "主人拍板", edInput(f.choice, "可空，例如：改吃辣炒蛏子", function (v) { f.choice = v; }, { area: true }));
box.appendChild(edSec(p));
return worldFormFoot(box, function () { worldClose("m", key); }, "保存", function () {
return worldPost({
kind: "comp_decision", action: "update", id: dec.id,
question: f.question, choice: f.choice, status: f.status
}, "已保存", function () { delete S.mEdit[key]; }, { from: wk, to: wk });
}, function () { return worldDirty(f); });
}
function worldCompNoticeRow(nt) {
var ek = "notice:" + nt.bot + ":" + String(nt.ts);
var row = h("div", { class: "lrow", "data-wk": "m:" + ek });
row.appendChild(h("div", { class: "lt" },
h("div", null, h("span", { class: "what", text: nt.text })),
h("div", { class: "lm" },
nt.injected ? h("span", { class: "tag acc", text: "注入中" }) : null,
nt.at ? h("span", { text: nt.at + " 留的" }) : null)));
var acts = h("div", { class: "la" });
var edit = h("button", { class: "btn quiet sm", type: "button", title: "编辑" }, icon("edit"));
edit.addEventListener("click", function () {
worldOpen("m", ek, { who: nt.bot, ts: nt.ts, text: nt.text || "" });
});
var del = h("button", { class: "btn quiet sm danger", type: "button", title: "删除这条留言" }, icon("trash"));
armed(del, "确认删除", function () {
worldPost({ kind: "comp_notice", action: "delete", who: nt.bot, ts: nt.ts, text: nt.text }, "已删除");
});
acts.appendChild(edit);
acts.appendChild(del);
row.appendChild(acts);
return row;
}
function worldCompNoticeForm(d, nt) {
var key = "notice:" + nt.bot + ":" + String(nt.ts);
var wk = "m:" + key;
var f = S.mEdit[key];
var box = edBox(wk, "改待说留言", worldLabel(d, nt.bot) + (nt.at ? " · " + nt.at : ""));
box.appendChild(edSec(edInput(f.text, "留言内容", function (v) { f.text = v; }, { area: true, cls: "ed-body", focus: true })));
return worldFormFoot(box, function () { worldClose("m", key); }, "保存", function () {
if (!String(f.text || "").trim()) { toast("留言不能空", { err: true }); return null; }
return worldPost({
kind: "comp_notice", action: "update", who: nt.bot, ts: nt.ts, text: f.text
}, "已保存", function () { delete S.mEdit[key]; }, { from: wk, to: wk });
}, function () { return worldDirty(f); });
}
var WORLD_SEED_ROWS = [["twists", "白天的小事"], ["night_twists", "晚上的小事"], ["pastimes", "消遣"],
["idles", "白天闲着时"], ["night_idles", "晚上闲着时"]];
function worldSeedSection(d, who) {
var sec = h("div", { class: "lsec" }, lsecHead("天象与当日已发生插曲", "0 点只定天气、底色心情与三餐参考；插曲与消遣在每轮补写时按实时天色和库存现抽，真采用后记入下方"));
var seed = d.seed || {};
var card = h("div", { class: "pc", "data-wk": "s:" + who });
if (!Object.keys(seed).length) {
card.appendChild(h("div", { class: "muted", style: "font-size:13px", text: "这天还没抽。" }));
sec.appendChild(card);
return sec;
}
var mine = function (v) { return v && typeof v === "object" && !Array.isArray(v) ? v[who] : v; };
var rows = h("div", { class: "kvl" });
var line = function (label, value, inline) {
var items = (Array.isArray(value) ? value : [value]).map(function (x) { return x === undefined || x === null ? "" : String(x).trim(); })
.filter(Boolean);
if (!items.length) { return null; }
var v = h("div");
if (items.length > 1 && !inline) {
v.className = "nlist";
items.forEach(function (x) { v.appendChild(h("div", { text: x })); });
} else {
v.textContent = items.join("、");
}
rows.appendChild(h("div", null, h("span", { class: "when-b", text: label }), v));
return v;
};
var hourly = seed.hourly || [];
var wv = line("天气", seed.weather_day || seed.weather) || (hourly.length ? line("天气", "分时段") : null);
if (wv && hourly.length) {
var hrs = h("div", { class: "kv-hours" });
hourly.forEach(function (x) { hrs.appendChild(h("div", null, h("span", { text: x.from + "–" + x.to }), h("span", { text: x.text }))); });
wv.appendChild(hrs);
}
line("起床时的心情", mine(seed.moods));
line("这天的基调", mine(seed.tone));
line("已发生框架活动", mine(seed.today_frames));
line("两人一起", (seed.today_together && seed.today_together.length) ? seed.today_together : seed.together);
WORLD_SEED_ROWS.forEach(function (r) { line(r[1], mine(seed[r[0]])); });
line("意外", mine(seed.accident));
var myFoiled = (Array.isArray(seed.foiled) ? seed.foiled : [])
.filter(function (f) { return f && (!f.bot || f.bot === who) && f.want && f.why; })
.map(function (f) { return "想「" + f.want + "」→ " + f.why + (f.instead ? "，改「" + f.instead + "」" : ""); });
line("临时变卦", myFoiled);
var menu = (seed.meals || {}).menu || {};
Object.keys(menu).forEach(function (k) { line(k, menu[k], true); });
card.appendChild(rows);
sec.appendChild(card);
return sec;
}
function worldStepNotesSection(d) {
var sec = h("div", { class: "lsec" }, lsecHead("补写注意事项", "只给补写看；一行一条，改完从下一次补写起生效"));
var value = String(d.step_notes || "");
var card = h("div", { class: "pc", "data-wk": "n:step" });
var f = S.nEdit["step"];
if (!f) {
var rows = value.split(/\n/).map(function (x) { return String(x).trim(); }).filter(Boolean);
if (rows.length) {
var lines = h("div", { class: "nlist" });
rows.forEach(function (x) { lines.appendChild(h("div", { text: x })); });
card.appendChild(lines);
} else {
card.appendChild(h("div", { class: "muted", style: "font-size:13px", text: "还没有填。" }));
}
var edit = h("button", { class: "btn sm", type: "button" }, icon("edit"), "编辑");
edit.addEventListener("click", function () { worldOpen("n", "step", { text: value }); });
card.appendChild(h("div", { class: "pc-f" }, edit));
} else {
var box = edBox(null, "改补写注意事项", "只给补写看", "下一次补写起生效");
box.appendChild(edSec(edInput(f.text, "一行一条，例如：不要总写走神；晚上不要写充电", function (v) { f.text = v; }, { area: true, cls: "ed-body", max: 420, focus: true })));
worldFormFoot(box, function () { worldClose("n", "step"); }, "保存", function () {
return worldPost({ kind: "step_notes", text: String(f.text || "") }, "已保存（下一次补写起生效）", function () { delete S.nEdit["step"]; },
{ from: "n:step", to: "n:step" });
}, function () { return worldDirty(f); });
card.appendChild(box);
}
sec.appendChild(card);
return sec;
}
function worldRoutineSection(d, b) {
var sec = h("div", { class: "lsec" }, lsecHead("作息骨架", "每天按这个加一点随机浮动定起床、入睡；补写照着它安排一天"));
sec.appendChild(worldRoutineCard(d, b));
return sec;
}
function worldRoutineCard(d, b) {
var rmap = (d.routine && d.routine.bots && typeof d.routine.bots === "object") ? d.routine.bots : (d.routine || {});
var r = rmap[b.key] || {};
var plan = (d.day_plan || {})[b.key] || {};
var card = h("div", { class: "pc", "data-wk": "r:" + b.key });
var f = S.rEdit[b.key];
if (!f) {
var lines = h("div", { class: "kvl" });
var kv = function (k, v) { lines.appendChild(h("div", null, h("span", { class: "when-b", text: k }), h("span", { text: v }))); };
kv(d.date === d.today ? "今天定的" : String(d.date).slice(5) + " 定的", plan.wake ? plan.wake + " 起床 · " + plan.sleep + " 入睡" : "还没定");
kv("起床", (r.wake || "—") + "（前后浮动 " + (r.wake_jitter_min || 0) + " 分钟）");
kv("入睡", (r.sleep || "—") + "（前后浮动 " + (r.sleep_jitter_min || 0) + " 分钟）");
kv("三餐", (r.meals || []).join("、") || "—");
if (r.notes) { kv("备注", r.notes); }
card.appendChild(lines);
var edit = h("button", { class: "btn sm", type: "button" }, icon("edit"), "编辑");
edit.addEventListener("click", function () {
worldOpen("r", b.key, {
wake: r.wake || "", wake_jitter_min: String(r.wake_jitter_min || 0), sleep: r.sleep || "", sleep_jitter_min: String(r.sleep_jitter_min || 0),
meals: (r.meals || []).join("、"),
notes: r.notes || ""
});
});
card.appendChild(h("div", { class: "pc-f" }, edit));
return card;
}
var box = edBox(null, "改作息骨架", b.label || worldLabel(d, b.key), "今天的已经定了，明天起按新的");
var p = edProps();
edRow(p, "起床", [edInput(f.wake, "06:30", function (v) { f.wake = v; }, { cls: "ed-num", auto: true, focus: true }),
h("span", { class: "ed-n", text: "前后浮动" }), edInput(f.wake_jitter_min, "0", function (v) { f.wake_jitter_min = v; }, { cls: "ed-num", auto: true }),
h("span", { class: "ed-n", text: "分钟" })]);
edRow(p, "入睡", [edInput(f.sleep, "23:00", function (v) { f.sleep = v; }, { cls: "ed-num", auto: true }),
h("span", { class: "ed-n", text: "前后浮动" }), edInput(f.sleep_jitter_min, "0", function (v) { f.sleep_jitter_min = v; }, { cls: "ed-num", auto: true }),
h("span", { class: "ed-n", text: "分钟" })]);
edRow(p, "三餐", edInput(f.meals, "07:00–08:00、11:30–13:00、17:30–19:00", function (v) { f.meals = v; }, { area: true }),
"每顿写一个时间段（在这段里吃就行），几顿用顿号或逗号隔开");
edRow(p, "备注", edInput(f.notes, "例如：不必每天睡觉，但要有必要的休息", function (v) { f.notes = v; }, { area: true }));
box.appendChild(edSec(p));
worldFormFoot(box, function () { worldClose("r", b.key); }, "保存", function () {
var clock = /^\d{1,2}[:：]\d{2}$/;
var wake = String(f.wake || "").trim().replace("：", ":"), sleep = String(f.sleep || "").trim().replace("：", ":");
if (!clock.test(wake) || !clock.test(sleep)) { toast("起床、入睡写成 06:30 这样", { err: true }); return null; }
var data = {
wake: wake, wake_jitter_min: parseInt(f.wake_jitter_min, 10) || 0,
sleep: sleep, sleep_jitter_min: parseInt(f.sleep_jitter_min, 10) || 0,
meals: String(f.meals || "").split(/[、,，\s]+/).filter(Boolean),
notes: String(f.notes || "").trim()
};
return worldPost({ kind: "routine", who: b.key, data: data }, "已保存（今天的起床入睡已经定了，明天起按新的）", function () { delete S.rEdit[b.key]; },
{ from: "r:" + b.key, to: "r:" + b.key });
}, function () { return worldDirty(f); });
card.appendChild(box);
return card;
}
setInterval(function () {
if (S.view !== "world" || document.hidden || !S.world) { return; }
var now = worldNowMs();
var done = worldTick(now);
var next = worldMs((S.world.status || {}).next_step);
var stepDue = next !== null && now > next + 90000 && S.worldLoadedAt + (S.worldOffset || 0) < next + 90000;
var quiet = Date.now() - (S.worldLoadedAt || 0) > 60000;
if ((done || stepDue) && quiet && !worldEditing() && !S.worldBusy && !S.worldLoading) { loadWorld(true); }
}, 1000);
$("worldStatusBtn").addEventListener("click", function () {
S.worldShowStatus = !S.worldShowStatus;
renderWorld(S.worldShowStatus ? { toTop: true } : {});
});
$("worldRefresh").addEventListener("click", function () {
if (!worldGuard()) { return; }
loadWorld().then(function () { if (!S.worldErr) { toast("已刷新"); } });
});
var THING_TONE = { "还新鲜": "ok", "还行": "acc", "快不行了": "warn", "坏了": "bad", "活养着": "acc" };
var THING_RANK = { "坏了": 0, "快不行了": 1, "还行": 2, "还新鲜": 3, "活养着": 4 };
function thingTone(it) { return it.ended ? "gone" : (THING_TONE[(it.fresh || {}).level] || "ok"); }
function thingRank(it) {
if (it.ended) { return 9; }
var r = THING_RANK[(it.fresh || {}).level];
if (r === undefined) { r = 3; }
return it.low ? Math.min(r, 1) : r;
}
function thingDot(it) {
var tone = thingTone(it);
return it.low && (tone === "ok" || tone === "acc") ? "warn" : tone;
}
function thingGauge(label, share, tone, text, title) {
var known = share !== null && share !== undefined;
return h("div", { class: "tgauge " + tone },
h("span", { class: "tg-l", text: label }),
h("span", { class: "tg-t" + (known ? "" : " unk"), title: title || null },
known ? h("i", { style: "width:" + (Math.max(0, Math.min(1, share)) * 100).toFixed(1) + "%" }) : null),
h("span", { class: "tg-x", text: text }));
}
function thingGauges(it) {
var f = it.fresh || {}, live = f.level === "活养着";
var keep = live ? 1 : Math.max(0, 1 - (+f.x || 0));
var left = String(it.left || "");
var m = it.measured;
return h("div", { class: "tgauges" },
thingGauge("保鲜", keep, live ? "acc" : thingTone(it), f.text || "",
live ? "活养着，不算放了多久" : "已经放了相当于能放多久的 " + Math.round((+f.x || 0) * 100) + "%"),
thingGauge("余量", it.share, it.low ? "warn" : "acc", left,
it.share === null || it.share === undefined ? "吃过、用过，没说剩多少"
: (m ? "对着" + (m.pack ? "一包 " + m.pack + " " + m.unit + "（买来不止一包就对着买来的那么多）" : "买来的那么多") : "对着一开始的那么多")
+ "还剩 " + Math.round(it.share * 100) + "%"),
thingTexture(it));
}
var TEXTURE_RANK = { ok: 0, acc: 1, warn: 2, bad: 3 };
function thingTexture(it) {
if (it.texture === null || it.texture === undefined) { return null; }
var rows = it.quality || [], tone = "ok";
rows.forEach(function (q) {
var t = q.danger ? "bad" : q.level >= 2 ? "warn" : q.level === 1 ? "acc" : "ok";
if (TEXTURE_RANK[t] > TEXTURE_RANK[tone]) { tone = t; }
});
var text = rows.map(function (q) { return q.text + (q.fix && (q.level >= 1 || q.danger) ? "（" + q.fix + "）" : ""); }).join("；");
return thingGauge("口感", it.texture, tone, text || "没什么变化", "跟刚有的时候比，口感还剩 " + Math.round(it.texture * 100) + "%");
}
function thingFind(id) {
return ((S.things && S.things.items) || []).filter(function (x) { return x.id === id; })[0] || null;
}
function thingIsStart(what) { return !!S.things && S.things.steps.start.indexOf(what) >= 0; }
function thingIsEnd(what) { return !!S.things && S.things.steps.end.indexOf(what) >= 0; }
function loadThings(silent, opts) {
opts = opts || {};
var wantEnded = !!(opts.includeEnded || S.thingsHasEnded || S.thingsFilter === "gone" || S.thingsFilter === "all");
if (S.thingsLoading && !(opts.includeEnded && S.things && !S.things.has_ended)) { return Promise.resolve(); }
S.thingsLoading = true;
return api("ctx/things", wantEnded ? { include_ended: 1 } : {}).then(function (d) {
S.thingsLoading = false;
if (d && d.has_ended) { S.thingsHasEnded = true; }
var sig = dataSig(d);
var changed = (sig !== S.vSig.things);
S.things = d;
S.thingsErr = "";
S.vAt.things = Date.now();
S.vSig.things = sig;
delete S.vDirty.things;
if (S.thingsFocus && S.things) {
var fid = S.thingsFocus;
var fObj = objFind(fid), fIt = fObj || thingFind(fid);
if (fIt) {
if (fIt.ended && S.thingsFilter === "now") { S.thingsFilter = "all"; }
if (S.thingsFilter === "future") { S.thingsFilter = fIt.ended ? "all" : "now"; }
tReveal(!!fObj, fIt);
}
}
if (changed) { renderSide(); }
if (S.view === "things" && (changed || !S.vDom.things || S.vRenderedSig.things !== sig || S.thingsFocus)) {
renderThings();
S.vDom.things = true;
S.vRenderedSig.things = sig;
}
}).catch(function (e) {
S.thingsLoading = false;
S.thingsErr = errMsg(e);
renderSide();
if (S.view === "things") { renderThings(); }
if (!silent && S.view === "things") { toast("家里的吃的读取失败：" + S.thingsErr, { err: true }); }
});
}
function thingPost(body, okMsg, done, focusId) {
return post("ctx/things/edit", body).then(function (r) {
if (r && r.ok === false) { toast("没改成：" + (r.why || "不知道为什么"), { err: true }); return; }
if (done) { done(); }
if (okMsg) { toast(okMsg); }
var id = focusId || (r && r.id) || "";
if (id) { S.thingsOpen[id] = true; S.thingsFocus = id; }
return loadThings(true);
}).catch(function (e) {
toast("没保存：" + errMsg(e), { err: true });
});
}
function thingGuard(except) {
var dirty = Object.keys(S.tEdit).filter(function (k) { return k !== except && worldDirty(S.tEdit[k]); })[0];
if (dirty) {
toast("先保存或取消正在改的那一项", { err: true });
var el = $("thingsBody").querySelector('[data-tf="' + dirty + '"]');
if (el) { thingsReveal(el); worldFlash(el); }
return false;
}
Object.keys(S.tEdit).forEach(function (k) { if (k !== except) { delete S.tEdit[k]; } });
return true;
}
function thingOpenForm(key, f) {
if (!thingGuard(key)) { return; }
S.tEdit[key] = worldDraft(f);
renderThings({ form: key });
}
function thingCloseForm(key) {
delete S.tEdit[key];
renderThings();
}
function thingsReveal(el) { revealIn(thingsScroller(), el); }
function thingsScroller() { return $("thingsBody").parentNode; }
function thingsAnchor() {
var sc = thingsScroller(), top0 = sc.getBoundingClientRect().top;
if (sc.scrollTop < 2) { return null; }
var rows = $("thingsBody").querySelectorAll("[data-tk]");
for (var i = 0; i < rows.length; i++) {
var r = rows[i].getBoundingClientRect();
if (r.bottom > top0 + 4) { return { key: rows[i].getAttribute("data-tk"), top: r.top - top0, y: sc.scrollTop }; }
}
return { key: "", top: 0, y: sc.scrollTop };
}
function thingsPlace(a) {
if (!a) { return; }
var sc = thingsScroller();
var el = a.key ? $("thingsBody").querySelector('[data-tk="' + a.key + '"]') : null;
if (el) { sc.scrollTop += el.getBoundingClientRect().top - sc.getBoundingClientRect().top - a.top; }
else { sc.scrollTop = a.y; }
}
function thingRedraw(id) {
var obj = objFind(id), it = obj || thingFind(id);
var old = it ? $("thingsBody").querySelector('[data-tk="t:' + it.id + '"]') : null;
if (!old) { renderThings(); return; }
var sc = thingsScroller(), y = sc.scrollTop;
var row = obj ? objRow(it) : thingRow(it);
old.parentNode.replaceChild(row, old);
Array.prototype.forEach.call(row.querySelectorAll("textarea[data-fit]"), worldFit);
if (Math.abs(sc.scrollTop - y) > 1) { sc.scrollTop = y; }
var top0 = sc.getBoundingClientRect().top, r = row.getBoundingClientRect();
if (r.top < top0) { sc.scrollTop += r.top - top0 - 8; }
}
function thingsHead(title, iconName) {
$("thingsTitle").textContent = title;
var av = $("thingsAv");
if (av && av.getAttribute("data-now") !== iconName) {
clear(av);
av.appendChild(icon(iconName));
av.setAttribute("data-now", iconName);
}
}
var T_WHENS = [["now", "现有的"], ["future", "未来"], ["gone", "没了的"], ["all", "全部"]];
var T_CATS = [["", "全部"], ["food", "吃的"], ["item", "东西"]];
var T_STATES = [["", "全部"], ["hurry", "快不行了"], ["bad", "按时间算坏了"], ["low", "余量不多"]];
var T_SORTS = [["new", "新到旧"], ["old", "旧到新"], ["urgent", "要紧的在前"], ["touched", "最近动过的在前"], ["name", "按名字"]];
function tDefaultPick() { return { where: "here", cat: "", state: "", kind: "", sort: "new" }; }
function tPick() { return S.tPick; }
function tAllEntries(d) {
if (!d) { return []; }
var out = [];
(d.items || []).forEach(function (x) { out.push({ it: x, obj: false }); });
(d.objects || []).forEach(function (x) { out.push({ it: x, obj: true }); });
return out;
}
function tKindOf(x, objectMode) { return objectMode ? objKind(x) : (x.kind || ""); }
function tPassWhere(x, where) {
var d = S.things || {};
if (!(d.homes || []).length || !where || where === "all") { return true; }
var w = x.where || "";
if (where === "here") { return w === "带在身上" || w === (d.home || ""); }
return w === where;
}
function tPassState(x, objectMode, state) {
if (!state) { return true; }
if (objectMode) { return false; }
var level = (x.fresh || {}).level;
if (state === "hurry") { return !x.ended && level === "快不行了"; }
if (state === "bad") { return !x.ended && level === "坏了"; }
if (state === "low") { return !x.ended && !!x.low; }
return true;
}
function tPassAll(entry, skip) {
var x = entry.it, objectMode = entry.obj, p = tPick(), filter = S.thingsFilter;
if (skip !== "when" && ((filter === "now" && x.ended) || (filter === "gone" && !x.ended))) { return false; }
if (skip !== "cat" && p.cat && ((p.cat === "item") !== objectMode)) { return false; }
if (skip !== "where" && !tPassWhere(x, p.where)) { return false; }
if (skip !== "state" && !tPassState(x, objectMode, p.state)) { return false; }
if (skip !== "kind" && p.kind && tKindOf(x, objectMode) !== p.kind) { return false; }
return true;
}
function tLastAt(x) {
var st = (x.stages || [])[(x.stages || []).length - 1];
return String((x.ended && x.ended.at) || (st && st.at) || x.created || "");
}
function tNum(x) { var m = /(\d+)/.exec(String(x.id || "")); return m ? +m[1] : 0; }
function tSort(entries) {
var s = tPick().sort;
if (s === "new") {
entries.sort(function (ea, eb) { return String(eb.it.created).localeCompare(String(ea.it.created)) || tNum(eb.it) - tNum(ea.it); });
} else if (s === "old") {
entries.sort(function (ea, eb) { return String(ea.it.created).localeCompare(String(eb.it.created)) || tNum(ea.it) - tNum(eb.it); });
} else if (s === "name") {
entries.sort(function (ea, eb) { return String(ea.it.name || "").localeCompare(String(eb.it.name || ""), "zh"); });
} else if (s === "touched") {
entries.sort(function (ea, eb) { return tLastAt(eb.it).localeCompare(tLastAt(ea.it)); });
} else if (s === "urgent") {
entries.sort(function (ea, eb) {
var ra = ea.obj ? 50 : thingRank(ea.it), rb = eb.obj ? 50 : thingRank(eb.it);
if (ra !== rb) { return ra - rb; }
if (!ea.obj && !eb.obj) {
if (ea.it.ended && eb.it.ended) { return String(eb.it.ended.at).localeCompare(String(ea.it.ended.at)); }
var ba = (ea.it.fresh || {}).bad_at || "9999", bb = (eb.it.fresh || {}).bad_at || "9999";
if (ba !== bb) { return ba.localeCompare(bb); }
}
return String(eb.it.created).localeCompare(String(ea.it.created)) || tNum(eb.it) - tNum(ea.it);
});
}
return entries;
}
function tWhereLabel(v) {
var d = S.things || {};
if (v === "here") { return "这一处" + (d.home ? "（" + d.home + "）" : ""); }
return v === "all" ? "全部" : v;
}
function tSet(key, value) {
if (key === "when") {
S.thingsFilter = value;
if ((value === "gone" || value === "all") && S.things && S.things.has_ended === false) {
renderDataPage({ toTop: true });
loadThings(false, { includeEnded: true });
return;
}
renderDataPage({ toTop: true });
return;
}
tPick()[key] = value;
renderDataPage();
}
function tReveal(objectMode, x) {
if (!x) { return; }
var p = tPick();
if (p.cat && ((p.cat === "item") !== !!objectMode)) { p.cat = ""; }
if (!tPassWhere(x, p.where)) { p.where = "all"; }
if (p.state && !tPassState(x, !!objectMode, p.state)) { p.state = ""; }
if (p.kind && tKindOf(x, !!objectMode) !== p.kind) { p.kind = ""; }
}
function tPicked() {
var p = tPick(), d = S.things || {}, out = [];
var lab = function (rows, v) { return (rows.filter(function (x) { return x[0] === v; })[0] || [0, v])[1]; };
if (p.sort !== "new") { out.push({ key: "sort", label: "排序：" + lab(T_SORTS, p.sort), reset: "new" }); }
if (p.cat) { out.push({ key: "cat", label: lab(T_CATS, p.cat), reset: "" }); }
if ((d.homes || []).length && p.where !== "here") { out.push({ key: "where", label: "在哪：" + tWhereLabel(p.where), reset: "here" }); }
if (p.state) { out.push({ key: "state", label: lab(T_STATES, p.state), reset: "" }); }
if (p.kind) { out.push({ key: "kind", label: "类别：" + p.kind, reset: "" }); }
return out;
}
function tEndedCountEst() {
var d = S.things || {}, es = d.ended_summary;
if (!es || d.has_ended) { return null; }
var p = tPick();
if (p.state || p.kind) { return null; }
var byW = es.by_where || {};
var sum = 0;
Object.keys(byW).forEach(function (w) {
if ((d.homes || []).length && p.where && p.where !== "all") {
if (p.where === "here") {
if (w !== "带在身上" && w !== (d.home || "")) { return; }
} else if (w !== p.where) {
return;
}
}
var slot = byW[w] || {};
if (!p.cat) { sum += (slot.food || 0) + (slot.item || 0); }
else if (p.cat === "item") { sum += (slot.item || 0); }
else { sum += (slot.food || 0); }
});
return sum;
}
function tWhenSeg(entries) {
var seg = clear($("thingsWhen"));
if (!entries) { return; }
var filter = S.thingsFilter;
var pass = entries.filter(function (e) { return tPassAll(e, "when"); });
var nowCnt = pass.filter(function (e) { return !e.it.ended; }).length;
var goneEst = tEndedCountEst();
var goneCnt = goneEst !== null ? goneEst : pass.filter(function (e) { return !!e.it.ended; }).length;
var counts = {
now: nowCnt,
gone: goneCnt,
all: nowCnt + goneCnt,
future: futureList(null, "").length
};
T_WHENS.forEach(function (o) {
seg.appendChild(h("button", { type: "button", class: o[0] === filter ? "on" : "", "aria-pressed": o[0] === filter ? "true" : "false",
onclick: function () { if (o[0] !== S.thingsFilter) { tSet("when", o[0]); } } },
o[1], h("span", { class: "wcount", text: String(counts[o[0]]) })));
});
}
function tMatch(entry, q) {
if (!q) { return true; }
var x = entry.it;
var fields = entry.obj
? [x.id, x.name, x.kind, x.look, x.inside, x.origin, x.place, x.holder_label, x.state, x.owner_label, x.container, x.container_name]
: [x.id, x.name, x.kind, x.origin, x.place];
return fields.join(" ").toLowerCase().indexOf(q) >= 0;
}
function tHiddenHint(hidden, filter, none) {
var p = tPick(), why = {}, order = [];
hidden.forEach(function (entry) {
var x = entry.it, k;
if (filter === "now" && x.ended) { k = "已经没了"; }
else if (filter === "gone" && !x.ended) { k = "还在的"; }
else if (!tPassWhere(x, p.where)) { k = x.where === "带在身上" ? "带在身上" : "在" + (x.where || "别处"); }
else { k = "被筛选挡住"; }
if (!why[k]) { why[k] = 0; order.push(k); }
why[k] += 1;
});
var parts = order.map(function (k) { return k + " " + why[k]; }).join(" · ");
return h("div", { class: none ? "muted" : "thidden", style: none ? "font-size:13px;line-height:1.7" : null },
(none ? "照现在的条件没有对得上的。别处还有 " : "别处还有 ") + hidden.length + " 件对得上：" + parts,
h("button", { class: "tlink", type: "button", style: none ? "font-size:13px;margin-left:8px" : null, onclick: function () {
S.thingsFilter = "all";
p.where = "all"; p.cat = ""; p.state = ""; p.kind = "";
if (S.things && S.things.has_ended === false) {
renderDataPage({ toTop: true });
loadThings(false, { includeEnded: true });
return;
}
renderDataPage({ toTop: true });
} }, "放开一起看"));
}
function tChips(key, opts, cur, counts) {
var wrap = h("div", { class: "chips" });
opts.forEach(function (o) {
wrap.appendChild(h("button", { type: "button", class: "chip-t" + (o[0] === cur ? " on" : ""), onclick: function () {
if (o[0] !== cur) { tSet(key, o[0]); }
} }, o[1], counts && counts[o[0]] !== undefined ? h("span", { class: "wcount", text: String(counts[o[0]]) }) : null));
});
return wrap;
}
function tFilterPanel(entries) {
var p = tPick(), d = S.things || {};
var panel = h("div", { class: "tfilt" });
var row = function (label, body) { panel.appendChild(h("div", { class: "fg" }, h("b", { text: label }), body)); };
var count = function (skip, pass) { return entries.filter(function (e) { return tPassAll(e, skip) && pass(e); }).length; };
row("排序", tChips("sort", T_SORTS, p.sort));
var cc = {};
T_CATS.forEach(function (o) { cc[o[0]] = count("cat", function (e) { return !o[0] || ((o[0] === "item") === e.obj); }); });
row("类型", tChips("cat", T_CATS, p.cat, cc));
if ((d.homes || []).length) {
var wopts = [["here", tWhereLabel("here")], ["带在身上", "带在身上"]];
(d.homes || []).forEach(function (hm) { if (hm !== d.home) { wopts.push([hm, hm]); } });
wopts.push(["all", "全部"]);
var wc = {};
wopts.forEach(function (o) { wc[o[0]] = count("where", function (e) { return tPassWhere(e.it, o[0]); }); });
row("在哪", tChips("where", wopts, p.where, wc));
}
var sc = {};
T_STATES.forEach(function (o) { sc[o[0]] = count("state", function (e) { return tPassState(e.it, e.obj, o[0]); }); });
row("状态", tChips("state", T_STATES, p.state, sc));
var kinds = {};
entries.forEach(function (e) { if (tPassAll(e, "kind")) { var k = tKindOf(e.it, e.obj); if (k) { kinds[k] = (kinds[k] || 0) + 1; } } });
var sel = h("select", { class: "inp" });
sel.appendChild(h("option", { value: "", text: "全部" }));
Object.keys(kinds).sort(function (a, b) { return kinds[b] - kinds[a] || a.localeCompare(b, "zh"); }).forEach(function (k) {
sel.appendChild(h("option", { value: k, text: k + "（" + kinds[k] + "）" }));
});
if (p.kind && !kinds[p.kind]) { sel.appendChild(h("option", { value: p.kind, text: p.kind + "（0）" })); }
sel.value = p.kind;
sel.addEventListener("change", function () { tSet("kind", sel.value); });
row("类别", sel);
var foot = h("div", { class: "ffoot" });
foot.appendChild(h("button", { class: "btn sm quiet", type: "button", disabled: !tPicked().length, onclick: function () {
S.tPick = tDefaultPick();
renderDataPage();
} }, "都恢复默认"));
foot.appendChild(h("button", { class: "btn sm", type: "button", onclick: function () { S.tPanel = false; renderDataPage(); } }, "收起"));
panel.appendChild(foot);
return panel;
}
function renderDataPage(opt) {
thingsHead("吃的和东西", "box");
opt = opt || {};
var anchor = opt.toTop ? null : opt.anchor !== undefined ? opt.anchor : thingsAnchor();
var box = clear($("thingsBody"));
var d = S.things;
if (!d) {
tWhenSeg(null);
if (S.thingsErr) {
box.appendChild(errState("吃的和东西读取失败", S.thingsErr, function () { loadThings(); }));
} else {
box.appendChild(skeleton("people", ["height:120px", "height:260px"]));
}
return;
}
$("thingsSub").textContent = "此刻 " + String(d.now || "").slice(11, 16) + " 现算 · 记录员记的 + 世界线里做完的段标的";
var entries = tAllEntries(d);
tWhenSeg(entries);
var bar = h("div", { class: "tbar" });
var q = h("input", { class: "inp", type: "text", placeholder: "搜名字、编号、样子、在哪、哪来的", value: S.thingsQ });
q.addEventListener("input", function () { S.thingsQ = q.value; drawDataList(); });
bar.appendChild(h("label", { class: "search" }, thingSearchIcon(), q));
var future = S.thingsFilter === "future";
var picked = future ? [] : tPicked();
bar.appendChild(h("button", { class: "btn sm fbtn" + (!future && (S.tPanel || picked.length) ? " on" : ""), type: "button",
"aria-expanded": !future && S.tPanel ? "true" : "false", disabled: future,
title: future ? "未来那张单子按世界线排，不分在哪、状态、类别" : null,
onclick: function () { S.tPanel = !S.tPanel; renderDataPage(); } },
icon("filter"), "筛选", picked.length ? h("span", { class: "wcount", text: String(picked.length) }) : null));
bar.appendChild(h("div", { class: "grow" }));
bar.appendChild(h("button", { class: "btn sm", type: "button", onclick: function () {
var draft = { name: "", kind: "", origin: "", from: [], what: d.steps.start[0], at: thingAt(d.now), left: "", amount: "",
place: "", keep: d.keeps[0], spot: (d.spots || [])[0] || "", state: d.states[0], by: [], note: "" };
thingOpenForm("new", draft);
} }, icon("plus"), "加吃的"));
bar.appendChild(h("button", { class: "btn sm", type: "button", onclick: function () {
var draft = { name: "", kind: "", look: "", inside: "", capacity: "", owner: "", origin: "", from: [], what: d.item_steps.start[0], at: thingAt(d.now), place: "", holder: "", state: "", by: [], note: "" };
thingOpenForm("onew", draft);
} }, icon("plus"), "加东西"));
box.appendChild(bar);
if (S.tPanel && !future) { box.appendChild(tFilterPanel(entries)); }
else if (picked.length) {
var pk = h("div", { class: "tpicked" });
picked.forEach(function (x) {
pk.appendChild(h("button", { class: "chip-t on", type: "button", title: "去掉这一条", onclick: function () { tSet(x.key, x.reset); } },
x.label, icon("x")));
});
box.appendChild(pk);
}
var sum = h("div", { class: "tsum" });
sum.appendChild(h("span", { text: "每件一个编号（w 吃的 / p 东西），记录哪来的、经过谁手、搁在哪；吃的按放法、冷热、天气和钟点现算保鲜、余量与口感" }));
box.appendChild(sum);
box.appendChild(h("div", { class: "tlist" }, h("div", { class: "pc", id: "thingsList" })));
drawDataList();
thingsAfterDraw(anchor, opt);
}
function renderThings(opt) { return renderDataPage(opt); }
function thingsAfterDraw(anchor, opt) {
if (opt.toTop) { thingsScroller().scrollTop = 0; } else { thingsPlace(anchor); }
Array.prototype.forEach.call($("thingsBody").querySelectorAll("textarea[data-fit]"), worldFit);
if (opt.form) {
var fe = $("thingsBody").querySelector('[data-tf="' + opt.form + '"]');
if (fe) {
thingsReveal(fe);
var first = fe.querySelector("[data-autofocus]") || fe.querySelector("input, textarea, select");
if (first && !window.matchMedia("(hover: none)").matches) { try { first.focus({ preventScroll: true }); } catch (e) {   } }
}
}
if (S.thingsFocus) {
var focusId = S.thingsFocus;
var focusEl = $("thingsBody").querySelector('[data-tk="t:' + focusId + '"]');
if (focusEl || !S.thingsLoading) { S.thingsFocus = ""; }
if (!focusEl && !S.thingsLoading && S.things) { toast("找不到 " + focusId + "：可能世界线里那一段已经撤掉了", { err: true }); }
if (focusEl) {
var sc = thingsScroller(), top0 = sc.getBoundingClientRect().top, r = focusEl.getBoundingClientRect();
if (r.top < top0 + 8 || r.bottom > top0 + sc.clientHeight - 8) { sc.scrollTop += r.top - top0 - Math.min(sc.clientHeight * 0.2, 120); }
worldFlash(focusEl);
}
}
}
function drawDataList() {
var card = $("thingsList");
if (!card || !S.things) { return; }
clear(card);
if (S.tEdit["new"]) { card.appendChild(dataNewForm(S.things, false)); }
if (S.tEdit["onew"]) { card.appendChild(dataNewForm(S.things, true)); }
var q = String(S.thingsQ || "").trim().toLowerCase();
var filter = S.thingsFilter;
if (filter === "future") { card.appendChild(futureRows(null, q)); return; }
var source = tAllEntries(S.things);
var list = source.filter(function (e) { return tPassAll(e, "") && tMatch(e, q); });
var hidden = q ? source.filter(function (e) { return !tPassAll(e, "") && tMatch(e, q); }) : [];
var rows = h("div", { class: "lrows" });
if (!list.length && hidden.length) {
rows.appendChild(tHiddenHint(hidden, filter, true));
card.appendChild(rows);
return;
}
if (hidden.length) { rows.appendChild(tHiddenHint(hidden, filter, false)); }
if (!list.length) {
if ((filter === "gone" || filter === "all") && S.things && S.things.has_ended === false) {
rows.appendChild(h("div", { class: "muted", style: "font-size:13px;line-height:1.7", text: "正在加载已经没了的历史记录…" }));
card.appendChild(rows);
if (!S.thingsLoading) { loadThings(false, { includeEnded: true }); }
return;
}
var empty = !source.length;
var emptyNode = h("div", { class: "muted", style: "font-size:13px;line-height:1.7" }, empty
? "家里还没有记着的吃的或东西。聊天里说买了、收到了、做好了、挪了、交给谁了，记录员会记下来；补写在世界线里排的段做完也会算进来。也可以点右上角手动加。"
: (q || tPicked().some(function (x) { return x.key !== "sort"; }) ? "没有对得上的。" : filter === "gone"
? "还没有吃完、送走、丢掉或用完的。"
: "家里现在没有了。"));
if (q && S.things && S.things.has_ended === false && S.things.ended_summary && S.things.ended_summary.total > 0) {
emptyNode.appendChild(h("button", { class: "tlink", type: "button", style: "font-size:13px;margin-left:8px", onclick: function () {
S.thingsFilter = "all";
renderDataPage({ toTop: true });
loadThings(false, { includeEnded: true });
} }, "连同已没了的 " + S.things.ended_summary.total + " 件一起搜"));
}
rows.appendChild(emptyNode);
card.appendChild(rows);
return;
}
tSort(list).forEach(function (entry) {
rows.appendChild(entry.obj ? objRow(entry.it) : thingRow(entry.it));
});
card.appendChild(rows);
}
function futureFind(id) {
var key = String(id || "").toLowerCase();
return ((S.things && S.things.future) || []).filter(function (x) { return String(x.id).toLowerCase() === key; })[0] || null;
}
function futureVerb(x) {
return { "做好了": "要做好", "买回来": "要买回来", "收到": "要收到", "原来就有": "要记上", "开始做": "要开始做", "捡到": "要捡到" }[x.what] ||
"要" + (x.what || "添");
}
function futureWhen(x) {
var m = x.made || {};
return thingAt(m.end || m.start);
}
function futureList(cat, q) {
return ((S.things && S.things.future) || []).filter(function (x) {
if (cat && (x.cat || "food") !== cat) { return false; }
return !q || [x.id, x.name, x.kind, x.origin, x.place, x.look].join(" ").toLowerCase().indexOf(q) >= 0;
});
}
function futureStock(exceptId) {
var out = thingCands(exceptId);
((S.things && S.things.future) || []).forEach(function (y) {
if (y.cat !== "item" && y.id !== exceptId) { out.push({ id: y.id, name: y.name, sub: "未来 · " + futureVerb(y) + " " + futureWhen(y), ended: false }); }
});
return out;
}
function futureEntryLink(m) {
return h("button", { class: "tlink", type: "button", title: "到世界线看这一段", onclick: function () { openWorldEntry(m.date, m.entry, m.who); } },
"世界线 " + String(m.date || "").slice(5) + " " + (m.who_label || "") + " " + rangeText(m.start, m.end, m.date));
}
function futureRows(cat, q) {
var rows = h("div", { class: "lrows" });
var fut = futureList(cat, q);
rows.appendChild(h("div", { class: "muted", style: "font-size:13px;line-height:1.7", text: fut.length
? "世界线里还没做完的段要添的，编号先发好了；那一段做完才算进「现有的」"
: (q ? "没有对得上的。" : "世界线里还没做完的段，眼下没有要添的吃的或东西。") }));
fut.forEach(function (x) { rows.appendChild(futureRow(x)); });
return rows;
}
function futureRow(x) {
var m = x.made || {};
var key = "f:" + x.id;
var row = h("div", { class: "trow tfut", "data-tk": "t:" + x.id });
row.appendChild(h("span", { class: "tdot future", title: "还没有：世界线那一段做完才算" }));
var main = h("div", { class: "tmain" });
main.appendChild(h("div", { class: "thead" },
h("span", { class: "tid", text: x.id }),
h("span", { class: "tname", text: x.name || "（还没起名）" }),
x.kind ? h("span", { class: "tag", text: x.kind }) : null));
var meta = [(m.who_label ? m.who_label + " " : "") + futureWhen(x) + " " + futureVerb(x) + (m.going ? "（正在做）" : ""),
x.amount || x.left, [x.place, x.keep, thingSpotShown(x.spot)].filter(Boolean).join("，"), x.look].filter(Boolean);
main.appendChild(h("div", { class: "tmeta", text: meta.join(" · ") }));
var line = h("div", { class: "tfrom" }, futureEntryLink(m), m.doing ? h("span", { text: m.doing }) : null);
if ((x.from || []).length) {
line.appendChild(h("span", { text: x.cat === "item" ? "材料" : "用料" }));
x.from.forEach(function (y) { line.appendChild(thingLink(y)); });
}
main.appendChild(line);
if ((x.later || []).length) {
var later = h("div", { class: "tfrom" }, h("span", { text: "之后" }));
x.later.forEach(function (y) {
var end = S.things.steps.end.indexOf(y.what) >= 0;
var text = thingAt(y.made.start) + " " + y.what + (y.used ? " " + y.used : "") +
(y.left && !end ? "，剩" + String(y.left).replace(/^还?剩/, "") : "") + (y.place ? " → " + y.place : "");
later.appendChild(h("button", { class: "tlink", type: "button", title: "到世界线看这一段",
onclick: function () { openWorldEntry(y.made.date, y.made.entry, y.made.who); } }, text));
});
main.appendChild(later);
}
if (S.tEdit[key]) { main.appendChild(h("div", { class: "tdetail" }, futureForm(x))); }
row.appendChild(main);
var acts = h("div", { class: "tacts" });
if (x.cat !== "item" && !S.tEdit[key]) {
acts.appendChild(h("button", { class: "btn quiet sm", type: "button", title: "改这一件（改的是世界线那一段）", onclick: function () {
thingOpenForm(key, { what: x.what, name: x.name || "", kind: x.kind || "", origin: x.origin || "",
from: (x.from || []).map(function (y) { return y.id; }), left: x.left || "", amount: x.amount || "",
place: x.place || "", keep: x.keep || "", spot: x.spot || "", state: x.state || "" });
} }, icon("edit")));
}
row.appendChild(acts);
return row;
}
function futureForm(x) {
var key = "f:" + x.id;
var f = S.tEdit[key];
var m = x.made || {};
var box = edBox(null, "改未来这一件", x.id + " · 世界线 " + String(m.date || "").slice(5) + " " + (m.who_label || "") + " " + rangeText(m.start, m.end, m.date),
"改的就是世界线那一段，存了那段算手动");
box.setAttribute("data-tf", key);
box.appendChild(edSec(edInput(f.name, "叫什么", function (v) { f.name = v; }, { cls: "ed-title", focus: true })));
var dyn = h("div", { class: "ed-dyn" });
box.appendChild(dyn);
var ui = edState(f);
function draw() {
dyn.textContent = "";
var measured = thingMeasuredKind(f.kind);
var p = edProps();
edRow(p, "怎么来的", edChips(edOpts(WT_NEW), f.what, function (v) {
var redo = (v === "做好了") !== (f.what === "做好了");
f.what = v;
if (redo) { draw(); }
}));
edRow(p, "哪一类", [edSelect(S.things.kinds.map(function (k) { return { key: k.key, label: k.key }; }), f.kind, function (v) {
var was = thingMeasuredKind(f.kind);
f.kind = v;
if (was === thingMeasuredKind(v)) { return; }
if (!was && !f.amount && f.left) { f.amount = f.left; f.left = ""; }
if (was && !f.left && f.amount) { f.left = f.amount; f.amount = ""; }
draw();
}), h("span", { class: "ed-n", text: "决定能放多久" })]);
if (measured) { edRow(p, "一共多少", edInput(f.amount, "例如：5 斤、500 毫升", function (v) { f.amount = v; })); }
else { edRow(p, "有多少", edInput(f.left, f.what === "做好了" ? "例如：一盘、两碗" : "例如：两块、一袋", function (v) { f.left = v; })); }
if (f.what === "做好了" || f.from.length) {
edRow(p, "用料", edPicker(f, "from", function () { return futureStock(x.id); }, { add: "挑用料", live: true }),
"做这道菜用了家里哪几件（也能挑未来里更早要添的）；那一段做完时，没另写用了多少的料按平常一次的量扣");
}
edRow(p, "哪来的", edInput(f.origin, "可空", function (v) { f.origin = v; }));
var sec = edSec(p);
sec.appendChild(edFold(ui, "more", "更多", "放在哪、放法、状态", function () {
return [f.place, f.keep, thingSpotShown(f.spot), f.state].filter(Boolean).join(" · ");
}, function () {
var q = edProps();
edRow(q, "放在哪", edInput(f.place, "例如：堂屋·矮桌", function (v) { f.place = v; }));
edRow(q, "怎么放", edChips(edOpts(S.things.keeps, "没说"), f.keep || "", function (v) { f.keep = v; }));
edRow(q, "冷热", edChips(edOpts(S.things.spots || [], "没说"), f.spot || "", function (v) { f.spot = v; }));
edRow(q, "状态", edChips(edOpts(S.things.states, "没说"), f.state || "", function (v) { f.state = v; }));
return q;
}));
dyn.appendChild(sec);
}
draw();
return worldFormFoot(box, function () { thingCloseForm(key); }, "保存", function () {
if (!String(f.name || "").trim()) { toast("名字不能空", { err: true }); return null; }
return thingPost({ action: "plan_update", id: x.id, ref: m.ref, fields: { what: f.what, name: f.name, kind: f.kind, origin: f.origin,
from: f.from, left: f.left, amount: f.amount, place: f.place, keep: f.keep, spot: f.spot, state: f.state } },
"已保存，世界线那一段跟着改了", function () { delete S.tEdit[key]; if (S.world) { loadWorld(true); } }, x.id);
}, function () { return worldDirty(f); });
}
function thingLink(x) {
return h("button", { class: "tlink", type: "button", title: "跳到这一件", onclick: function () { thingJump(x.id); } }, x.id + (x.name ? " " + x.name : ""));
}
function thingJump(id) {
var obj = objFind(id);
if (obj) {
if ((S.thingsFilter === "now" && obj.ended) || (S.thingsFilter === "gone" && !obj.ended) || S.thingsFilter === "future") { S.thingsFilter = "all"; }
tReveal(true, obj);
if (S.thingsQ) { S.thingsQ = ""; }
S.thingsOpen[id] = true;
S.thingsFocus = id;
renderThings({});
return;
}
var it = thingFind(id);
if (!it) {
var fu = futureFind(id);
if (fu) {
S.thingsFilter = "future";
S.thingsQ = "";
S.thingsFocus = fu.id;
renderThings({});
return;
}
if (S.things && S.things.has_ended === false) {
S.thingsOpen[id] = true;
S.thingsFocus = id;
S.thingsQ = "";
S.thingsFilter = "all";
loadThings(false, { includeEnded: true });
return;
}
toast("没有 " + id + " 这一件", { err: true });
return;
}
if ((S.thingsFilter === "now" && it.ended) || (S.thingsFilter === "gone" && !it.ended) || S.thingsFilter === "future") { S.thingsFilter = "all"; }
tReveal(false, it);
if (S.thingsQ) { S.thingsQ = ""; }
S.thingsOpen[id] = true;
S.thingsFocus = id;
renderThings({});
}
function dataRow(it, opt) {
var open = !!S.thingsOpen[it.id];
var row = h("div", { class: "trow", "data-tk": "t:" + it.id });
row.appendChild(opt.dot(it));
var main = h("div", { class: "tmain" });
main.appendChild(h("div", { class: "thead" }, opt.head(it)));
[].concat(opt.meta(it) || []).filter(Boolean).forEach(function (node) { main.appendChild(node); });
var dd = S.things || {};
if (!it.ended && (dd.homes || []).length && it.where && it.where !== "带在身上" && it.where !== dd.home) {
main.appendChild(h("div", { class: "tmeta" }, h("span", { class: "tag", title: "她们这会儿住在" + (dd.home || "别处") + "，这件留在" + it.where + "，补写和记录员都看不到", text: "在" + it.where })));
}
var body = opt.body && opt.body(it);
if (body) { main.appendChild(body); }
var first = it.stages[0] || {};
var line = h("div", { class: "tfrom" }, h("span", { text: String(first.at || "").slice(5, 16) + " " + (first.by_label || "") + (first.what || "") + (it.origin ? "（" + it.origin + "）" : "") }));
if (it.from.length) { line.appendChild(h("span", { text: opt.fromLabel })); it.from.forEach(function (y) { line.appendChild(thingLink(y)); }); }
if (it.made.length) { line.appendChild(h("span", { text: "做成了" })); it.made.forEach(function (y) { line.appendChild(thingLink(y)); }); }
main.appendChild(line);
if (open) { main.appendChild(opt.detail(it)); }
row.appendChild(main);
row.appendChild(h("div", { class: "tacts" }, h("button", { class: "btn quiet sm tmore" + (open ? " on" : ""), type: "button", "aria-expanded": open ? "true" : "false", title: open ? "收起每一步" : "看每一步、改某一步", onclick: function () {
if (S.thingsOpen[it.id]) {
var keys = Object.keys(S.tEdit).filter(function (k) { return k.split(":")[1] === it.id; });
if (keys.some(function (k) { return worldDirty(S.tEdit[k]); })) { toast("先保存或取消正在改的那一项", { err: true }); return; }
keys.forEach(function (k) { delete S.tEdit[k]; }); delete S.thingsOpen[it.id];
} else { S.thingsOpen[it.id] = true; }
thingRedraw(it.id);
} }, "每一步", icon("chev"))));
return row;
}
function thingSrc(st) {
var src = st.src || {};
if (st.wl) {
var m = /^(\d{4}-\d{2}-\d{2})\/(.+)$/.exec(String(st.wl));
return h("button", { class: "tlink", type: "button", title: "世界线里这一段标的；要改就去世界线改那一段（删掉标错的）",
onclick: function () { if (m) { openWorldEntry(m[1], m[2], st.by); } } }, "世界线 " + (m ? m[1].slice(5) + " " + m[2] : st.wl));
}
if (src.manual) { return h("span", { class: "tag", text: "网页手动" }); }
if (src.quote) {
return h("span", { title: "记录员从这句话记的", text: "聊天：「" + src.quote + "」" + (src.who ? "（" + src.who + (src.at ? " " + String(src.at).slice(5, 16) : "") + "）" : "") });
}
return null;
}
function thingWlStep(st) { return (st.idx === null || st.idx === undefined) && !!st.wl; }
function thingStageKey(it, st, pos, obj) {
var p = obj ? "o" : "";
if (thingWlStep(st)) { return p + "w:" + it.id + ":" + pos; }
return st.idx !== null && st.idx !== undefined ? p + "e:" + it.id + ":" + st.idx : "";
}
function thingWlNth(it, st, pos) {
return it.stages.slice(0, pos).filter(function (x) { return thingWlStep(x) && x.wl === st.wl && x.what === st.what; }).length;
}
function dataStageRow(it, st, objectMode, vidx, isFirst, pos) {
var isVoid = vidx !== undefined;
var kind, bits;
if (objectMode) {
kind = isFirst ? "start" : objIsEnd(st.what) ? "end" : "";
bits = [objWhere(st), st.state, st.owner ? "归" + (st.owner_label || st.owner) : ""].filter(Boolean);
} else {
kind = thingIsStart(st.what) ? "start" : thingIsEnd(st.what) ? "end" : "";
bits = [];
if (st.left_shown) { bits.push(st.left_shown); }
else if (st.left) { var lv2 = String(st.left); bits.push(((kind === "start" || lv2.indexOf("剩") === 0 || lv2.indexOf("还剩") === 0) ? "" : "剩") + lv2); }
if (kind === "start" || st.what === "挪地方" || st.what === "切开了" || WT_PROC.indexOf(st.what) >= 0) {
var w = [st.place, st.keep, thingSpotShown(st.spot), st.state].filter(Boolean).join("，");
if (w) { bits.push(w); }
} else if (st.what === "热了一下" && thingSpotShown(st.spot)) {
bits.push("搁在" + st.spot);
}
}
var row = h("li", { class: "tstep" + (isVoid ? " void" : "") });
row.appendChild(h("span", { class: "ts-at", text: String(st.at || "").slice(5, 16) }));
row.appendChild(h("div", { class: "ts-b" },
h("div", null,
h("span", { class: "ts-w " + kind, text: st.what }),
st.by_label ? h("span", { class: "muted", text: "（" + st.by_label + "）" }) : null,
st.into ? [" → ", thingLink(st.into)] : null,
bits.length ? h("span", { text: "　" + bits.join(" · ") }) : null),
h("div", { class: "ts-m" },
thingSrc(st),
objectMode && st.src && st.src.entry && !st.wl ? objEntryLink(st) : null,
st.note ? h("span", { text: "备注：" + st.note }) : null,
st.fresh_note ? h("span", { text: "手写保鲜：" + st.fresh_note }) : null,
st.taste_note ? h("span", { text: "手写口感：" + st.taste_note }) : null,
st.edited ? h("span", { text: "网页改过 " + String(st.edited).slice(5, 16) }) : null,
isVoid ? h("span", { text: "作废于 " + String(st.void_at || "").slice(5, 16) + (st.void_why ? "：" + st.void_why : "") }) : null)));
var acts = h("span", { class: "ts-a" });
if (isVoid) {
acts.appendChild(h("button", { class: "btn quiet sm", type: "button", title: "恢复这一步", onclick: function () {
thingPost({ action: "unvoid_stage", id: it.id, index: vidx, guard: { at: st.at, what: st.what } }, "已恢复", null, it.id);
} }, icon("undo")));
} else if (st.idx !== null && st.idx !== undefined) {
acts.appendChild(h("button", { class: "btn quiet sm", type: "button", title: "改这一步", onclick: function () {
var draft = objectMode
? { what: st.what, at: thingAt(st.at), place: st.place || "", holder: st.holder || "", state: st.state || "",
owner: st.owner || "", by: byList(st.by), into: st.into ? st.into.id : "", note: st.note || "" }
: { what: st.what, at: thingAt(st.at), left: st.left || "", amount: st.amount || "", used: st.used || "",
place: st.place || "", keep: st.keep || "", spot: st.spot || "", state: st.state || "",
by: byList(st.by), into: st.into ? st.into.id : "", note: st.note || "",
fresh_note: st.fresh_note || "", taste_note: st.taste_note || "" };
thingOpenForm((objectMode ? "oe:" : "e:") + it.id + ":" + st.idx, draft);
} }, icon("edit")));
if (st.idx > 0) {
var del = h("button", { class: "btn quiet sm danger", type: "button", title: "作废这一步（留着，不再算）" }, icon("trash"));
armed(del, "确认作废", function () {
thingPost({ action: "void_stage", id: it.id, index: st.idx, guard: { at: st.at, what: st.what }, why: "网页上作废" }, "已作废（在「作废的」里能恢复）", null, it.id);
});
acts.appendChild(del);
}
} else if (thingWlStep(st)) {
acts.appendChild(h("button", { class: "btn quiet sm", type: "button", title: "改这一步（改的是世界线那一段里标的）", onclick: function () {
var draft = objectMode
? { what: st.what, into: st.into ? st.into.id : "", place: st.place || "", holder: st.holder || "", state: st.state || "", owner: st.owner || "" }
: { what: st.what, left: st.left || "", amount: st.amount || "", used: st.used || "",
place: st.place || "", keep: st.keep || "", spot: st.spot || "", state: st.state || "" };
thingOpenForm(thingStageKey(it, st, pos, objectMode), draft);
} }, icon("edit")));
}
row.appendChild(acts);
return row;
}
function dataDetail(it, objectMode) {
var box = h("div", { class: "tdetail" });
if (objectMode && it.note) { box.appendChild(h("div", { class: "muted", style: "font-size:13px", text: it.note })); }
if (objectMode && it.inside) {
var seal = h("div", { class: "muted", style: "font-size:13px;line-height:1.7" },
h("div", { text: objSealText(it) + (it.opened ? "" : "：她按编号看这一件就算拆开了") }),
h("div", { text: "里面：" + it.inside }));
seal.appendChild(h("button", { class: "tlink", type: "button", onclick: function () {
thingPost({ action: "seal", id: it.id, opened: !it.opened, by: "master" }, it.opened ? "已改回没拆" : "已标成拆开了", null, it.id);
} }, it.opened ? "改回没拆" : "标成拆开了"));
box.appendChild(seal);
}
if (objectMode && (it.capacity > 0 || (it.contained && it.contained.length))) {
var cList = it.contained || [];
var cHead = "收纳容器（" + cList.length + (it.capacity > 0 ? "/" + it.capacity : "") + " 件" + (it.capacity > 0 && cList.length >= it.capacity ? " · 已满待整理" : "") + "）";
var cBox = h("div", { class: "muted", style: "font-size:13px;line-height:1.7;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--side)" },
h("div", { style: "font-weight:600;color:var(--t1);margin-bottom:4px", text: cHead }));
if (cList.length) {
cList.forEach(function (sub) {
cBox.appendChild(h("div", { text: "· " + sub.id + " " + sub.name + (sub.kind ? "〔" + sub.kind + "〕" : "") + (sub.created ? " (" + sub.created + ")" : "") + (sub.look ? "：" + sub.look : "") }));
});
} else {
cBox.appendChild(h("div", { text: "（眼下空着）" }));
}
box.appendChild(cBox);
}
var list = h("ol", { class: "tsteps" });
it.stages.forEach(function (st, i) {
var key = thingStageKey(it, st, i, objectMode);
if (S.tEdit[key]) {
list.appendChild(h("li", null, dataStageForm(it, st, i, objectMode)));
} else {
list.appendChild(dataStageRow(it, st, objectMode, undefined, objectMode ? i === 0 : undefined, i));
}
});
box.appendChild(list);
if (it.voided.length) {
var open = !!S.thingsVoid[it.id];
box.appendChild(h("button", { class: "tlink", type: "button", style: "align-self:flex-start", onclick: function () {
S.thingsVoid[it.id] = !open; thingRedraw(it.id);
} }, open ? "收起作废的" : "作废的 " + it.voided.length + " 步"));
if (open) {
var vl = h("ol", { class: "tsteps" });
it.voided.forEach(function (st) { vl.appendChild(dataStageRow(it, st, objectMode, st.vidx, objectMode ? false : undefined)); });
box.appendChild(vl);
}
}
var stageKey = (objectMode ? "os:" : "s:") + it.id;
var itemKey = (objectMode ? "oi:" : "i:") + it.id;
if (S.tEdit[stageKey]) { box.appendChild(dataStageForm(it, null, undefined, objectMode)); }
if (S.tEdit[itemKey]) { box.appendChild(dataItemForm(it, objectMode)); }
var foot = h("div", { class: "tfoot" });
if (!it.ended && !S.tEdit[stageKey]) {
foot.appendChild(h("button", { class: "btn sm", type: "button", onclick: function () {
var draft = objectMode
? { what: S.things.item_steps.mid[0], at: thingAt(S.things.now), place: "", holder: "", state: "", owner: "", by: [], into: "", note: "" }
: { what: it.measured ? "用掉一部分" : "吃了一部分", at: thingAt(S.things.now), left: "", amount: "", used: "",
place: "", keep: "", spot: "", state: "", by: [], into: "", note: "", fresh_note: "", taste_note: "" };
thingOpenForm(stageKey, draft);
} }, icon("plus"), "加一步"));
}
if (!S.tEdit[itemKey]) {
foot.appendChild(h("button", { class: "btn sm", type: "button", onclick: function () {
var draft = objectMode
? { name: it.name, kind: it.kind, look: it.look || "", inside: it.inside || "", capacity: it.capacity ? String(it.capacity) : "", owner: it.owner || "", origin: it.origin || "", from: it.from.map(function (y) { return y.id; }) }
: { name: it.name, kind: it.kind, origin: it.origin || "", from: it.from.map(function (y) { return y.id; }) };
thingOpenForm(itemKey, draft);
} }, icon("edit"), objectMode ? "改名字和样子" : "改名字和来历"));
}
if (!it.ended) {
var wrong = h("button", { class: "btn sm danger", type: "button", title: "整件都是记错的：加一步「记错了」收尾（编号留着）" }, "记错了");
armed(wrong, "确认：这件记错了", function () { thingPost({ action: "void_item", id: it.id, why: "网页上标的" }, "已标成记错了", null, it.id); });
foot.appendChild(wrong);
}
box.appendChild(foot);
return box;
}
function thingToday() { return String((S.things && S.things.now) || "").slice(0, 10); }
function thingAt(at) { return shortTime(at, thingToday(), null, true); }
var THING_AT_TIP = "写 08:30、昨天 08:30 或 10-18 08:30；空着就是现在";
function thingMeasuredKind(kind) { return ((S.things && S.things.measured_kinds) || []).indexOf(kind) >= 0; }
function thingCands(exceptId) {
return ((S.things && S.things.items) || []).filter(function (x) { return x.id !== exceptId; }).map(function (x) {
return { id: x.id, name: x.name, ended: !!x.ended,
sub: x.ended ? "没了" : [x.kind, String(x.left || "").replace(/，快用完了$/, "")].filter(Boolean).join(" · ") };
});
}
var THING_FIELDS = { left: "还剩多少", amount: "清点出", used: "用了多少", place: "放在哪", keep: "怎么放", spot: "冷热", state: "状态" };
function thingSpotShown(v) { return v && v !== "屋里" ? v : ""; }
function thingFieldRow(p, f, k, c) {
var af = function () { var on = !!c.af; c.af = false; return on; };
if (k === "left") {
edRow(p, c.first ? "有多少" : "还剩多少", edInput(f.left, c.first ? "例如：两块、一锅、一袋" : "例如：两个、小半锅", function (v) { f.left = v; }, { focus: af() }));
} else if (k === "amount") {
edRow(p, c.first ? "一共多少" : "清点出", edInput(f.amount, c.first ? "例如：5 斤、500 毫升、300 克" : "例如：300 克、半瓶", function (v) { f.amount = v; }, { focus: af() }),
c.first ? "米面油盐、调料干货、腌菜按克、毫升、斤记，之后用一次扣一次" : "清点出这会儿一共还有多少");
} else if (k === "used") {
edRow(p, "用了多少", edInput(f.used, "空着按平常一次" + (c.perUse ? "的 " + c.perUse : "的量") + "扣", function (v) { f.used = v; }, { focus: af() }),
"写这次用了多少，例如 3 克、15 毫升");
} else if (k === "place") {
edRow(p, "放在哪", edInput(f.place, c.first ? "例如：灶房·水盆里" : "没挪就空着", function (v) { f.place = v; }, { focus: af() }));
} else if (k === "keep") {
edRow(p, "怎么放", edChips(edOpts(S.things.keeps, c.first ? null : "照上一步"), f.keep, function (v) { f.keep = v; }));
} else if (k === "spot") {
edRow(p, "冷热", edChips(edOpts(S.things.spots || [], c.first ? null : "照上一步"), f.spot, function (v) { f.spot = v; }),
"屋里常温、阴凉处、地窖、井里、冰箱、冻着、屋外、太阳底下、灶上温着");
} else if (k === "state") {
edRow(p, "状态", edChips(edOpts(S.things.states, c.first ? null : "照上一步"), f.state, function (v) { f.state = v; }));
}
}
function dataFieldSum(f, keys, objectMode) {
var people = {};
((S.things && S.things.people) || []).forEach(function (x) { people[x.key] = x.label; });
return keys.map(function (k) {
var v = String(f[k] || "").trim();
if (!v) { return ""; }
if (objectMode && k === "holder") { return "在" + (people[v] || v) + "手上"; }
if (objectMode && k === "owner") { return "归" + (people[v] || v); }
return k === "left" ? "剩" + v.replace(/^还?剩/, "") : k === "used" ? "用了 " + v : k === "amount" ? "清点出 " + v : v;
}).filter(Boolean).join(" · ");
}
var THING_MAIN = { "挪地方": ["place", "keep", "spot"], "切开了": ["state", "keep"], "用掉一部分": ["qty"], "吃了一部分": ["qty"], "清点": ["qty"],
"热了一下": ["spot"], "腌上了": ["place", "keep", "spot"], "晒上了": ["place", "keep", "spot"], "熏上了": ["place", "spot"] };
function dataNewForm(d, objectMode) {
var key = objectMode ? "onew" : "new";
var f = S.tEdit[key];
var box = edBox(null, objectMode ? "加一件东西" : "加一件吃的", objectMode ? "编号由程序发（p 开头）" : "编号由程序发", "存成网页手动");
box.setAttribute("data-tf", key);
box.appendChild(edSec(edInput(f.name, objectMode ? "叫什么，叫得出区别的，例如：深青围巾" : "是什么，例如：嫩豆腐", function (v) { f.name = v; }, { cls: "ed-title", focus: true })));
if (objectMode) {
var top = edProps();
edRow(top, "是什么", edInput(f.kind, "一个词：围巾、窗花、纸条、书……", function (v) { f.kind = v; }), "同一种的排在一起，提醒认准编号");
edRow(top, "样子", edInput(f.look, "颜色、材料、大小、上面有什么，能和同一种的别的那件分清", function (v) { f.look = v; }, { area: true }));
edRow(top, "封着的里面", edInput(f.inside, "寄来的信、没拆的包裹才写；空着就不是封着的", function (v) { f.inside = v; }, { area: true }), "她按编号看这一件才看得到、看了就算拆开");
edRow(top, "容器容量", edInput(f.capacity, "可空；作为收纳盒/木箱时填最大件数（如 15）", function (v) { f.capacity = v; }, { cls: "ed-num" }), "设了容量后，别的物品可「收进」此容器并按容量触发断舍离");
edRow(top, "归谁", edChips(edPeople("大家一起用"), f.owner, function (v) { f.owner = v; }));
edRow(top, "哪来的", edInput(f.origin, "例如：丛雨给主人织的", function (v) { f.origin = v; }));
box.appendChild(edSec(top));
}
var dyn = h("div", { class: "ed-dyn" });
box.appendChild(dyn);
function draw() {
dyn.textContent = "";
if (objectMode) {
var c = { first: true, exceptId: "" };
var q = edProps();
edRow(q, "怎么来的", edChips(edOpts(d.item_steps.start), f.what, function (v) {
var redo = !!OBJ_MADE[v] !== !!OBJ_MADE[f.what];
f.what = v;
if (redo) { draw(); }
}));
edRow(q, "什么时候", edInput(f.at, "现在", function (v) { f.at = v; }, { cls: "ed-num", auto: true }), THING_AT_TIP);
edRow(q, "谁", edMulti(edWho(), f.by, function (v) { f.by = v; }), "可以多选；都不选就是没说");
if (OBJ_MADE[f.what] || f.from.length) {
edRow(q, "材料", edPicker(f, "from", function () { return objCands(""); }, { add: "挑材料", live: true }), "用家里哪几件东西做的，例如红纸剪成窗花");
}
["place", "holder", "state"].forEach(function (k) { objFieldRow(q, f, k, c); });
edRow(q, "备注", edInput(f.note, "可空", function (v) { f.note = v; }));
dyn.appendChild(edSec(q));
edFitIn(dyn);
return;
}
var measured = thingMeasuredKind(f.kind);
var c = { first: true, measured: measured, exceptId: "" };
var p = edProps();
edRow(p, "哪一类", [edSelect([{ key: "", label: "选一类…" }].concat(d.kinds.map(function (k) { return { key: k.key, label: k.key }; })), f.kind, function (v) {
var was = thingMeasuredKind(f.kind);
f.kind = v;
if (was === thingMeasuredKind(v)) { return; }
if (!was && !f.amount && f.left) { f.amount = f.left; f.left = ""; }
if (was && !f.left && f.amount) { f.left = f.amount; f.amount = ""; }
draw();
}), h("span", { class: "ed-n", text: "决定能放多久" })]);
edRow(p, "怎么来的", edChips(edOpts(d.steps.start), f.what, function (v) {
var redo = (v === "做好了") !== (f.what === "做好了");
f.what = v;
if (redo) { draw(); }
}));
edRow(p, "什么时候", edInput(f.at, "现在", function (v) { f.at = v; }, { cls: "ed-num", auto: true }), THING_AT_TIP);
edRow(p, "谁", edMulti(edWho(), f.by, function (v) { f.by = v; }), "可以多选；都不选就是没说");
edRow(p, "哪来的", edInput(f.origin, "例如：主人在商店街豆腐店买的", function (v) { f.origin = v; }));
if (f.what === "做好了" || f.from.length) {
edRow(p, "用料", edPicker(f, "from", function () { return thingCands(""); }, { add: "挑用料", live: true }),
"做这道菜用了家里哪几件；存的时候每件补一步「用掉一部分」");
}
var q = edProps();
[measured ? "amount" : "left", "place", "keep", "spot", "state"].forEach(function (k) { thingFieldRow(q, f, k, c); });
edRow(q, "备注", edInput(f.note, "可空", function (v) { f.note = v; }));
dyn.appendChild(edSec(p));
dyn.appendChild(edSec(q));
}
draw();
return worldFormFoot(box, function () { thingCloseForm(key); }, "添加", function () {
if (!String(f.name || "").trim()) { toast(objectMode ? "写一下叫什么" : "写一下是什么", { err: true }); return null; }
if (!objectMode && !f.kind) { toast("选一下哪一类（决定能放多久）", { err: true }); return null; }
var at = fullTime(f.at, thingToday());
if (at === null) { toast("时间写成 08:30、昨天 08:30 或 10-18 08:30", { err: true }); return null; }
var body = objectMode
? { action: "add", cat: "item", name: f.name, kind: f.kind, look: f.look, inside: f.inside || "", capacity: f.capacity, owner: f.owner, origin: f.origin, from: f.from,
stage: { what: f.what, at: at, place: f.place, holder: f.holder, state: f.state, by: (f.by || []).join(","), note: f.note } }
: { action: "add", name: f.name, kind: f.kind, origin: f.origin, from: f.from,
stage: { what: f.what, at: at, left: f.left, amount: f.amount, place: f.place, keep: f.keep, spot: f.spot, state: f.state, by: (f.by || []).join(","), note: f.note } };
return thingPost(body,
"已添加", function () { delete S.tEdit[key]; });
}, function () { return worldDirty(f); });
}
function dataStageForm(it, st, pos, objectMode) {
var wl = !!st && thingWlStep(st);
var key = st ? thingStageKey(it, st, pos, objectMode) : (objectMode ? "os:" : "s:") + it.id;
var f = S.tEdit[key];
var first = !!st && (wl ? pos === 0 : st.idx === 0);
var measured = !objectMode && !!it.measured;
var box = edBox(null, st ? "改这一步" : "加一步", it.id + " " + it.name + (st ? " · " + thingAt(st.at) + " " + st.what : ""),
wl ? "改的是世界线那一段，时间跟着那一段" : "存成网页手动");
box.setAttribute("data-tf", key);
var dyn = h("div", { class: "ed-dyn" });
box.appendChild(dyn);
var ui = edState(f);
function draw() {
dyn.textContent = "";
var c, all, main, steps;
if (objectMode) {
c = { first: first, exceptId: it.id, af: true };
all = first ? ["place", "holder", "state"] : ["into", "place", "holder", "state", "owner"];
main = first ? all : OBJ_MAIN[f.what] || [];
steps = first ? edOpts(S.things.item_steps.start)
: edOpts(S.things.item_steps.mid).concat(S.things.item_steps.end.map(function (x, i) { return { key: x, label: x, end: true, br: i === 0 }; }));
} else {
c = { first: first, measured: measured, perUse: measured ? it.measured.per_use_text : "", exceptId: it.id, af: true };
var qty = first || f.what === "清点" ? (measured ? "amount" : "left") : (measured ? "used" : "left");
all = first ? [qty, "place", "keep", "spot", "state"] : (measured ? ["used", "amount"] : ["left"]).concat(["place", "keep", "spot", "state"]);
main = (first ? ["qty", "place", "keep", "spot", "state"] : THING_MAIN[f.what] || []).map(function (k) { return k === "qty" ? qty : k; });
steps = first ? edOpts(S.things.steps.start)
: edOpts(S.things.steps.mid).concat(S.things.steps.end.map(function (x, i) { return { key: x, label: x, end: true, br: i === 0 }; }));
}
var p = edProps();
edRow(p, "这一步", edChips(steps, f.what, function (v) { if (v !== f.what) { f.what = v; draw(); } }));
if (!wl) {
edRow(p, "什么时候", edInput(f.at, "现在", function (v) { f.at = v; }, { cls: "ed-num", auto: true }), THING_AT_TIP);
edRow(p, "谁", edMulti(edWho(), f.by, function (v) { f.by = v; }), "可以多选；都不选就是没说");
}
main.forEach(function (k) { objectMode ? objFieldRow(p, f, k, c) : thingFieldRow(p, f, k, c); });
if (!wl) { edRow(p, "备注", edInput(f.note, "可空", function (v) { f.note = v; })); }
if (!wl && !objectMode) {
edRow(p, "手写保鲜", edInput(f.fresh_note, "可空；写了就照这句显示，程序不再按时间算", function (v) { f.fresh_note = v; }));
edRow(p, "手写口感", edInput(f.taste_note, "可空；例如：凉透了，皮有点发硬", function (v) { f.taste_note = v; }));
}
var sec = edSec(p);
var rest = all.filter(function (k) { return main.indexOf(k) < 0; });
if (rest.length) {
var c2 = { first: first, measured: measured, perUse: c.perUse, exceptId: it.id };
var labels = objectMode ? OBJ_FIELDS : THING_FIELDS;
sec.appendChild(edFold(ui, "more", "更多", rest.map(function (k) { return labels[k]; }).join("、"),
function () { return dataFieldSum(f, rest, objectMode); },
function () { var q = edProps(); rest.forEach(function (k) { objectMode ? objFieldRow(q, f, k, c2) : thingFieldRow(q, f, k, c2); }); return q; }));
}
dyn.appendChild(sec);
}
draw();
return worldFormFoot(box, function () { thingCloseForm(key); }, st ? "保存" : "添加", function () {
if (wl) {
var fields = objectMode
? { what: f.what, into: f.into || "", place: f.place, holder: f.holder, state: f.state, owner: f.owner }
: { what: f.what, left: f.left, amount: f.amount, used: f.used, place: f.place, keep: f.keep, spot: f.spot, state: f.state };
return thingPost({ action: "wl_stage", ref: st.wl, id: it.id, guard: objectMode
? { what: st.what, nth: thingWlNth(it, st, pos) }
: { what: st.what, into: st.into ? st.into.id : "", nth: thingWlNth(it, st, pos) },
fields: fields },
"已保存", function () { delete S.tEdit[key]; }, it.id);
}
var at = fullTime(f.at, thingToday());
if (at === null) { toast("时间写成 08:30、昨天 08:30 或 10-18 08:30", { err: true }); return null; }
var stage = objectMode
? { what: f.what, at: at || (st ? String(st.at || "").slice(0, 16) : ""), place: f.place, holder: f.holder, state: f.state,
owner: f.owner, by: (f.by || []).join(","), into: f.into, note: f.note }
: { what: f.what, at: at || (st ? String(st.at || "").slice(0, 16) : ""), left: f.left, amount: f.amount, used: f.used,
place: f.place, keep: f.keep, spot: f.spot, state: f.state, by: (f.by || []).join(","), into: f.into, note: f.note,
fresh_note: f.fresh_note || "", taste_note: f.taste_note || "" };
if (st) {
return thingPost({ action: "update_stage", id: it.id, index: st.idx, guard: { at: st.at, what: st.what }, fields: stage },
"已保存", function () { delete S.tEdit[key]; }, it.id);
}
return thingPost({ action: "stage", id: it.id, stage: stage }, "已添加", function () { delete S.tEdit[key]; }, it.id);
}, function () { return worldDirty(f); });
}
function dataItemForm(it, objectMode) {
var key = (objectMode ? "oi:" : "i:") + it.id;
var f = S.tEdit[key];
var box = edBox(null, objectMode ? "改名字和样子" : "改名字和来历", it.id + " · 编号改不了", "");
box.setAttribute("data-tf", key);
box.appendChild(edSec(edInput(f.name, objectMode ? "叫什么" : "名字", function (v) { f.name = v; }, { cls: "ed-title", focus: true })));
var p = edProps();
edRow(p, objectMode ? "是什么" : "哪一类", objectMode
? edInput(f.kind, "一个词：围巾、窗花、纸条……", function (v) { f.kind = v; })
: [edSelect(S.things.kinds.map(function (k) { return { key: k.key, label: k.key }; }), f.kind, function (v) { f.kind = v; }), h("span", { class: "ed-n", text: "决定能放多久" })],
objectMode ? "同一种的排在一起，提醒认准编号" : null);
if (objectMode) { edRow(p, "样子", edInput(f.look, "能和同一种的别的那件分清", function (v) { f.look = v; }, { area: true })); }
if (objectMode) { edRow(p, "封着的里面", edInput(f.inside, "寄来的信、没拆的包裹：里面写着什么、装着什么；空着就不是封着的", function (v) { f.inside = v; }, { area: true }), "清单里只显示封着，她按编号看这一件才看得到、看了就算拆开"); }
if (objectMode) { edRow(p, "容器容量", edInput(f.capacity, "可空或 0（普通物品）；作为收纳容器时填上限件数（如 15）", function (v) { f.capacity = v; }, { cls: "ed-num" })); }
if (objectMode) { edRow(p, "归谁", edChips(edPeople("大家一起用"), f.owner, function (v) { f.owner = v; })); }
edRow(p, "哪来的", edInput(f.origin, "可空", function (v) { f.origin = v; }));
edRow(p, objectMode ? "材料" : "用料", edPicker(f, "from", function () { return objectMode ? objCands(it.id) : thingCands(it.id); }, { add: objectMode ? "挑材料" : "挑用料", live: true }), objectMode ? "用家里哪几件东西做的；买来的、别人送的不用挑" : "做这道菜用了家里哪几件；买来的、别人送的不用挑");
box.appendChild(edSec(p));
return worldFormFoot(box, function () { thingCloseForm(key); }, "保存", function () {
if (!String(f.name || "").trim()) { toast("名字不能空", { err: true }); return null; }
var body = { action: "update_item", id: it.id, name: f.name, kind: f.kind, origin: f.origin, from: f.from };
if (objectMode) { body.look = f.look; body.owner = f.owner; body.inside = f.inside || ""; body.capacity = f.capacity; }
return thingPost(body, "已保存", function () { delete S.tEdit[key]; }, it.id);
}, function () { return worldDirty(f); });
}
function objFind(id) {
var key = String(id || "").toLowerCase();
return ((S.things && S.things.objects) || []).filter(function (x) { return String(x.id).toLowerCase() === key; })[0] || null;
}
function objIsEnd(what) { return !!S.things && S.things.item_steps.end.indexOf(what) >= 0; }
function objWhere(x) {
var who = x.holder_label || x.holder || "";
if (who) { return (x.place ? x.place + "，" : "") + "在" + who + "手上"; }
return x.place || "";
}
function objKind(x) { return x.kind || x.name || ""; }
function objSealText(x) {
if (!x.opened) { return "封着没拆"; }
var who = ((S.things && S.things.people) || []).filter(function (p) { return p.key === x.opened.by; })[0];
return String(x.opened.at || "").slice(5, 16) + " " + (who ? who.label : (x.opened.by || "")) + "拆开了";
}
function objEntryLink(st) {
var m = /^(\d{4}-\d{2}-\d{2})\/(.+)$/.exec(String(st.src.entry));
return h("button", { class: "tlink", type: "button", title: "照世界线这一段补登的",
onclick: function () { if (m) { openWorldEntry(m[1], m[2], st.by); } } }, "世界线 " + (m ? m[1].slice(5) + " " + m[2] : st.src.entry));
}
function objCands(exceptId) {
return ((S.things && S.things.objects) || []).filter(function (x) { return x.id !== exceptId; }).map(function (x) {
return { id: x.id, name: x.name, ended: !!x.ended, sub: x.ended ? "没了" : [x.kind, objWhere(x)].filter(Boolean).join(" · ") };
});
}
function thingSearchIcon() {
var w = document.createElement("span");
w.innerHTML = '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/></svg>';
return w.firstChild;
}
function thingRow(it) {
var tone = thingTone(it);
return dataRow(it, {
dot: function (x) { return h("span", { class: "tdot " + thingDot(x), title: x.ended ? "没了" : x.fresh.level + (x.low ? "，余量不多" : "") }); },
head: function (x) { return [h("span", { class: "tid", text: x.id }), h("span", { class: "tname", text: x.name }), h("span", { class: "tag", text: x.kind })]; },
meta: function (x) { var w = [x.place, x.keep, thingSpotShown(x.spot), x.state && x.state !== "整的" ? x.state : ""].filter(Boolean).join("，"); return !x.ended && w ? h("div", { class: "tmeta", text: w }) : null; },
body: function (x) { return x.ended ? h("div", { class: "tfresh " + tone, text: x.fresh.text }) : thingGauges(x); },
fromLabel: "用料", detail: function (x) { return dataDetail(x, false); }
});
}
function objRow(it) {
return dataRow(it, {
dot: function (x) { return h("span", { class: "tdot " + (x.ended ? "gone" : "ok"), title: x.ended ? "没了" : "在家里" }); },
head: function (x) {
var cLen = (x.contained || []).length;
var isFull = x.capacity > 0 && cLen >= x.capacity;
return [
h("span", { class: "tid", text: x.id }),
h("span", { class: "tname", text: x.name }),
x.kind ? h("span", { class: "tag", text: x.kind }) : null,
x.owner_label ? h("span", { class: "tag", text: "归" + x.owner_label }) : null,
x.secret ? h("span", { class: "tag", text: "私人物品", title: "记录员、世界线和补写不能替它添内容" }) : null,
x.inside ? h("span", { class: "tag", text: x.opened ? "已拆" : "封着" }) : null,
x.capacity > 0 ? h("span", { class: "tag" + (isFull ? " warn" : " acc"), text: "容器 " + cLen + "/" + x.capacity }) : null,
x.container ? h("span", { class: "tag", text: "收在 " + x.container + " " + (x.container_name || "") + " 内" }) : null
];
},
meta: function (x) {
var out = x.look ? [h("div", { class: "tmeta", text: x.look })] : [];
if (x.inside) { out.push(h("div", { class: "tmeta", text: objSealText(x) + "，里面：" + x.inside })); }
if (x.weather && !x.ended) { out.push(h("div", { class: "tmeta", text: "按天气算，此刻：" + x.weather })); }
if (x.ended) { out.push(h("div", { class: "tmeta", text: "已经没了：" + String(x.ended.at || "").slice(5, 16) + " " + x.ended.what })); }
else { var now = [x.state && String(x.look || "").indexOf(x.state) < 0 ? x.state : "", objWhere(x)].filter(Boolean).join(" · "); if (now) { out.push(h("div", { class: "tmeta", text: now })); } }
return out;
},
body: null, fromLabel: "用什么做的", detail: function (x) { return dataDetail(x, true); }
});
}
var OBJ_FIELDS = { into: "收进容器", place: "搁在哪", holder: "在谁手上", state: "什么样", owner: "归谁" };
function objContainerOpts(exceptId) {
var objs = ((S.things && S.things.objects) || []).filter(function (x) { return !x.ended && x.id !== exceptId; });
objs.sort(function (a, b) { return (b.capacity || 0) - (a.capacity || 0); });
return [{ key: "", label: "不收进容器…" }].concat(objs.map(function (x) {
var capTag = x.capacity > 0 ? (" [" + (x.contained || []).length + "/" + x.capacity + "]") : "";
return { key: x.id, label: x.id + " " + x.name + capTag };
}));
}
function objFieldRow(p, f, k, c) {
var af = function () { var on = !!c.af; c.af = false; return on; };
if (k === "into") {
edRow(p, "收进容器", edSelect(objContainerOpts(c.exceptId), f.into || "", function (v) { f.into = v; }),
"选定要收进哪只物理容器（优先列出标了容量的匣/箱/册）");
} else if (k === "place") {
edRow(p, "搁在哪", edInput(f.place, c.first ? "例如：堂屋·柜里" : "没挪就空着", function (v) { f.place = v; }, { focus: af() }),
c.first ? null : "写了搁在哪、没选谁拿着，就算放下了");
} else if (k === "holder") {
edRow(p, "在谁手上", edChips(edPeople(c.first ? "没人拿着" : "照上一步"), f.holder, function (v) { f.holder = v; }));
} else if (k === "state") {
edRow(p, "什么样", edInput(f.state, c.first ? "例如：起了个头、织好了" : "没变就空着", function (v) { f.state = v; }, { focus: af() }));
} else if (k === "owner") {
edRow(p, "归谁", edChips(edPeople("没换"), f.owner, function (v) { f.owner = v; }), "送给谁了才选");
}
}
var OBJ_MAIN = { "挪地方": ["place", "holder"], "交给": ["holder", "place"], "做了一截": ["state"], "做好了": ["state", "place"], "变了样": ["state"], "用了": ["state"], "送人了": ["owner"], "收进": ["into", "state"], "取出": ["place", "holder", "state"] };
var OBJ_MADE = { "开始做": 1, "做好了": 1 };
$("thingsRefresh").addEventListener("click", function () {
if (!thingGuard()) { return; }
loadThings().then(function () { if (!S.thingsErr) { toast("已刷新"); } });
});
document.addEventListener("keydown", function (ev) {
var typing = /^(INPUT|TEXTAREA|SELECT)$/.test((ev.target && ev.target.tagName) || "");
if (!$("modal").hidden) {
if (ev.key === "Escape" && modalDone) { modalDone(false); }
return;
}
if (ev.key === "Escape") {
if (S.insp) { closeInsp(); return; }
if (S.multi) { setMulti(false); return; }
if ($("app").classList.contains("side-open")) { setSideOpen(false); }
return;
}
if ((ev.metaKey || ev.ctrlKey) && ev.key === "Enter" && S.insp) {
var btn = $("insp").querySelector(".pf .btn.pri");
if (btn && !btn.disabled) { ev.preventDefault(); btn.click(); }
return;
}
if (typing) { return; }
if (ev.key === "/" && S.view === "conv" && S.tab === "history") { ev.preventDefault(); $("q").focus(); }
});
window.addEventListener("resize", syncScrim);
$("refreshBtn").addEventListener("click", function () {
loadConvs();
if (S.tab === "history") { loadHistory(S.items.length ? "keep" : "fresh"); } else { loadRequests(); }
});
var POLL_MS = 4000, pollBusy = false, pollAgain = false, pollRetryT = null, newCount = 0;
function nearBottom() {
var sc = $("histScroll");
return sc.scrollHeight - sc.scrollTop - sc.clientHeight < 80;
}
function showNewPill(n) {
newCount += n;
var p = clear($("newPill"));
p.appendChild(icon("right"));
p.appendChild(document.createTextNode(newCount + " 条新消息"));
p.hidden = false;
}
function hideNewPill() { newCount = 0; $("newPill").hidden = true; }
$("newPill").addEventListener("click", function () {
var sc = $("histScroll");
sc.scrollTo({ top: sc.scrollHeight, behavior: "smooth" });
hideNewPill();
});
$("histScroll").addEventListener("scroll", function () { if (newCount && nearBottom()) { hideNewPill(); } });
function pollTick() {
if (pollBusy) { pollAgain = true; return; }
if (document.hidden || S.view !== "conv" || !S.cid) { return; }
var cid = S.cid;
pollBusy = true;
api("ctx/pulse", { cid: cid }).then(function (d) {
if (cid !== S.cid) { return; }
if (typeof d.conv_sig === "string") {
if (S.convSig && d.conv_sig !== S.convSig) { loadConvs(); }
S.convSig = d.conv_sig;
} else if (d.conversations_changed) {
loadConvs();
}
var sig = d.last && d.last.sig || "";
if (d.total !== S.total || sig !== S.lastSig) {
var busy = S.multi || (S.insp && S.insp.dirty) || !$("modal").hidden;
if (!busy && !S.histLoading && S.range) {
return loadHistory("poll", Math.max(0, (d.total || 0) - (S.total || 0)));
}
if (busy && LIVE.on) { clearTimeout(pollRetryT); pollRetryT = setTimeout(pollTick, 1500); }
}
if (S.tab === "requests" && d.versions && d.versions.requests !== S.requestVersion) { return pollRequests(); }
}).catch(function () {}).then(function () {
pollBusy = false;
if (pollAgain) { pollAgain = false; pollTick(); }
});
}
function pollRequests() {
var c = curConv();
if (!c || S.req.loading) { return; }
if (S.req.err || !S.req.list.length) { loadRequests(); return; }
return api("ctx/requests", { umo: c.umo, limit: 30 }).then(function (d) {
if (!curConv() || curConv().umo !== c.umo || S.tab !== "requests") { return; }
S.requestVersion = d && d.version || 0;
var list = (d && d.items) || [];
var oldFirst = S.req.list[0] && S.req.list[0].id;
if (!list.length || list[0].id === oldFirst) { return; }
var curId = S.req.list[S.req.idx] && S.req.list[S.req.idx].id;
var following = S.req.idx === 0 || !curId;
S.req.list = list;
S.req.disabled = !!d.disabled;
if (following) { S.req.idx = 0; renderReqBar(); loadSnap(true); }
else {
var k = -1;
list.forEach(function (x, j) { if (x.id === curId) { k = j; } });
S.req.idx = k >= 0 ? k : 0;
renderReqBar();
$("reqHint").textContent += " · 有新快照，点 › 查看";
}
});
}
setInterval(function () { if (!LIVE.on) { pollTick(); } }, POLL_MS);
document.addEventListener("visibilitychange", function () {
if (document.hidden) { return; }
if (LIVE.on) { liveFlush(); } else { pollTick(); }
if (Date.now() - sideAt > 60000) { loadSide(); }
});
setInterval(function () {
if (document.hidden || LIVE.on) { return; }
if (S.view === "ledger" && !ledgerEditing()) { loadLedger(true); }
if (S.view === "money" && !moneyEditing()) { loadMoney(true); }
if (S.view === "heat" && !S.heatBusy && !S.heatPop) { loadHeat(true); }
}, 30000);
setInterval(function () {
if (!document.hidden && S.view === "heat" && !S.heatBusy && !S.heatPop) { loadHeat(true); }
}, 60000);
var LIVE = { on: false, id: null, gen: 0, retry: 0, last: 0, opened: false, timer: null, flushT: null, pending: {}, side: false, versions: null };
var LIVE_DEAD_MS = 30000;
function liveStart() {
var b = bridge();
if (!b || typeof b.subscribeSSE !== "function") { return; }
if (LIVE.id) { try { b.unsubscribeSSE(LIVE.id); } catch (e) {   } LIVE.id = null; }
var myGen = ++LIVE.gen;
LIVE.last = Date.now();
b.subscribeSSE("ctx/stream", {
onMessage: function (m) { if (myGen === LIVE.gen) { liveGot(m); } },
onError: function () { if (myGen === LIVE.gen) { liveLost(); } }
}).then(function (id) {
if (myGen !== LIVE.gen) {
if (id) { try { b.unsubscribeSSE(id); } catch (e) {   } }
return;
}
LIVE.id = id;
}).catch(function () {
if (myGen === LIVE.gen) { liveLost(); }
});
}
function liveLost() {
LIVE.gen++;
LIVE.on = false;
if (LIVE.id) { try { bridge().unsubscribeSSE(LIVE.id); } catch (e) {   } LIVE.id = null; }
if (LIVE.timer) { return; }
var wait = Math.min(30000, 2000 * Math.pow(2, LIVE.retry++));
LIVE.timer = setTimeout(function () { LIVE.timer = null; liveStart(); }, wait);
if (!document.hidden) { pollTick(); }
}
function liveGot(m) {
LIVE.last = Date.now();
var type = m && m.eventType, data = (m && m.parsed) || {};
if (type === "hello") {
LIVE.on = true;
LIVE.retry = 0;
var newVers = (data && data.versions && typeof data.versions === "object") ? data.versions : null;
if (LIVE.opened) {
if (newVers && LIVE.versions) {
var prev = LIVE.versions;
var changedTopics = [];
var map = [
["world", "world", "world"],
["things", "things", "things"],
["heat", "heat", "things"],
["pools", "pool", "pools"],
["ledger", "ledger", "ledger"],
["money", "money", "money"],
["requests", "conv", "requests"]
];
map.forEach(function (r) {
if (newVers[r[0]] !== prev[r[0]]) {
markViewDirty(r[1]);
if (changedTopics.indexOf(r[2]) < 0) { changedTopics.push(r[2]); }
}
});
if (newVers.side !== prev.side) { LIVE.side = true; }
LIVE.versions = newVers;
if (changedTopics.length || LIVE.side) {
if (changedTopics.length) { liveRefresh(changedTopics); }
else { liveFlush(); }
} else if (S.view === "conv") {
pollTick();
}
} else {
if (newVers) { LIVE.versions = newVers; }
markViewDirty("conv", "world", "things", "heat", "pool", "ledger", "money", "set");
var viewTopic = { conv: "conv", world: "world", things: "things", heat: "things", pool: "pools", ledger: "ledger", money: "money" }[S.view];
if (viewTopic) { liveRefresh([viewTopic]); }
else { loadSide(); }
}
} else if (newVers) {
LIVE.versions = newVers;
}
LIVE.opened = true;
return;
}
if (type !== "change") { return; }
if (data && data.versions && typeof data.versions === "object") { LIVE.versions = data.versions; }
(data.runs || []).forEach(worldRunDone);
liveRefresh(data.topics || []);
}
setInterval(function () {
if (LIVE.id && Date.now() - LIVE.last > LIVE_DEAD_MS) { liveLost(); }
}, 10000);
function liveRefresh(topics) {
topics.forEach(function (t) {
LIVE.pending[t] = true;
if (t !== "conv" && t !== "requests") { LIVE.side = true; }
if (t === "world" || t === "things") { markViewDirty("world", "things", "heat"); }
else if (t === "pools") { markViewDirty("pool"); }
else if (t === "ledger") { markViewDirty("ledger"); }
else if (t === "money") { markViewDirty("money"); }
else if (t === "conv" || t === "requests") { markViewDirty("conv"); }
});
liveFlush();
}
function liveFlush() {
clearTimeout(LIVE.flushT);
if (document.hidden) { return; }
var p = LIVE.pending, later = false;
function drop() { Array.prototype.forEach.call(arguments, function (t) { delete p[t]; }); }
if (p.conv || p.requests) {
if (S.view !== "conv") { drop("conv", "requests"); }
else { drop("conv", "requests"); pollTick(); }
}
if (p.world || p.things) {
if (S.view === "world") {
if (worldEditing() || S.worldLoading) { later = true; } else { drop("world", "things"); loadWorld(true); }
} else if (S.view === "things") {
if (thingsEditing() || S.thingsLoading) { later = true; } else { drop("world", "things"); loadThings(true); }
} else if (S.view === "heat") {
if (S.heatBusy || S.heatLoading || S.heatPop) { later = true; } else { drop("world", "things"); loadHeat(true); }
} else { drop("world", "things"); }
}
if (p.pools) {
if (S.view !== "pool") { drop("pools"); } else if (poolEditing() || S.poolsLoading) { later = true; } else { drop("pools"); loadPools(true); }
}
if (p.ledger) {
if (S.view !== "ledger") { drop("ledger"); } else if (ledgerEditing() || S.ledgerLoading) { later = true; } else { drop("ledger"); loadLedger(true); }
}
if (p.money) {
if (S.view !== "money") { drop("money"); } else if (moneyEditing() || S.moneyLoading) { later = true; } else { drop("money"); loadMoney(true); }
}
if (LIVE.side) { LIVE.side = false; loadSide(); }
if (later) { LIVE.flushT = setTimeout(liveFlush, 1500); }
}
function setConvs(d) {
var list = (d && d.conversations) || [];
list.sort(function (a, b) { return (b.updated_at || 0) - (a.updated_at || 0); });
S.convs = list;
S.convErr = "";
if (d && typeof d.conv_sig === "string") { S.convSig = d.conv_sig; }
return list;
}
function loadConvs() {
return api("ctx/conversations").then(function (d) {
setConvs(d);
renderSide();
if (S.view === "conv") { renderHead(); }
}).catch(function (e) {
S.convErr = errMsg(e);
renderSide();
});
}
var sideAt = 0, sideFlight = null;
function loadSide(force) {
if (sideFlight) { return sideFlight; }
if (!force && sideAt && Date.now() - sideAt < 5000) { return Promise.resolve(); }
sideAt = Date.now();
sideFlight = api("ctx/side").then(function (d) {
sideAt = Date.now();
S.side = d || {};
renderSide();
}).catch(function () {   }).then(function () {
sideFlight = null;
});
return sideFlight;
}
function scheduleIdlePrefetch() {
var tasks = [
function () { if (!S.world && !S.worldLoading) { return loadWorld(true); } },
function () { if (!S.heat && !S.heatLoading) { return loadHeat(true); } },
function () { if (!S.money && !S.moneyLoading) { return loadMoney(true); } },
function () { if (!S.ledger && !S.ledgerLoading) { return loadLedger(true); } },
function () { if (!S.things && !S.thingsLoading) { return loadThings(true); } }
];
var idx = 0;
function next() {
if (idx >= tasks.length) { return; }
if (document.hidden) { setTimeout(next, 1500); return; }
var fn = tasks[idx++];
var run = function () {
Promise.resolve(fn()).catch(function () {}).then(function () {
setTimeout(next, 120);
});
};
if (typeof window.requestIdleCallback === "function") {
window.requestIdleCallback(run, { timeout: 1200 });
} else {
setTimeout(run, 80);
}
}
setTimeout(next, 400);
}
function ensureIcons() {
if (S.iconsReady) { return; }
S.iconsReady = true;
Array.prototype.forEach.call(document.querySelectorAll("[data-icon]"), function (el) {
el.insertBefore(icon(el.getAttribute("data-icon")), el.firstChild);
});
}
function hydrateFromSwr() {
ensureIcons();
var cached = swr.get("boot", 7 * 86400000);
if (!cached || !Array.isArray(cached.conversations) || !cached.conversations.length) { return; }
S.swrBooted = true;
var list = setConvs(cached);
S.labels = {};
(cached.bots || []).forEach(function (x) { S.labels[x.id] = x.label; });
if (cached.side) { S.side = cached.side; }
renderSide();
showView();
var saved = store.get("cid", "");
var has = list.some(function (c) { return c.cid === saved; });
var cid = has ? saved : list[0].cid;
if (S.tab === "history" && cached.history && cached.history.cid === cid) {
S.view = "conv";
S.cid = cid;
S.items = cached.history.items || [];
S.range = cached.history;
S.lastSig = cached.history.last_sig || "";
S.total = cached.history.total || 0;
renderSide();
renderHead();
renderStream();
var sc = $("histScroll");
if (sc) { sc.scrollTop = sc.scrollHeight; }
}
}
function saveSwrBoot(d) {
if (!d || !Array.isArray(d.conversations)) { return; }
var hist = null;
if (d.history && Array.isArray(d.history.items)) {
hist = Object.assign({}, d.history, { items: d.history.items.slice(-50) });
}
swr.set("boot", {
conversations: d.conversations,
conv_sig: d.conv_sig || "",
bots: d.bots || [],
side: d.side || null,
history: hist
});
}
function start() {
ensureIcons();
var b = bridge();
Promise.resolve(typeof b.ready === "function" ? b.ready() : null).catch(function () {}).then(function () {
return api("ctx/boot");
}).then(function (d) {
saveSwrBoot(d);
var list = setConvs(d);
S.labels = {};
(d.bots || []).forEach(function (x) { S.labels[x.id] = x.label; });
if (d && d.side) { S.side = d.side; sideAt = Date.now(); }
renderSide();
showView();
liveStart();
if (!list.length) { renderStream(); return; }
var saved = store.get("cid", "");
var has = list.some(function (c) { return c.cid === saved; });
var cid = has ? saved : list[0].cid;
var pre = (cid === list[0].cid) ? d.history : null;
if (S.swrBooted && S.view === "conv" && S.cid === cid && S.tab === "history" && pre && pre.last_sig && pre.last_sig === S.lastSig && pre.total === S.total) {
S.items = pre.items || S.items;
S.range = pre;
renderHead();
} else if (S.swrBooted && S.view !== "conv") {
} else {
selectConv(cid, pre);
}
if (!d || !d.side) { loadSide(); }
scheduleIdlePrefetch();
}).catch(function (e) {
toast("初始化失败：" + errMsg(e), { err: true });
});
}
function waitBridge(tries) {
if (window.AstrBotPluginPage) { start(); return; }
if (tries >= 600) {
var box = clear($("stream"));
box.appendChild(h("div", { class: "empty-state" }, h("div", { class: "big", text: "页面桥接未就绪" }), h("div", { text: "请刷新一次页面；若仍如此，说明面板版本不支持插件页面。" })));
return;
}
setTimeout(function () { waitBridge(tries + 1); }, 10);
}
function bootInit() {
hydrateFromSwr();
waitBridge(0);
}
if (document.readyState === "loading") {
document.addEventListener("DOMContentLoaded", bootInit);
} else {
bootInit();
}
})();
