# Veille Technologique : Bonnes Pratiques RAG Multimodal (MaintiDoc)

**Équipe :** `ELAOUAZI-SOUILI-YEKHLEF`  
**Période de veille :** 1er – 3 décembre 2026  

## 1. Méthode de veille
L'équipe a formulé quatre questions structurantes pour guider l'architecture du Livrable 2 :
1. Comment segmenter des fiches techniques de maintenance (sections, tableaux, figures) sans perdre le contexte ?
2. Comment combiner efficacement recherche textuelle multilingue et recherche visuelle sur des photographies d'atelier ?
3. Où et comment appliquer le contrôle d'accès documentaire pour garantir zéro fuite d'information ?
4. Quelles métriques objectives (Recall@5, MRR@10) utiliser pour valider le moteur de recherche avant la phase VLM ?

Les recherches ont été menées sur arXiv, la documentation officielle de Qdrant, LlamaIndex, Pinecone et Evidently AI, avec vérification systématique de chaque lien et lecture des sources primaires.

---

## 2. Fiches thématiques

### Fiche 1 : Découpage des documents (Chunking)
- **Problème résolu :** Éviter de couper une procédure de sécurité ou un tableau de symptômes au milieu d'une phrase tout en respectant la fenêtre d'attention des modèles d'embeddings.
- **Approches courantes :** Découpage à taille fixe (caractères/tokens) avec chevauchement (overlap) vs découpage sémantique/structurel par titres et paragraphes [S4].
- **Avantages et limites :** Le découpage fixe avec chevauchement est simple, rapide et déterministe, mais peut scinder un tableau ; le découpage structurel préserve mieux le sens mais reste sensible aux erreurs de mise en page PDF/OCR.
- **Décision pour MaintiDoc :** Nous retenons un découpage de **450 caractères avec chevauchement de 75 caractères** (`decouper_texte`) complété par l'extraction dédiée des **tableaux** (`find_tables()`) et des **figures** (`images_vues`) comme éléments autonomes liés à leur page d'origine.

### Fiche 2 : Recherche hybride et fusion des résultats (RRF)
- **Problème résolu :** Les scores de similarité cosinus issus de modèles différents (MiniLM/BGE-M3 pour le texte, CLIP pour les images) ne sont pas directement comparables sur la même échelle.
- **Approches courantes :** Combinaison linéaire pondérée des scores (nécessitant une normalisation délicate) vs **Reciprocal Rank Fusion (RRF)** basée uniquement sur le rang des résultats [S3].
- **Avantages et limites :** RRF est robuste sans hyperparamètres sensibles et gère nativement des listes hétérogènes [S3]. Sa limite est d'ignorer l'amplitude exacte des scores.
- **Décision pour MaintiDoc :** Application de **RRF (`k_rrf = 60`)** dans `src/recherche/moteur.py` pour fusionner les résultats textuels et visuels.

### Fiche 3 : Recherche multimodale (Texte + Images)
- **Problème résolu :** Permettre à une question en français ou à une photo prise en atelier de retrouver la bonne figure technique.
- **Approches courantes :** (1) Description textuelle préalable des images par un VLM ; (2) Encodage direct dans un espace partagé texte-image compatible CLIP [S5] ; (3) Indexation directe des pages entières.
- **Avantages et limites :** L'encodage CLIP multilingue permet une recherche directe texte $\leftrightarrow$ image en temps réel sans coût VLM à l'ingestion [S5], mais reste moins précis sur du texte dense dans une image (d'où le couplage avec embeddings texte + OCR).
- **Décision pour MaintiDoc :** Double indexation dans Qdrant : `maintidoc_texte` (`paraphrase-multilingual-MiniLM-L12-v2`, choisi sous contrainte CPU/8 Go RAM au lieu de `BAAI/bge-m3` [S2]) et `maintidoc_visuel` (`clip-ViT-B-32-multilingual-v1` / `clip-ViT-B-32`).

### Fiche 4 : Métadonnées et contrôle d'accès (Pre-filtering)
- **Problème résolu :** Empêcher qu'un technicien d'une famille d'équipements (ou sans habilitation) ne voie apparaître un document confidentiel ou hors périmètre.
- **Approches courantes :** Filtrage *a posteriori* (post-filtering) après recherche vectorielle vs **filtrage *a priori* (pre-filtering)** directement dans le moteur vectoriel Qdrant [S1].
- **Avantages et limites :** Le post-filtering risque de renvoyer moins de $k$ résultats (voire 0) et expose à des fuites si mal géré. Le pre-filtering Qdrant (`query_filter` avec index payload) garantit zéro fuite et des résultats complets [S1].
- **Décision pour MaintiDoc :** Pre-filtering strict via `construire_filtre_qdrant()` sur le champ `groupes_acces`, doublé d'une vérification `verifier_acces_ressource()` avant toute ouverture de page ou d'image (HTTP 403).

---

## 3. Tableau de synthèse des décisions

| Bonne pratique | Sources | Décision | Justification pour MaintiDoc |
| :--- | :--- | :--- | :--- |
| Pre-filtering Qdrant sur `groupes_acces` | [S1] | **Appliquée** | Zéro fuite inter-groupes avant même le calcul des top-k. |
| Embeddings multilingues légers (MiniLM-L12 vs BGE-M3) | [S2] | **Appliquée (adaptée)** | `BAAI/bge-m3` écarté sur contrainte RAM (1 Go libre CPU) ; MiniLM-L12 retenu après benchmark. |
| Fusion RRF (`k=60`) texte + visuel | [S3] | **Appliquée** | Fusionne proprement les scores texte et CLIP sans recalibrage. |
| Découpage 450 car. + overlap 75 car. + tableaux | [S4] | **Appliquée** | Compromis optimal entre contexte procédural et granularité. |
| Double index texte + figures originales | [S5] | **Appliquée** | Prépare la transmission directe des images au VLM en Semaine 3. |
| Évaluation quantitative Recall@5 et MRR@10 | [S6] | **Appliquée** | Mesure objective du gain multimodal sur les 20 questions de test. |

---

## 4. Liste des sources
- **[S1]** Qdrant Documentation, *Filtering and Hybrid Search*, 2025-09, https://qdrant.tech/documentation/concepts/filtering/
- **[S2]** Chen et al. (BAAI), *BGE M3-Embedding: Multi-Lingual, Multi-Functionality, Multi-Granularity Text Embeddings*, 2024-02, https://arxiv.org/abs/2402.03216
- **[S3]** Cormack et al., *Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods*, SIGIR, 2009, https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf
- **[S4]** Pinecone, *Chunking Strategies for LLM Applications*, 2024-06, https://www.pinecone.io/learn/chunk-strategies/
- **[S5]** LlamaIndex, *Multimodal RAG: Retrieval-Augmented Generation with Vision-Language Models*, 2025-05, https://docs.llamaindex.ai/en/stable/examples/multi_modal/multi_modal_retrieval/
- **[S6]** Evidently AI, *Evaluating Retrieval-Augmented Generation: Recall@K and MRR Metrics*, 2025-03, https://www.evidentlyai.com/llm-evaluation/rag-evaluation
