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
    viewer.querySelector("figcaption").textContent = link.nextElementSibling.textContent;
    viewer.querySelector(".count").textContent = `${index + 1} / ${links.length}`;
    new Image().src = links[(index + 1) % links.length].href;
  };
  links.forEach((link, i) => link.addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    show(i);
    viewer.showModal();
    root.style.overflow = "hidden";
  }));
  viewer.addEventListener("close", () => {
    root.style.overflow = "";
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
