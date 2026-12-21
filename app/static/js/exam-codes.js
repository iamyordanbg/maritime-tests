// app/static/js/exam-codes.js
// The USCG exam picker (templates/layouts/_exam_codes.html) of the admin upload popup and the test edit page.

// The area box ticks / unticks every exam of its area.
function examAreaToggle(box) {
  var root = box.closest('.ex-picker');
  root.querySelectorAll('.ex-code[data-area="' + box.dataset.area + '"]').forEach(function (c) { c.checked = box.checked; });
}

// An exam box updates its area box: all ticked / none / some (the dash).
function examSyncArea(box) {
  var root = box.closest('.ex-picker');
  var codes = root.querySelectorAll('.ex-code[data-area="' + box.dataset.area + '"]');
  var ticked = Array.prototype.filter.call(codes, function (c) { return c.checked; }).length;
  var area = root.querySelector('.ex-area-box[data-area="' + box.dataset.area + '"]');
  area.checked = ticked === codes.length;
  area.indeterminate = ticked > 0 && ticked < codes.length;
}

// The ticked exam codes of the picker, in page order.
function examCodesChecked(rootId) {
  var root = document.getElementById(rootId);
  if (!root) return [];
  return Array.prototype.map.call(root.querySelectorAll('.ex-code:checked'), function (c) { return c.value; });
}

// Tick exactly these codes (or none) and refresh the area boxes.
function examCodesSet(rootId, codes) {
  var root = document.getElementById(rootId);
  if (!root) return;
  root.querySelectorAll('.ex-code').forEach(function (c) { c.checked = codes.indexOf(c.value) >= 0; });
  root.querySelectorAll('.ex-area-box').forEach(function (a) {
    var first = root.querySelector('.ex-code[data-area="' + a.dataset.area + '"]');
    if (first) examSyncArea(first);
  });
}
