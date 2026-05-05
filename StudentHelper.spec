# StudentHelper.spec  –  PyInstaller build specification (server/all-in-one build)
# Rename this file and update APP_NAME below when deploying for your institution.
# Run via build.bat (do not invoke pyinstaller directly).

APP_NAME = "StudentHelper"   # Change to match your institution's branding

block_cipher = None

a = Analysis(
    ['desktop.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        ('static', 'static'),   # Bundle entire static folder inside the exe
    ],
    hiddenimports=[
        # ── Local modules (explicit so PyInstaller always traces them) ──────────
        'auth',
        'models',
        'database',

        # ── uvicorn internals ───────────────────────────────────────────────────
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.loops.asyncio',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.http.h11_impl',
        'uvicorn.protocols.http.httptools_impl',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',

        # ── SQLAlchemy 2.x dialects ─────────────────────────────────────────────
        'sqlalchemy.dialects.sqlite',
        'sqlalchemy.dialects.sqlite.pysqlite',

        # ── MSAL / cryptography ─────────────────────────────────────────────────
        'msal',
        'msal.oauth2cli',
        'msal.oauth2cli.oidc',
        'cryptography.hazmat.backends.openssl',
        'cryptography.hazmat.primitives.asymmetric.rsa',
        'cryptography.hazmat.primitives.asymmetric.ec',

        # ── pywebview EdgeChromium renderer ─────────────────────────────────────
        'webview.platforms.winforms',
        'webview.platforms.edgechromium',
        'clr_loader',

        # ── Starlette / itsdangerous ────────────────────────────────────────────
        'starlette.middleware.sessions',
        'itsdangerous',
        'itsdangerous.url_safe',

        # ── Form / multipart support (FastAPI dependency) ───────────────────────
        'multipart',
        'python_multipart',

        # ── anyio async backend ─────────────────────────────────────────────────
        'anyio._backends._asyncio',
        'anyio.abc._streams',

        # ── OpenAI / httpx ──────────────────────────────────────────────────────
        'httpx',
        'openai',
        'openai.lib.azure',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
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
    upx=False,          # UPX can corrupt WebView2 DLLs — leave off
    console=False,      # No black console window; set True to debug startup crashes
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
    name=APP_NAME,      # Output folder: dist\StudentHelper\
)
