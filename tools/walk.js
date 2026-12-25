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
  // Where the reader came from: every page notes its name. About, opened from the footer of any page, sends Back and the logo to that page
  // and its board (the board after, from the approval on). With no note, About keeps its own order: Back goes to step 6.
  var LAST = "wentlive-walk-last";
  var here = location.pathname.split("/").pop() || "index.html";
  var KNOWN = /^(index|card|decide|receipt|board-after|agent)\.html$|^card(-after)?-O\d+\.html$/;
  var AFTER = /^(receipt|board-after|agent)\.html$|^card-after-/;
  if (here !== "about.html") {
    try { sessionStorage.setItem(LAST, here); } catch (e) { /* About then keeps its own order */ }
  } else {
    var came = "";
    try { came = sessionStorage.getItem(LAST) || ""; } catch (e) { came = ""; }
    if (KNOWN.test(came)) {
      var back = document.querySelector(".walk a.btn:not(.primary)");
      if (back) { back.setAttribute("href", came); }
      var board = AFTER.test(came) ? "board-after.html" : "index.html";
      var brand = document.querySelector("a.brand");
      if (brand) { brand.setAttribute("href", board); }
    }
  }
})();
