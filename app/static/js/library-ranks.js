// app/static/js/library-ranks.js
// Positions (ranks) of the library and the free demo for a country whose grades differ from the Bulgarian ones (shared by library.js and demo.js).
// The Bulgarian lists stay in library.js / demo.js; the page's flag (data-admin of #libFlow, from services/library_admin.py) decides which list is used.
// US (US Coast Guard): Master, Chief Mate, Second Mate, Third Mate / Chief Engineer and First, Second, Third Assistant Engineer;
// levels follow STCW (management: Master, Chief Mate, Chief Engineer, First Assistant; operational: Second and Third Mate, Second and Third Assistant).
var LIB_COUNTRY_RANKS = {
  US: {
    deck: [
      {id:'r1', label:'Master', stripes:4, level:'management'},
      {id:'r2', label:'Chief Mate', stripes:3, level:'management'},
      {id:'r3', label:'Second Mate', stripes:2, level:'operational'},
      {id:'r4', label:'Third Mate', stripes:1, level:'operational'}
    ],
    engine: [
      {id:'e1', label:'Chief Engineer', stripes:4, level:'management'},
      {id:'e2', label:'First Assistant Engineer', stripes:3, level:'management'},
      {id:'e3', label:'Second Assistant Engineer', stripes:2, level:'operational'},
      {id:'e4', label:'Third Assistant Engineer', stripes:1, level:'operational'}
    ],
    deckRatings: [{id:'dr1', label:'Able Seafarer · Ordinary Seaman', stripes:0, level:'rating_deck'}],
    engineRatings: [{id:'er1', label:'QMED · Wiper', stripes:0, level:'rating_engine'}]
  }
};

function libAdmin() {
  var f = document.getElementById('libFlow');
  return f ? f.dataset.admin || '' : '';
}

// US Deck: the USCG positions of every navigation area (services/us_deck.py, passed as JSON in #libFlow data-us-deck):
// {area: [{code: 'ONC03', label, stripes}]}. A position is an exam; its tests are the modules that belong to it (libTestsForRank).
var libUsDeckCache = null;
function libUsDeck() {
  if (!libUsDeckCache) {
    var f = document.getElementById('libFlow');
    libUsDeckCache = f && f.dataset.usDeck ? JSON.parse(f.dataset.usDeck) : {};
  }
  return libUsDeckCache;
}

// The positions of the flag's country for `kind` (deck / engine / deckRatings / engineRatings), else the page's own (Bulgarian) list.
// With a navigation area chosen (US Deck) they are the positions of that area.
function libRanks(kind, fallback) {
  if (kind === 'deck' && libArea) {
    var positions = libUsDeck()[libArea];
    if (positions) return positions.map(function (p) { return {id: 'p' + p.code, label: p.label, stripes: p.stripes, level: '', code: p.code}; });
  }
  var c = LIB_COUNTRY_RANKS[libAdmin()];
  return c && c[kind] ? c[kind] : fallback;
}
