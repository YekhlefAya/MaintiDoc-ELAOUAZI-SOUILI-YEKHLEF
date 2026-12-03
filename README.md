# Projet MaintiDoc — Livrable 2 : RAG Multimodal (Ingestion, Recherche et Contrôle d'Accès)

**Module :** IA Générative Multimodale (EMSI — Promotion 2026)  
**Enseignante :** Pr. Mariam CHERRABI  
**Équipe :** `ELAOUAZI-SOUILI-YEKHLEF` (ELAOUAZI Hafsa, SOUILI Wiam, YEKHLEF Aya)  
**Tag Git :** `v0.2-L2`

---

## 1. Modèles, Outils Utilisés et Contraintes Matérielles

Ce pipeline généralise à l'ensemble des **45 documents PDF** (`corpus/inventaire.csv`) l'approche d'extraction et d'alignement multimodal vue dans le notebook de référence (`rag_multimodal_agentique.ipynb`), en l'adaptant au cahier des charges MaintiDoc (Qdrant, OCR local, RBAC par pré-filtrage, API FastAPI et interface Streamlit).

| Composant | Outil / Modèle retenu | Version / Détail | Remplacement / Justification |
| :--- | :--- | :--- | :--- |
| Extraction PDF | `PyMuPDF` (`fitz`) | `2.2` | Conforme (extraction triée `sort=True`, tableaux, déduplication `xref`). |
| OCR local (`pdf_scanne`) | `RapidOCR` (`rapidocr-onnxruntime`) | `1.4.4` | Retenu après benchmark vs `Windows.Media.Ocr` (`1940` car. vs `1288` car.). |
| Embeddings texte | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | `sentence-transformers==6.3.0` (dim 384) | **Remplacement justifié de `BAAI/bge-m3`** : machine CPU sans GPU (8,3 Go RAM total, ~1,0 Go libre) ne permettant pas de charger `BAAI/bge-m3` (2,27 Go poids / >3,5 Go RAM FP32). Benchmarké dans `eval/benchmark_outils.csv`. |
| Encodeur texte-image | `clip-ViT-B-32-multilingual-v1` (requêtes FR) + `clip-ViT-B-32` (images) | dim 512 | Retenu pour le support multilingue français après benchmark vs `clip-ViT-B-32`. |
| Base vectorielle | `Qdrant` | `qdrant/qdrant:v1.12.5` (Docker) / `qdrant-client==1.20.0` | Conforme (repli local persistant `qdrant_storage` si Docker arrêté). |
| API & Interface | `FastAPI` + `Streamlit` | `0.141.1` / `1.68.0` | Conforme. |

**Temps d'ingestion et d'indexation mesuré sur le corpus complet (45 PDF, 2 scannés, 42 figures) :**
- Extraction PyMuPDF + OCR RapidOCR (472 éléments : 405 textes, 19 tableaux, 6 OCR, 42 figures) : **57,33 s**
- Indexation vectorielle Qdrant (`maintidoc_texte` : 430 vecteurs, `maintidoc_visuel` : 42 vecteurs) : **55,32 s**
- **Temps total :** **112,66 s** (CPU uniquement)

---

## 2. Installation (depuis un clone neuf)

```bash
git clone https://github.com/YekhlefAya/MaintiDoc-ELAOUAZI-SOUILI-YEKHLEF.git
cd MaintiDoc-ELAOUAZI-SOUILI-YEKHLEF
python -m venv .venv
.venv\Scripts\activate        # Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Lancer Qdrant via Docker Compose (optionnel : sans Docker, `qdrant-client` utilise automatiquement le stockage local persistant `qdrant_storage/`) :
```bash
docker compose up -d
```

---

## 3. Commandes d'Exécution

### Ingestion et Indexation dans Qdrant (tous les PDF)
```bash
python scripts/ingest.py --corpus corpus/
```

### Tests Automatiques de Contrôle d'Accès (RBAC)
```bash
python -m pytest tests/ -v
```

### Évaluation (20 questions : Texte seul vs Multimodal + Recall@5 & MRR@10)
```bash
python scripts/evaluer_recherche.py --questions eval/questions_test.csv --out eval/resultats_evaluation.csv
```

### Lancement de l'API FastAPI et de l'Interface Streamlit
```bash
uvicorn src.recherche.api:app --reload --port 8000
streamlit run src/recherche/app_streamlit.py
```
