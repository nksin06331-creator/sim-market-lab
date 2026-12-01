/* Shared reading controls for report pages. Display only: never changes analysis values. */
(function () {
  "use strict";
  var links = Array.prototype.slice.call(document.querySelectorAll(".nav-index .nav-item[href^='#']"));
  var sections = links.map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); });
  var nav = document.querySelector(".nav-index");
  var current = null;

  function setActive(id) {
    if (id === current) return;
    current = id;
    links.forEach(function (a, i) {
      var on = sections[i] && sections[i].id === id;
      a.classList.toggle("is-active", on);
      if (on) {
        a.setAttribute("aria-current", "location");
        var box = a.parentElement;
        if (box && box.scrollWidth > box.clientWidth) {
          box.scrollTo({ left: a.offsetLeft - (box.clientWidth - a.offsetWidth) / 2, behavior: "smooth" });
        }
      } else {
        a.removeAttribute("aria-current");
      }
    });
  }

  var top = document.createElement("button");
  top.type = "button";
  top.className = "report-top";
  top.setAttribute("aria-label", "ページの先頭へ戻る");
  top.textContent = "↑";
  top.addEventListener("click", function () { window.scrollTo({ top: 0, behavior: "smooth" }); });
  document.body.appendChild(top);

  function update() {
    var y = window.scrollY || document.documentElement.scrollTop;
    top.classList.toggle("is-visible", y > window.innerHeight);
    if (!links.length) return;
    var line = (nav ? nav.getBoundingClientRect().bottom : 0) + 24;
    var id = null;
    sections.forEach(function (s) { if (s && s.getBoundingClientRect().top <= line) id = s.id; });
    setActive(id);
  }
  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update);
  update();

})();
