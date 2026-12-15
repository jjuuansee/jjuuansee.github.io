// Tema, barra, apariciones, email y la tabla de contenidos de los casos de estudio.
(() => {
  const root = document.documentElement;

  // Tema claro/oscuro (el valor inicial lo pone el script en <head> para no parpadear)
  const themeButtons = document.querySelectorAll("[data-theme-toggle]");
  const labelThemes = () => themeButtons.forEach((btn) => {
    const label = root.dataset.theme === "dark" ? btn.dataset.toLight : btn.dataset.toDark;
    if (label) { btn.setAttribute("aria-label", label); btn.title = label; }
  });
  labelThemes();
  themeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const next = root.dataset.theme === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      try { localStorage.setItem("theme", next); } catch (_) { /* modo privado */ }
      labelThemes();
    });
  });

  // Idioma: el menú se cierra al hacer clic afuera o con Escape, y la elección se recuerda
  const langMenu = document.querySelector("details.lang");
  if (langMenu) {
    document.addEventListener("click", (e) => { if (langMenu.open && !langMenu.contains(e.target)) langMenu.open = false; });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && langMenu.open) { langMenu.open = false; langMenu.querySelector("summary").focus(); }
    });
    langMenu.querySelectorAll("a[data-lang]").forEach((a) => {
      a.addEventListener("click", () => {
        try { localStorage.setItem("lang", a.dataset.lang); } catch (_) { /* modo privado */ }
        a.href = a.getAttribute("href").split("#")[0] + location.hash;
      });
    });
  }

  // Borde de la barra al hacer scroll
  const nav = document.querySelector(".nav");
  const onScroll = () => nav && nav.classList.toggle("scrolled", window.scrollY > 8);
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });

  // Email armado en el navegador (no queda en texto plano para los bots)
  const user = "parolicosta.juansebastian", host = "gmail.com";
  document.querySelectorAll("[data-email]").forEach((a) => {
    a.href = `mailto:${user}@${host}`;
    if (a.dataset.email === "show") a.textContent = `${user}@${host}`;
  });

  // Aparición suave de bloques
  const items = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
    }, { rootMargin: "0px 0px -8% 0px" });
    items.forEach((el) => io.observe(el));
  } else {
    items.forEach((el) => el.classList.add("in"));
  }

  // Tabla de contenidos: marca la sección visible
  const links = [...document.querySelectorAll(".toc a")];
  if (links.length && "IntersectionObserver" in window) {
    const byId = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
    const spy = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (!e.isIntersecting) return;
        links.forEach((a) => a.classList.remove("active"));
        const a = byId.get(e.target.id);
        if (a) a.classList.add("active");
      });
    }, { rootMargin: "-20% 0px -70% 0px" });
    byId.forEach((_, id) => { const s = document.getElementById(id); if (s) spy.observe(s); });
  }

  const year = document.getElementById("year");
  if (year) year.textContent = new Date().getFullYear();
})();
