import os.path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = ["https://www.googleapis.com/auth/tasks"]


def authenticate() -> Credentials:
    creds_path = "token.json"

    creds = None
    if os.path.exists(creds_path):
        creds = Credentials.from_authorized_user_file(creds_path, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                "credentials.json", SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as token:
            token.write(creds.to_json())

    return creds


def choose_tasklist(service, prompt: str) -> dict:
    """Zeigt alle Tasklists an und lässt den Nutzer eine auswählen.
    Gibt das komplette Tasklist-Objekt zurück (u.a. mit 'id')."""
    results = service.tasklists().list(maxResults=100).execute()
    lists = results.get("items", [])

    if not lists:
        print("Keine Listen gefunden")
        exit(1)

    print(prompt)
    print()
    for index, item in enumerate(lists):
        print(f"[{index}] {item['title']}")

    choice = int(input("Nummer wählen: "))
    return lists[choice]


def fetch_all_tasks(service, tasklist_id: str) -> list[dict]:
    """Holt alle Tasks einer Liste (inkl. Pagination, falls >100 Einträge)."""
    tasks = []
    page_token = None

    while True:
        results = (
            service.tasks()
            .list(
                tasklist=tasklist_id,
                showCompleted=True,
                showHidden=True,
                pageToken=page_token,
            )
            .execute()
        )
        tasks.extend(results.get("items", []))
        page_token = results.get("nextPageToken")
        if not page_token:
            break

    return tasks


def move_task(service, task: dict, source_list_id: str, target_list_id: str):
    new_task_body = {
        "title": task.get("title"),
        "notes": task.get("notes"),
        "due": task.get("due"),
        "status": task.get("status", "needsAction"),
    }
    new_task_body = {k: v for k, v in new_task_body.items() if v is not None}
    created = service.tasks().insert(tasklist=target_list_id, body=new_task_body).execute()
    service.tasks().delete(tasklist=source_list_id, task=task["id"]).execute()

    return created


def main():
    creds = authenticate()

    try:
        service = build("tasks", "v1", credentials=creds)

        source_list = choose_tasklist(service, "Von welcher Liste verschieben?")
        target_list = choose_tasklist(service, "In welche Liste verschieben?")

        if source_list["id"] == target_list["id"]:
            print("Quelle und Ziel sind identisch — Abbruch.")
            return

        tasks = fetch_all_tasks(service, source_list["id"])

        if not tasks:
            print("Keine Aufgaben in der Quellliste gefunden.")
            return

        confirm = input("Fortfahren? (j/n): ")
        if confirm.lower() != "j":
            print("Abgebrochen.")
            return

        for t in tasks:
            move_task(service, t, source_list["id"], target_list["id"])
            print(f"Verschoben: {t.get('title')}")

        print("\nFertig!")

    except HttpError as err:
        print(err)


if __name__ == "__main__":
    main()