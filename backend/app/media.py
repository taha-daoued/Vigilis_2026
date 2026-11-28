"""Vidéos des témoins : fichiers sur le disque du serveur, hors de Git et hors du cloud.

Interface séparée pour pouvoir déplacer les fichiers vers un stockage en ligne sans réécrire les routes.
Chaque vidéo a une fiche (type MIME, date d'expiration). La suppression ne dépend pas de Firestore.
"""
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator

ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")  # l'identifiant devient un nom de fichier : rien d'autre n'est accepté


class TooLarge(Exception):
    pass


class NotVideo(Exception):
    pass


def sniff(head: bytes) -> str | None:
    """Type réel d'après les premiers octets (on ne fait pas confiance à l'en-tête envoyé par le navigateur)."""
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return "video/webm"
    if head[4:8] == b"ftyp":
        return "video/quicktime" if head[8:12] == b"qt  " else "video/mp4"
    return None


class VideoStore:
    def __init__(self, root: Path):
        self.root = Path(root)

    def _paths(self, video_id: str) -> tuple[Path, Path]:
        if not ID_RE.match(video_id):
            raise ValueError("identifiant invalide")
        return self.root / f"{video_id}.video", self.root / f"{video_id}.json"

    async def save(self, video_id: str, chunks: AsyncIterator[bytes], max_bytes: int, expires_at: datetime | None) -> tuple[int, str]:
        """Écrit au fil de la réception ; s'arrête dès que la taille est dépassée. Aucun fichier partiel ne reste."""
        video, meta = self._paths(video_id)
        self.root.mkdir(parents=True, exist_ok=True)
        part = self.root / f"{video_id}.{uuid.uuid4().hex}.part"
        size, head = 0, b""
        try:
            with part.open("wb") as out:
                async for chunk in chunks:
                    size += len(chunk)
                    if size > max_bytes:
                        raise TooLarge
                    if len(head) < 12:
                        head += chunk[: 12 - len(head)]
                    out.write(chunk)
            mime = sniff(head)
            if mime is None:
                raise NotVideo
            os.replace(part, video)
        finally:
            part.unlink(missing_ok=True)
        meta.write_text(json.dumps({"mime": mime, "expiresAt": expires_at.isoformat() if expires_at else None}), encoding="utf-8")
        return size, mime

    def get(self, video_id: str, now: datetime) -> tuple[Path, str] | None:
        """(fichier, type MIME), ou None s'il n'existe pas ou a expiré (il est alors supprimé)."""
        video, meta = self._paths(video_id)
        if not video.is_file() or not meta.is_file():
            return None
        info = json.loads(meta.read_text(encoding="utf-8"))
        if info["expiresAt"] and datetime.fromisoformat(info["expiresAt"]) <= now:
            self.delete(video_id)
            return None
        return video, info["mime"]

    def set_expiry(self, video_id: str, expires_at: datetime | None) -> None:
        _, meta = self._paths(video_id)
        if meta.is_file():
            info = json.loads(meta.read_text(encoding="utf-8"))
            info["expiresAt"] = expires_at.isoformat() if expires_at else None
            meta.write_text(json.dumps(info), encoding="utf-8")

    def delete(self, video_id: str) -> None:
        for p in self._paths(video_id):
            p.unlink(missing_ok=True)

    def purge(self, now: datetime | None = None) -> int:
        """Supprime les vidéos expirées. Renvoie leur nombre."""
        now = now or datetime.now(timezone.utc)
        ids = [m.stem for m in self.root.glob("*.json")] if self.root.is_dir() else []
        return sum(1 for i in ids if ID_RE.match(i) and (self.root / f"{i}.video").is_file() and self.get(i, now) is None)
