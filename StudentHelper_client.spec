# StudentHelper_client.spec – PyInstaller spec for the lightweight student client
# Builds StudentHelper_client.exe — no backend, no database, no OpenAI.
# Run via build_client.bat

APP_NAME = "StudentHelper_client"   # Change to match your institution's branding

block_cipher = None

a = Analysis(
    ['desktop_client.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        # ('static\\images\\favicon.ico', 'static\\images'),  # Uncomment when you have a custom icon
    ],
    hiddenimports=[
        # pywebview EdgeChromium renderer
        'webview.platforms.winforms',
        'webview.platforms.edgechromium',
        'clr_loader',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude everything server-side — keeps the exe small
        'fastapi', 'uvicorn', 'sqlalchemy', 'openai', 'msal',
        'cryptography', 'httpx', 'anyio', 'starlette',
        'tkinter', 'matplotlib', 'PIL', 'numpy',
        'PyQt5', 'PyQt6', 'PySide2', 'PySide6',
        'gtk', 'gi',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    # icon='static\\images\\favicon.ico',   # Uncomment and supply your own .ico
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,      # Output: dist\StudentHelper_client\
)
