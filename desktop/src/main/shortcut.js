'use strict';
/* The icon on the desktop: made or taken away by the choice on the first screen. Only Windows has such shortcuts. */
const fs = require('node:fs');
const path = require('node:path');

function setDesktopIcon({ wanted, desktopDir, target, shell, platform = process.platform }) {
  if (platform !== 'win32') return false;
  const file = path.join(desktopDir, 'MARADTEST.lnk');
  if (!wanted) { fs.rmSync(file, { force: true }); return false; }
  return shell.writeShortcutLink(file, 'create', { target, cwd: path.dirname(target), icon: target, iconIndex: 0, description: 'MARADTEST' });
}

module.exports = { setDesktopIcon };
