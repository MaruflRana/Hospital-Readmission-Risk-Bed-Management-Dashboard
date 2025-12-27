(function () {
  const root = document.documentElement;
  const btn = document.getElementById("themeToggle");

  function getTheme() {
    return root.getAttribute("data-bs-theme") || "light";
  }

  function setTheme(theme) {
    root.setAttribute("data-bs-theme", theme);
    try { localStorage.setItem("theme", theme); } catch (e) {}

    if (btn) {
      const icon = btn.querySelector("i");
      if (icon) icon.className = theme === "dark" ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
    }
  }

  if (btn) {
    setTheme(getTheme());
    btn.addEventListener("click", () => {
      setTheme(getTheme() === "dark" ? "light" : "dark");
    });
  }

  // Tiny scroll-in animation hook (optional use: data-animate="rise" / "fade")
  document.addEventListener("DOMContentLoaded", () => {
    const els = document.querySelectorAll("[data-animate]");
    if (!("IntersectionObserver" in window) || els.length === 0) return;

    els.forEach(el => el.classList.add("anim-ready"));

    const io = new IntersectionObserver((entries) => {
      entries.forEach(e => {
        if (e.isIntersecting) {
          e.target.classList.add("anim-in");
          io.unobserve(e.target);
        }
      });
    }, { threshold: 0.12 });

    els.forEach(el => io.observe(el));
  });
})();
