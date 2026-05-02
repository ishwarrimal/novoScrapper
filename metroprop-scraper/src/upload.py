import json
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, firestore

load_dotenv()

KEY_PATH   = os.getenv("FIREBASE_KEY_PATH", "serviceAccountKey.json")
COLLECTION = "properties"
INPUT      = os.path.join(os.path.dirname(__file__), "..", "data", "copy_properties.json")

cred = credentials.Certificate(KEY_PATH)
firebase_admin.initialize_app(cred)
db = firestore.client()


def upload(data: list):
    batch = db.batch()

    for prop in data:
        doc = dict(prop)
        # Convert ISO strings to datetime for Firestore Timestamps
        for key in ("createdAt", "updatedAt"):
            if doc.get(key):
                doc[key] = datetime.fromisoformat(doc[key])

        batch.set(db.collection(COLLECTION).document(), doc)

    batch.commit()
    print(f"Done! Uploaded {len(data)} properties to '{COLLECTION}'.")


if __name__ == "__main__":
    with open(INPUT, "r", encoding="utf-8") as f:
        data = json.load(f)

    print(f"Uploading {len(data)} properties...")
    upload(data)
