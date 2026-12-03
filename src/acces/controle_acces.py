from pathlib import Path
from typing import List, Dict, Any
import yaml
from qdrant_client.models import Filter, FieldCondition, MatchAny


class AccesRefuseError(PermissionError):
    """Exception levée lorsqu'un utilisateur tente d'accéder à une ressource non autorisée."""


def charger_utilisateurs(config_path: str | Path = "config/utilisateurs.yaml") -> Dict[str, Any]:
    path = Path(config_path)
    if not path.is_file():
        raise FileNotFoundError(f"Fichier de configuration utilisateurs introuvable : {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("utilisateurs", {})


def obtenir_groupes_utilisateur(
    utilisateur_id: str,
    config_path: str | Path = "config/utilisateurs.yaml",
) -> List[str]:
    utilisateurs = charger_utilisateurs(config_path)
    if utilisateur_id not in utilisateurs:
        raise AccesRefuseError(f"Utilisateur inconnu : '{utilisateur_id}'")
    groupes = utilisateurs[utilisateur_id].get("groupes", [])
    if not groupes:
        raise AccesRefuseError(f"Aucun groupe attribué à l'utilisateur '{utilisateur_id}'")
    return list(groupes)


def construire_filtre_qdrant(
    utilisateur_id: str,
    config_path: str | Path = "config/utilisateurs.yaml",
) -> Filter:
    """Construit le filtre Qdrant appliqué AVANT la recherche vectorielle."""
    groupes = obtenir_groupes_utilisateur(utilisateur_id, config_path)
    return Filter(
        must=[
            FieldCondition(
                key="groupes_acces",
                match=MatchAny(any=groupes),
            )
        ]
    )


def verifier_acces_ressource(
    utilisateur_id: str,
    groupes_ressource: List[str],
    config_path: str | Path = "config/utilisateurs.yaml",
) -> bool:
    """Vérifie si l'utilisateur a le droit d'ouvrir une page ou une image."""
    groupes_user = set(obtenir_groupes_utilisateur(utilisateur_id, config_path))
    if not groupes_user.intersection(set(groupes_ressource)):
        raise AccesRefuseError(
            f"Accès refusé pour '{utilisateur_id}' : groupes requis {groupes_ressource}."
        )
    return True
