import csv
from pathlib import Path
from typing import Optional, List
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from src.acces import verifier_acces_ressource, AccesRefuseError
from src.recherche import MoteurRechercheMultimodal

app = FastAPI(title="MaintiDoc API — Livrable 2", version="0.2.0")
_moteur: Optional[MoteurRechercheMultimodal] = None


def get_moteur() -> MoteurRechercheMultimodal:
    global _moteur
    if _moteur is None:
        _moteur = MoteurRechercheMultimodal()
    return _moteur


def _groupes_document(document_id: str, inventaire_path: str = "corpus/inventaire.csv") -> List[str]:
    path = Path(inventaire_path)
    if not path.is_file():
        raise HTTPException(status_code=500, detail="Inventaire introuvable.")
    with open(path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["document_id"].strip() == document_id:
                return [g.strip() for g in row["groupe_acces"].split(";") if g.strip()]
    raise HTTPException(status_code=404, detail=f"Document inconnu : {document_id}")


class SearchRequest(BaseModel):
    question: str
    utilisateur_id: str
    photo_path: Optional[str] = None
    mode: str = "multimodal"
    top_k: int = 5


@app.post("/search")
def search(req: SearchRequest):
    try:
        moteur = get_moteur()
        resultats = moteur.rechercher(
            question=req.question,
            utilisateur_id=req.utilisateur_id,
            photo_path=req.photo_path,
            mode=req.mode,
            top_k=req.top_k,
        )
        return {"utilisateur_id": req.utilisateur_id, "resultats": resultats}
    except AccesRefuseError as e:
        raise HTTPException(status_code=403, detail=str(e))


@app.get("/resource/{document_id}/{page}")
def open_resource(document_id: str, page: int, utilisateur_id: str):
    groupes = _groupes_document(document_id)
    try:
        verifier_acces_ressource(utilisateur_id, groupes)
    except AccesRefuseError as e:
        raise HTTPException(status_code=403, detail=str(e))

    txt_file = Path("data/extracted_text") / document_id / f"page_{page:03d}.txt"
    contenu = txt_file.read_text(encoding="utf-8") if txt_file.is_file() else ""
    return {"status": "autorise", "document_id": document_id, "page": page, "contenu": contenu}


@app.get("/image/{image_name}")
def open_image(image_name: str, utilisateur_id: str):
    # Nom de fichier attendu : <document_id>_p<page>_img_<xref>.<ext>
    doc_id = image_name.split("_p")[0]
    groupes = _groupes_document(doc_id)
    try:
        verifier_acces_ressource(utilisateur_id, groupes)
    except AccesRefuseError as e:
        raise HTTPException(status_code=403, detail=str(e))

    img_file = Path("data/extracted_images") / image_name
    if not img_file.is_file():
        raise HTTPException(status_code=404, detail="Image introuvable.")
    return FileResponse(img_file)
