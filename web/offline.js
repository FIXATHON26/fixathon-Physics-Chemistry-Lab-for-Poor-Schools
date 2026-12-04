// Offline support: registers the service worker (/sw.js), shows "Ready offline", and offers
// an "Update" button when a newer version has installed in the background. The new version is
// applied only when the teacher presses the button, never in the middle of a lesson.
(function () {
  var sw = navigator.serviceWorker;
  if (!sw) return;
  var state = document.getElementById('offlineState'), update = document.getElementById('offlineUpdate');
  var waiting = null, switching = false;

  function show() {
    state.hidden = false;
    state.className = 'pill on';
    state.textContent = navigator.onLine === false ? 'Offline: running from this device' : 'Ready offline';
  }

  function track(worker) {
    if (!worker) return;
    function check() {
      if (worker.state === 'installed' && sw.controller) { waiting = worker; update.hidden = false; }
    }
    worker.addEventListener('statechange', check);
    check();
  }

  // Active means the whole page is already cached: the worker installs only after that.
  sw.ready.then(show);
  window.addEventListener('online', show);
  window.addEventListener('offline', show);
  sw.addEventListener('controllerchange', function () { if (switching) window.location.reload(); });
  update.addEventListener('click', function () {
    if (!waiting) return;
    switching = true;
    waiting.postMessage({ type: 'SKIP_WAITING' });
  });
  sw.register('/sw.js').then(function (reg) {
    if (reg.waiting && sw.controller) { waiting = reg.waiting; update.hidden = false; }
    track(reg.installing);
    reg.addEventListener('updatefound', function () { track(reg.installing); });
    window.addEventListener('online', function () { reg.update(); });
  }).catch(function () { /* not https or localhost, or blocked: the page works online as before */ });
})();
