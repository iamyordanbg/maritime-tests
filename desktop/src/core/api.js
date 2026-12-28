'use strict';
/* HTTP client of the server API (routes/desktop_api.py). Only https (http only for a local test server). */

class ApiError extends Error {
  constructor(code, status, info) { super(code); this.code = code; this.status = status || 0; this.info = info || null; }
}

const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

function checkBase(baseUrl) {
  const u = new URL(baseUrl);
  const local = u.hostname === 'localhost' || u.hostname === '127.0.0.1';
  if (u.protocol !== 'https:' && !(local && u.protocol === 'http:')) throw new Error('server_url_must_be_https');
  return u.origin;
}

function createApi({ baseUrl, getToken, fetchImpl = fetch, timeoutMs = 30000 }) {
  const origin = checkBase(baseUrl);

  async function call(path, { method = 'GET', body, auth = true, cookie = '' } = {}) {
    const headers = { Accept: 'application/json' };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (cookie) headers.Cookie = cookie;
    if (auth) headers.Authorization = `Bearer ${getToken()}`;
    let res;
    try {
      res = await fetchImpl(origin + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(timeoutMs) });
    } catch (err) {
      throw new ApiError('offline', 0);
    }
    let json = null;
    try { json = await res.json(); } catch (err) { /* not JSON */ }
    if (!res.ok) throw new ApiError((json && json.error) || 'server_error', res.status, json);
    return json;
  }

  return {
    pair: (code, label, hw, confirm) => call('/api/desktop/pair', { method: 'POST', body: { code, label, hw, confirm: !!confirm }, auth: false }),
    manifest: () => call('/api/desktop/manifest'),
    downloadTest: (id) => call(`/api/desktop/tests/${encodeURIComponent(id)}`),
    sendResults: (results) => call('/api/desktop/results', { method: 'POST', body: { results } }),
    engineList: () => call('/api/desktop/engine'),
    engineFiles: () => call('/api/desktop/engine/files'),
    siteManifest: () => call('/api/desktop/site/manifest'),
    siteContext: (lang) => call('/api/desktop/site/context', { cookie: lang ? `landing_lang=${lang}` : '' }),
    /** One file of the website (bytes). */
    async siteFile(rel) {
      let res;
      try { res = await fetchImpl(`${origin}/api/desktop/site/file/${rel.split('/').map(encodeURIComponent).join('/')}`, { headers: { Authorization: `Bearer ${getToken()}` }, signal: AbortSignal.timeout(timeoutMs) }); } catch (err) { throw new ApiError('offline', 0); }
      if (!res.ok) throw new ApiError('site_file_failed', res.status);
      return Buffer.from(await res.arrayBuffer());
    },
    unlink: () => call('/api/desktop/unlink', { method: 'POST', body: {} }),
    /** Picture bytes; a relative URL is on the server, an absolute one must be https. */
    async image(url) {
      const target = new URL(url, origin);
      if (target.protocol !== 'https:' && target.origin !== origin) throw new ApiError('bad_image_url', 0);
      let res;
      try { res = await fetchImpl(target.href, { signal: AbortSignal.timeout(timeoutMs) }); } catch (err) { throw new ApiError('offline', 0); }
      if (!res.ok) throw new ApiError('image_failed', res.status);
      const buf = Buffer.from(await res.arrayBuffer());
      if (buf.length > MAX_IMAGE_BYTES) throw new ApiError('image_too_big', 0);
      return { bytes: buf, type: res.headers.get('content-type') || 'image/jpeg' };
    },
  };
}

module.exports = { createApi, ApiError, checkBase };
