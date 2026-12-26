'use strict';
/* The link the website's "Open in the program" button opens: maradtest://link?key=XXXX. Free of Electron so it can be tested.
   Only a well-formed key is accepted (letters and digits, 16-40 characters); anything else is ignored. */
const PROTOCOL = 'maradtest';

function parseLinkUrl(raw) {
  try {
    const u = new URL(String(raw));
    if (u.protocol !== PROTOCOL + ':' || u.hostname !== 'link') return null;
    const key = u.searchParams.get('key') || '';
    return /^[A-Za-z0-9]{16,40}$/.test(key) ? key : null;
  } catch (err) { return null; }
}

function findLinkArg(argv) {
  return (argv || []).find((a) => typeof a === 'string' && a.toLowerCase().startsWith(PROTOCOL + ':')) || null;
}

module.exports = { PROTOCOL, parseLinkUrl, findLinkArg };
