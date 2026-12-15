// One clue scene (ADR 0024). GSAP pushes the backdrop and brings the panel's text and cards in.
// Everything that acts per frame — the detective's states, the suspect portraits, the dog and
// the draining bar — comes from Python (`clue-data.js`) and is shown on `hf-seek`. Every picture
// is stacked in the page from the start, so a state change is a toggle, never a load.
(function () {
  const C = window.CLUE_DATA;
  const tl = gsap.timeline({ paused: true });
  const utils = window.GSAPSceneUtils.make(tl);
  const box = utils.box;
  const byId = (id) => document.getElementById(id);
  const stacked = (holder) => Array.from(holder.querySelectorAll("img"));

  const cameraEl = byId("camera");
  if (C.camera.staticScale) {
    cameraEl.style.transform = "scale(" + C.camera.staticScale + ")";
  } else if (C.camera.push) {
    utils.cameraPush(C.camera.start, C.camera.end, C.camera.zoomFrom, C.camera.zoomTo, C.camera.ease);
  }

  const panel = byId("panel");
  Object.assign(panel.style, box(C.panel.box), { background: C.panel.background });

  function placeText(id, item) {
    const el = byId(id);
    Object.assign(el.style, box(item.box), {
      fontSize: item.size + "px",
      lineHeight: item.lineHeight,
      color: item.color,
    });
    el.textContent = item.text;
    return el;
  }
  const title = placeText("title", C.title);
  const subtitle = placeText("subtitle", C.subtitle);
  const lead = placeText("lead", C.lead);
  const note = placeText("note", C.note);

  const badge = byId("badge");
  Object.assign(badge.style, box(C.badge.box), {
    background: C.badge.background,
    border: "2px solid " + C.badge.edge,
  });
  const badgeText = byId("badge-text");
  Object.assign(badgeText.style, box(C.badge.textBox), {
    fontSize: C.badge.size + "px",
    lineHeight: C.badge.lineHeight,
    color: C.badge.color,
  });
  badgeText.textContent = C.badge.text;
  const badgeCover = byId("badge-cover");
  if (C.badge.cover) {
    badgeCover.style.display = "block";
    Object.assign(badgeCover.style, box(C.badge.cover.box), { opacity: C.badge.cover.opacity });
    // The bob is set per frame in `drawAt`, from the same wave the Pillow badge uses.
  }

  const barBack = byId("bar-back");
  Object.assign(barBack.style, box(C.bar.box), { background: C.bar.back });
  const barFill = byId("bar-fill");
  Object.assign(barFill.style, {
    left: C.bar.box[0] + "px",
    top: C.bar.box[1] + "px",
    height: C.bar.box[3] + "px",
    background: C.bar.fill,
  });

  if (C.enter) {
    const rises = [title, subtitle, lead, note];
    rises.forEach((el, index) => {
      utils.tween(el, { opacity: 0, y: 18 },
        { opacity: 1, y: 0, duration: 0.4, ease: "power2.out" }, 0.1 + index * 0.15);
    });
    utils.tween(panel, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out" }, 0);
    document.querySelectorAll(".subject").forEach((el, index) => {
      utils.tween(el, { opacity: 0, y: 26 },
        { opacity: 1, y: 0, duration: 0.45, ease: "back.out(1.7)" }, 0.25 + index * 0.12);
    });
  }

  const detectiveImgs = stacked(byId("detective"));
  const dogImgs = stacked(byId("dog"));
  const subjectImgs = C.subjects.map((subject, subjectIndex) =>
    stacked(document.querySelector('[data-subject="' + subjectIndex + '"]')));
  function show(imgs, wanted) {
    imgs.forEach((img) => {
      img.style.display = img.dataset.state === wanted ? "block" : "none";
    });
  }
  function drawAt(time) {
    const index = Math.min(Math.max(Math.round(time * C.fps), 0), C.frames - 1);
    show(detectiveImgs, String(C.detective.frames[index]));
    C.subjects.forEach((subject, subjectIndex) => {
      if (subject.frames) {
        show(subjectImgs[subjectIndex], subject.frames[index]);
      }
    });
    if (C.dog.frames) {
      show(dogImgs, C.dog.frames[index]);
    }
    barFill.style.width = Math.max(0, C.bar.shares[index]) * C.bar.box[2] + "px";
    if (C.badge.cover) {
      badgeCover.style.transform = "translateY(" + C.badge.cover.wave[index] + "px)";
    }
  }
  window.addEventListener("hf-seek", (event) => drawAt(event.detail.time));
  drawAt(0);

  window.__timelines = window.__timelines || {};
  window.__timelines["root"] = tl;
})();
