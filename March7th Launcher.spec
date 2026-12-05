# -*- mode: python ; coding: utf-8 -*-
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

sys.path.append(SPECPATH)
from tools.pyinstaller_openssl import OPENSSL_RUNTIME_HOOKS, python_openssl_binaries

binaries = python_openssl_binaries()
datas = []

binaries += collect_dynamic_libs('openvino', search_patterns=['openvino_intel_cpu_plugin.dll', 'openvino_onnx_frontend.dll'])

datas += collect_data_files('rapidocr')


a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=[
        # CredRead 读取已有凭据时，pywin32 会动态导入此模块来转换 LastWritten。
        'win32timezone',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=OPENSSL_RUNTIME_HOOKS,
    excludes=[],
    noarchive=False,
    optimize=0,
)
# 裁剪确认用不到的二进制与数据，减小打包体积：
# - rapidocr 的 _infer 模型：OCR 固定使用 MOBILE 模型（module/ocr/ocr.py）
# - opencv_videoio_ffmpeg：视频编解码，项目不处理视频
# - Pillow 的 _avif 插件：项目只处理 PNG/JPEG 截图
# - *.lib：MSVC 链接期导入库，运行时用不到
def _is_excluded(dest_name: str) -> bool:
    dest = dest_name.replace('\\', '/').lower()
    base = dest.rsplit('/', 1)[-1]
    if base.endswith('.lib'):
        return True
    if dest.startswith('rapidocr/') and base.endswith('_infer.onnx'):
        return True
    if 'opencv_videoio_ffmpeg' in base or base.startswith('_avif.'):
        return True
    return False


a.binaries = [item for item in a.binaries if not _is_excluded(item[0])]
a.datas = [item for item in a.datas if not _is_excluded(item[0])]

if not any(name == 'win32timezone' for name, _, _ in a.pure):
    raise RuntimeError("启动器缺少 win32timezone，无法读取已保存的桌面分身凭据")

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='March7th Launcher',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    uac_admin=True,
    icon=['assets\\logo\\March7th.ico'],
    contents_directory='libraries',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='March7th Launcher',
)
