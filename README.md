# StudentHelper – AI Learning Assistant for Schools

A self-hosted AI learning assistant that helps students understand concepts, think critically, and develop problem-solving skills — without doing their work for them.

StudentHelper runs as a Windows desktop application (backed by a Python server) and uses Microsoft Entra ID (Azure AD) for school account sign-in. It is designed for institutional deployment via Microsoft Intune, but can also run locally for development.

---

## Screenshots

### Loading Screen
![Loading screen](docs/screenshots/01-loading.png)
*The branded loading screen shown while the app starts up.*

### Student Login
![Login screen](docs/screenshots/02-login.png)
*Students sign in with their institutional Microsoft account — no separate password needed.*

### Chat Interface
![Chat interface](docs/screenshots/03-chat.png)
*The main chat screen. The AI guides students through problems without giving away answers.*

### Admin Dashboard
![Admin dashboard](docs/screenshots/04-admin.png)
*Admins can view usage statistics, browse student activity, and export chat logs as CSV.*

---

## Features

- **Guided learning** — the AI explains concepts and asks guiding questions; it does not complete assignments
- **Microsoft sign-in** — students use their existing school Microsoft account (Entra ID / Azure AD)
- **Domain restriction** — only emails matching your institution's domain can log in
- **Persistent chat history** — students pick up where they left off across sessions
- **Admin dashboard** — view usage stats, browse all conversations, export CSV logs
- **Fully configurable branding** — app name, colours, logo, and system prompt via `.env`
- **Supports standard OpenAI and Azure OpenAI** — switch with a single env variable
- **Two deployment modes:**
  - **All-in-one** — server + desktop app on one machine (`desktop.py` / `StudentHelper.exe`)
  - **Client–server** — server on a central PC, lightweight client on each student PC (`desktop_client.py` / `StudentHelper_client.exe`)
- **Intune-ready** — includes PowerShell installer scripts for Win32 app deployment

---

## Architecture

```
main.py                ← FastAPI backend (routes, AI chat, admin API)
auth.py                ← Microsoft MSAL OAuth2 login
models.py              ← SQLAlchemy ORM (Student, ChatLog)
database.py            ← SQLite setup (studenthelper.db)
desktop.py             ← All-in-one launcher (pywebview window + embedded server)
desktop_client.py      ← Lightweight client launcher (connects to remote server)
static/index.html      ← Single-page student chat frontend
static/admin.html      ← Admin dashboard frontend
StudentHelper.spec     ← PyInstaller spec (server/all-in-one build)
StudentHelper_client.spec ← PyInstaller spec (client-only build)
build.bat              ← Build script for the server exe
build_client.bat       ← Build script for the client exe
install.ps1            ← Intune installer (server)
install_client.ps1     ← Intune installer (client)
```

---

## Prerequisites

- **Python 3.11 or 3.12**
- **Microsoft WebView2 Runtime** (pre-installed on Windows 10/11 via Windows Update)
- **An OpenAI account** with API access — *or* an Azure OpenAI resource
- **An Azure AD App Registration** for Microsoft sign-in

---

## Setup

### 1 — Azure AD App Registration

1. Go to **portal.azure.com → Microsoft Entra ID → App registrations → New registration**
2. Name the app (e.g. `StudentHelper`), account type: **Single tenant**
3. **Redirect URIs → Web**, add both:
   ```
   http://YOUR-SERVER-HOSTNAME:8000/auth/callback   ← server / client–server mode
   http://localhost:8000/auth/callback               ← local dev (browser)
   ```
   > Azure AD does **not** accept raw IP addresses — use `hostname` to find your server's name.
4. Note the **Application (client) ID** and **Directory (tenant) ID**
5. **Certificates & secrets → New client secret** — copy the value immediately
6. **API permissions → Add → Microsoft Graph → Delegated → User.Read → Grant admin consent**

### 2 — Configure `.env`

```bash
cp .env.example .env
```

Open `.env` and fill in all values. Key variables:

| Variable | Description |
|---|---|
| `INSTITUTION_NAME` | Full name shown in the UI (e.g. `Springfield High School`) |
| `INSTITUTION_SHORT_NAME` | Short name for filenames (e.g. `SpringfieldHS`) |
| `APP_NAME` | App window title (default: `StudentHelper`) |
| `ALLOWED_DOMAIN` | Email domain restriction (e.g. `@springfield.edu`) |
| `OPENAI_API_KEY` | Your OpenAI API key (standard OpenAI) |
| `OPENAI_MODEL` | Model name (e.g. `gpt-4o`, `gpt-4o-mini`) |
| `AZURE_CLIENT_ID` | App registration → Overview |
| `AZURE_TENANT_ID` | App registration → Overview |
| `REDIRECT_URI` | `http://YOUR-SERVER-HOSTNAME:8000/auth/callback` |
| `ADMIN_PASSWORD` | Password for the `/admin` dashboard |
| `SESSION_SECRET` | Random string — generate with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `PRIMARY_COLOR` | Hex colour for your brand (e.g. `#1D4ED8`) |
| `SECONDARY_COLOR` | Secondary brand colour |

