from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow


BASE_DIR = Path(__file__).resolve().parent

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send"
]


def autorizar_gmail():

    flow = InstalledAppFlow.from_client_secrets_file(
        str(BASE_DIR / "credentials.json"),
        SCOPES
    )

    credenciais = flow.run_local_server(
        port=0,
        open_browser=False,
        access_type="offline",
        prompt="consent select_account",
        login_hint="suporteanota@gmail.com"
    )
    with open(
        BASE_DIR / "token.json",
        "w",
        encoding="utf-8"
    ) as arquivo:

        arquivo.write(credenciais.to_json())

    print("Gmail autorizado com sucesso!")


if __name__ == "__main__":
    autorizar_gmail()