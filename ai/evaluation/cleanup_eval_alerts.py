"""Supprime les alertes de test cam-eval-* (et leurs lignes de journal). À lancer avec le venv du backend, depuis backend/ :
  venv\Scripts\python.exe ..\ai\evaluation\cleanup_eval_alerts.py
"""
from app.config import get_settings
from app.firebase_app import init_firebase
from firebase_admin import firestore

init_firebase(get_settings())
db = firestore.client()
ids = [d.id for d in db.collection("alerts").stream() if str((d.to_dict() or {}).get("cameraId", "")).startswith("cam-eval-")]
batch = db.batch()
n_logs = 0
for i in ids:
    batch.delete(db.collection("alerts").document(i))
    for lg in db.collection("alert_logs").where("incidentId", "==", i).stream():
        batch.delete(lg.reference)
        n_logs += 1
batch.commit()
print(f"supprimé : {len(ids)} alertes de test, {n_logs} lignes de journal")
print("alertes restantes :", sum(1 for _ in db.collection("alerts").stream()))
