// Light and dark switch. The site opens dark; the choice is remembered.
const root = document.documentElement;
const themeButton = document.querySelector(".theme");
const labelTheme = () => {
  const light = root.dataset.theme === "light";
  themeButton.setAttribute("aria-label", `Switch to ${light ? "dark" : "light"} mode`);
  document.querySelector('meta[name="theme-color"]').content = light ? "#F7F7F4" : "#0C0C0D";
};
labelTheme();
themeButton.addEventListener("click", () => {
  root.dataset.theme = root.dataset.theme === "light" ? "dark" : "light";
  try { localStorage.theme = root.dataset.theme; } catch { /* private browsing */ }
  labelTheme();
});

// Opening video. It stays a still picture for people who ask for less motion or less data.
const video = document.querySelector(".hero-video");
if (video) {
  const pause = document.querySelector(".pause");
  const label = () => { pause.textContent = video.paused ? "Play video" : "Pause video"; };
  video.addEventListener("play", label);
  video.addEventListener("pause", label);
  pause.addEventListener("click", () => { video.paused ? video.play() : video.pause(); });
  pause.hidden = false;
  label();
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches && !navigator.connection?.saveData) {
    video.play().catch(label);
  }
}

document.querySelector("button.print")?.addEventListener("click", () => print());

const motion = root.classList.contains("motion");

// Types an element's text, letter by letter. The rest of the text is there but hidden, so nothing moves.
const type = (element, speed) => {
  const caret = element.querySelector(".cursor");
  const parts = [];
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) parts.push({ node: walker.currentNode, text: walker.currentNode.data });
  element.setAttribute("aria-label", element.textContent);
  for (const part of parts) {
    part.rest = document.createElement("span");
    part.rest.className = "untyped";
    part.rest.textContent = part.text;
    part.node.data = "";
    part.node.after(part.rest);
  }
  element.classList.add("ready", "typing");
  let part = 0;
  let letter = 0;
  const next = () => {
    const { node, rest, text } = parts[part];
    letter += 1;
    node.data = text.slice(0, letter);
    rest.textContent = text.slice(letter);
    node.after(caret);
    const typed = text[letter - 1];
    if (letter === text.length) {
      rest.remove();
      part += 1;
      letter = 0;
    }
    if (part < parts.length) return setTimeout(next, typed === "," ? speed * 6 : speed);
    element.append(caret);
    element.classList.remove("typing");
    element.removeAttribute("aria-label");
  };
  setTimeout(next, 250);
};

if (motion) {
  const headline = document.querySelector(".hero h1");
  if (headline) type(headline, 28);

  // Photos uncover and text rises as it comes into view. Whatever is already on screen stays put.
  const seen = new IntersectionObserver((entries) => entries.forEach((entry) => {
    if (!entry.isIntersecting) return;
    seen.unobserve(entry.target);
    if (entry.target.matches(".mail")) type(entry.target, 70);
    else entry.target.classList.remove("wait");
  }), { rootMargin: "0px 0px -10% 0px" });
  const prepare = (selector, kind) => document.querySelectorAll(selector).forEach((element) => {
    if (element.getBoundingClientRect().top < innerHeight) return;
    const place = kind === "uncover" ? [...element.parentElement.children].indexOf(element) : 0;
    element.style.setProperty("--late", `${place * 0.09}s`);
    element.classList.add(kind, "wait");
    seen.observe(element);
  });
  prepare(".row figure", "uncover");
  prepare("section > h2, .clients li, .facts dl div, .more, .names li", "rise");
  const touch = document.querySelector(".mail");
  if (touch) seen.observe(touch);
}

// The menu steps aside while scrolling down and returns on the way up. The ring shows how far down the page is.
const header = document.querySelector(".top");
const toTop = document.querySelector(".to-top");
const staysPut = document.querySelector(".about");
let lastY = scrollY;
const onScroll = () => {
  const y = Math.max(scrollY, 0);
  if (motion && !staysPut && Math.abs(y - lastY) > 4) header.classList.toggle("away", y > 400 && y > lastY);
  if (y < 400) header.classList.remove("away");
  toTop.classList.toggle("on", y > innerHeight * 0.8);
  toTop.style.setProperty("--read", Math.min(y / Math.max(root.scrollHeight - innerHeight, 1), 1));
  lastY = y;
};
addEventListener("scroll", onScroll, { passive: true });
onScroll();
toTop.addEventListener("click", () => scrollTo({ top: 0 }));

