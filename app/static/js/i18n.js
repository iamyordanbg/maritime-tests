// t(<English text>) -> the text in the interface language. The server puts the Bulgarian dictionary in window.I18N
// (services/i18n_bg_js.py) only when the page is Bulgarian; a text that is not in it stays English.
function t(text) {
  var d = window.I18N;
  return (d && Object.prototype.hasOwnProperty.call(d, text)) ? d[text] : text;
}
