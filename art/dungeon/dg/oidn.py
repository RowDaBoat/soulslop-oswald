"""Open Image Denoise through ctypes, with the library that ships inside Blender. Float RGB."""
import ctypes as C, os, glob, sys
import numpy as np
_lib = None
def lib():
    global _lib
    if _lib is None:
        base = os.path.dirname(os.path.dirname(os.path.realpath(sys.argv[0] if 'Blender' in sys.argv[0] else '/Applications/Blender.app/Contents/MacOS/Blender'))); f = glob.glob(os.path.join(base, 'Resources/lib/libOpenImageDenoise.dylib'))[0]; L = C.CDLL(f)
        for n, r, a in (('oidnNewDevice', C.c_void_p, [C.c_int]), ('oidnCommitDevice', None, [C.c_void_p]), ('oidnNewFilter', C.c_void_p, [C.c_void_p, C.c_char_p]), ('oidnSetSharedFilterImage', None, [C.c_void_p, C.c_char_p, C.c_void_p, C.c_int, C.c_size_t, C.c_size_t, C.c_size_t, C.c_size_t, C.c_size_t]), ('oidnCommitFilter', None, [C.c_void_p]), ('oidnExecuteFilter', None, [C.c_void_p]), ('oidnGetDeviceError', C.c_int, [C.c_void_p, C.POINTER(C.c_char_p)]), ('oidnReleaseFilter', None, [C.c_void_p]), ('oidnReleaseDevice', None, [C.c_void_p]), ('oidnSetFilterInt', None, [C.c_void_p, C.c_char_p, C.c_int]), ('oidnSetFilterBool', None, [C.c_void_p, C.c_char_p, C.c_bool])): g = getattr(L, n); g.restype = r; g.argtypes = a
        _lib = L
    return _lib
def denoise(img, kind='RT'):
    """img (h, w, 3) float32 -> denoised copy. (The lightmap network is not part of Blender's build, the general one does the job)"""
    L = lib(); a = np.ascontiguousarray(img, np.float32); o = np.zeros_like(a); h, w = a.shape[:2]; d = L.oidnNewDevice(1); L.oidnCommitDevice(d); f = L.oidnNewFilter(d, kind.encode())
    for n, x in ((b'color', a), (b'output', o)): L.oidnSetSharedFilterImage(f, n, x.ctypes.data, 3, w, h, 0, 0, 0)
    L.oidnSetFilterBool(f, b'hdr', True); L.oidnSetFilterInt(f, b'maxMemoryMB', 3000); L.oidnCommitFilter(f); L.oidnExecuteFilter(f); m = C.c_char_p(); e = L.oidnGetDeviceError(d, C.byref(m)); L.oidnReleaseFilter(f); L.oidnReleaseDevice(d)
    if e: raise RuntimeError(f'OIDN {e} {m.value}')
    return o
def channels(img):
    """each channel on its own: they carry unrelated things"""
    return np.stack([denoise(np.repeat(img[..., k:k + 1], 3, 2))[..., 0] for k in range(img.shape[2])], -1)
