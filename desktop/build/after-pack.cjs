// Linux: what has to be settled before the program begins. A small script takes the place of the program and starts it. main.cjs comes too late for all of this.
const fs = require('node:fs'), path = require('node:path');

const LAUNCHER = name => `#!/bin/sh
# --no-sandbox: Ubuntu since 24.04 and others forbid the sandbox of Chromium to programs that were not installed, and the program would end at once.
#   The game shows nothing but its own files.
# --ozone-platform=x11: the window and the graphics process must both speak X11 (XWayland), Vulkan can draw into no other window here.
#   The window side chooses before main.cjs runs, so the switch has to stand here.
#
# NODEVICE_SELECT: a PC with two graphics cards. Chromium draws its windows with the first card in Vulkan's list, WebGPU takes the fast one, and a picture cannot be
#   handed from one card to the other ("The light has gone out"). Vulkan puts the fast card first by itself, but a layer of Mesa then moves the card of the desktop to
#   the front. Without that layer both take the same card. It changes nothing with one card and needs no names of drivers.
#   A player who has nailed Mesa to a single card ("...!") keeps that. VK_DRIVER_FILES, VK_ICD_FILENAMES and the VK_LOADER_ variables work as ever.
case "\${MESA_VK_DEVICE_SELECT:-}\${DRI_PRIME:-}" in
  *!) ;;
  *) export NODEVICE_SELECT="\${NODEVICE_SELECT:-1}" ;;
esac
exec "$(dirname "$(readlink -f "$0")")/${name}-bin" --no-sandbox --ozone-platform=x11 "$@"
`;

exports.LAUNCHER = LAUNCHER;
exports.default = async ({ electronPlatformName, appOutDir, packager }) => {
  if (electronPlatformName !== 'linux') return; const exe = path.join(appOutDir, packager.executableName);
  fs.renameSync(exe, exe + '-bin'); fs.writeFileSync(exe, LAUNCHER(packager.executableName), { mode: 0o755 });
};
