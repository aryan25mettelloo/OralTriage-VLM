const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const md = require("react-icons/md");
const { applyTheme } = require("C:/Users/Aryan/.claude/skills/synced/d8eea75f-f90b-4c9a-9f80-41667d54c32f_26225065-5adf-4fcd-99e2-9f73bd2ec777/pptx/scripts/apply_theme.js");

const OUT = process.argv[2] || "OralTriage-VLM_Final_Presentation.pptx";
const D = JSON.parse(fs.readFileSync(path.join(__dirname, "data.json"), "utf8"));
const E = D.exp;

// ---------------------------------------------------------------- theme
const THEME = {
  name: "OralTriage Teal",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1F2A30", lt1: "FFFFFF", dk2: "0E3B43", lt2: "EAF4F2",
    accent1: "1A9E8F",  // teal  -> BiomedCLIP / main
    accent2: "E4572E",  // coral -> suspicious / highlight
    accent3: "8A99A6",  // slate -> CLIP
    accent4: "F3A712",  // amber -> caution
    accent5: "0E3B43",  // deep teal -> supervised probes
    accent6: "5B6C7A",
    hlink: "1A9E8F", folHlink: "5B6C7A",
  },
};
const H = THEME.colors; // hex, for hex-only chart options

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.title = "OralTriage-VLM: zero-shot triage of oral cavity photographs";
pres.subject = "Project C: Zero-Shot Learning";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333;

// ---------------------------------------------------------------- layouts
const FOOTER = "OralTriage-VLM · Project C: Zero-Shot Learning";
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.7, w: 8.6, h: 1.3,
      fontSize: 54, bold: true, color: C.background1, valign: "bottom", align: "left", fontFace: THEME.headFontFace }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.15, w: 8.4, h: 1.4,
      fontSize: 22, color: C.background2, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85,
      fontSize: 34, bold: true, color: C.text2, valign: "middle", fontFace: THEME.headFontFace }, text: "" } },
    { text: { text: FOOTER, options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.accent6, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent6, align: "right" },
});
pres.defineSlideMaster({
  title: "APPENDIX",
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85,
      fontSize: 34, bold: true, color: C.text2, valign: "middle", fontFace: THEME.headFontFace }, text: "" } },
    { text: { text: "Appendix · background for questions", options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.accent6, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent6, align: "right" },
});
pres.defineSlideMaster({
  title: "DARK_STATEMENT",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.6, w: 11.7, h: 1.0,
      fontSize: 38, bold: true, color: C.background1, valign: "middle", fontFace: THEME.headFontFace }, text: "" } },
  ],
});

// ---------------------------------------------------------------- helpers
async function icon(Comp, hex = "FFFFFF") {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + hex, size: 256 }));
  const png = await sharp(Buffer.from(svg)).resize(256, 256).png().toBuffer();
  return "image/png;base64," + png.toString("base64");
}
function iconCircle(slide, img, x, y, d, fill, name) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { type: "none" }, objectName: name + " circle" });
  const p = d * 0.22;
  slide.addImage({ data: img, x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, objectName: name + " icon" });
}
function card(slide, x, y, w, h, name, fill = C.background2) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { type: "none" }, objectName: name });
}
function text(slide, t, opts) {
  slide.addText(t, Object.assign({ isTextBox: true, margin: 0, valign: "top", fontSize: 15, color: C.text1 }, opts));
}
function stat(slide, value, label, x, y, w, color, name) {
  text(slide, value, { x, y, w, h: 0.85, fontSize: 44, bold: true, color, fontFace: THEME.headFontFace, objectName: name + " value" });
  text(slide, label, { x, y: y + 0.85, w, h: 0.6, fontSize: 13, color: C.text1, objectName: name + " label" });
}
const pct = (v) => `${Math.round(v * 100)}%`;
const f2 = (v) => v.toFixed(2);
const f3 = (v) => v.toFixed(3);
const chartText = {
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt",
  legendFontFace: "+mn-lt", titleFontFace: "+mn-lt",
  catAxisLabelColor: H.dk1, valAxisLabelColor: H.accent6, dataLabelColor: H.dk1,
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, dataLabelFontSize: 11, legendFontSize: 12,
  valGridLine: { color: "D9E3E1", size: 0.75 }, catGridLine: { style: "none" },
  catAxisLineShow: true, valAxisLineShow: false,
};

// ---------------------------------------------------------------- derived numbers
const zsNames = ["clip_class_names", "clip_descriptive_ensemble", "clip_llm_reviewed",
  "biomedclip_class_names", "biomedclip_descriptive_ensemble", "biomedclip_llm_reviewed"];
const best = (pred) => zsNames.filter(pred).reduce((a, b) => (E[a].bacc >= E[b].bacc ? a : b));
const bestClip = best((n) => n.startsWith("clip_"));
const bestBio = best((n) => n.startsWith("biomedclip_"));
const sus = E.biomedclip_descriptive_ensemble;
const cancers = D.class_counts["Oral Cancer"];
const zsErr = zsNames.map((n) => E[n].err_auroc);
const probeErr = ["clip_linear_probe", "biomedclip_linear_probe"].map((n) => E[n].err_auroc);
const calDelta = zsNames.map((n) => E[n + "_calibrated"].bacc - E[n].bacc);
const total = Object.values(D.class_counts).reduce((a, b) => a + b, 0);

