'use strict';
/*
 * Which computer this is: the id its maker wrote in the hardware (SMBIOS UUID). It stays the same when Windows is installed
 * again. Only its hash leaves the computer. A board without a real id falls back to the id of the Windows installation.
 */
const { execFile } = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs');

const JUNK = new Set(['00000000-0000-0000-0000-000000000000', 'ffffffff-ffff-ffff-ffff-ffffffffffff', '03000200-0400-0500-0006-000700080009', '12345678-1234-5678-90ab-cddeefaabbcc']);      // what careless makers leave
const UUID_RE = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i;
const REG = `${process.env.SystemRoot || 'C:\\Windows'}\\System32\\reg.exe`;
const POWERSHELL = `${process.env.SystemRoot || 'C:\\Windows'}\\System32\\WindowsPowerShell\\v1.0\\powershell.exe`;

const run = (file, args) => new Promise((resolve) => {
  execFile(file, args, { windowsHide: true, timeout: 15000, maxBuffer: 4 * 1024 * 1024 }, (err, out) => resolve(err ? '' : String(out)));
});
const good = (text) => { const m = String(text || '').match(UUID_RE); const id = m && m[0].toLowerCase(); return id && !JUNK.has(id) ? id : null; };

/** The UUID of the "System Information" record (type 1) in the raw SMBIOS table, written the way Windows shows it. */
function uuidFromSmbios(raw) {
  let at = 8;                                                   // header of the registry value: version (4) + length (4)
  while (at + 4 <= raw.length) {
    const type = raw[at];
    const length = raw[at + 1];
    if (length < 4) return null;
    if (type === 1 && length >= 0x18 && at + 0x18 <= raw.length) {
      const b = raw.subarray(at + 8, at + 24);
      const hex = (...i) => i.map((n) => b[n].toString(16).padStart(2, '0')).join('');
      return `${hex(3, 2, 1, 0)}-${hex(5, 4)}-${hex(7, 6)}-${hex(8, 9)}-${hex(10, 11, 12, 13, 14, 15)}`;
    }
    at += length;                                               // then the texts of the record, ended by two zero bytes
    while (at + 1 < raw.length && (raw[at] || raw[at + 1])) at += 1;
    at += 2;
  }
  return null;
}

async function windowsId() {
  const table = (await run(REG, ['query', 'HKLM\\SYSTEM\\CurrentControlSet\\Services\\mssmbios\\Data', '/v', 'SMBiosData'])).match(/REG_BINARY\s+([0-9A-F]+)/i);
  const fromTable = table && good(uuidFromSmbios(Buffer.from(table[1], 'hex')));
  if (fromTable) return fromTable;
  const asked = good(await run(POWERSHELL, ['-NoProfile', '-NonInteractive', '-Command', '(Get-CimInstance Win32_ComputerSystemProduct).UUID']));
  if (asked) return asked;
  const install = good(await run(REG, ['query', 'HKLM\\SOFTWARE\\Microsoft\\Cryptography', '/v', 'MachineGuid', '/reg:64']));
  return install && `windows:${install}`;
}

/** 64 hex characters, the same every time on this computer. Throws no_machine_id when nothing can be read. */
async function machineHash(platform = process.platform) {
  const id = platform === 'win32' ? await windowsId() : fs.readFileSync('/etc/machine-id', 'utf8').trim();
  if (!id) throw Object.assign(new Error('no_machine_id'), { code: 'no_machine_id' });
  return crypto.createHash('sha256').update(`maradtest-pc:${id}`).digest('hex');
}

module.exports = { machineHash, uuidFromSmbios };
