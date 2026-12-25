/* The recorded walk through only: the name box on the decision page and the receipt that shows the name. */
(function () {
  var KEY = "wentlive-walk-approver";
  var approve = document.querySelector('[data-walk="approve"]');
  if (approve) {
    var box = document.getElementById("approver");
    var need = document.querySelector('[data-testid="name-needed"]');   // the app's own message for an empty name, saved with the page
    approve.addEventListener("click", function (event) {
      var name = (box.value || "").trim();
      if (!name) {
        event.preventDefault();
        if (need) { need.hidden = false; need.scrollIntoView({ block: "nearest" }); }
        box.focus();
        return;
      }
      try { sessionStorage.setItem(KEY, name); } catch (e) { /* the page still goes on, with the name it was saved with */ }
    });
  }
  var shown = document.querySelector('[data-testid="approved-by"]');
  if (shown) {
    try {
      var name = sessionStorage.getItem(KEY);
      if (name) { shown.textContent = name; }
    } catch (e) { /* keep the name the page was saved with */ }
  }
})();
