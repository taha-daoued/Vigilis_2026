"""Journal d'audit : filtres, tri et découpage en pages, faits par le serveur.

Le navigateur ne reçoit que la page affichée (25 lignes par défaut) au lieu des 500 lignes à chaque rafraîchissement.
La recherche porte sur la fenêtre des entrées les plus récentes tenue par le serveur (voir app/cache.py) : avec la copie en
mémoire, changer de page ne coûte aucune lecture Firestore supplémentaire.
"""
from app.models import LogQuery

LOG_WINDOW = 500  # nombre d'entrées récentes consultables

# Mêmes libellés que l'interface (web/src/lib/format.ts), pour que la recherche trouve ce que l'administrateur voit.
KIND_LABEL = {
    "detection": "Détection", "sos": "SOS reçu", "prise_en_charge": "Prise en charge", "cloture": "Clôture",
    "resolution": "Résolution", "reouverture": "Réouverture", "panne_camera": "Panne caméra simulée",
    "retablissement": "Rétablissement caméra", "reinitialisation": "Réinitialisation", "situation": "Situation SOS",
    "signalement": "Signalement témoin", "video_consultee": "Vidéo consultée", "verification": "Vérification",
    "consentement": "Consentement", "analyse_ia": "Analyse IA",
}
TYPE_LABEL = {"violence": "Violence", "chute": "Chute / malaise", "sos": "SOS", "vol": "Vol", "incendie": "Incendie", "autre": "Autre"}


def _order_key(row: dict):
    # clôture et résolution ont la même heure : la résolution vient après. L'identifiant rend l'ordre stable d'une page à l'autre.
    return (row["at"], row["kind"] == "resolution", str(row["id"]))


def search_logs(logs: list[dict], alerts: list[dict], query: LogQuery) -> dict:
    """Renvoie {items, total, page, pageSize, actors}. Une page au-delà de la fin est ramenée à la dernière."""
    types = {a["id"]: a["type"] for a in alerts}
    needle = (query.q or "").strip().lower()

    def keep(row: dict) -> bool:
        incident_type = types.get(row.get("incidentId"))
        if query.incident_id and row.get("incidentId") != query.incident_id:
            return False
        if query.actor and row["actor"] != query.actor:
            return False
        if query.kind and row["kind"] != query.kind:
            return False
        if query.incident_type and incident_type != query.incident_type:
            return False
        if query.since and row["at"] < query.since:
            return False
        if query.until and row["at"] > query.until:
            return False
        if needle:
            text = (f"{row['action']} {row['actor']} {row.get('incidentId') or ''} "
                    f"{KIND_LABEL.get(row['kind'], row['kind'])} {TYPE_LABEL.get(incident_type, '')}")
            return needle in text.lower()
        return True

    rows = sorted((r for r in logs if keep(r)), key=_order_key, reverse=query.order == "desc")
    total = len(rows)
    page = min(query.page, max(1, -(-total // query.page_size)))
    start = (page - 1) * query.page_size
    items = [{**r, "incidentType": types.get(r.get("incidentId"))} for r in rows[start:start + query.page_size]]
    return {"items": items, "total": total, "page": page, "pageSize": query.page_size,
            "actors": sorted({r["actor"] for r in logs})}