See [`.env.example`](.env.example) for the full list with comments.

### 3 — Install Dependencies

```bash
pip install -r requirements.txt
```

### 4 — Run in Development (browser)

```bash
python main.py
```

Open [http://localhost:8000](http://localhost:8000) in your browser. The server auto-reloads on file changes.

The admin panel is at [http://localhost:8000/admin](http://localhost:8000/admin).

### 5 — Run as Desktop App (no build needed)

```bash
python desktop.py
```

Opens a pywebview window running the full app locally on port 48000.

---

## Customising Branding

### Colours
Set `PRIMARY_COLOR` and `SECONDARY_COLOR` in `.env`. The frontend picks these up automatically at startup via `/api/config`.

### Logo
Replace the placeholder SVG files in `static/images/` with your institution's logo:

| File | Used in | Dimensions |
|---|---|---|
| `static/images/logo-center.svg` | Loading screen, login card | ~260 × 90 px |
| `static/images/logo-top.svg` | Chat header (banner) | ~180 × 42 px |
| `static/images/favicon.svg` | Browser tab | 32 × 32 px |
| `static/images/favicon.ico` | Windows exe icon (PyInstaller) | 256 × 256 px |

Set `LOGO_URL` in `.env` if you want to use an external image URL instead.

### System Prompt
The AI's personality is controlled by `SYSTEM_PROMPT` in `.env`. The default prompt instructs the assistant to explain rather than answer. Example customisation:

```
SYSTEM_PROMPT=You are a learning assistant at Springfield High School. Focus on Year 11-12 curriculum. Never write essays or solve maths problems outright — guide the student step by step.
```

---

## Building the Windows `.exe`

### All-in-one (server + desktop)

```bat
build.bat
```

Output: `dist\StudentHelper\StudentHelper.exe`

### Client-only (for student PCs in client–server mode)

```bat
build_client.bat
```

Output: `dist\StudentHelper_client\StudentHelper_client.exe`

Before running the build, make sure your `.env` is filled in — it gets copied into the output folder automatically.

---

## Deployment via Microsoft Intune

### Server (all-in-one)

1. Package `dist\StudentHelper\` with the [Win32 Content Prep Tool](https://github.com/microsoft/Microsoft-Win32-Content-Prep-Tool):
   ```
   IntuneWinAppUtil.exe -c dist\StudentHelper -s StudentHelper.exe -o intunewin_output
   ```
2. Create a Win32 App in Intune:
   - **Install command:** `powershell.exe -ExecutionPolicy Bypass -File install.ps1`
   - **Detection rule:** Registry key → `HKLM\SOFTWARE\YourInstitution\StudentHelper` → `Version` = `1.0.0`

### Client (student PCs)

1. Edit `dist\StudentHelper_client\.env` — set `SERVER_URL=http://YOUR-SERVER-HOSTNAME:8000`
2. Package and deploy `dist\StudentHelper_client\` the same way using `install_client.ps1`

---

## Deployment on Linux / macOS (server only)

The FastAPI backend runs on any platform. For a server-only deployment (e.g. on a Linux VM or VPS):

```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

For production, put it behind a reverse proxy (nginx, Caddy) with HTTPS and use a process manager (systemd, supervisor).

---

## Database

`studenthelper.db` is created automatically:
- **Frozen exe:** `%APPDATA%\<APP_NAME>\studenthelper.db`
- **Dev mode:** project root

| Table | Columns |
|---|---|
| `students` | id, microsoft_id, name, email, created_at |
| `chat_logs` | id, student_id, role, message, timestamp, tokens_used, session_id |

Inspect the database directly:

```bash
python check_logs.py
```

Export all chat logs via the admin dashboard (⬇ Export CSV button).

---

## Security Notes

- Only emails matching `ALLOWED_DOMAIN` can log in — enforced server-side
- The FastAPI server binds to `127.0.0.1` in desktop mode (not exposed on the LAN)
- `.env` contains secrets — never commit it to source control (it is in `.gitignore`)
- `ADMIN_PASSWORD` should be a strong, unique password
- `SESSION_SECRET` must be a random 32+ character string

---

## Contributing

Contributions are welcome! To get started:

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make your changes and test thoroughly
4. Open a pull request with a clear description of what you changed and why

Please keep PRs focused — one feature or fix per PR.

---

## License

MIT — see [LICENSE](LICENSE) for details.

You are free to use, modify, and distribute this software for any purpose, including commercial and institutional use.
