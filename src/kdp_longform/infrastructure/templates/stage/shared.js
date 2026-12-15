// Shared helpers for the GSAP scenes: the cold open, the character scenes and the clue scenes.
// `make(timeline)` binds the helpers to one paused GSAP timeline, so a page creates its timeline
// first and its helpers second. Nothing here is random and nothing reads the clock: every value
// comes from Python (ADR 0023), so the same case renders the same frames.
window.GSAPSceneUtils = {
  make(tl) {
    const at = (target, vars, time) => tl.set(target, vars, time);
    const tween = (target, from, to, time) =>
      tl.fromTo(target, from, Object.assign({ immediateRender: false }, to), time);
    const box = ([x, y, w, h]) => ({
      left: x + "px",
      top: y + "px",
      width: w + "px",
      height: h + "px",
    });
    // A line types in one character at a time. `line` is {text, chars} from Python.
    function typed(boxElement, line) {
      Array.from(line.text).forEach((char, index) => {
        const span = document.createElement("span");
        span.textContent = char;
        boxElement.appendChild(span);
        at(span, { opacity: 1 }, line.chars[index]);
      });
    }
    // One white flash over `#flash`: up fast, then away. `peak` is the strongest opacity.
    function flashEffect(startTime, duration = 0.12, fadeDuration = 0.3, peak = 0.9) {
      tween("#flash", { opacity: 0 }, { opacity: peak, duration, ease: "power2.in" }, startTime - duration);
      tween("#flash", { opacity: peak }, { opacity: 0, duration: fadeDuration, ease: "power2.out" }, startTime);
    }
    // A slow push on the camera layer.
    function cameraPush(startTime, endTime, zoomFrom = 1.0, zoomTo = 1.08, ease = "power1.inOut", target = "#camera") {
      tween(target, { scale: zoomFrom }, { scale: zoomTo, duration: endTime - startTime, ease }, startTime);
    }
    // A soft pool of light that fades in, holds, and fades out. Ids count up, never from a clock.
    // With `atOpacity` the pool simply stands at that opacity: a one-frame still page evaluates
    // the pool at its moment instead of playing the fades.
    let lightCount = 0;
    function lightPool(x, y, radius, startTime, endTime, intensity = 0.45, atOpacity) {
      const lightEl = document.createElement("div");
      lightEl.id = "light-" + lightCount++;
      lightEl.style.cssText =
        "position: absolute; left: " + (x - radius) + "px; top: " + (y - radius) + "px;" +
        " width: " + radius * 2 + "px; height: " + radius * 2 + "px; border-radius: 50%;" +
        " background: radial-gradient(circle at center, rgba(255,255,255," + intensity + ") 0%," +
        " rgba(255,255,255,0) 70%); pointer-events: none; z-index: 15; opacity: 0;";
      document.getElementById("root").appendChild(lightEl);
      if (atOpacity !== undefined) {
        lightEl.style.opacity = atOpacity;
        return;
      }
      at(lightEl, { opacity: 0 }, startTime);
      tween(lightEl, { opacity: 0 }, { opacity: 1, duration: 0.2, ease: "power2.out" }, startTime);
      tween(lightEl, { opacity: 1 }, { opacity: 0, duration: 0.5, ease: "power2.in" }, endTime - 0.5);
      at(lightEl, { display: "none" }, endTime);
    }
    return { at, tween, box, typed, flashEffect, cameraPush, lightPool };
  },
};
