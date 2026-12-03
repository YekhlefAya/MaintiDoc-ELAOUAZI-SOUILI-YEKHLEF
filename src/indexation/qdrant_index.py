import gc
import os
import uuid
from typing import List, Dict, Any
from PIL import Image
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer

COLLECTION_TEXTE = "maintidoc_texte"
COLLECTION_VISUEL = "maintidoc_visuel"

DEFAULT_TEXT_MODEL = os.getenv(
    "TEXT_MODEL_NAME",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
DEFAULT_VISION_IMAGE_MODEL = os.getenv(
    "VISION_IMAGE_MODEL_NAME",
    "sentence-transformers/clip-ViT-B-32",
)


def obtenir_client_qdrant() -> QdrantClient:
    """Retourne un client Qdrant (serveur HTTP si actif, sinon stockage local persistant)."""
    host = os.getenv("QDRANT_HOST", "localhost")
    port = int(os.getenv("QDRANT_PORT", "6333"))
    try:
        client = QdrantClient(host=host, port=port, timeout=2.0)
        client.get_collections()
        return client
    except Exception:
        path = os.getenv("QDRANT_PATH", "qdrant_storage")
        return QdrantClient(path=path)


def indexer_elements(
    elements: List[Dict[str, Any]],
    client: QdrantClient | None = None,
    text_model_name: str = DEFAULT_TEXT_MODEL,
    vision_image_model_name: str = DEFAULT_VISION_IMAGE_MODEL,
) -> Dict[str, int]:
    """Indexe les éléments textuels et visuels (CLIP) dans deux collections Qdrant."""
    if client is None:
        client = obtenir_client_qdrant()

    el_texte = [e for e in elements if e["type_element"] in ("texte", "ocr", "tableau")]
    el_visuel = [e for e in elements if e["type_element"] == "figure" and e.get("image_path")]

    # 1. Index textuel (un modèle chargé à la fois pour économiser la RAM)
    text_model = SentenceTransformer(text_model_name)
    dim_texte = text_model.get_sentence_embedding_dimension()
    if client.collection_exists(COLLECTION_TEXTE):
        client.delete_collection(COLLECTION_TEXTE)
    client.create_collection(
        collection_name=COLLECTION_TEXTE,
        vectors_config=VectorParams(size=dim_texte, distance=Distance.COSINE),
    )

    if el_texte:
        contenus = [e["contenu"] for e in el_texte]
        vecteurs = text_model.encode(contenus, normalize_embeddings=True, batch_size=32)
        points = []
        for e, vec in zip(el_texte, vecteurs):
            pid = str(uuid.uuid5(uuid.NAMESPACE_DNS, e["element_id"]))
            points.append(PointStruct(id=pid, vector=vec.tolist(), payload=e))
        for i in range(0, len(points), 100):
            client.upsert(collection_name=COLLECTION_TEXTE, points=points[i : i + 100])

    del text_model
    gc.collect()

    # 2. Index visuel (CLIP ViT-B-32, 512 dim)
    vision_model = SentenceTransformer(vision_image_model_name)
    dim_visuel = 512
    if client.collection_exists(COLLECTION_VISUEL):
        client.delete_collection(COLLECTION_VISUEL)
    client.create_collection(
        collection_name=COLLECTION_VISUEL,
        vectors_config=VectorParams(size=dim_visuel, distance=Distance.COSINE),
    )

    if el_visuel:
        points_v = []
        for e in el_visuel:
            with Image.open(e["image_path"]) as img:
                vec = vision_model.encode(img.convert("RGB"), normalize_embeddings=True)
            pid = str(uuid.uuid5(uuid.NAMESPACE_DNS, e["element_id"]))
            points_v.append(PointStruct(id=pid, vector=vec.tolist(), payload=e))
        for i in range(0, len(points_v), 50):
            client.upsert(collection_name=COLLECTION_VISUEL, points=points_v[i : i + 50])

    del vision_model
    gc.collect()

    return {"texte_indexes": len(el_texte), "images_indexees": len(el_visuel)}