// Custom cursor. Only for a real mouse; the normal pointer is hidden only while this one is showing.
let focusFrame = null;
if (motion && matchMedia("(hover: hover) and (pointer: fine)").matches) {
  focusFrame = document.createElement("div");
  focusFrame.className = "focus";
  focusFrame.setAttribute("aria-hidden", "true");
  focusFrame.innerHTML = '<i class="frame"><b></b><b></b><b></b><b></b></i><i class="point"></i>';
  document.body.append(focusFrame);
  const [frame, point] = focusFrame.children;
  const mouse = { x: 0, y: 0 };
  const trail = { x: 0, y: 0 };
  let last = 0; // time of the previous frame, 0 when at rest
  const follow = (now) => {
    // Based on time, so it glides the same on 60 Hz and 144 Hz screens.
    const share = 1 - Math.exp(-Math.min(now - last, 50) / 55);
    last = now;
    trail.x += (mouse.x - trail.x) * share;
    trail.y += (mouse.y - trail.y) * share;
    const resting = Math.hypot(mouse.x - trail.x, mouse.y - trail.y) < 0.1;
    if (resting) Object.assign(trail, mouse);
    frame.style.transform = `translate3d(${trail.x}px, ${trail.y}px, 0)`;
    if (resting) last = 0;
    else requestAnimationFrame(follow);
  };
  const showCursor = (on) => {
    focusFrame.classList.toggle("on", on);
    root.classList.toggle("own-cursor", on);
  };
  const lookAt = (target) => {
    focusFrame.dataset.over = target?.closest?.(".row a, .viewer img") ? "photo" : target?.closest?.("a, button, .choices label") ? "link" : "";
    focusFrame.dataset.on = target?.closest?.(".mark") ? "mark" : target?.closest?.(".row a, .hero, .viewer, .portrait") ? "dark" : "";
  };
  addEventListener("pointermove", (event) => {
    if (event.pointerType !== "mouse") return;
    mouse.x = event.clientX;
    mouse.y = event.clientY;
    if (!focusFrame.classList.contains("on")) Object.assign(trail, mouse);
    // Video controls and text fields keep the normal pointer.
    showCursor(!event.target.closest?.(".films video, .contact input:not([type='radio']), textarea"));
    point.style.transform = `translate3d(${mouse.x}px, ${mouse.y}px, 0)`;
    lookAt(event.target);
    if (!last) {
      last = performance.now();
      requestAnimationFrame(follow);
    }
  }, { passive: true });
  addEventListener("scroll", () => lookAt(document.elementFromPoint(mouse.x, mouse.y)), { passive: true });
  // A photo can uncover underneath a mouse that isn't moving.
  document.addEventListener("transitionend", (event) => {
    if (event.propertyName === "clip-path") lookAt(document.elementFromPoint(mouse.x, mouse.y));
  });
  addEventListener("pointerdown", () => focusFrame.classList.add("press"));
  addEventListener("pointerup", () => focusFrame.classList.remove("press"));
  addEventListener("pointercancel", () => focusFrame.classList.remove("press"));
  root.addEventListener("pointerleave", () => showCursor(false));
}

// Contact form. Sends in place, and never loses what someone wrote.
const form = document.querySelector(".contact");
form?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = form.querySelector(".send");
  const status = form.querySelector(".sent");
  const data = Object.fromEntries(new FormData(form));
  data.subject = `New enquiry from ${data.name}`;
  if (!data.access_key) {
    const text = ["name", "email", "Looking for", "When and where"].filter((key) => data[key]).map((key) => `${key[0].toUpperCase()}${key.slice(1)}: ${data[key]}`);
    location.href = `mailto:${form.dataset.email}?subject=${encodeURIComponent(data.subject)}&body=${encodeURIComponent(`${text.join("\n")}\n\n${data.message}`)}`;
    status.textContent = "Your email app should open with the message ready to send.";
    return;
  }
  button.disabled = true;
  button.textContent = "Sending";
  status.textContent = "";
  try {
    const response = await fetch(form.action, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(data),
      signal: AbortSignal.timeout(20000),
    });
    if (!response.ok || !(await response.json()).success) throw new Error("not sent");
    form.reset();
    status.textContent = "Thank you, your message is sent. I'll reply by email.";
  } catch {
    status.textContent = `That didn't send. Please try again, or email ${form.dataset.email}.`;
  }
  button.disabled = false;
  button.textContent = "Send message";
});

// Photo viewer. Without JavaScript the links simply open the large photo.
const viewer = document.querySelector(".viewer");
if (viewer) {
  const links = [...document.querySelectorAll("[data-view]")];
  const img = viewer.querySelector("img");
  let index = 0;
  const show = (i) => {
    index = (i + links.length) % links.length;
    const link = links[index];
    img.src = link.href;
    img.alt = link.querySelector("img").alt;
    if (motion) img.animate([{ opacity: 0, transform: "scale(.98)" }, { opacity: 1, transform: "none" }], { duration: 350, easing: "ease-out" });
    viewer.querySelector(".count").textContent = `${index + 1} / ${links.length}`;
    new Image().src = links[(index + 1) % links.length].href;
  };
  links.forEach((link, i) => link.addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    show(i);
    viewer.showModal();
    if (focusFrame) viewer.append(focusFrame); // an open dialog covers everything outside it
    root.style.overflow = "hidden";
  }));
  viewer.addEventListener("close", () => {
    root.style.overflow = "";
    if (focusFrame) document.body.append(focusFrame);
    img.removeAttribute("src");
    links[index].focus({ preventScroll: true });
    links[index].scrollIntoView({ block: "nearest" });
  });
  viewer.addEventListener("click", (event) => {
    const step = event.target.closest("[data-step]");
    if (step) show(index + Number(step.dataset.step));
    else if (event.target !== img) viewer.close();
  });
  viewer.addEventListener("keydown", (event) => {
    if (event.key === "ArrowRight") show(index + 1);
    if (event.key === "ArrowLeft") show(index - 1);
  });
  let startX = null;
  viewer.addEventListener("touchstart", (event) => { startX = event.touches.length === 1 ? event.touches[0].clientX : null; }, { passive: true });
  viewer.addEventListener("touchend", (event) => {
    if (startX === null) return;
    const moved = event.changedTouches[0].clientX - startX;
    if (Math.abs(moved) > 50) show(index + (moved < 0 ? 1 : -1));
    startX = null;
  });
}
