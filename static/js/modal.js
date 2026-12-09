/* Pop-ups (FindMyShift's profile, time-off and department windows) are
 * HTML the server renders, fetched into #dialog.
 *
 *  - <a data-dialog href="…"> or <button data-dialog data-url="…"> fetches
 *    the URL (GET, same origin, X-Requested-With) and puts the body in
 *    #dialog, focusing the first field.
 *  - <form data-dialog-form> inside posts by fetch, its buttons disabled
 *    while the post is in flight. A 200 replaces the dialog with the response
 *    (a form shown again with its errors); a JSON {"redirect": url} follows it, and
 *    {"refresh": true} closes the dialog and fires shift-central:refresh (the
 *    rota grid reloads its window; on any other page the page reloads).
 *  - A form that posts itself when a field changes (data-submit-on-change, the
 *    Time off dialog's preview) is redrawn around the field in use: that
 *    field is left exactly as it is, its half-typed date and the caret
 *    included, and everything else is replaced. Only the answer to the latest
 *    such post is shown.
 *  - <form method="get" data-dialog-get> inside (the statement's year picker)
 *    fetches its action with the fields as the query and shows the result.
 *  - Any HTML shown that contains [data-dialog-refresh] also fires
 *    shift-central:refresh (the outcome of Notify staff, a paste that skipped rows).
 *  - Failures never put an error page in the dialog. A redirect to the log-in
 *    page (the session ended) or a non-2xx answer shows a "Something went
 *    wrong" dialog for a fetch, or a flash at the top of the form (which stays
 *    on screen, buttons re-enabled) for a post; a network error says the
 *    server couldn't be reached.
 *  - [data-dialog-close], Escape and a click on the backdrop close it.
 *  - Tab stays inside while it is open; focus returns to the opener after.
 */
