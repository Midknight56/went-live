// Show a working message and stop double clicks while a form is sent.
document.querySelectorAll("form.busy-form").forEach(function (form) {
  form.addEventListener("submit", function () {
    form.setAttribute("aria-busy", "true");
    var note = form.querySelector(".loading");
    if (note) { note.hidden = false; }
    setTimeout(function () {
      form.querySelectorAll("button").forEach(function (b) { b.disabled = true; });
    }, 0);
  });
});

// The UTC clock in the top bar shows the real time of this computer in UTC.
(function () {
  var clocks = document.querySelectorAll("[data-clock]");
  if (!clocks.length) { return; }
  function tick() {
    var text = "UTC " + new Date().toISOString().slice(11, 19);
    clocks.forEach(function (c) { c.textContent = text; });
  }
  tick();
  setInterval(tick, 1000);
})();
