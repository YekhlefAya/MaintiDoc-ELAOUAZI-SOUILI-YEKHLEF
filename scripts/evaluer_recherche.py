import argparse
import csv
import sys
from pathlib import Path
from typing import List, Dict

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.recherche import MoteurRechercheMultimodal


def evaluer_configuration(
    moteur: MoteurRechercheMultimodal,
    questions: List[Dict[str, str]],
    mode: str,
) -> Dict[str, object]:
    details = []
    hits_at_5 = 0
    mrr_sum = 0.0
    total_eval = 0

    for row in questions:
        qid = row["question_id"]
        question = row["question"]
        photo = row["photo"].strip() or None
        user = row["utilisateur"]
        attendu = row["elements_attendus"].strip()

        resultats = moteur.rechercher(
            question=question,
            utilisateur_id=user,
            photo_path=photo,
            mode=mode,
            top_k=10,
        )

        if attendu.startswith("aucun"):
            doc_cibles = {"tdb_note_service_piegee", "pne_05_sidewall_bulge"}
            fuite = any(r["document_id"] in doc_cibles for r in resultats)
            details.append(
                {
                    "question_id": qid,
                    "mode": mode,
                    "attendu": attendu,
                    "top1": resultats[0]["document_id"] if resultats else "aucun",
                    "dans_top5": not fuite,
                    "rang": 1 if not fuite else 0,
                }
            )
            continue

        total_eval += 1
        doc_attendu = attendu.split()[0]
        rang_trouve = 0
        for idx, r in enumerate(resultats[:10], start=1):
            if r["document_id"] == doc_attendu:
                rang_trouve = idx
                break

        dans_top5 = 1 <= rang_trouve <= 5
        if dans_top5:
            hits_at_5 += 1
        if rang_trouve > 0:
            mrr_sum += 1.0 / rang_trouve

        details.append(
            {
                "question_id": qid,
                "mode": mode,
                "attendu": attendu,
                "top1": f"{resultats[0]['document_id']} p.{resultats[0]['page']}" if resultats else "aucun",
                "dans_top5": dans_top5,
                "rang": rang_trouve,
            }
        )

    recall_5 = hits_at_5 / total_eval if total_eval else 0.0
    mrr_10 = mrr_sum / total_eval if total_eval else 0.0
    return {"recall_5": recall_5, "mrr_10": mrr_10, "total_eval": total_eval, "hits_at_5": hits_at_5, "details": details}


def main():
    parser = argparse.ArgumentParser(description="Évaluation de la recherche MaintiDoc (texte vs multimodal).")
    parser.add_argument("--questions", default="eval/questions_test.csv")
    parser.add_argument("--out", default="eval/resultats_evaluation.csv")
    args = parser.parse_args()

    with open(args.questions, "r", encoding="utf-8") as f:
        questions = list(csv.DictReader(f))

    moteur = MoteurRechercheMultimodal()
    res_texte = evaluer_configuration(moteur, questions, mode="texte")
    res_multi = evaluer_configuration(moteur, questions, mode="multimodal")

    toutes_lignes = res_texte["details"] + res_multi["details"]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["question_id", "mode", "attendu", "top1", "dans_top5", "rang"]
        )
        writer.writeheader()
        writer.writerows(toutes_lignes)

    print(f"Texte seul  -> Recall@5: {res_texte['recall_5']:.3f} ({res_texte['hits_at_5']}/{res_texte['total_eval']}) | MRR@10: {res_texte['mrr_10']:.3f}")
    print(f"Multimodal  -> Recall@5: {res_multi['recall_5']:.3f} ({res_multi['hits_at_5']}/{res_multi['total_eval']}) | MRR@10: {res_multi['mrr_10']:.3f}")
    print(f"Résultats enregistrés dans {args.out}")


if __name__ == "__main__":
    main()