(function () {
  var dialog = document.getElementById("dialog");
  if (!dialog) { return; }
  var FOCUSABLE = 'a[href], button:not([disabled]), select:not([disabled]), textarea:not([disabled]), input:not([type="hidden"]):not([disabled]), [tabindex]:not([tabindex="-1"])';
  var opener = null;
  var csrf = document.querySelector('meta[name="csrf-token"]').content;

  function open() { return dialog.childElementCount > 0; }
  // Only the rota grid listens for shift-central:refresh. On any other page
  // (the statement, My leave, the bank holidays list) a refresh reloads the
  // page; a dialog that still has something to say (the outcome of Add for
  // everyone) reloads when it is closed instead of wiping its message.
  var reloadOnClose = false;
  function refresh(afterClose) {
    if (document.querySelector('[data-component="rota-grid"]')) {
      document.dispatchEvent(new CustomEvent("shift-central:refresh"));
    } else if (afterClose) {
      reloadOnClose = true;
    } else {
      // assign, not reload: a page rendered from a POST would otherwise ask to resubmit it
      window.location.assign(window.location.href);
    }
  }
  function close() {
    dialog.innerHTML = "";
    if (reloadOnClose) { reloadOnClose = false; window.location.assign(window.location.href); return; }
    if (opener && opener.isConnected) { opener.focus({ preventScroll: true }); }
    opener = null;
  }
  function focusFirst() {
    // The header's close button is first in the DOM but never the right
    // place to start typing; it is only the fallback.
    var first = dialog.querySelector("[autofocus]");
    if (!first) {
      first = [].filter.call(dialog.querySelectorAll(FOCUSABLE), function (el) { return !el.classList.contains("close"); })[0]
        || dialog.querySelector(".close");
    }
    if (first) { first.focus(); }
  }
  // Islands (the colour picker) inside new dialog HTML mount on this event.
  function mounted() { document.dispatchEvent(new CustomEvent("shift-central:mounted", { detail: dialog })); }
  // A dialog that did something to the rota (the outcome of Notify staff, a
  // paste that skipped rows) carries [data-dialog-refresh]; the grid reloads.
  function show(html) {
    dialog.innerHTML = html;
    mounted();
    if (dialog.querySelector("[data-dialog-refresh]")) { refresh(true); }
    focusFirst();
  }

  // --- redrawing around the field in use ---
  // The child of `parent` that is `node` or holds it.
  function holder(parent, node) {
    while (node && node.parentNode !== parent) { node = node.parentNode; }
    return node;
  }
  // [[live, fresh], …] from the dialog down to the field: the same elements
  // in the dialog and in the new HTML. null when the two do not line up.
  function pairs(live, fresh, field, twin) {
    var out = [];
    while (live !== field) {
      live = holder(live, field);
      fresh = holder(fresh, twin);
      if (!live || !fresh || live.tagName !== fresh.tagName) { return null; }
      out.push([live, fresh]);
    }
    return fresh === twin ? out : null;
  }
  function sameAttributes(live, fresh) {
    [].slice.call(live.attributes).forEach(function (a) { if (!fresh.hasAttribute(a.name)) { live.removeAttribute(a.name); } });
    [].slice.call(fresh.attributes).forEach(function (a) { live.setAttribute(a.name, a.value); });
  }
  // Show `html` with `field`, the field the person is in, left untouched: at
  // each level from the dialog down to it, everything beside the element on
  // the way to the field is replaced by what the new HTML has there. Removing
  // or moving the field itself would end its focus and empty a date being
  // typed, so it is never touched. Returns false, having changed nothing,
  // when the new HTML has no such field in the same place.
  function showAround(html, field) {
    var fresh = document.createElement("div");
    fresh.innerHTML = html;
    var twin = field.id ? fresh.querySelector("#" + CSS.escape(field.id)) : null;
    var path = twin && dialog.contains(field) ? pairs(dialog, fresh, field, twin) : null;
    if (!path) { return false; }
    var liveParent = dialog, freshParent = fresh;
    path.forEach(function (pair) {
      var live = pair[0], counterpart = pair[1], after = false;
      [].slice.call(liveParent.childNodes).forEach(function (n) { if (n !== live) { liveParent.removeChild(n); } });
      [].slice.call(freshParent.childNodes).forEach(function (n) {
        if (n === counterpart) { after = true; }
        else if (after) { liveParent.appendChild(n); }
        else { liveParent.insertBefore(n, live); }
      });
      if (live !== field) { sameAttributes(live, counterpart); }
      liveParent = live;
      freshParent = counterpart;
    });
    mounted();
    if (dialog.querySelector("[data-dialog-refresh]")) { refresh(true); }
    return true;
  }
  // The form field the person is in, if it is in the dialog.
  function fieldInUse() {
    var el = document.activeElement;
    return el && dialog.contains(el) && /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName) ? el : null;
  }
  var latestOwnPost = 0;    // the count of posts a form has made of itself, so that only the last is answered

  var UNREACHABLE = "The server couldn't be reached. Check your connection and try again.";

  // What went wrong with a response, or null when it is fine. A session that
  // ended answers with a redirect to the log-in page, which fetch follows.
  function problem(r) {
    if (r.redirected && new URL(r.url).pathname.indexOf("/accounts/login/") === 0) {
      return { message: "Your session ended. Sign in again.", signIn: true };
    }
    if (!r.ok) {
      return { message: "That didn't work (HTTP " + r.status + "). Reload the page and try again." };
    }
    return null;
  }

  function flash(p) {
    var el = document.createElement("p");
    el.className = "flash flash-error";
    el.setAttribute("role", "alert");
    el.setAttribute("data-dialog-error", "");
    el.textContent = p.message;
    if (p.signIn) {
      var a = document.createElement("a");
      // Back to the page the dialog was opened on, once signed in again.
      a.href = "/accounts/login/?next=" + encodeURIComponent(location.pathname + location.search);
      a.textContent = "Sign in";
      el.appendChild(document.createTextNode(" "));
      el.appendChild(a);
    }
    return el;
  }

  // A whole dialog of its own, for a fetch that never produced one.
  function fail(p) {
    dialog.innerHTML = '<div class="dialog"><div class="dialog-head"><span id="dialog-title">Something went wrong</span>'
      + '<button type="button" class="close" data-dialog-close aria-label="Close">\u00d7</button></div>'
      + '<div class="dialog-body"></div></div>';
    dialog.querySelector(".dialog-body").appendChild(flash(p));
    mounted();
    focusFirst();
  }

  // The same message above a form that stays on screen, so nothing typed is lost.
  function failInForm(form, p) {
    var body = form.closest(".dialog-body");
    if (!body) { fail(p); return; }
    var old = body.querySelector("[data-dialog-error]");
    if (old) { old.remove(); }
    body.insertBefore(flash(p), body.firstChild);
  }

  function get(url) {
    return fetch(url, { headers: { "X-Requested-With": "fetch" }, credentials: "same-origin" })
      .then(function (r) {
        var p = problem(r);
        if (p) { fail(p); return; }
        return r.text().then(show);
      })
      .catch(function () { fail({ message: UNREACHABLE }); });
  }

  function load(url, from) {
    opener = from;
    get(url);
  }

  document.addEventListener("click", function (e) {
    var t = e.target.closest && e.target.closest("[data-dialog]");
    if (t) { e.preventDefault(); load(t.getAttribute("href") || t.dataset.url, t); return; }
    if (e.target.closest && e.target.closest("[data-dialog-close]")) { e.preventDefault(); close(); return; }
    if (e.target === dialog) { close(); }
  });

  document.addEventListener("submit", function (e) {
    var form = e.target.closest && e.target.closest("form[data-dialog-form]");
    if (!form) { return; }
    e.preventDefault();
    var data = new FormData(form);
    if (e.submitter && e.submitter.name) { data.append(e.submitter.name, e.submitter.value); }
    // No button was pressed: the form posted itself because a field changed
    // (shell.js). Its answer is shown around the field in use, and not at all
    // if a later such post has gone, or the form it came from is gone.
    var own = !e.submitter, mine = own ? ++latestOwnPost : 0;
    var buttons = form.querySelectorAll('button, input[type="submit"]');
    function setBusy(busy) { [].forEach.call(buttons, function (b) { b.disabled = busy; }); }
    setBusy(true);
    fetch(form.getAttribute("action"), { method: "POST", body: data, credentials: "same-origin",
                         headers: { "X-CSRFToken": csrf, "X-Requested-With": "fetch" } })
      .then(function (r) {
        if (own && (mine !== latestOwnPost || !form.isConnected)) { return; }
        var p = problem(r);
        if (p) { setBusy(false); failInForm(form, p); return; }
        var type = r.headers.get("Content-Type") || "";
        if (type.indexOf("application/json") === 0) {
          return r.json().then(function (j) {
            if (j.redirect) { window.location.assign(j.redirect); return; }
            if (j.refresh) { close(); refresh(false); return; }
            setBusy(false);
          });
        }
        return r.text().then(function (html) {
          var field = own && fieldInUse();
          if (!field || !showAround(html, field)) { show(html); }
        });
      })
      .catch(function () { setBusy(false); failInForm(form, { message: UNREACHABLE }); });
  });

  document.addEventListener("submit", function (e) {
    var form = e.target.closest && e.target.closest("form[data-dialog-get]");
    if (!form) { return; }
    e.preventDefault();
    get(form.getAttribute("action") + "?" + new URLSearchParams(new FormData(form)).toString());
  });

  document.addEventListener("keydown", function (e) {
    if (!open()) { return; }
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if (e.key !== "Tab") { return; }
    var items = [].filter.call(dialog.querySelectorAll(FOCUSABLE), function (el) { return el.offsetParent !== null; });
    if (!items.length) { return; }
    var first = items[0], last = items[items.length - 1];
    if (!dialog.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
    else if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  // Tabs inside a dialog (the profile's General / Display / …) load their
  // panel the same way, keeping the dialog open.
  document.addEventListener("click", function (e) {
    var tab = e.target.closest && e.target.closest("#dialog a.tab");
    if (tab) { e.preventDefault(); get(tab.href); }
  });
})();
