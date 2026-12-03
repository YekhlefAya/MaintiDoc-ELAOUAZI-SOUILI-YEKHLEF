from .qdrant_index import (
    obtenir_client_qdrant,
    indexer_elements,
    COLLECTION_TEXTE,
    COLLECTION_VISUEL,
)

__all__ = [
    "obtenir_client_qdrant",
    "indexer_elements",
    "COLLECTION_TEXTE",
    "COLLECTION_VISUEL",
]
