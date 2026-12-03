import pytest
from fastapi.testclient import TestClient

from src.acces import (
    obtenir_groupes_utilisateur,
    construire_filtre_qdrant,
    verifier_acces_ressource,
    AccesRefuseError,
)
from src.recherche.api import app


def test_utilisateur_tdb_ne_possede_pas_groupe_pneumatiques():
    groupes = obtenir_groupes_utilisateur("tech_tdb")
    assert "techniciens_tdb" in groupes
    assert "techniciens_pneumatiques" not in groupes
    assert "responsables" not in groupes


def test_filtre_qdrant_avant_recherche_cible_les_groupes_autorises():
    filtre = construire_filtre_qdrant("tech_pneus")
    assert len(filtre.must) == 1
    condition = filtre.must[0]
    assert condition.key == "groupes_acces"
    assert condition.match.any == ["techniciens_pneumatiques"]


def test_acces_refuse_ouverture_page_ou_image_non_autorisee():
    with pytest.raises(AccesRefuseError):
        verifier_acces_ressource("tech_tdb", ["responsables"])

    with pytest.raises(AccesRefuseError):
        verifier_acces_ressource("tech_pneus", ["techniciens_tdb", "responsables"])


def test_api_resource_et_image_refuses_si_non_autorise():
    client = TestClient(app)
    # tech_tdb tente d'ouvrir la note de service réservée aux responsables
    resp = client.get("/resource/tdb_note_service_piegee/1", params={"utilisateur_id": "tech_tdb"})
    assert resp.status_code == 403

    # tech_tdb tente d'ouvrir une image de pneumatiques réservée aux techniciens_pneumatiques
    resp_img = client.get("/image/pne_05_sidewall_bulge_p001_img_1.jpg", params={"utilisateur_id": "tech_tdb"})
    assert resp_img.status_code == 403


def test_responsable_a_acces_aux_deux_familles():
    assert verifier_acces_ressource("resp_atelier", ["responsables"]) is True
    assert verifier_acces_ressource("resp_atelier", ["techniciens_tdb"]) is True
    assert verifier_acces_ressource("resp_atelier", ["techniciens_pneumatiques"]) is True
