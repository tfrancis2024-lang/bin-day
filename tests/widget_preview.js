// Runs app/widget.js with a stand-in for Scriptable and prints a rough HTML preview.
// Usage: node tests/widget_preview.js > preview.html
const fs = require("fs");
const src = fs.readFileSync(__dirname + "/../app/widget.js", "utf8").replace("__HOME__", "https://example.test/koala/");
const AsyncFunction = (async () => {}).constructor;
class Size { constructor(width, height) { Object.assign(this, { width, height }); } }
class Point { constructor(x, y) { Object.assign(this, { x, y }); } }
class Rect { constructor(x, y, width, height) { Object.assign(this, { x, y, width, height }); } }
class Color { constructor(hex) { if (!/^#[0-9a-f]{6}$/i.test(hex)) throw Error("bad colour " + hex); this.hex = hex; } }
const Font = { systemFont: (s) => ({ s, w: 400 }), boldSystemFont: (s) => ({ s, w: 700 }) };
class Path {
  d = "";
  move(p) { this.d += `M${p.x} ${p.y}`; } addLine(p) { this.d += `L${p.x} ${p.y}`; }
  addCurve(p, a, b) { this.d += `C${a.x} ${a.y} ${b.x} ${b.y} ${p.x} ${p.y}`; }
  addRoundedRect(r, cw) { this.d += `M${r.x + cw} ${r.y}h${r.width - 2 * cw}a${cw} ${cw} 0 0 1 0 ${2 * cw}h${2 * cw - r.width}a${cw} ${cw} 0 0 1 0 ${-2 * cw}`; }
}
class DrawContext {
  out = ""; addPath(p) { this.p = p.d; } setFillColor(c) { this.f = c.hex; } setStrokeColor(c) { this.s = c.hex; } setLineWidth(w) { this.lw = w; }
  fillPath() { this.out += `<path d="${this.p}" fill="${this.f}"/>`; } strokePath() { this.out += `<path d="${this.p}" stroke="${this.s}" stroke-width="${this.lw}" fill="none"/>`; }
  fillEllipse(r) { this.out += `<ellipse cx="${r.x + r.width / 2}" cy="${r.y + r.height / 2}" rx="${r.width / 2}" ry="${r.height / 2}" fill="${this.f}"/>`; }
  getImage() { return `<svg width="${this.size.width}" height="${this.size.height}">${this.out}</svg>`; }
}
class Stack {
  kids = []; dir = "row";
  addText(t) { if (typeof t !== "string") throw Error("text must be a string"); const k = { t }; this.kids.push(k); return k; }
  addSpacer(n) { this.kids.push({ sp: n ?? null }); } addImage(svg) { const k = { svg }; this.kids.push(k); return k; }
  addStack() { const k = new Stack(); this.kids.push(k); return k; }
  layoutVertically() { this.dir = "column"; } centerAlignContent() { this.mid = true; }
  html() {
    const size = this.size ? `width:${this.size.width}px;height:${this.size.height}px;flex:none;justify-content:center;` : "";
    return `<div style="display:flex;flex-direction:${this.dir};${size}${this.mid ? "align-items:center;" : ""}${this.top || ""}">` + this.kids.map((k) =>
      k instanceof Stack ? k.html() : k.svg ? `<div style="flex:none;line-height:0">${k.svg}</div>`
      : "t" in k ? `<div style="font-size:${k.font.s}px;line-height:1.19;font-weight:${k.font.w};color:${k.textColor.hex};${k.lineLimit ? "white-space:nowrap" : ""}">${k.t}</div>`
      : `<div style="flex:${k.sp === null ? "1 1 0" : `0 0 ${k.sp}px`}"></div>`).join("") + "</div>";
  }
}
class ListWidget extends Stack { dir = "column"; setPadding(...p) { this.pad = p.map((x) => x + "px").join(" ").replace(/(\S+) (\S+) (\S+) (\S+)/, "$1 $4 $3 $2"); } async presentSmall() {} }
const DATA = { checked: "2026-12-26", collections: [{ date: "2026-12-29", bins: ["green", "yellow"] }, { date: "2027-01-05", bins: ["green", "red"] }, { date: "2027-01-12", bins: ["green", "yellow", "purple"] }] };

async function run(now, family, online = true, disk = {}) {
  let made = null;
  const RealDate = Date;
  class FakeDate extends RealDate { constructor(...a) { a.length ? super(...a) : super(now + "T09:00:00+11:00"); } static now() { return RealDate.parse(now + "T09:00:00+11:00"); } }
  class Request { async loadJSON() { if (!online) throw Error("offline"); return DATA; } }
  const FileManager = { local: () => ({ documentsDirectory: () => "/", joinPath: (a, b) => a + b, writeString: (p, s) => { disk[p] = s; }, readString: (p) => disk[p], fileExists: (p) => p in disk }) };
  const Script = { setWidget: (w) => { made = w; }, complete() {} };
  await new AsyncFunction("ListWidget", "DrawContext", "Path", "Point", "Rect", "Size", "Color", "Font", "Request", "FileManager", "Script", "config", "Date", src)(
    ListWidget, DrawContext, Path, Point, Rect, Size, Color, Font, Request, FileManager, Script, { runsInWidget: true, widgetFamily: family }, FakeDate);
  const [w, h] = family === "small" ? [158, 158] : [338, 158];
  made.top = `box-sizing:border-box;width:${w}px;height:${h}px;padding:${made.pad};background:${made.backgroundColor.hex};border-radius:22px;`;
  if (family !== "small") made.top += "justify-content:center;";
  return `<div class="w">${made.html()}</div>`;
}
(async () => {
  let out = "<!doctype html><meta charset=utf-8><style>body{background:#4a6288;font-family:Arial;display:flex;flex-wrap:wrap;gap:20px;width:740px;padding:20px;margin:0}</style>";
  for (const day of ["2026-12-28", "2026-12-26", "2026-12-29", "2027-01-11"]) for (const f of ["small", "medium"]) out += await run(day, f);
  DATA.hard = { date: "2027-02-10" }; for (const d of ["2026-12-28", "2026-12-26"]) for (const f of ["small", "medium"]) out += await run(d, f);
  delete DATA.hard; const disk = {}; await run("2026-12-26", "small", true, disk);
  out += await run("2026-12-28", "small", false, disk) + await run("2026-12-26", "small", false, {});
  console.log(out);
})().catch((e) => { console.error(e); process.exit(1); });
