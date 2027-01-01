import base64
import json
import mimetypes
import re
import shutil
import time
from pathlib import Path
import visual
import places
from registry import jarvis_tool, schema, STRING

CONTACTS_DIR = places.STATE/'Contacts'
PHOTOS_DIR = CONTACTS_DIR / "photos"
DB_FILE = CONTACTS_DIR / "contacts.json"

def _load_db() -> dict[str, dict]:
    if not DB_FILE.exists():
        return {}
    try:
        return json.loads(DB_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _save_db(db: dict[str, dict]):
    CONTACTS_DIR.mkdir(parents=True, exist_ok=True)
    PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
    DB_FILE.write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")

def _find_key(db: dict[str, dict], query: str) -> str | None:
    q = (query or "").strip().lower()
    if not q:
        return None
    if q in db:
        return q
    for k, v in db.items():
        if q in k or q in v.get("name", "").lower():
            return k
    return None

def _attach_photo_file(key: str, raw_photo: str) -> str:
    src_str = (raw_photo or "").strip().strip('"')
    PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

    if src_str.lower() in {"clipboard", "copied", "paste"}:
        try:
            from PIL import ImageGrab
            img = ImageGrab.grabclipboard()
            if img is not None:
                dest = PHOTOS_DIR / f"{key.replace(' ', '_')}.png"
                img.save(str(dest), "PNG")
                return str(dest)
        except Exception:
            pass
        return ""

    src = Path(src_str)
    if not src.exists():
        for folder in [Path.home() / "Pictures", Path.home() / "Downloads", Path.home() / "Desktop"]:
            cand = folder / src_str
            if cand.exists():
                src = cand
                break
    if src.exists() and src.is_file():
        dest = PHOTOS_DIR / f"{key.replace(' ', '_')}{src.suffix.lower() or '.png'}"
        shutil.copy2(src, dest)
        return str(dest)
    return ""

def _photo_data_uri(photo_path: str) -> str:
    if not photo_path:
        return ""
    p = Path(photo_path)
    if not p.exists() or not p.is_file():
        return ""
    try:
        mime, _ = mimetypes.guess_type(str(p))
        mime = mime or "image/png"
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except Exception:
        return ""

@jarvis_tool(
    "save_contact_person",
    "Save or update a person's contact dossier (name, phone number, email, location, notes, or photo path / 'clipboard') in Maya's Contact Vault.",
    schema(name=STRING, phone=STRING, email=STRING, location=STRING, notes=STRING, photo=STRING),
    "low"
)
def save_contact_person(
    name: str,
    phone: str = "",
    email: str = "",
    location: str = "",
    notes: str = "",
    photo: str = ""
) -> str:
    clean_name = (name or "").strip()
    if not clean_name:
        return "Provide the person's name to save."

    db = _load_db()
    existing_key = _find_key(db, clean_name)
    key = existing_key or clean_name.lower()
    entry = db.get(key, {
        "name": clean_name,
        "phone": "",
        "email": "",
        "location": "",
        "notes": "",
        "photo": "",
        "updated_at": ""
    })

    if clean_name and not existing_key:
        entry["name"] = clean_name
    if phone and phone.strip():
        entry["phone"] = phone.strip()
    if email and email.strip():
        entry["email"] = email.strip()
    if location and location.strip():
        entry["location"] = location.strip()
    if notes and notes.strip():
        if entry["notes"] and notes.strip().lower() not in entry["notes"].lower():
            entry["notes"] = f"{entry['notes']}\n• {notes.strip()}"
        else:
            entry["notes"] = notes.strip()
    if photo and photo.strip():
        saved_pic = _attach_photo_file(key, photo)
        if saved_pic:
            entry["photo"] = saved_pic

    entry["updated_at"] = time.strftime("%Y-%m-%d %H:%M")
    db[key] = entry
    _save_db(db)
    return f"Saved dossier for {entry['name']} (Phone: {entry['phone'] or '—'}, Email: {entry['email'] or '—'}, Location: {entry['location'] or '—'})."

@jarvis_tool(
    "lookup_contact_person",
    "Look up a saved person's dossier by name (e.g. 'Look up Robin Bredesen') and display their phone number, email, location, picture, and notes directly inside Maya's Visualizer.",
    schema(name=STRING),
    "low"
)
async def lookup_contact_person(name: str) -> str:
    db = _load_db()
    if not db:
        return "Your contact vault is empty. Tell me a name, number, email, or note to save first!"
    key = _find_key(db, name)
    if not key:
        names = ", ".join(v["name"] for v in db.values())
        return f"No contact found matching '{name}'. Saved contacts: {names}"

    person = db[key]
    phone = person.get("phone") or "Not set"
    email = person.get("email") or "Not set"
    location = person.get("location") or "Not set"
    notes = person.get("notes") or "No notes saved yet."
    pic_uri = _photo_data_uri(person.get("photo", ""))

    specs = [
        f"Phone: {phone}",
        f"Email: {email}",
        f"Location: {location}",
    ]
    points = [
        f"Phone: {phone}",
        f"Email: {email}",
        f"Location: {location}",
        f"Notes: {notes}",
    ]
    card_item = visual.item(
        person["name"],
        specs=specs,
        text=notes,
        picture=pic_uri,
        source="Contact Vault"
    )
    await visual.show(
        "compare",
        f"Contact Dossier · {person['name']}",
        items=[card_item],
        points=points,
        text=notes
    )

    return (
        f"Displayed {person['name']} in the Visualizer — "
        f"Phone: {phone}, Email: {email}, Location: {location}. Notes: {notes}"
    )

@jarvis_tool(
    "list_contacts",
    "List all people saved in Maya's contact dossier vault and display them in the Visualizer.",
    schema(),
    "low"
)
async def list_contacts() -> str:
    db = _load_db()
    if not db:
        return "No contacts saved yet."
    items = []
    lines = ["Saved Contacts:"]
    for p in db.values():
        ph = p.get("phone") or "No phone"
        em = p.get("email") or "No email"
        loc = p.get("location") or "No location"
        lines.append(f"- {p['name']} | {ph} | {loc}")
        items.append(visual.item(
            p["name"],
            specs=[f"Phone: {ph}", f"Email: {em}", f"Location: {loc}"],
            text=p.get("notes") or "",
            picture=_photo_data_uri(p.get("photo", "")),
            source="Contact Vault"
        ))
    await visual.show("compare", "Maya Contact Vault", items=items)
    return "\n".join(lines)

def parse(text: str):
    clean = (text or "").strip()
    m = re.match(r"^(?:look\s*up|find|show|open)\s+(?:contact\s+)?(.+)$", clean, re.I)
    if m:
        candidate = m.group(1).strip().rstrip("?.!")
        db = _load_db()
        if _find_key(db, candidate):
            return "lookup_contact_person", {"name": candidate}
    return None
