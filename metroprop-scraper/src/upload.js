const admin = require("firebase-admin");
const serviceAccount = require("../serviceAccountKey.json");
const data = require("../data/copy_properties.json");

admin.initializeApp({
  credential: admin.credential.cert(serviceAccount),
});

const db = admin.firestore();
const COLLECTION = "properties";

async function upload() {
  console.log(`Uploading ${data.length} properties to '${COLLECTION}'...`);
  const batch = db.batch();

  for (const prop of data) {
    const doc = { ...prop };
    if (doc.createdAt) doc.createdAt = new Date(doc.createdAt);
    if (doc.updatedAt) doc.updatedAt = new Date(doc.updatedAt);
    batch.set(db.collection(COLLECTION).doc(), doc);
  }

  await batch.commit();
  console.log(`Done! Uploaded ${data.length} properties.`);
  process.exit(0);
}

upload().catch((err) => {
  console.error(err);
  process.exit(1);
});
