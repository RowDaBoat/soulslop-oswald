// The game as a program: a window of its own with the browser it was made for. The files of the build lie next to this one in game/, nothing is loaded from the internet.
const { app, BrowserWindow, Menu, powerSaveBlocker, protocol, net, session } = require('electron');
const path = require('node:path'), { pathToFileURL } = require('node:url');
const ROOT = path.join(__dirname, app.isPackaged ? 'game' : '../dist'), HOME = 'game://oswald/', TITLE = 'Oswald, Gilded Dark Knight';

// a page of its own scheme counts as safe, which WebGPU and the sound processors ask for
protocol.registerSchemesAsPrivileged([{ scheme: 'game', privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true, codeCache: true } }]);
const on = (k, v) => app.commandLine.appendSwitch(k, v);
on('autoplay-policy', 'no-user-gesture-required');                         // a button of a gamepad is no "gesture" for a browser, the sound would stay off
on('force_high_performance_gpu'); on('ignore-gpu-blocklist'); on('enable-unsafe-webgpu');
if (process.platform === 'linux') on('enable-features', 'Vulkan');          // WebGPU stands on Vulkan there. It also needs --ozone-platform=x11, which is too late here: see build/after-pack.cjs

let win = null;
function open() {
  win = new BrowserWindow({ width: 1440, height: 860, minWidth: 640, minHeight: 400, title: TITLE, backgroundColor: '#000000', show: false, autoHideMenuBar: true, webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false, spellcheck: false } });
  win.maximize(); win.show();
  win.on('page-title-updated', e => e.preventDefault()); if (process.platform !== 'darwin') win.setTitle(`${TITLE}  (F11: full screen)`);
  win.webContents.on('will-prevent-unload', e => e.preventDefault());       // the page asks "really leave?" during a fight. Whoever closes the window means it
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' })); win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith(HOME)) e.preventDefault(); });
  win.webContents.on('before-input-event', (e, k) => {
    if (k.type !== 'keyDown' || k.isAutoRepeat) return;
    if (k.key === 'F11' || (k.key === 'Enter' && k.alt)) { win.setFullScreen(!win.isFullScreen()); e.preventDefault(); }
  });
  win.on('closed', () => { win = null; }); void win.loadURL(HOME + 'index.html' + (process.env.OSWALD_QUERY ?? '')).then(() => process.env.OSWALD_GPU && cards());
}

/** OSWALD_GPU=1: says on the terminal which card draws the window and which one the game, for a player whose picture does not come. Both have to be the same.
 *  Chromium's own word for the "active" card is a guess on Linux. What counts is the order of Vulkan's list: the first card draws the window. */
async function cards() {
  const say = (what, x) => console.log(`[gpu] ${what}: ${typeof x === 'string' ? x : JSON.stringify(x)}`), hex = n => '0x' + (n ?? 0).toString(16);
  say('environment', Object.fromEntries(['NODEVICE_SELECT', 'MESA_VK_DEVICE_SELECT', 'DRI_PRIME', 'VK_DRIVER_FILES', 'VK_ICD_FILENAMES', 'VK_LOADER_DEVICE_SELECT', 'XDG_SESSION_TYPE'].map(k => [k, process.env[k] ?? null])));
  const i = await app.getGPUInfo('complete').catch(e => ({ error: String(e) })), aux = i.auxAttributes ?? {}; say('chromium', (i.gpuDevice ?? []).map(d => `${hex(d.vendorId)}:${hex(d.deviceId)}${d.active ? ' active' : ''}`)); if (aux.glRenderer) say('opengl', aux.glRenderer);
  say('features', app.getGPUFeatureStatus()); const ask = "navigator.gpu ? navigator.gpu.requestAdapter({ powerPreference: 'high-performance' }).then(a => a && ({ vendor: a.info.vendor, architecture: a.info.architecture, device: a.info.device, description: a.info.description })) : 'no WebGPU'";
  say('game drawn by', await win.webContents.executeJavaScript(ask).catch(String));
}

if (!app.requestSingleInstanceLock()) app.quit(); else {
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
  app.on('window-all-closed', () => app.quit());
  app.whenReady().then(() => {
    protocol.handle('game', q => {
      const f = path.normalize(path.join(ROOT, decodeURIComponent(new URL(q.url).pathname)));
      return f.startsWith(ROOT + path.sep) ? net.fetch(pathToFileURL(f).toString()) : new Response('', { status: 404 });
    });
    session.defaultSession.setPermissionRequestHandler((_w, what, answer) => answer(what === 'pointerLock' || what === 'fullscreen'));
    // on a Mac the program needs a menu to be left with Cmd+Q, elsewhere the Alt key would only open one
    Menu.setApplicationMenu(process.platform === 'darwin' ? Menu.buildFromTemplate([{ role: 'appMenu' }, { label: 'View', submenu: [{ role: 'togglefullscreen' }] }]) : null);
    powerSaveBlocker.start('prevent-display-sleep');                       // a gamepad does not keep the screen awake
    open();
  });
}
