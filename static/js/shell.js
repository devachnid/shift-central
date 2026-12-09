/* The side panel's collapse state, per browser; and the Log out form on
 * the panel's last item. No inline handlers: the CSP forbids them. */
(function () {
  var app = document.querySelector(".app");
  var toggle = document.getElementById("collapse-toggle");
  if (!app || !toggle) { return; }
  var KEY = "shift-central.sidebar";
  try { if (localStorage.getItem(KEY) === "collapsed") { app.classList.add("is-collapsed"); } } catch (e) {}
  toggle.addEventListener("click", function () {
    app.classList.toggle("is-collapsed");
    try { localStorage.setItem(KEY, app.classList.contains("is-collapsed") ? "collapsed" : "open"); } catch (e) {}
  });
})();

/* Selects and date inputs marked data-submit-on-change submit their form
 * when changed (the Rota's weeks and from, the Time off dialog's dates), and
 * text boxes marked data-submit-on-pause when the typing pauses (the same
 * dialog's hours for a day). No inline onchange: the CSP forbids it.
 *
 * A date box "changes" at every keystroke that leaves a whole date, and at
 * some that leave none: the day typed into a box that already holds a date,
 * the first digit of the year typed into an empty one (the year 2 is a
 * date), a part being retyped (the box is empty for a moment). Submitting at
 * each takes the box away from someone half way through typing, and
 * submitting the empty one makes the browser complain that the date is
 * missing and put the caret back at the start of the box. So, for a date box:
 *  - an empty date, or one whose year is under 1000, is never submitted: it
 *    is half typed;
 *  - nor is any change while another required field is empty (send, below);
 *  - on a page, where the submit loads the page again, a date being typed
 *    waits until the typist presses Enter or leaves the box. One picked from
 *    the calendar with the mouse goes at once;
 *  - in a dialog a date being typed goes once the typing pauses: the dialog
 *    is redrawn around the box in use, which is left exactly as it is
 *    (modal.js). */
(function () {
  var DATE = 'input[type="date"][data-submit-on-change]';
  var PAUSE = 300;       // ms without a key before a date typed in a dialog is submitted
  var typing = null;     // the date box the last key was pressed in, until the mouse is used
  var waiting = null;    // on a page: the date box whose typed date has not been submitted yet
  var timer = null;

  function whole(el) { return el.value !== "" && parseInt(el.value, 10) >= 1000; }
  // A form with a required field still empty is not submitted: the browser
  // would refuse it anyway, and say so by moving to that field, away from
  // the one in use. It goes at the next change after the last one is filled.
  function send(el) {
    waiting = null;
    var form = el.isConnected && el.form;
    if (!form || (el.type === "date" && !whole(el)) || (!form.noValidate && !form.checkValidity())) { return; }
    form.requestSubmit();
  }

  document.addEventListener("keydown", function (e) {
    var el = e.target;
    if (!el.matches || !el.matches(DATE)) { return; }
    if (e.key === "Enter" && waiting === el) {
      // A form with a button of its own is submitted by Enter as it always was, typed date included.
      if (el.form.querySelector('button:not([type="button"]), input[type="submit"]')) { waiting = null; }
      else { e.preventDefault(); send(el); }
      return;
    }
    typing = el;
  });
  document.addEventListener("pointerdown", function () { typing = null; });

  document.addEventListener("change", function (e) {
    var el = e.target.closest && e.target.closest("[data-submit-on-change]");
    if (!el || !el.form) { return; }
    if (el.type === "date" && typing === el) {
      clearTimeout(timer);
      if (el.form.hasAttribute("data-dialog-form")) { timer = setTimeout(function () { send(el); }, PAUSE); }
      else { waiting = el; }
      return;
    }
    send(el);
  });

  document.addEventListener("focusout", function (e) {
    if (waiting && e.target === waiting) { send(waiting); }
  });

  // A text box marked data-submit-on-pause (the hours typed against a day in
  // the Time off dialog) submits its form once the typing pauses, so the
  // total and the balance below follow what is typed. Longer than a date's
  // pause: "7:30" is typed with a reach for the colon. A button pressed
  // first wins: its own submit carries what was typed.
  var PAUSE_TEXT = 600;
  var textTimer = null;
  document.addEventListener("input", function (e) {
    var el = e.target;
    if (!el.matches || !el.matches("[data-submit-on-pause]") || !el.form) { return; }
    clearTimeout(textTimer);
    textTimer = setTimeout(function () { send(el); }, PAUSE_TEXT);
  });
  document.addEventListener("submit", function () { clearTimeout(textTimer); }, true);
})();

/* Log out (forms marked data-logout) first stops this phone's notifications:
 * it tells the server to forget the device, then drops the subscription, so a
 * phone handed to someone else shows nothing more of the last person's. The
 * idle sign-out after ten minutes does not, which is what lets notifications
 * reach a closed app. Log out still happens if any of this fails or stalls. */
document.addEventListener("submit", function (e) {
  var form = e.target;
  if (!form.hasAttribute || !form.hasAttribute("data-logout")) { return; }
  if (!("serviceWorker" in navigator) || !navigator.serviceWorker.getRegistration) { return; }
  e.preventDefault();
  var gone = false;
  function leave() { if (!gone) { gone = true; form.submit(); } }
  setTimeout(leave, 2000);
  var token = form.querySelector("input[name=csrfmiddlewaretoken]");
  navigator.serviceWorker.getRegistration().then(function (reg) {
    return reg && reg.pushManager ? reg.pushManager.getSubscription() : null;
  }).then(function (sub) {
    if (!sub) { return null; }
    return fetch(form.dataset.unsubscribeUrl, { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": token ? token.value : "" },
      body: JSON.stringify({ endpoint: sub.endpoint }) })
      .catch(function () { return null; })
      .then(function () { return sub.unsubscribe(); });
  }).catch(function () { return null; }).then(leave);
});

/* The phone's Menu closes when one of its entries opens a dialog in place
 * (Time off…, Send a message…), so the dialog is not left under it. */
document.addEventListener("click", function (e) {
  var link = e.target.closest && e.target.closest(".phone-menu [data-dialog]");
  if (link) { link.closest(".phone-menu").removeAttribute("open"); }
});
