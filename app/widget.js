// Bin Day widget for iPhone. Runs in the free Scriptable app.
// It reads bin dates only from the address below, and sends nothing.
const HOME = "__HOME__";

const BINS = {
  green: { name: "Green", night: "#45b649", day: "#2f9a35" },
  yellow: { name: "Yellow", night: "#ffd21f", day: "#ffd21f" },
  red: { name: "Red", night: "#e8453c", day: "#d22f2f" },
  purple: { name: "Purple", night: "#a678d8", day: "#7b45b5" }
};
const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DAY = 864e5;

function today() {
  const p = {};
  new Intl.DateTimeFormat("en-AU", { timeZone: "Australia/Melbourne", year: "numeric", month: "2-digit", day: "2-digit" })
    .formatToParts(new Date()).forEach((x) => { p[x.type] = x.value; });
  return `${p.year}-${p.month}-${p.day}`;
}
const addDays = (iso, n) => new Date(Date.parse(iso) + n * DAY).toISOString().slice(0, 10);
function say(iso, shortDay, shortMonth) {
  const d = new Date(iso), w = DAYS[d.getUTCDay()], m = MONTHS[d.getUTCMonth()];
  return `${shortDay ? w.slice(0, 3) : w} ${d.getUTCDate()} ${shortMonth ? m.slice(0, 3) : m}`;
}

// Newest dates when online, last saved dates when not.
async function loadDates() {
  const files = FileManager.local();
  const key = HOME.replace(/[^a-z0-9]+/gi, "-");
  const saved = files.joinPath(files.documentsDirectory(), `bin-day-${key}.json`);
  try {
    const request = new Request(HOME + "bins.json");
    request.timeoutInterval = 15;
    const data = await request.loadJSON();
    if (!Array.isArray(data.collections)) throw new Error("no dates");
    files.writeString(saved, JSON.stringify(data));
    return data;
  } catch (e) {
    return files.fileExists(saved) ? JSON.parse(files.readString(saved)) : null;
  }
}

function drawBin(lid, night, width) {
  const k = width / 140;
  const at = (x, y) => new Point(x * k, y * k);
  const box = (x, y, w, h) => new Rect(x * k, y * k, w * k, h * k);
  const c = new DrawContext();
  c.size = new Size(width, 176 * k);
  c.opaque = false;
  c.respectScreenScale = true;
  const fill = (path, colour) => { c.addPath(path); c.setFillColor(new Color(colour)); c.fillPath(); };
  const body = new Path();
  body.move(at(24, 44)); body.addLine(at(116, 44)); body.addLine(at(106, 162)); body.addLine(at(34, 162)); body.addLine(at(24, 44));
  fill(body, night ? "#647691" : "#4d5e78");
  c.setStrokeColor(new Color(night ? "#4d5e78" : "#3b4a62"));
  c.setLineWidth(5 * k);
  for (const [x1, x2] of [[44, 49], [70, 70], [96, 91]]) {
    const rib = new Path();
    rib.move(at(x1, 62)); rib.addLine(at(x2, 146));
    c.addPath(rib); c.strokePath();
  }
  c.setFillColor(new Color(night ? "#0a1326" : "#14233f"));
  c.fillEllipse(box(27, 149, 26, 26));
  c.fillEllipse(box(87, 149, 26, 26));
  const top = new Path();
  top.move(at(12, 44));
  top.addCurve(at(46, 14), at(12, 24), at(26, 14));
  top.addLine(at(94, 14));
  top.addCurve(at(128, 44), at(114, 14), at(128, 24));
  top.addLine(at(12, 44));
  fill(top, lid);
  const handle = new Path();
  handle.addRoundedRect(box(50, 5, 40, 13), 6 * k, 6 * k);
  fill(handle, lid);
  return c.getImage();
}

