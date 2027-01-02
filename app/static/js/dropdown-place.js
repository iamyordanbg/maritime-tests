// Shared by the demo and the library: puts a "Load" mode menu next to its button so that it is ALWAYS inside the visible screen
// (phone, tablet, laptop, desktop). The menu is moved to <body> and placed with position:fixed:
//   - below the button if it fits there, otherwise above it, otherwise on the side with more room (then it gets a max-height and scrolls);
//   - horizontally aligned to the right edge of the button, but pushed back inside the screen when needed (it never goes outside left or right).
// Closes itself on scroll/resize, because a fixed menu would otherwise stay behind while the page moves.
var DD_GAP = 6, DD_EDGE = 8;

function placeDropdown(dd, btn) {
  var rect = btn.getBoundingClientRect();
  var vw = document.documentElement.clientWidth, vh = window.innerHeight;
  if (window.visualViewport) vh = Math.min(vh, window.visualViewport.height);
  if (dd.parentNode !== document.body) document.body.appendChild(dd);
  dd.style.position = 'fixed';
  dd.style.zIndex = '99999';
  dd.style.right = 'auto'; dd.style.bottom = '';      // 'auto': a right: 0 of the style sheet would stretch it over the whole screen
  dd.style.maxHeight = ''; dd.style.overflowY = '';
  dd.style.maxWidth = (vw - 2 * DD_EDGE) + 'px';
  dd.style.visibility = 'hidden';
  dd.style.top = '0px'; dd.style.left = '0px';
  dd.style.display = 'block';
  var w = dd.offsetWidth, h = dd.offsetHeight;

  var left = rect.right - w;
  left = Math.max(DD_EDGE, Math.min(left, vw - w - DD_EDGE));
  dd.style.left = left + 'px';

  var below = vh - rect.bottom - DD_GAP - DD_EDGE, above = rect.top - DD_GAP - DD_EDGE;
  var top;
  if (h <= below) top = rect.bottom + DD_GAP;
  else if (h <= above) top = rect.top - DD_GAP - h;
  else if (below >= above) { top = rect.bottom + DD_GAP; dd.style.maxHeight = Math.max(below, 120) + 'px'; dd.style.overflowY = 'auto'; }
  else { var mh = Math.max(above, 120); dd.style.maxHeight = mh + 'px'; dd.style.overflowY = 'auto'; top = rect.top - DD_GAP - Math.min(h, mh); }
  dd.style.top = Math.max(DD_EDGE, top) + 'px';
  dd.style.visibility = 'visible';
}

function resetDropdown(dd) {
  dd.style.display = 'none';
  dd.style.position = 'absolute';
  dd.style.top = 'calc(100% + 6px)';
  dd.style.bottom = ''; dd.style.left = ''; dd.style.right = '0'; dd.style.maxHeight = ''; dd.style.maxWidth = ''; dd.style.overflowY = '';
}
