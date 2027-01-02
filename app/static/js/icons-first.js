// app/static/js/icons-first.js - in the head of the pages with the side menu: the icons and the letters of the account picture (css/fonts.css) are made ready
// before the page is drawn. Otherwise the browser starts with them when it meets the first one, and every icon comes a frame late and pushes its text.
if (document.fonts) ['900 1em "Font Awesome 6 Free"', '400 1em "Font Awesome 6 Free"', '400 1em "Playfair Display"'].forEach(font => document.fonts.load(font));
