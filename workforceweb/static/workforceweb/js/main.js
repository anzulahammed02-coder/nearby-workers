(function () {
  // Hero slider on the home page
  var slider = document.getElementById("slider");
  if (slider) {
    var slides = slider.querySelectorAll(".slide");
    var dotsBox = slider.querySelector(".dots");
    var current = 0, timer;
    slides.forEach(function (_, i) {
      var b = document.createElement("button");
      b.setAttribute("aria-label", "Go to slide " + (i + 1));
      b.addEventListener("click", function () { show(i); restart(); });
      dotsBox.appendChild(b);
    });
    var dots = dotsBox.querySelectorAll("button");
    function show(n) {
      current = (n + slides.length) % slides.length;
      slides.forEach(function (s, i) { s.classList.toggle("active", i === current); });
      dots.forEach(function (d, i) { d.classList.toggle("on", i === current); });
    }
    function restart() { clearInterval(timer); timer = setInterval(function () { show(current + 1); }, 5000); }
    slider.querySelector(".prev").addEventListener("click", function () { show(current - 1); restart(); });
    slider.querySelector(".next").addEventListener("click", function () { show(current + 1); restart(); });
    show(0); restart();
  }

  // Confirm destructive actions (forms carrying data-confirm)
  document.addEventListener("submit", function (e) {
    var msg = e.target.getAttribute("data-confirm");
    if (msg && !window.confirm(msg)) e.preventDefault();
  });

  // If registration failed, scroll the register pane into view
  var grid = document.querySelector(".auth-grid[data-active='register']");
  if (grid) { var r = document.getElementById("register"); if (r) r.scrollIntoView({block: "start"}); }
})();
