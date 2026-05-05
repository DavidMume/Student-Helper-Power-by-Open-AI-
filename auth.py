import os
import msal

SCOPES = ["User.Read"]


def _get_app() -> msal.PublicClientApplication:
    return msal.PublicClientApplication(
        client_id=os.environ["AZURE_CLIENT_ID"],
        authority=f"https://login.microsoftonline.com/{os.environ['AZURE_TENANT_ID']}",
    )


def build_auth_url(redirect_uri: str, state: str | None = None) -> str:
    kwargs: dict = {"scopes": SCOPES, "redirect_uri": redirect_uri}
    if state:
        kwargs["state"] = state
    return _get_app().get_authorization_request_url(**kwargs)


def acquire_token(code: str, redirect_uri: str) -> dict:
    return _get_app().acquire_token_by_authorization_code(
        code=code,
        scopes=SCOPES,
        redirect_uri=redirect_uri,
    )
