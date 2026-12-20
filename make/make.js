// Paste-a-link pilot: builds a prefilled GitHub issue for the skill-request form in
// arm-pz/caffeinity-skills. Nothing is sent from this page; GitHub opens with the fields filled.
(function () {
  "use strict";
  var NEW_ISSUE = "https://github.com/arm-pz/caffeinity-skills/issues/new";
  var MAX_URL = 7500; // GitHub refuses very long prefilled links; keep well under 8 KB.

  function issueLink(url, text) {
    var base = NEW_ISSUE + "?template=skill-request.yml&labels=skill-request&title=" +
      encodeURIComponent("Skill request") + "&source_url=" + encodeURIComponent(url);
    var cut = false;
    var body = text;
    while (body && (base + "&source_text=" + encodeURIComponent(body)).length > MAX_URL) {
      body = body.slice(0, Math.floor(body.length * 0.9));
      cut = true;
    }
    return { href: body ? base + "&source_text=" + encodeURIComponent(body) : base, cut: cut };
  }

  function isWebLink(s) {
    try { var u = new URL(s); return u.protocol === "https:" || u.protocol === "http:"; }
    catch (e) { return false; }
  }

  if (typeof document === "undefined") { if (typeof module !== "undefined") module.exports = { issueLink: issueLink, isWebLink: isWebLink }; return; }

  var form = document.getElementById("form");
  var status = document.getElementById("status");
  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var url = document.getElementById("url").value.trim();
    var text = document.getElementById("text").value.trim();
    status.className = "";
    if (!url && !text) { status.className = "err"; status.textContent = "Paste a link or the post's text first."; return; }
    if (url && !isWebLink(url)) { status.className = "err"; status.textContent = "The link needs to start with https://."; return; }
    var link = issueLink(url, text);
    status.textContent = link.cut
      ? "The text was too long for one link, so the end was cut. Paste the rest into the request on GitHub."
      : "Opening the request on GitHub.";
    window.open(link.href, "_blank", "noopener");
  });
})();