// Decide what to say. Kept apart from the drawing so it can be tested.
function plan(data, now) {
  const days = ((data && data.collections) || [])
    .map((c) => ({ date: c.date, bins: c.bins.filter((b) => BINS[b]) }))
    .filter((c) => c.bins.length && c.date >= now);
  if (!days.length) return null;
  const h = data.hard && data.hard.date;
  const hard = h && h >= now ? "Hard rubbish " + say(h, true, true).slice(4) : "";
  const next = days[0];
  const night = next.date === addDays(now, 1);
  const old = (Date.parse(now) - Date.parse(data.checked)) / DAY > 4;
  if (next.date === now) {
    const after = days[1];
    return { hard, night: false, bins: next.bins, label: "Today", small: "Collected", big: ["Collected"],
      foot: old ? ["Old dates,", "please check"] : after ? ["Next out", say(addDays(after.date, -1), true, true)] : ["Bring bins in", ""] };
  }
  const out = addDays(next.date, -1);
  return { hard, night, bins: next.bins, label: "Put out",
    small: night ? "Tonight" : say(out, true, true),
    big: night ? ["Tonight"] : say(out, false, true).replace(" ", "|").split("|"),
    foot: old ? ["Old dates,", "please check"] : ["Collected", say(next.date, true, true)] };
}

function build(data, now, family) {
  const w = new ListWidget();
  w.url = HOME;
  // Ask for a refresh in 3 hours, or just after midnight if that is sooner.
  const midnight = new Date(); midnight.setHours(24, 1, 0, 0);
  w.refreshAfterDate = new Date(Math.min(midnight.getTime(), Date.now() + 3 * 36e5));

  const p = plan(data, now);
  const night = !!(p && p.night);
  w.backgroundColor = new Color(night ? "#14233f" : "#dcebf9");
  const ink = new Color(night ? "#ffffff" : "#14233f");
  const soft = new Color(night ? "#c9d6ec" : "#3b4d6b");
  const text = (to, words, size, bold, colour) => {
    const t = to.addText(words);
    t.font = bold ? Font.boldSystemFont(size) : Font.systemFont(size);
    t.textColor = colour;
    t.lineLimit = 1;
    t.minimumScaleFactor = 0.7;
    return t;
  };
  if (!p) {
    w.setPadding(14, 14, 14, 14);
    text(w, "Bin Day", 20, true, ink);
    w.addSpacer(6);
    const t = w.addText("Can’t show dates. Tap to open.");
    t.font = Font.systemFont(15); t.textColor = soft;
    return w;
  }
  const lid = (b) => BINS[b][night ? "night" : "day"];

  if (family === "small") {
    w.setPadding(12, 14, 12, 12);
    text(w, p.label, 14, false, soft);
    text(w, p.small, 22, true, ink);
    w.addSpacer();
    const row = w.addStack();
    const size = p.hard ? 26 : 36; // Make room for the hard rubbish line.
    p.bins.forEach((b, i) => {
      if (i) row.addSpacer(10);
      const image = row.addImage(drawBin(lid(b), night, size));
      image.imageSize = new Size(size, Math.round(size * 1.25));
    });
    w.addSpacer();
    text(w, p.bins.map((b) => BINS[b].name).join(" + "), p.bins.length > 2 ? 12 : 16, true, ink);
    text(w, p.foot.join(" ").trim(), 13, false, soft);
    if (p.hard) text(w, p.hard, 13, true, ink);
    return w;
  }

  w.setPadding(14, 20, 14, 20);
  const row = w.addStack();
  row.centerAlignContent();
  const left = row.addStack();
  left.layoutVertically();
  text(left, p.label, 17, false, soft);
  p.big.forEach((line) => text(left, line, 28, true, ink));
  left.addSpacer(8);
  if (p.hard) {
    text(left, p.foot.join(" ").trim(), 14, false, soft);
    text(left, p.hard, 14, true, ink);
  } else p.foot.filter(Boolean).forEach((line) => text(left, line, 15, false, soft));
  row.addSpacer();
  const wide = p.bins.length > 2 ? 48 : 64;
  p.bins.forEach((b, i) => {
    if (i) row.addSpacer(12);
    const col = row.addStack();
    col.layoutVertically();
    const pic = col.addStack();
    pic.size = new Size(wide, Math.round(wide * 176 / 140));
    const image = pic.addImage(drawBin(lid(b), night, wide));
    image.imageSize = new Size(wide, Math.round(wide * 176 / 140));
    col.addSpacer(4);
    const name = col.addStack();
    name.size = new Size(wide, 21);
    name.centerAlignContent();
    text(name, BINS[b].name, 16, true, ink);
  });
  return w;
}

const data = await loadDates();
const family = config.runsInWidget && config.widgetFamily === "small" ? "small" : config.runsInWidget ? "medium" : "small";
const widget = build(data, today(), family);
if (config.runsInWidget) Script.setWidget(widget);
else await widget.presentSmall(); // Pressing play in Scriptable shows a preview.
Script.complete();