(async () => {
  const I = {
    camera: await icon(md.MdPhotoCamera), text: await icon(md.MdTextFields), compare: await icon(md.MdCompareArrows),
    queue: await icon(md.MdFormatListNumbered), data: await icon(md.MdCollections), model: await icon(md.MdMemory),
    prompt: await icon(md.MdChatBubbleOutline), probe: await icon(md.MdSchool), eval: await icon(md.MdInsights),
    group: await icon(md.MdGroups), repeat: await icon(md.MdAutorenew), ci: await icon(md.MdStraighten),
    all: await icon(md.MdDoneAll), warn: await icon(md.MdWarningAmber), bug: await icon(md.MdBugReport),
    block: await icon(md.MdDoNotDisturbOn), flag: await icon(md.MdFlag), bolt: await icon(md.MdBolt),
    star: await icon(md.MdStar), person: await icon(md.MdPersonSearch), lock: await icon(md.MdLockOutline),
    hosp: await icon(md.MdLocalHospital), id: await icon(md.MdBadge), loc: await icon(md.MdCropFree),
    shuffle: await icon(md.MdShuffle), bio: await icon(md.MdBiotech, H.accent1), bioWhite: await icon(md.MdBiotech),
    q: await icon(md.MdQuestionAnswer), check: await icon(md.MdCheckCircle),
  };
  Object.assign(I, {
    yes: await icon(md.MdCheck), no: await icon(md.MdClose), phone: await icon(md.MdSmartphone),
    rank: await icon(md.MdSort), review: await icon(md.MdRateReview), refer: await icon(md.MdMedicalServices),
    help: await icon(md.MdHelpOutline), folder: await icon(md.MdFolderOpen), trend: await icon(md.MdTrendingUp),
    globe: await icon(md.MdPublic), laptop: await icon(md.MdLaptop),
  });
  const P = "C:/Aryan/masters/OralTriage-VLM/outputs/demo_images/";
  const img64 = async (file, w, h, fit = "cover", extract) => {
    let pipe = sharp(file);
    if (extract) pipe = pipe.extract(extract);
    const buf = await pipe.resize(w, h, { fit }).jpeg({ quality: 85 }).toBuffer();
    return "image/jpeg;base64," + buf.toString("base64");
  };
  const SHOT = await img64(path.join(__dirname, "app_home.png"), 1600, 680, "fill", { left: 0, top: 60, width: 1600, height: 680 });
  const EX = await img64(P + "bangladesh_cancer_example.jpg", 600, 800);
  const TH = {};
  for (const [k, f] of [["healthy", "healthy_1.jpg"], ["variation", "variation_1.jpeg"], ["opmd", "opmd_1.jpeg"], ["cancer", "cancer_1.png"]]) TH[k] = await img64(P + f, 400, 300);
  const EXS = D.example;


  // =============================================================== 1 Title
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Introduction" });
  s.addText("OralTriage-VLM", { placeholder: "title" });
  s.addText("Zero-shot triage of oral cavity photographs using vision–language models and clinically informed text prompts", { placeholder: "body" });
  text(s, "Project C · Zero-Shot Learning · MSc Data Science & AI", { x: 0.8, y: 4.6, w: 8, h: 0.4, fontSize: 15, color: C.accent1, objectName: "course line" });
  s.addImage({ data: I.bio, x: 9.7, y: 1.5, w: 2.9, h: 2.9, objectName: "hero icon", transparency: 20 });
  [["2,469", "smartphone oral photographs"], ["2 × 3", "models × prompt strategies"], ["0", "task-specific labels needed"]].forEach(([v, l], i) => {
    const x = 0.8 + i * 3.2;
    text(s, v, { x, y: 5.6, w: 3, h: 0.6, fontSize: 30, bold: true, color: C.background1, fontFace: THEME.headFontFace, objectName: `title stat ${i} value` });
    text(s, l, { x, y: 6.2, w: 3, h: 0.4, fontSize: 13, color: C.background2, objectName: `title stat ${i} label` });
  });
  s.addNotes("Introduce the project: Project C, zero-shot triage of oral photographs. The headline: we test CLIP and BiomedCLIP with three prompt strategies on 2,469 SMART-OM photos, without any task-specific labels, and ask whether their scores can order an expert's review queue.");

  // =============================================================== 1b Why it matters
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
  s.addText("Why it matters: the window to act is early", { placeholder: "title" });
  [["143,759", "new oral-cancer cases in India in 2022, with 79,979 deaths", C.accent2],
   ["7.9%", "of oral potentially malignant disorders (OPMD) progress to cancer (pooled rate)", C.accent4],
   ["84% vs 39%", "5-year survival when caught localised vs. after distant spread", C.accent1]].forEach(([v, l, col], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.45, 3.85, 2.15, `why card ${i}`);
    text(s, v, { x: x + 0.3, y: 1.6, w: 3.3, h: 0.85, fontSize: 40, bold: true, color: col, fontFace: THEME.headFontFace, objectName: `why ${i} value` });
    text(s, l, { x: x + 0.3, y: 2.5, w: 3.3, h: 1.0, fontSize: 15, objectName: `why ${i} label` });
  });
  const stages = [["Healthy mucosa", C.accent3], ["OPMD\n(leukoplakia, erythroplakia…)", C.accent4], ["Early oral cancer", C.accent2], ["Advanced cancer", C.text2]];
  stages.forEach(([t, col], i) => {
    const x = 0.6 + i * 3.1;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 4.0, w: 2.7, h: 1.0, rectRadius: 0.12, fill: { color: col }, line: { type: "none" }, objectName: `stage ${i}` });
    text(s, t, { x: x + 0.1, y: 4.0, w: 2.5, h: 1.0, fontSize: 15, bold: true, color: C.background1, align: "center", valign: "middle", objectName: `stage ${i} text` });
    if (i < 3) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 2.75, y: 4.33, w: 0.3, h: 0.34, fill: { color: C.accent3 }, line: { type: "none" }, objectName: `stage ${i} arrow` });
  });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 3.7, y: 5.15, w: 5.8, h: 0.5, rectRadius: 0.1, fill: { color: C.background2 }, line: { color: C.accent1, width: 1.5 }, objectName: "window box" });
  text(s, "Best moment to find it: an expert sees the image here", { x: 3.8, y: 5.15, w: 5.6, h: 0.5, fontSize: 14, bold: true, color: C.text2, align: "center", valign: "middle", objectName: "window text" });
  text(s, "Smartphone screening can collect thousands of photos, but every one needs an expert to look at it. A tool that puts the suspicious ones first could shorten the time to that look.", { x: 0.6, y: 5.85, w: 12.1, h: 0.6, fontSize: 15, objectName: "why message" });
  text(s, "Sources: GLOBOCAN 2022 India analysis (ecancer 2025); Iocca et al., Head & Neck 2020;42(3):539–555; SEER oral cavity & pharynx, 2009–2015.", { x: 0.6, y: 6.55, w: 12.1, h: 0.3, fontSize: 10, color: C.accent6, objectName: "why sources" });
  s.addNotes("Why this matters clinically. Oral cancer is a major burden in India: about 144 thousand new cases and 80 thousand deaths in 2022. Oral potentially malignant disorders such as leukoplakia carry a pooled 7.9% risk of becoming cancer. Catching disease early changes survival dramatically: around 84% five-year survival when localised versus 39% after distant spread. So the goal is to get suspicious images in front of an expert sooner. Our tool does not diagnose; it orders the review.");

  // =============================================================== 2 Problem
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
  s.addText("Every annotation project starts with zero labels", { placeholder: "title" });
  text(s, "Before any expert has labelled an image, no supervised model can be trained, so every photograph must be annotated manually from scratch. Oral cancer and potentially malignant disorders are rare, so the important images are buried among thousands of healthy ones.", { x: 0.6, y: 1.5, w: 6.0, h: 1.8, fontSize: 17, objectName: "problem text" });
  card(s, 0.6, 3.55, 6.0, 2.9, "question card", C.text2);
  text(s, "Research question", { x: 0.95, y: 3.85, w: 5.3, h: 0.4, fontSize: 14, bold: true, color: C.accent1, objectName: "question label" });
  text(s, "How far does zero-shot classification get — and are its scores useful for ordering expert review?", { x: 0.95, y: 4.35, w: 5.3, h: 1.8, fontSize: 24, italic: true, color: C.background1, fontFace: THEME.headFontFace, objectName: "question text" });
  [[I.camera, "Classify", "Healthy · Variation from normal · OPMD · Oral cancer, with no training"],
   [I.compare, "Compare", "Against a supervised linear probe and 1/5/10-shot probes"],
   [I.queue, "Triage", "Do scores push errors and high-risk images to the front of the queue?"]].forEach(([ic, h, b], i) => {
    const y = 1.6 + i * 1.65;
    iconCircle(s, ic, 7.3, y, 0.85, i === 2 ? C.accent2 : C.accent1, `aim ${i}`);
    text(s, h, { x: 8.4, y: y - 0.02, w: 4.3, h: 0.4, fontSize: 19, bold: true, color: C.text2, objectName: `aim ${i} head` });
    text(s, b, { x: 8.4, y: y + 0.4, w: 4.3, h: 0.9, fontSize: 15, objectName: `aim ${i} body` });
  });
  s.addNotes("The motivation: at the start of an annotation project there are no labels, so nothing can be trained. We frame the project honestly, as the brief suggests: not 'can zero-shot diagnose', but how far does it get, and are its scores useful for triage. Three aims: classify, compare with supervised baselines, and test triage.");

  // =============================================================== 3 Study design
  pres.addSection({ title: "Method" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
  s.addText("Study design at a glance", { placeholder: "title" });
  const steps = [
    [I.data, "Data", "SMART-OM, 2,469 images, 4 classes, 321 patient groups"],
    [I.model, "Models", "CLIP ViT-B/32 (general) and BiomedCLIP ViT-B/16 (biomedical)"],
    [I.prompt, "Prompts", "Class names · clinical descriptive ensemble · LLM-drafted"],
    [I.probe, "Baselines", "Linear probe on frozen features; 1/5/10-shot probes"],
    [I.eval, "Evaluation", "Balanced accuracy, recall, error & suspicion ranking"],
  ];
  steps.forEach(([ic, h, b], i) => {
    const x = 0.6 + i * 2.5;
    card(s, x, 1.7, 2.2, 3.4, `step ${i} card`);
    iconCircle(s, ic, x + 0.65, 2.0, 0.9, i === 4 ? C.accent2 : C.accent1, `step ${i}`);
    text(s, `${i + 1}. ${h}`, { x: x + 0.2, y: 3.1, w: 1.8, h: 0.45, fontSize: 18, bold: true, color: C.text2, align: "center", objectName: `step ${i} head` });
    text(s, b, { x: x + 0.2, y: 3.6, w: 1.8, h: 1.8, fontSize: 14, align: "center", objectName: `step ${i} body` });
    if (i < 4) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 2.23, y: 3.45, w: 0.24, h: 0.35, fill: { color: C.accent3 }, line: { type: "none" }, objectName: `step ${i} arrow` });
  });
  text(s, "Every image is encoded once per model and cached, so all 20 experiments use identical frozen features and the whole study reruns from one command.", { x: 0.6, y: 5.5, w: 12.1, h: 0.6, fontSize: 15, italic: true, color: C.accent6, objectName: "design note" });
  s.addNotes("Five building blocks. Two vision-language models, three prompt strategies, supervised and few-shot baselines on the same frozen features, and an evaluation covering both classification and triage. Image embeddings are computed once and cached, which makes everything reproducible: a second full run gave identical numbers.");

  // =============================================================== 4 Data
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
  s.addText("SMART-OM: realistic and heavily imbalanced", { placeholder: "title" });
  const order = ["Healthy", "Variations from Normal", "Oral Potentially Malignant Disorders", "Oral Cancer"];
  s.addChart(pres.charts.BAR, [{ name: "Images", labels: ["Healthy", "Variation from normal", "OPMD", "Oral cancer"], values: order.map((k) => D.class_counts[k]) }], Object.assign({
    x: 0.6, y: 1.45, w: 7.4, h: 5.3, barDir: "bar", catAxisOrientation: "maxMin",
    chartColors: [H.accent3, H.accent3, H.accent2, H.accent2], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0",
    showLegend: false, showTitle: true, title: "Images per class", titleColor: H.dk2, titleFontSize: 14,
    valAxisHidden: true, barGapWidthPct: 45, objectName: "class count chart",
  }, chartText));
  stat(s, pct(D.class_counts.Healthy / total), "of images are Healthy, so plain accuracy is misleading; we report balanced accuracy", 8.5, 1.6, 4.2, C.accent1, "healthy share");
  stat(s, `${cancers}`, "oral-cancer images, from only 10 patients", 8.5, 3.35, 4.2, C.accent2, "cancer count");
  stat(s, `${D.n_groups}`, "patient groups inferred from filenames (paper reports 331 subjects)", 8.5, 5.1, 4.2, C.text2, "groups");
  s.addNotes("SMART-OM, our collaborators' dataset, matches the four-class schema exactly. It is very imbalanced: 87% Healthy, only 20 cancer images from 10 patients. So accuracy is meaningless (always saying Healthy gives 87%) and we use balanced accuracy and per-class recall. Patient IDs come from filenames: 321 groups vs 331 reported subjects, which is a limitation.");

  // =============================================================== 5 Evaluation design
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
  s.addText("A fair comparison on every image", { placeholder: "title" });
  const evalCards = [
    [I.all, "Zero-shot: scored on all 2,469 images", "No training is involved, so there is nothing to hold out."],
    [I.group, "Probes: patient-grouped 5-fold cross-validation", "Every image is predicted by a model that never saw that patient. All 20 cancers count (a single 15% test split held only 3)."],
    [I.repeat, "Few-shot: 10 random draws per K", "1, 5, 10 labelled images per class, drawn only from training folds; mean ± sd reported."],
    [I.ci, "95% CI: patient-level bootstrap", "Whole patients are resampled, because images of one patient are correlated."],
  ];
  evalCards.forEach(([ic, h, b], i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 1.5 + Math.floor(i / 2) * 2.45;
    card(s, x, y, 5.95, 2.2, `eval card ${i}`);
    iconCircle(s, ic, x + 0.3, y + 0.35, 0.8, C.accent1, `eval ${i}`);
    text(s, h, { x: x + 1.35, y: y + 0.3, w: 4.4, h: 0.75, fontSize: 18, bold: true, color: C.text2, objectName: `eval ${i} head` });
    text(s, b, { x: x + 1.35, y: y + 1.05, w: 4.4, h: 1.05, fontSize: 15, objectName: `eval ${i} body` });
  });
  text(s, "Metrics: balanced accuracy · per-class recall · macro-F1 · confusion matrices · error-detection AUROC · suspicion ranking", { x: 0.6, y: 6.5, w: 12.1, h: 0.4, fontSize: 14, color: C.accent6, objectName: "metric list" });
  s.addNotes("Key design decision. Zero-shot needs no training, so we score it on every image. For supervised probes we use 5-fold cross-validation grouped by patient, so all methods are compared on the same 2,469 images and all 20 cancers count. Few-shot is repeated 10 times because one draw of one image per class is mostly luck. Confidence intervals resample whole patients.");

  // =============================================================== 6 Prompts
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
  s.addText("Three ways to describe each class in words", { placeholder: "title" });
  const prompts = [
    ["Class names", "The diagnosis name only", "“oral potentially malignant disorder”", "“oral cancer lesion”", C.accent3],
    ["Clinical descriptive ensemble", "What the lesion looks like; 3 phrases averaged", "“a white patch on the oral mucosa suggestive of leukoplakia”", "“an ulcerated lesion with irregular margins”", C.accent1],
    ["LLM-drafted, reviewed", "Written by an LLM, edited for plausibility", "“a persistent white patch on the lateral tongue … suggestive of leukoplakia”", "“a persistent ulcerated oral lesion with irregular or rolled borders”", C.accent2],
  ];
  prompts.forEach(([h, sub, opmd, ca, col], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.5, 3.85, 4.2, `prompt card ${i}`);
    iconCircle(s, I.prompt, x + 0.3, 1.8, 0.75, col, `prompt ${i}`);
    text(s, h, { x: x + 1.2, y: 1.8, w: 2.5, h: 0.8, fontSize: 18, bold: true, color: C.text2, valign: "middle", objectName: `prompt ${i} head` });
    text(s, sub, { x: x + 0.3, y: 2.8, w: 3.3, h: 0.6, fontSize: 14, italic: true, color: C.accent6, objectName: `prompt ${i} sub` });
    text(s, [
      { text: "OPMD", options: { bold: true, color: C.text2, breakLine: true } },
      { text: opmd, options: { breakLine: true } },
      { text: " ", options: { fontSize: 8, breakLine: true } },
      { text: "Oral cancer", options: { bold: true, color: C.text2, breakLine: true } },
      { text: ca },
    ], { x: x + 0.3, y: 3.5, w: 3.3, h: 2.9, fontSize: 15, objectName: `prompt ${i} examples` });
  });
  text(s, "Everything else is identical across strategies: same images, same models, same scoring. Only the wording changes.", { x: 0.6, y: 6.0, w: 12.1, h: 0.5, fontSize: 15, italic: true, color: C.accent6, objectName: "prompt note" });
  s.addNotes("The prompt is the text that describes each class. Strategy 1 is just the class name. Strategy 2 describes visible appearance, like a white patch or an ulcer with irregular margins, which an image model can actually see; three phrases are averaged per class. Strategy 3 was drafted by a large language model and edited; it has not been independently validated by a clinician, which I list as a limitation.");

  // =============================================================== 6b App analysis settings
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
  s.addText("The triage app: what each analysis setting does", { placeholder: "title" });
  s.addImage({ data: SHOT, x: 0.6, y: 1.4, w: 7.3, h: 3.1, objectName: "app screenshot" });
  s.addShape(pres.shapes.RECTANGLE, { x: 0.6, y: 1.4, w: 7.3, h: 3.1, fill: { type: "none" }, line: { color: C.accent3, width: 1 }, objectName: "screenshot frame" });
  const sc = 7.3 / 1600;
  [[1, 200, 100], [2, 275, 182], [3, 935, 445], [4, 1495, 330]].forEach(([n, px, py]) => {
    const cx = 0.6 + px * sc, cy = 1.4 + py * sc;
    s.addShape(pres.shapes.OVAL, { x: cx - 0.19, y: cy - 0.19, w: 0.38, h: 0.38, fill: { color: C.accent2 }, line: { color: C.background1, width: 1.5 }, objectName: `marker ${n}` });
    text(s, String(n), { x: cx - 0.19, y: cy - 0.19, w: 0.38, h: 0.38, fontSize: 13, bold: true, color: C.background1, align: "center", valign: "middle", objectName: `marker ${n} num` });
  });
  const settings = [
    ["Vision-language model", "CLIP (general internet images) or BiomedCLIP (biomedical papers). Decides how the photo and the text are turned into vectors."],
    ["Prompt strategy", "Class names, clinical descriptive ensemble, or LLM-drafted. Decides the words each class is matched against."],
    ["Image intake", "Upload a clear intraoral photo (PNG/JPG). It is resized and encoded; nothing is trained."],
    ["Model output", "A score per class (sums to 100%), the top class, confidence, margin and entropy."],
  ];
  settings.forEach(([h, b], i) => {
    const y = 1.4 + i * 1.32;
    s.addShape(pres.shapes.OVAL, { x: 8.2, y, w: 0.42, h: 0.42, fill: { color: C.accent2 }, line: { type: "none" }, objectName: `setting ${i} dot` });
    text(s, String(i + 1), { x: 8.2, y, w: 0.42, h: 0.42, fontSize: 14, bold: true, color: C.background1, align: "center", valign: "middle", objectName: `setting ${i} num` });
    text(s, h, { x: 8.8, y: y - 0.02, w: 3.9, h: 0.4, fontSize: 16, bold: true, color: C.text2, objectName: `setting ${i} head` });
    text(s, b, { x: 8.8, y: y + 0.38, w: 3.9, h: 0.9, fontSize: 13, objectName: `setting ${i} body` });
  });
  card(s, 0.6, 4.8, 7.3, 1.95, "tabs card");
  text(s, [
    { text: "Four tabs", options: { bold: true, color: C.text2, fontSize: 16, breakLine: true } },
    { text: "Triage workspace: upload and score one image", options: { bullet: true, breakLine: true } },
    { text: "Experiment results: metrics, CIs, recall, confusion matrices for all 2,469 images", options: { bullet: true, breakLine: true } },
    { text: "Methodology and Project brief: how and why", options: { bullet: true } },
  ], { x: 0.85, y: 4.95, w: 6.9, h: 1.7, fontSize: 14, paraSpaceAfter: 3, objectName: "tabs text" });
  text(s, "Recommended: BiomedCLIP + clinical descriptive ensemble", { x: 8.2, y: 6.35, w: 4.5, h: 0.4, fontSize: 14, bold: true, color: C.accent1, objectName: "recommended" });
  s.addNotes("This is the app used for the live demo. On the left, the analysis settings. Setting 1 chooses the vision-language model: CLIP, trained on general internet images, or BiomedCLIP, trained on biomedical papers. Setting 2 chooses the prompt strategy, the words each class is compared with. Then you upload a photo, and the output panel shows a score for each class with confidence, margin and entropy. The results tab shows the full evaluation. The best setup is BiomedCLIP with the clinical descriptive ensemble.");

  // =============================================================== 6c Worked example
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
  s.addText("Worked example: same photo, two models", { placeholder: "title" });
  s.addImage({ data: EX, x: 0.6, y: 1.45, w: 3.6, h: 4.8, objectName: "example photo" });
  text(s, "True label: oral cancer (Bangladesh dataset, cancer_137). Prompts: clinical descriptive ensemble.", { x: 0.6, y: 6.32, w: 3.6, h: 0.6, fontSize: 11, color: C.accent6, objectName: "example caption" });
  const exLabels = ["Healthy", "Variation", "OPMD", "Cancer"];
  [["BiomedCLIP", EXS.biomedclip, H.accent1, 4.55], ["CLIP", EXS.clip, H.accent3, 8.65]].forEach(([name, vals, col, x]) => {
    s.addChart(pres.charts.BAR, [{ name: "Score", labels: exLabels, values: vals }], Object.assign({
      x, y: 1.45, w: 3.95, h: 3.3, chartColors: exLabels.map((_, k) => (k === vals.indexOf(Math.max(...vals)) ? col : "D3DCE0")),
      showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0%", showLegend: false, valAxisHidden: true,
      valAxisMinVal: 0, valAxisMaxVal: 1.15, barGapWidthPct: 35, showTitle: true, title: name, titleColor: H.dk2, titleFontSize: 16,
      objectName: `${name} example chart`,
    }, chartText));
  });
  card(s, 4.55, 5.0, 4.0, 1.85, "verdict bio");
  text(s, [{ text: "Cancer, " + pct(EXS.biomedclip[3]), options: { bold: true, color: C.accent1, fontSize: 22, breakLine: true } },
    { text: "Confident and correct: the medical vocabulary matches the visible lesion.", options: { fontSize: 14 } }], { x: 4.8, y: 5.15, w: 3.5, h: 1.6, objectName: "verdict bio text" });
  card(s, 8.65, 5.0, 4.05, 1.85, "verdict clip");
  text(s, [{ text: "Healthy, " + pct(EXS.clip[0]), options: { bold: true, color: C.accent2, fontSize: 22, breakLine: true } },
    { text: "Wrong: general pretraining has seen few clinical mouth photos.", options: { fontSize: 14 } }], { x: 8.9, y: 5.15, w: 3.6, h: 1.6, objectName: "verdict clip text" });
  s.addNotes(`One real photo from the Bangladesh dataset, labelled oral cancer. Same image, same descriptive prompts; only the model changes. BiomedCLIP gives cancer ${pct(EXS.biomedclip[3])}; CLIP says healthy ${pct(EXS.clip[0])}. This is an illustration, not evidence: across SMART-OM, BiomedCLIP's top label was right for only 8 of 20 cancers with these prompts, but it ranked 19 of 20 in the first fifth of the queue. Remove the photo from shared copies if dataset terms do not allow it.`);

  // =============================================================== 7 Classification results
  pres.addSection({ title: "Results" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("BiomedCLIP beats CLIP; zero-shot ≈ a 1-shot probe", { placeholder: "title" });
  const barNames = [...zsNames, "biomedclip_linear_probe_1shot", "biomedclip_linear_probe_10shot", "biomedclip_linear_probe"];
  const barLabels = ["CLIP · class names", "CLIP · descriptive", "CLIP · LLM-drafted", "BiomedCLIP · class names", "BiomedCLIP · descriptive", "BiomedCLIP · LLM-drafted", "BiomedCLIP probe · 1-shot", "BiomedCLIP probe · 10-shot", "BiomedCLIP probe · all labels"];
  const barVals = barNames.map((n) => (E[n].fs ? E[n].fs.mean : E[n].bacc));
  s.addChart(pres.charts.BAR, [{ name: "Balanced accuracy", labels: barLabels, values: barVals }], Object.assign({
    x: 0.6, y: 1.4, w: 8.0, h: 5.4, barDir: "bar", catAxisOrientation: "maxMin",
    chartColors: [H.accent3, H.accent3, H.accent3, H.accent1, H.accent1, H.accent1, H.dk2, H.dk2, H.dk2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", showLegend: false,
    valAxisMinVal: 0, valAxisMaxVal: 0.8, valAxisMajorUnit: 0.25, valAxisLabelFormatCode: "0.00",
    showTitle: true, title: "Balanced accuracy (chance = 0.25)", titleColor: H.dk2, titleFontSize: 14,
    barGapWidthPct: 40, objectName: "balanced accuracy chart",
  }, chartText));
  [["CLIP", C.accent3], ["BiomedCLIP zero-shot", C.accent1], ["Supervised probes", C.text2]].forEach(([l, c], i) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 9.0, y: 1.6 + i * 0.42, w: 0.28, h: 0.28, rectRadius: 0.05, fill: { color: c }, line: { type: "none" }, objectName: `legend ${i} swatch` });
    text(s, l, { x: 9.4, y: 1.58 + i * 0.42, w: 3.3, h: 0.32, fontSize: 13, objectName: `legend ${i} label` });
  });
  stat(s, f2(E[bestBio].bacc), `best zero-shot (BiomedCLIP, LLM-drafted); CLIP stays near chance (${f2(E[bestClip].bacc)} at best)`, 9.0, 3.0, 3.8, C.accent1, "best zs");
  stat(s, f2(E.biomedclip_linear_probe.bacc), "BiomedCLIP probe with all labels: the supervised ceiling here", 9.0, 4.85, 3.8, C.text2, "probe");
  s.addNotes(`Balanced accuracy, where chance is 0.25. CLIP zero-shot is near chance for all three prompt strategies. BiomedCLIP, pretrained on biomedical literature, reaches 0.43 to 0.46, roughly the level of a 1-shot supervised probe. The supervised probe on BiomedCLIP features reaches ${f2(E.biomedclip_linear_probe.bacc)}. Few-shot bars show the mean over 10 random draws. For BiomedCLIP, the three prompt strategies' confidence intervals overlap, so no strategy is clearly best on accuracy.`);

  // =============================================================== 8 Few-shot curve
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("A handful of labels closes much of the gap", { placeholder: "title" });
  const ks = ["Zero-shot (best prompt)", "1 per class", "5 per class", "10 per class", "All labels"];
  const curve = (m, bestName) => [E[bestName].bacc, ...[1, 5, 10].map((k) => E[`${m}_linear_probe_${k}shot`].fs.mean), E[`${m}_linear_probe`].bacc];
  s.addChart(pres.charts.LINE, [
    { name: "BiomedCLIP", labels: ks, values: curve("biomedclip", bestBio) },
    { name: "CLIP", labels: ks, values: curve("clip", bestClip) },
  ], Object.assign({
    x: 0.6, y: 1.4, w: 7.6, h: 5.4, chartColors: [H.accent1, H.accent3], lineSize: 3, lineDataSymbol: "circle", lineDataSymbolSize: 9,
    showValue: true, dataLabelPosition: "r", dataLabelFormatCode: "0.00", showLegend: true, legendPos: "b",
    valAxisMinVal: 0.2, valAxisMaxVal: 0.8, valAxisMajorUnit: 0.1, valAxisLabelFormatCode: "0.0",
    showTitle: true, title: "Balanced accuracy vs labelled images", titleColor: H.dk2, titleFontSize: 14, objectName: "few-shot chart",
  }, chartText));
  const bioVarRecall = E.biomedclip_linear_probe.recall["Variations from Normal"];
  [[I.bolt, "10 labels per class → " + f2(E.biomedclip_linear_probe_10shot.fs.mean), `BiomedCLIP recovers most of the full-label performance (${f2(E.biomedclip_linear_probe.bacc)}) with 40 labelled images in total.`],
   [I.shuffle, "Few-shot is noisy", `1-shot varies ±${f2(E.biomedclip_linear_probe_1shot.fs.std)} across draws, which is why we report 10 repeats.`],
   [I.warn, "Variation vs Healthy is hardest", `Even the full probe recalls only ${pct(bioVarRecall)} of “variation from normal” images.`]].forEach(([ic, h, b], i) => {
    const y = 1.55 + i * 1.75;
    iconCircle(s, ic, 8.65, y, 0.75, i === 2 ? C.accent4 : C.accent1, `fs ${i}`);
    text(s, h, { x: 9.6, y: y - 0.02, w: 3.3, h: 0.45, fontSize: 17, bold: true, color: C.text2, objectName: `fs ${i} head` });
    text(s, b, { x: 9.6, y: y + 0.45, w: 3.3, h: 1.15, fontSize: 14, objectName: `fs ${i} body` });
  });
  s.addNotes("This links zero-shot to few-shot, our stretch goal. Starting from the best zero-shot prompt, adding 1, 5 and 10 labelled images per class steadily improves performance; at 10 per class BiomedCLIP reaches 0.60 against 0.71 with all labels. 1-shot is noisy, hence 10 repeats. The hardest distinction for every trained model is variation-from-normal versus healthy.");

  // =============================================================== 9 Suspicion triage
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Triage: high-risk images reach the expert first", { placeholder: "title" });
  const frac = [...Array(101).keys()].map((i) => `${i}%`);
  s.addChart(pres.charts.LINE, [
    { name: "BiomedCLIP · descriptive (zero-shot)", labels: frac, values: sus.sus_curve },
    { name: "BiomedCLIP probe · 10-shot", labels: frac, values: E.biomedclip_linear_probe_10shot.sus_curve },
    { name: "CLIP · LLM-drafted (zero-shot)", labels: frac, values: E.clip_llm_reviewed.sus_curve },
    { name: "Random order", labels: frac, values: frac.map((_, i) => i / 100) },
  ], Object.assign({
    x: 0.6, y: 1.4, w: 7.6, h: 5.4, chartColors: [H.accent1, H.dk2, H.accent2, "B8C2CA"], lineSize: 2.5, lineDataSymbol: "none",
    showLegend: true, legendPos: "b", catAxisLabelFrequency: 20, catAxisTitle: "Share of images reviewed (queue ranked by P(OPMD) + P(cancer))",
    showCatAxisTitle: true, catAxisTitleFontSize: 12, catAxisTitleColor: H.dk1, valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.2, valAxisLabelFormatCode: "0%",
    showTitle: true, title: "Share of OPMD + cancer images found", titleColor: H.dk2, titleFontSize: 14, objectName: "suspicion curve chart",
  }, chartText));
  text(s, "BiomedCLIP · descriptive prompts, no labels, first 20% of the queue:", { x: 8.65, y: 1.5, w: 4.1, h: 0.7, fontSize: 15, bold: true, color: C.text2, objectName: "susp intro" });
  stat(s, pct(sus.sus20), "of all OPMD + cancer images (a random queue finds 20%)", 8.65, 2.25, 4.1, C.accent1, "susp share");
  stat(s, `${Math.round(sus.can20 * cancers)} / ${cancers}`, "oral-cancer images", 8.65, 3.85, 4.1, C.accent2, "susp cancer");
  text(s, `Ranking AUROC ${f3(sus.sus_auroc)}, on par with a 10-shot probe (${f3(E.biomedclip_linear_probe_10shot.sus_auroc)}). But a poor prompt can invert the queue: CLIP · LLM-drafted scores ${f3(E.clip_llm_reviewed.sus_auroc)}.`, { x: 8.65, y: 5.45, w: 4.1, h: 1.3, fontSize: 14, objectName: "susp note" });
  s.addNotes(`This is the main finding. Instead of using the predicted label, we sort images by the combined score for OPMD plus cancer. With BiomedCLIP and descriptive prompts, and no labels at all, the first 20 percent of the queue contains ${pct(sus.sus20)} of all OPMD and cancer images and ${Math.round(sus.can20 * cancers)} of ${cancers} cancers. That matches a 10-shot supervised probe. The caution: CLIP with LLM-drafted prompts ranks worse than random, so prompts must be checked on a small labelled sample before use.`);

  // =============================================================== 10 Error ranking
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Zero-shot confidence is a weak error detector", { placeholder: "title" });
  const errNames = [...zsNames, "clip_linear_probe", "biomedclip_linear_probe"];
  const errLabels = [...barLabels.slice(0, 6), "CLIP probe · all labels", "BiomedCLIP probe · all labels"];
  s.addChart(pres.charts.BAR, [{ name: "Error-detection AUROC", labels: errLabels, values: errNames.map((n) => E[n].err_auroc) }], Object.assign({
    x: 0.6, y: 1.4, w: 7.6, h: 5.4, barDir: "bar", catAxisOrientation: "maxMin",
    chartColors: [H.accent3, H.accent3, H.accent3, H.accent1, H.accent1, H.accent1, H.dk2, H.dk2],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", showLegend: false,
    valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.25, valAxisLabelFormatCode: "0.00",
    showTitle: true, title: "Does low confidence flag wrong predictions? (0.5 = no better than random)", titleColor: H.dk2, titleFontSize: 14,
    barGapWidthPct: 40, objectName: "error auroc chart",
  }, chartText));
  card(s, 8.65, 1.5, 4.1, 1.85, "err card 1");
  text(s, [{ text: `${f2(Math.min(...zsErr))}–${f2(Math.max(...zsErr))}`, options: { fontSize: 34, bold: true, color: C.accent3, breakLine: true } },
    { text: `zero-shot, versus ${f2(Math.min(...probeErr))}–${f2(Math.max(...probeErr))} for supervised probes`, options: { fontSize: 14 } }],
    { x: 8.95, y: 1.7, w: 3.6, h: 1.5, objectName: "err stat" });
  card(s, 8.65, 3.6, 4.1, 2.5, "err card 2");
  text(s, [{ text: "Lesson for the tool", options: { bold: true, color: C.text2, fontSize: 17, breakLine: true } },
    { text: `CLIP · class names scores ${f2(E.clip_class_names.err_auroc)}: it is most confident when it is wrong. Use the suspicion score to order the queue; use confidence only once a few labels exist.`, options: { fontSize: 14 } }],
    { x: 8.95, y: 3.8, w: 3.6, h: 2.15, objectName: "err lesson" });
  s.addNotes("Second triage question: if we review the least-confident images first, do we find the errors? Error-detection AUROC is only 0.40 to 0.68 for zero-shot, against about 0.80 for supervised probes. One configuration is below 0.5, meaning it is most confident when wrong. So for zero-shot, ranking by suspicion is more useful than ranking by confidence.");

  // =============================================================== 11 What did not work
  pres.addSection({ title: "Discussion" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Discussion" });
  s.addText("What did not work, and one correction", { placeholder: "title" });
  const neg = [
    [I.block, C.accent3, "Label-free prior correction", `Subtracting each class's mean score over the unlabelled pool removed the “always Healthy” bias but changed balanced accuracy by ${calDelta.reduce((a, b) => Math.min(a, b)).toFixed(2)} to +${calDelta.reduce((a, b) => Math.max(a, b)).toFixed(2)}, and weakened error ranking. Reported as a negative result.`],
    [I.warn, C.accent4, "Prompts can invert triage", `CLIP · LLM-drafted placed high-risk images at the end of the queue (AUROC ${f3(E.clip_llm_reviewed.sus_auroc)}). LLM-written prompts need clinical review and a small labelled check.`],
    [I.bug, C.accent2, "Corrected error-ranking analysis", "An earlier version sorted most-confident first and measured the first 10 images, not 10%. Fixed, unit-tested, and the conclusion revised."],
  ];
  neg.forEach(([ic, col, h, b], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.55, 3.85, 4.3, `neg card ${i}`);
    iconCircle(s, ic, x + 0.3, 1.85, 0.85, col, `neg ${i}`);
    text(s, h, { x: x + 0.3, y: 2.9, w: 3.3, h: 0.8, fontSize: 18, bold: true, color: C.text2, valign: "middle", objectName: `neg ${i} head` });
    text(s, b, { x: x + 0.3, y: 3.8, w: 3.3, h: 2.55, fontSize: 15, objectName: `neg ${i} body` });
  });
  s.addNotes("Being transparent about what did not work. First, a label-free calibration idea did not improve balanced accuracy. Second, prompt choice can invert triage. Third, an earlier version of my error-ranking analysis sorted most-confident first; I found and fixed it, added unit tests, and revised the conclusion.");

  // =============================================================== 11b Is it useful?
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Discussion" });
  s.addText("Is it useful? Where it helps, and where it does not", { placeholder: "title" });
  const good = [
    "Ordering a review queue on day 0, with no labels at all",
    `Surfacing rare high-risk images early: ${Math.round(sus.can20 * cancers)}/${cancers} cancers in the first 20%`,
    "Cheap: runs on a laptop CPU, no training, results in seconds per image",
    "Bootstrapping annotation: the first labels feed a few-shot probe",
  ];
  const bad = [
    `Diagnosis or unattended labelling: best balanced accuracy ${f2(E[bestBio].bacc)}`,
    "Trusting zero-shot confidence to flag its own errors",
    "Telling normal variation apart from healthy mucosa",
    "Any prompt set that has not been checked on labelled images",
  ];
  [[good, "Useful for", C.accent1, I.yes, 0.6], [bad, "Not useful for", C.accent2, I.no, 6.75]].forEach(([items, head, col, ic, x]) => {
    card(s, x, 1.45, 5.95, 5.35, `${head} card`);
    text(s, head, { x: x + 0.35, y: 1.65, w: 5.2, h: 0.5, fontSize: 22, bold: true, color: col, objectName: `${head} head` });
    items.forEach((t, k) => {
      const y = 2.4 + k * 1.08;
      iconCircle(s, ic, x + 0.35, y, 0.55, col, `${head} ${k}`);
      text(s, t, { x: x + 1.1, y: y - 0.05, w: 4.6, h: 0.9, fontSize: 15, valign: "middle", objectName: `${head} ${k} text` });
    });
  });
  s.addNotes("A balanced verdict. Useful: ordering the review queue from day zero, surfacing rare high-risk images early, cheap to run, and a natural starting point for few-shot learning. Not useful: diagnosis or labelling without an expert, relying on zero-shot confidence, separating normal variation from healthy, or using prompts that have not been checked.");

  // =============================================================== 11c Earlier detection pathway
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Discussion" });
  s.addText("How it could support earlier detection", { placeholder: "title" });
  const path5 = [
    [I.phone, "Photo", "Smartphone image at a screening camp or dental clinic"],
    [I.bioWhite, "Score", "BiomedCLIP scores P(OPMD) + P(cancer), in seconds, no labels"],
    [I.rank, "Rank", "Queue sorted: most suspicious images first"],
    [I.review, "Expert review", "Specialist sees the high-risk images first"],
    [I.refer, "Act early", "Biopsy or referral; OPMD followed up, habit counselling"],
  ];
  path5.forEach(([ic, h, b], i) => {
    const x = 0.6 + i * 2.5;
    iconCircle(s, ic, x + 0.6, 1.55, 1.0, i === 4 ? C.accent2 : C.accent1, `path ${i}`);
    text(s, h, { x, y: 2.7, w: 2.2, h: 0.45, fontSize: 18, bold: true, color: C.text2, align: "center", objectName: `path ${i} head` });
    text(s, b, { x: x + 0.05, y: 3.15, w: 2.1, h: 1.2, fontSize: 14, align: "center", objectName: `path ${i} body` });
    if (i < 4) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 2.15, y: 1.88, w: 0.3, h: 0.34, fill: { color: C.accent3 }, line: { type: "none" }, objectName: `path ${i} arrow` });
  });
  card(s, 0.6, 4.6, 5.95, 2.15, "benefit card");
  text(s, [{ text: "What our results support", options: { bold: true, color: C.accent1, fontSize: 17, breakLine: true } },
    { text: `In a queue of 2,469 photos, reviewing the top 20% (≈ 494) would have reached ${Math.round(sus.can20 * cancers)} of ${cancers} cancers and ${pct(sus.sus20)} of OPMD + cancer images.`, options: { fontSize: 15 } }],
    { x: 0.9, y: 4.8, w: 5.4, h: 1.85, objectName: "benefit text" });
  card(s, 6.75, 4.6, 5.95, 2.15, "caveat card");
  text(s, [{ text: "What it cannot claim", options: { bold: true, color: C.accent2, fontSize: 17, breakLine: true } },
    { text: "The model prevents nothing by itself: prevention comes from earlier expert review and follow-up. Clinical benefit needs prospective validation; it must never delay or replace an examination.", options: { fontSize: 15 } }],
    { x: 7.05, y: 4.8, w: 5.4, h: 1.85, objectName: "caveat text" });
  s.addNotes("If asked how this could help prevent cancer: it does not prevent anything on its own. The value is speed to expert review. In a screening programme, photos are collected by health workers; BiomedCLIP ranks them; the specialist reviews the most suspicious first; OPMDs are followed up and patients counselled on tobacco and areca nut. Our retrospective data suggest the top 20% of the queue holds 19 of 20 cancers. Real-world benefit would need a prospective study.");

  // =============================================================== 12 Workflow
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Discussion" });
  s.addText("A day-0 workflow for expert-in-the-loop annotation", { placeholder: "title" });
  s.addShape(pres.shapes.LINE, { x: 1.2, y: 2.35, w: 8.2, h: 0, line: { color: C.accent3, width: 2 }, objectName: "timeline line" });
  const wf = [
    ["Day 0 · no labels", "BiomedCLIP + descriptive prompts", `Order the queue by suspicion score, not by predicted label. ${pct(sus.sus20)} of OPMD/cancer in the first 20%.`, C.accent1],
    ["~10 labels per class", "Few-shot linear probe", `Trains in seconds on cached features; balanced accuracy ${f2(E.biomedclip_linear_probe_10shot.fs.mean)}.`, C.text2],
    ["Full labels", "Supervised linear probe", `Balanced accuracy ${f2(E.biomedclip_linear_probe.bacc)}; confidence becomes a useful error signal (AUROC ${f2(E.biomedclip_linear_probe.err_auroc)}).`, C.text2],
  ];
  wf.forEach(([when, what, why, col], i) => {
    const x = 0.6 + i * 4.1;
    s.addShape(pres.shapes.OVAL, { x: x + 0.45, y: 2.1, w: 0.5, h: 0.5, fill: { color: col }, line: { color: C.background1, width: 3 }, objectName: `wf ${i} dot` });
    text(s, when, { x, y: 1.45, w: 3.8, h: 0.45, fontSize: 16, bold: true, color: col, objectName: `wf ${i} when` });
    card(s, x, 2.95, 3.85, 2.45, `wf ${i} card`);
    text(s, what, { x: x + 0.3, y: 3.1, w: 3.3, h: 0.8, valign: "middle", fontSize: 18, bold: true, color: C.text2, objectName: `wf ${i} what` });
    text(s, why, { x: x + 0.3, y: 4.0, w: 3.3, h: 1.3, fontSize: 15, objectName: `wf ${i} why` });
  });
  iconCircle(s, I.person, 0.6, 5.75, 0.7, C.accent2, "demo");
  text(s, "Live demo: the Streamlit app scores an uploaded photo with either model and prompt strategy, and shows the full evaluation (streamlit run app/streamlit_app.py).", { x: 1.5, y: 5.72, w: 11.2, h: 0.75, fontSize: 15, valign: "middle", objectName: "demo text" });
  s.addNotes("What this means for an annotation tool. On day 0, use BiomedCLIP with descriptive prompts to order the review queue by suspicion, so high-risk images get labelled first. Once about 10 labels per class exist, switch to a few-shot probe. With full labels, the linear probe gives the best labels and a useful confidence signal. Then switch to the live demo if time allows.");

  // =============================================================== 13 Limitations
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Discussion" });
  s.addText("Limitations", { placeholder: "title" });
  const lim = [
    [I.hosp, "Tiny cancer class", "20 images from 10 patients: cancer figures such as 19/20 rest on very few patients."],
    [I.id, "Inferred patient IDs", "321 filename-derived groups versus 331 reported subjects; not yet reconciled."],
    [I.lock, "No external test", "No institution-held-out cohort, so generalisation to other clinics is untested."],
    [I.prompt, "Prompts not clinically validated", "No independent clinician review; the best configuration was chosen on the same data."],
    [I.loc, "No quantitative localisation", "Grounding DINO + SAM is implemented but not evaluated: no ground-truth masks were used."],
    [I.flag, "Research prototype", "Scores are relative similarities, not diagnoses or calibrated probabilities."],
  ];
  lim.forEach(([ic, h, b], i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 1.5 + Math.floor(i / 2) * 1.75;
    iconCircle(s, ic, x, y, 0.75, C.accent3, `lim ${i}`);
    text(s, h, { x: x + 1.0, y: y - 0.02, w: 4.9, h: 0.42, fontSize: 17, bold: true, color: C.text2, objectName: `lim ${i} head` });
    text(s, b, { x: x + 1.0, y: y + 0.42, w: 4.9, h: 1.0, fontSize: 15, objectName: `lim ${i} body` });
  });
  s.addNotes("Main limitations: very few cancer images, filename-inferred patient IDs, no external cohort, prompts without independent clinical validation, localisation not evaluated, and the outputs are not clinical probabilities.");

  // =============================================================== 14 Conclusion
  pres.addSection({ title: "Close" });
  s = pres.addSlide({ masterName: "DARK_STATEMENT", sectionTitle: "Close" });
  s.addText("Conclusion", { placeholder: "title" });
  const concl = [
    ["Zero-shot labels are not reliable annotations", `Best balanced accuracy ${f2(E[bestBio].bacc)} (chance 0.25), about one labelled image per class. CLIP stays near chance.`],
    ["Zero-shot ranking is useful from day one", `BiomedCLIP puts ${pct(sus.sus20)} of OPMD/cancer and ${Math.round(sus.can20 * cancers)}/${cancers} cancers in the first 20% of the queue, with no labels.`],
    ["Domain pretraining and prompt checking matter", "Biomedical pretraining beats general CLIP; a poor prompt can invert the queue."],
  ];
  concl.forEach(([h, b], i) => {
    const y = 1.95 + i * 1.6;
    text(s, `${i + 1}`, { x: 0.8, y, w: 0.9, h: 1.0, fontSize: 48, bold: true, color: C.accent1, fontFace: THEME.headFontFace, objectName: `concl ${i} num` });
    text(s, h, { x: 1.8, y: y + 0.05, w: 10.6, h: 0.5, fontSize: 22, bold: true, color: C.background1, objectName: `concl ${i} head` });
    text(s, b, { x: 1.8, y: y + 0.6, w: 10.6, h: 0.8, fontSize: 16, color: C.background2, objectName: `concl ${i} body` });
  });
  s.addNotes("Three takeaways. Zero-shot labels are not good enough to annotate unattended. But the zero-shot ranking is useful from day one for ordering expert review. Domain pretraining matters, and prompts must be checked.");

  // =============================================================== 15 Thank you
  s = pres.addSlide({ masterName: "DARK_STATEMENT", sectionTitle: "Close" });
  text(s, "Thank you", { x: 0.8, y: 2.2, w: 8, h: 1.3, fontSize: 60, bold: true, color: C.background1, fontFace: THEME.headFontFace, objectName: "thanks" });
  text(s, "Questions welcome", { x: 0.8, y: 3.5, w: 8, h: 0.6, fontSize: 26, color: C.accent1, objectName: "questions" });
  text(s, "Reproduce:  python main.py --mode all   ·   Demo:  streamlit run app/streamlit_app.py", { x: 0.8, y: 5.6, w: 11.5, h: 0.4, fontSize: 14, color: C.background2, fontFace: "Courier New", objectName: "reproduce" });
  text(s, "Dataset: Madan Kumar et al., Scientific Data (2026), doi:10.1038/s41597-026-06954-5", { x: 0.8, y: 6.1, w: 11.5, h: 0.4, fontSize: 13, color: C.background2, objectName: "citation" });
  s.addImage({ data: I.q, x: 9.8, y: 1.9, w: 2.4, h: 2.4, transparency: 30, objectName: "questions icon" });
  s.addNotes("Thank the panel and open for questions. Backup slides follow: how zero-shot works, CLIP versus BiomedCLIP, prompt strategies, datasets and demo images, and prepared answers to likely questions.");

  // =============================================================== A1 How zero-shot works
  pres.addSection({ title: "Appendix" });
  s = pres.addSlide({ masterName: "APPENDIX", sectionTitle: "Appendix" });
  s.addText("How zero-shot classification works", { placeholder: "title" });
  const box = (t, x, y, w, h, fill, name, color = C.background1) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { type: "none" }, objectName: name });
    text(s, t, { x: x + 0.1, y, w: w - 0.2, h, fontSize: 14, bold: true, color, align: "center", valign: "middle", objectName: name + " text" });
  };
  const arrow = (x, y, name) => s.addShape(pres.shapes.RIGHT_ARROW, { x, y, w: 0.35, h: 0.32, fill: { color: C.accent3 }, line: { type: "none" }, objectName: name });
  box("Uploaded oral photo", 0.6, 1.55, 2.0, 0.85, C.accent3, "a1 photo");
  arrow(2.7, 1.82, "a1 arrow 1");
  box("Image encoder", 3.15, 1.55, 1.9, 0.85, C.text2, "a1 img enc");
  arrow(5.15, 1.82, "a1 arrow 2");
  box("Image vector", 5.6, 1.55, 1.7, 0.85, C.background2, "a1 img vec", C.text2);
  box("4 class descriptions (the prompts)", 0.6, 2.85, 2.0, 0.85, C.accent2, "a1 prompts");
  arrow(2.7, 3.12, "a1 arrow 3");
  box("Text encoder", 3.15, 2.85, 1.9, 0.85, C.text2, "a1 txt enc");
  arrow(5.15, 3.12, "a1 arrow 4");
  box("4 text vectors", 5.6, 2.85, 1.7, 0.85, C.background2, "a1 txt vec", C.text2);
  s.addShape(pres.shapes.RIGHT_BRACE, { x: 7.4, y: 1.55, w: 0.3, h: 2.15, line: { color: C.accent3, width: 2 }, objectName: "a1 brace" });
  box("Cosine similarity → softmax → 4 scores (sum to 100%)", 7.85, 2.2, 2.3, 0.85, C.accent1, "a1 sim");
  s.addChart(pres.charts.BAR, [{ name: "Score", labels: ["Healthy", "Variation", "OPMD", "Cancer"], values: [0.12, 0.08, 0.55, 0.25] }], Object.assign({
    x: 10.3, y: 1.4, w: 2.6, h: 2.5, chartColors: [H.accent3, H.accent3, H.accent2, H.accent3], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0%", showLegend: false, valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 0.7, barGapWidthPct: 35,
    showTitle: true, title: "Illustrative output", titleColor: H.dk2, titleFontSize: 11, objectName: "a1 example chart",
  }, chartText, { catAxisLabelFontSize: 10, dataLabelFontSize: 10 }));
  text(s, "Both encoders were pre-trained together on image–caption pairs, so a picture and a caption that describes it land close together. Classifying means asking: which written description is this photo closest to? No oral photo was ever labelled, which is why it is called zero-shot.", { x: 0.6, y: 4.15, w: 12.1, h: 0.9, fontSize: 15, objectName: "a1 explain" });
  const defs = [["Prediction", "The class with the highest score"], ["Confidence", "The top score. Low = unsure, so review first"], ["Margin", "Gap between the top two scores. Small = torn between two classes"], ["Entropy", "How spread out all four scores are. High = very uncertain"]];
  defs.forEach(([h, b], i) => {
    const x = 0.6 + i * 3.06;
    card(s, x, 5.2, 2.9, 1.5, `a1 def ${i}`);
    text(s, h, { x: x + 0.2, y: 5.3, w: 2.5, h: 0.4, fontSize: 15, bold: true, color: C.text2, objectName: `a1 def ${i} head` });
    text(s, b, { x: x + 0.2, y: 5.72, w: 2.5, h: 0.9, fontSize: 14, objectName: `a1 def ${i} body` });
  });
  s.addNotes("Backup slide: how zero-shot works. The photo goes through the image encoder; each of the four class descriptions goes through the text encoder. We compute cosine similarity between the image vector and each text vector, and softmax turns them into four scores that sum to 100 percent. The highest is the prediction. These are relative similarities, not probabilities of disease: 'cancer 55%' does not mean a 55% chance of cancer. The scores in the small chart are illustrative only.");

  // =============================================================== A2 CLIP vs BiomedCLIP
  s = pres.addSlide({ masterName: "APPENDIX", sectionTitle: "Appendix" });
  s.addText("CLIP vs BiomedCLIP", { placeholder: "title" });
  const rows = [
    ["", "CLIP (OpenAI, 2021)", "BiomedCLIP (Microsoft, 2023)"],
    ["Trained on", "~400 million general internet image–caption pairs (pets, cars, food…)", "~15 million figure–caption pairs from biomedical papers (PubMed Central)"],
    ["Text encoder", "General-purpose transformer", "PubMedBERT: knows terms like leukoplakia, erythroplakia"],
    ["Image encoder", "ViT-B/32: 32×32-pixel patches (coarser)", "ViT-B/16: 16×16-pixel patches (finer detail)"],
    ["Zero-shot balanced accuracy", `${f2(Math.min(...zsNames.slice(0, 3).map((n) => E[n].bacc)))}–${f2(E[bestClip].bacc)} (≈ chance 0.25)`, `${f2(Math.min(...zsNames.slice(3).map((n) => E[n].bacc)))}–${f2(E[bestBio].bacc)}`],
    ["Suspicion ranking AUROC", `${f2(Math.min(...zsNames.slice(0, 3).map((n) => E[n].sus_auroc)))}–${f2(Math.max(...zsNames.slice(0, 3).map((n) => E[n].sus_auroc)))}`, `${f2(Math.min(...zsNames.slice(3).map((n) => E[n].sus_auroc)))}–${f2(Math.max(...zsNames.slice(3).map((n) => E[n].sus_auroc)))}`],
    ["Uploading a photo in the app", "Scores often close together, or nearly everything called one class (descriptive prompts: 96% of images → Healthy)", "Classes separate more sensibly; OPMD/cancer photos usually get higher suspicious-class scores"],
  ];
  s.addTable(rows.map((r, ri) => r.map((c, ci) => ({
    text: c,
    options: {
      bold: ri === 0 || ci === 0, fontSize: ri === 0 ? 16 : 14,
      color: ri === 0 ? C.background1 : (ci === 0 ? C.text2 : C.text1),
      fill: { color: ri === 0 ? (ci === 2 ? C.accent1 : ci === 1 ? C.accent3 : C.background1) : (ri % 2 ? C.background2 : C.background1) },
      valign: "middle", margin: [4, 8, 4, 8],
    },
  }))), { x: 0.6, y: 1.45, w: 12.1, colW: [2.7, 4.7, 4.7], rowH: [0.5, 0.7, 0.6, 0.6, 0.55, 0.55, 0.9], border: { type: "none" }, objectName: "clip vs biomedclip table" });
  card(s, 0.6, 6.05, 12.1, 0.75, "a2 takeaway card", C.text2);
  text(s, "Same architecture idea, different training data: domain-specific pretraining is what makes BiomedCLIP useful here.", { x: 0.9, y: 6.05, w: 11.5, h: 0.75, fontSize: 16, bold: true, color: C.background1, valign: "middle", objectName: "a2 takeaway" });
  s.addNotes("Backup slide: CLIP versus BiomedCLIP. They work the same way, but CLIP learned from general internet photos while BiomedCLIP learned from biomedical paper figures with a medical text encoder, and looks at finer image patches. In the app, CLIP usually gives flat scores or calls everything one class; BiomedCLIP separates the classes more sensibly. One-sentence answer: domain-specific pretraining matters.");

  // =============================================================== A3 Prompt strategies
  s = pres.addSlide({ masterName: "APPENDIX", sectionTitle: "Appendix" });
  s.addText("Prompt strategies, explained", { placeholder: "title" });
  text(s, "The prompt is the written description of each class. Changing its wording changes the text vector, so the same photo can receive different scores.", { x: 0.6, y: 1.35, w: 12.1, h: 0.6, fontSize: 15, objectName: "a3 intro" });
  const ps = [
    ["Class names", C.accent3, "Idea: rely only on the model knowing the medical term.", "Healthy → “healthy oral mucosa”", `A solid baseline: suspicion AUROC ${f2(E.biomedclip_class_names.sus_auroc)} with BiomedCLIP`],
    ["Clinical descriptive ensemble", C.accent1, "Idea: describe what is visible (white patch, ulcer, irregular border); 3 phrases per class, vectors averaged so one awkward phrase does not dominate.", "Cancer → “an ulcerated lesion with irregular margins”", `Best triage: suspicion AUROC ${f2(E.biomedclip_descriptive_ensemble.sus_auroc)} with BiomedCLIP`],
    ["LLM-drafted, reviewed", C.accent2, "Idea: let a large language model write detailed clinical descriptions, then edit them. Not yet validated by a clinician.", "OPMD → “a persistent white patch on the lateral tongue …”", `Best BiomedCLIP accuracy (${f2(E.biomedclip_llm_reviewed.bacc)}), but with CLIP it inverted triage (${f2(E.clip_llm_reviewed.sus_auroc)})`],
  ];
  ps.forEach(([h, col, idea, ex, res], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 2.1, 3.85, 3.85, `a3 card ${i}`);
    iconCircle(s, I.prompt, x + 0.3, 2.3, 0.65, col, `a3 ${i}`);
    text(s, h, { x: x + 1.1, y: 2.3, w: 2.6, h: 0.65, fontSize: 17, bold: true, color: C.text2, valign: "middle", objectName: `a3 ${i} head` });
    text(s, idea, { x: x + 0.3, y: 3.1, w: 3.3, h: 1.35, fontSize: 14, objectName: `a3 ${i} idea` });
    text(s, ex, { x: x + 0.3, y: 4.5, w: 3.3, h: 0.65, fontSize: 14, italic: true, color: C.accent6, objectName: `a3 ${i} example` });
    text(s, res, { x: x + 0.3, y: 5.2, w: 3.3, h: 0.7, fontSize: 14, bold: true, color: col === C.accent3 ? C.text2 : col, objectName: `a3 ${i} result` });
  });
  iconCircle(s, I.check, 0.6, 6.15, 0.65, C.accent1, "a3 tip");
  text(s, "For a demo: BiomedCLIP + clinical descriptive ensemble is the strongest zero-shot triage set-up. Switching to CLIP on the same photo shows why domain pretraining matters.", { x: 1.45, y: 6.1, w: 11.25, h: 0.75, fontSize: 15, valign: "middle", objectName: "a3 tip text" });
  s.addNotes("Backup slide: the three prompt strategies. Class names rely on the model knowing the term. The descriptive ensemble describes visible appearance and averages three phrases per class. LLM-drafted prompts are detailed but not clinically validated. For BiomedCLIP, accuracy differences between strategies are within confidence intervals; for triage the descriptive ensemble was best, and the LLM-drafted set with CLIP inverted the ranking.");

  // =============================================================== A4 Datasets and images
  s = pres.addSlide({ masterName: "APPENDIX", sectionTitle: "Appendix" });
  s.addText("Which dataset, and which images to upload?", { placeholder: "title" });
  const dsRows = [
    ["Dataset", "Classes", "Used for"],
    ["SMART-OM (India, 2,469 images)", "Healthy · Variation · OPMD · Cancer", "All results; 4 classes match the brief"],
    ["Bangladesh multi-institution", "Cancer / Non-cancer only", "External demo example (not in the 4-class results)"],
    ["Sri Lankan (Peradeniya)", "Healthy · Benign · OPMD · Cancer + masks", "Not used: restricted access; future localisation"],
  ];
  s.addTable(dsRows.map((r, ri) => r.map((c, ci) => ({ text: c, options: {
    bold: ri === 0 || ci === 0, fontSize: 13, color: ri === 0 ? C.background1 : C.text1,
    fill: { color: ri === 0 ? C.text2 : (ri % 2 ? C.background2 : C.background1) }, valign: "middle", margin: [3, 6, 3, 6] } }))),
    { x: 0.6, y: 1.4, w: 7.4, colW: [2.6, 2.4, 2.4], rowH: [0.4, 0.6, 0.6, 0.6], border: { type: "none" }, objectName: "dataset table" });
  text(s, "Good demo images", { x: 8.4, y: 1.4, w: 4.3, h: 0.4, fontSize: 17, bold: true, color: C.text2, objectName: "good head" });
  text(s, [
    { text: "Sharp, well lit, close-up intraoral photo", options: { bullet: true, breakLine: true } },
    { text: "Lesion or region fills most of the frame", options: { bullet: true, breakLine: true } },
    { text: "Avoid blurry, dark or distant shots: both models then default to “Healthy”", options: { bullet: true } },
  ], { x: 8.4, y: 1.85, w: 4.3, h: 1.6, fontSize: 14, paraSpaceAfter: 4, objectName: "good list" });
  [["healthy", "Healthy"], ["variation", "Variation"], ["opmd", "OPMD"], ["cancer", "Cancer"]].forEach(([k, l], i) => {
    const x = 0.6 + i * 3.06;
    s.addImage({ data: TH[k], x, y: 4.05, w: 2.85, h: 2.14, objectName: `thumb ${k}` });
    text(s, `${l} · BiomedCLIP correct`, { x, y: 6.25, w: 2.85, h: 0.3, fontSize: 12, bold: true, color: C.text2, objectName: `thumb ${k} label` });
  });
  text(s, "Demo set (3 per class + the Bangladesh example): outputs/demo_images. Chosen because the model gets them right, so say so when demoing.", { x: 0.6, y: 6.58, w: 12.1, h: 0.35, fontSize: 12, color: C.accent6, objectName: "demo folder" });
  s.addNotes("If asked which data and images: all reported results use SMART-OM, whose four classes match the brief. The Bangladesh dataset is binary, cancer versus non-cancer, so I only use it for an external demo example. The Sri Lankan dataset has masks for localisation but is restricted access. For demos use sharp, close-up photos; blurry or distant photos get called Healthy by both models. Demo images were selected because the model is right on them, which I state openly.");

  // =============================================================== A5 Likely questions
  s = pres.addSlide({ masterName: "APPENDIX", sectionTitle: "Appendix" });
  s.addText("Questions the panel may ask", { placeholder: "title" });
  const qa = [
    ["Why balanced accuracy, not accuracy?", "87% of images are Healthy: always answering “Healthy” scores 87% accuracy but only 0.25 balanced accuracy."],
    ["Why cross-validation, not one test split?", "The 15% test split held only 3 cancers. Patient-grouped folds use all 20 with no patient leakage."],
    ["Isn't picking the best prompt on the same data optimistic?", "Yes, and it is stated as a limitation. BiomedCLIP strategies' intervals overlap; a separate selection set is next."],
    ["If the probe is better, why zero-shot?", "On day 0 there are no labels to train a probe. Zero-shot orders the first labelling; then switch to few-shot."],
    ["Are the scores probabilities?", "No: a softmax of image–text similarities, not calibrated. 55% “cancer” is not a 55% risk."],
    ["What next?", "Clinician-reviewed prompts, an external cohort, localisation with masks, and an active-learning loop."],
  ];
  qa.forEach(([q, a], i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 1.4 + Math.floor(i / 2) * 1.8;
    card(s, x, y, 5.95, 1.6, `qa card ${i}`);
    iconCircle(s, I.help, x + 0.25, y + 0.25, 0.5, C.accent1, `qa ${i}`);
    text(s, q, { x: x + 0.95, y: y + 0.2, w: 4.8, h: 0.55, fontSize: 15, bold: true, color: C.text2, valign: "middle", objectName: `qa ${i} q` });
    text(s, a, { x: x + 0.95, y: y + 0.78, w: 4.8, h: 0.75, fontSize: 13, objectName: `qa ${i} a` });
  });
  s.addNotes("Prepared answers to likely questions. Keep each answer to one or two sentences, then offer to show the relevant slide.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
