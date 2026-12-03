import os
from typing import List, Dict, Any, Optional
from pathlib import Path
from PIL import Image
from sentence_transformers import SentenceTransformer

from src.acces import construire_filtre_qdrant
from src.indexation import obtenir_client_qdrant, COLLECTION_TEXTE, COLLECTION_VISUEL


def fusion_rrf(listes: List[List[Dict[str, Any]]], k_rrf: int = 60, top_k: int = 5) -> List[Dict[str, Any]]:
    """Fusionne plusieurs listes classées via Reciprocal Rank Fusion (RRF)."""
    scores: Dict[str, float] = {}
    items: Dict[str, Dict[str, Any]] = {}

    for liste in listes:
        for rang, item in enumerate(liste, start=1):
            eid = item["element_id"]
            scores[eid] = scores.get(eid, 0.0) + 1.0 / (k_rrf + rang)
            if eid not in items:
                items[eid] = dict(item)

    classes = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    resultats = []
    for eid, score_rrf in classes[:top_k]:
        res = items[eid]
        res["score"] = round(score_rrf, 6)
        resultats.append(res)
    return resultats


class MoteurRechercheMultimodal:
    def __init__(
        self,
        text_model_name: str | None = None,
        vision_text_model_name: str | None = None,
        vision_image_model_name: str | None = None,
        config_utilisateurs: str = "config/utilisateurs.yaml",
    ):
        self.text_model_name = text_model_name or os.getenv(
            "TEXT_MODEL_NAME",
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        )
        self.vision_text_model_name = vision_text_model_name or os.getenv(
            "VISION_MODEL_NAME",
            "sentence-transformers/clip-ViT-B-32-multilingual-v1",
        )
        self.vision_image_model_name = vision_image_model_name or os.getenv(
            "VISION_IMAGE_MODEL_NAME",
            "sentence-transformers/clip-ViT-B-32",
        )
        self.client = obtenir_client_qdrant()
        self.text_model = SentenceTransformer(self.text_model_name)
        self.vision_text_model = SentenceTransformer(self.vision_text_model_name)
        self.vision_image_model = SentenceTransformer(self.vision_image_model_name)
        self.config_utilisateurs = config_utilisateurs

    def _query_qdrant(self, collection: str, vector: List[float], filtre, limit: int = 10) -> List[Dict[str, Any]]:
        res = self.client.query_points(
            collection_name=collection,
            query=vector,
            query_filter=filtre,
            limit=limit,
            with_payload=True,
        )
        sortie = []
        for pt in res.points:
            payload = dict(pt.payload or {})
            payload["score"] = round(float(pt.score), 6)
            sortie.append(payload)
        return sortie

    def rechercher(
        self,
        question: str,
        utilisateur_id: str,
        photo_path: Optional[str | Path] = None,
        mode: str = "multimodal",
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        Exécute la recherche avec filtrage par groupe AVANT interrogation Qdrant.
        mode: 'texte' (texte seul) ou 'multimodal' (texte + visuel + photo fusionnés RRF).
        """
        filtre = construire_filtre_qdrant(utilisateur_id, self.config_utilisateurs)

        vec_texte = self.text_model.encode(question, normalize_embeddings=True).tolist()
        res_texte = self._query_qdrant(COLLECTION_TEXTE, vec_texte, filtre, limit=max(10, top_k))

        if mode == "texte":
            return res_texte[:top_k]

        listes = [res_texte]

        vec_vis_txt = self.vision_text_model.encode(question, normalize_embeddings=True).tolist()
        res_vis_txt = self._query_qdrant(COLLECTION_VISUEL, vec_vis_txt, filtre, limit=max(10, top_k))
        listes.append(res_vis_txt)

        if photo_path is not None and Path(photo_path).is_file():
            with Image.open(photo_path) as img:
                vec_photo = self.vision_image_model.encode(img.convert("RGB"), normalize_embeddings=True).tolist()
            res_photo = self._query_qdrant(COLLECTION_VISUEL, vec_photo, filtre, limit=max(10, top_k))
            listes.append(res_photo)

        return fusion_rrf(listes, top_k=top_k)
