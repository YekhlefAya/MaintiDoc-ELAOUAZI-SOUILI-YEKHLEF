import argparse
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.ingestion import extraire_corpus
from src.indexation import indexer_elements


def main():
    parser = argparse.ArgumentParser(description="Ingestion et indexation du corpus MaintiDoc dans Qdrant.")
    parser.add_argument("--corpus", default="corpus", help="Chemin vers le dossier corpus/")
    parser.add_argument("--images-out", default="data/extracted_images", help="Dossier de sortie des figures")
    args = parser.parse_args()

    t0 = time.perf_counter()
    print(f"[1/2] Extraction et OCR du corpus depuis '{args.corpus}'...")
    elements = extraire_corpus(corpus_dir=args.corpus, images_out_dir=args.images_out)
    t_extract = time.perf_counter() - t0
    print(f"      -> {len(elements)} éléments extraits en {t_extract:.2f} s")

    t1 = time.perf_counter()
    print("[2/2] Indexation texte et images (CLIP) dans Qdrant...")
    stats = indexer_elements(elements)
    t_index = time.perf_counter() - t1
    print(f"      -> {stats['texte_indexes']} passages texte, {stats['images_indexees']} figures indexées en {t_index:.2f} s")
    print(f"Temps total : {time.perf_counter() - t0:.2f} s")


if __name__ == "__main__":
    main()
