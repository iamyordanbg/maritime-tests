/* Loads the Cloudflare Web Analytics beacon (templates/layouts/_analytics.html passes the site token in data-token).
   Same as Cloudflare's own snippet: <script type="module" src=".../beacon.min.js" data-cf-beacon='{"token": "..."}'>. */
(function () {
  var me = document.currentScript;
  var token = me && me.dataset.token;
  if (!token) return;
  var s = document.createElement('script');
  s.type = 'module';
  s.src = 'https://static.cloudflareinsights.com/beacon.min.js';
  s.setAttribute('data-cf-beacon', JSON.stringify({ token: token }));
  document.head.appendChild(s);
})();
