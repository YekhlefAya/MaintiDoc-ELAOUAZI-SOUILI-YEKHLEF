from pathlib import Path
from typing import List, Dict, Any
import csv
import pymupdf
from rapidocr_onnxruntime import RapidOCR


def decouper_texte(texte: str, taille: int = 450, chevauchement: int = 75) -> List[str]:
    """Découpe un texte en passages recherchables avec chevauchement (adapté de rag_multimodal_agentique.ipynb)."""
    texte = " ".join(texte.split())
    if not texte:
        return []
    if len(texte) <= taille:
        return [texte]
    chunks = []
    debut = 0
    pas = max(1, taille - chevauchement)
    while debut < len(texte):
        extrait = texte[debut : debut + taille].strip()
        if extrait:
            chunks.append(extrait)
        if debut + taille >= len(texte):
            break
        debut += pas
    return chunks


def extraire_ocr_page(page: pymupdf.Page, ocr_engine: RapidOCR, dpi: int = 150) -> str:
    """Effectue un OCR local sur une page PDF rasterisée."""
    pix = page.get_pixmap(dpi=dpi)
    img_bytes = pix.tobytes("png")
    result, _ = ocr_engine(img_bytes)
    if not result:
        return ""
    return "\n".join([ligne[1] for ligne in result if len(ligne) >= 2])


def extraire_corpus(
    corpus_dir: str | Path = "corpus",
    images_out_dir: str | Path = "data/extracted_images",
    text_out_dir: str | Path = "data/extracted_text",
    taille_chunk: int = 450,
    chevauchement: int = 75,
) -> List[Dict[str, Any]]:
    """
    Extrait l'ensemble des PDF du corpus selon inventaire.csv.
    Adapte la logique d'extraction PyMuPDF de rag_multimodal_agentique.ipynb
    (sort=True, déduplication xref via images_vues, détection des pages sans texte + OCR local)
    à tous les documents des deux familles MaintiDoc.
    """
    corpus_path = Path(corpus_dir)
    inventaire_path = corpus_path / "inventaire.csv"
    out_img_path = Path(images_out_dir)
    out_txt_path = Path(text_out_dir)
    out_img_path.mkdir(parents=True, exist_ok=True)
    out_txt_path.mkdir(parents=True, exist_ok=True)

    if not inventaire_path.is_file():
        raise FileNotFoundError(f"Inventaire introuvable : {inventaire_path}")

    ocr_engine = RapidOCR()
    elements: List[Dict[str, Any]] = []

    with open(inventaire_path, "r", encoding="utf-8") as f:
        lecteur = csv.DictReader(f)
        for row in lecteur:
            doc_id = row["document_id"].strip()
            titre = row["titre"].strip()
            fichier_rel = row["fichier"].strip()
            version = row["version"].strip()
            equipement_id = row["equipement_id"].strip()
            famille = row["famille_equipement"].strip()
            fmt = row["format"].strip()
            groupes = [g.strip() for g in row["groupe_acces"].split(";") if g.strip()]

            pdf_path = corpus_path / fichier_rel
            if not pdf_path.is_file():
                continue

            doc_txt_dir = out_txt_path / doc_id
            doc_txt_dir.mkdir(parents=True, exist_ok=True)
            pages_sans_texte = []

            with pymupdf.open(pdf_path) as doc:
                for page_idx, page in enumerate(doc, start=1):
                    # Extraction triée comme dans rag_multimodal_agentique.ipynb
                    texte_natif = page.get_text("text", sort=True).strip()
                    if fmt == "pdf_scanne" or not texte_natif:
                        pages_sans_texte.append(page_idx)
                        texte_page = extraire_ocr_page(page, ocr_engine)
                        type_el = "ocr"
                    else:
                        texte_page = texte_natif
                        type_el = "texte"

                    fichier_texte = doc_txt_dir / f"page_{page_idx:03d}.txt"
                    fichier_texte.write_text(texte_page, encoding="utf-8")

                    for chunk_idx, chunk in enumerate(
                        decouper_texte(texte_page, taille=taille_chunk, chevauchement=chevauchement),
                        start=1,
                    ):
                        elements.append(
                            {
                                "document_id": doc_id,
                                "titre": titre,
                                "version": version,
                                "page": page_idx,
                                "element_id": f"{doc_id}_p{page_idx}_{type_el}_{chunk_idx}",
                                "type_element": type_el,
                                "equipement_id": equipement_id,
                                "famille": famille,
                                "groupes_acces": groupes,
                                "contenu": chunk,
                                "image_path": None,
                                "fichier_pdf": str(pdf_path),
                                "source": str(fichier_texte),
                            }
                        )

                    # Extraction des tableaux si détectés par PyMuPDF
                    try:
                        tables = page.find_tables()
                        for tab_idx, tab in enumerate(tables.tables, start=1):
                            lignes_tab = [" | ".join(str(c or "").strip() for c in r) for r in tab.extract()]
                            contenu_tab = "\n".join(l for l in lignes_tab if l.strip())
                            if contenu_tab:
                                elements.append(
                                    {
                                        "document_id": doc_id,
                                        "titre": titre,
                                        "version": version,
                                        "page": page_idx,
                                        "element_id": f"{doc_id}_p{page_idx}_tab_{tab_idx}",
                                        "type_element": "tableau",
                                        "equipement_id": equipement_id,
                                        "famille": famille,
                                        "groupes_acces": groupes,
                                        "contenu": contenu_tab,
                                        "image_path": None,
                                        "fichier_pdf": str(pdf_path),
                                        "source": str(fichier_texte),
                                    }
                                )
                    except Exception:
                        pass

                    # Extraction et déduplication xref des images (images_vues) comme dans le notebook
                    images_vues = set()
                    for image_info in page.get_images(full=True):
                        xref = image_info[0]
                        if xref in images_vues:
                            continue
                        images_vues.add(xref)

                        try:
                            img_data = doc.extract_image(xref)
                            if not img_data:
                                continue
                            ext = img_data.get("ext", "png")
                            img_name = f"{doc_id}_p{page_idx:03d}_img_{xref}.{ext}"
                            img_file = out_img_path / img_name
                            img_file.write_bytes(img_data["image"])

                            elements.append(
                                {
                                    "document_id": doc_id,
                                    "titre": titre,
                                    "version": version,
                                    "page": page_idx,
                                    "element_id": f"{doc_id}_p{page_idx}_fig_{xref}",
                                    "type_element": "figure",
                                    "equipement_id": equipement_id,
                                    "famille": famille,
                                    "groupes_acces": groupes,
                                    "contenu": f"Figure extraite de {doc_id} ({titre}) page {page_idx}",
                                    "image_path": str(img_file),
                                    "fichier_pdf": str(pdf_path),
                                    "source": str(img_file),
                                }
                            )
                        except Exception:
                            continue

    return elements
