"""Figures de résultats (à partir de ai/evaluation/metrics.json) pour la présentation."""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "ai" / "evaluation" / "figures"
BLUE, TURQ, DEEP, ORANGE, RED = "#1B6CA8", "#14B8A6", "#0B2545", "#F59E0B", "#DC2626"


def main():
    m = json.loads((ROOT / "ai" / "evaluation" / "metrics.json").read_text())
    OUT.mkdir(exist_ok=True)
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})

    # 1. détection par taille de fuite
    d = m["detection"]["leak_by_size"]
    labels = [f"Petites\n{d['small']['range_lps'][0]}–{d['small']['range_lps'][1]} L/s",
              f"Moyennes\n{d['medium']['range_lps'][0]}–{d['medium']['range_lps'][1]} L/s",
              f"Importantes\n{d['large']['range_lps'][0]}–{d['large']['range_lps'][1]} L/s"]
    vals = [d[k]["detection_rate"] * 100 for k in ("small", "medium", "large")]
    fig, ax = plt.subplots(figsize=(6, 3.6))
    b = ax.bar(labels, vals, color=[ORANGE, BLUE, DEEP])
    ax.bar_label(b, fmt="%.0f %%")
    ax.set_ylim(0, 110)
    ax.set_ylabel("Fuites détectées (%)")
    ax.set_title(f"Détection (test) — fausses alarmes : {m['detection']['false_alarm_days_rate']*100:.1f} % des journées")
    fig.tight_layout()
    fig.savefig(OUT / "detection_par_taille.png", dpi=150)

    # 2. localisation top-k
    L = m["localization"]
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ks = ["Top-1", "Top-3", "Top-5"]
    v = [L["top1"] * 100, L["top3"] * 100, L["top5"] * 100]
    rnd = [100 / L["candidates"], 300 / L["candidates"], 500 / L["candidates"]]
    x = np.arange(3)
    b1 = ax.bar(x - 0.18, v, 0.36, color=TURQ, label="WaterNetTwin-AI")
    ax.bar(x + 0.18, rnd, 0.36, color="#CBD5E1", label="Hasard")
    ax.bar_label(b1, fmt="%.0f %%")
    ax.set_xticks(x, ks)
    ax.set_ylabel("Vraie conduite trouvée (%)")
    ax.set_title(f"Localisation — {L['n_detected_test_leaks']} fuites test, MRR {L['mrr']:.2f}")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "localisation_topk.png", dpi=150)

    # 3. matrice de confusion du type d'anomalie
    c = m["detection"]["classification"]
    cm = np.array(c["models"][c["selected"]]["confusion_matrix"], float)
    cmn = cm / cm.sum(axis=1, keepdims=True)
    names = ["Normal", "Fuite", "Pompe", "Vanne", "Capteur"]
    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    for i in range(5):
        for j in range(5):
            ax.text(j, i, f"{cmn[i, j]*100:.0f}", ha="center", va="center", color="white" if cmn[i, j] > 0.5 else DEEP)
    ax.set_xticks(range(5), names, rotation=30)
    ax.set_yticks(range(5), names)
    ax.set_xlabel("Prédit")
    ax.set_ylabel("Réel")
    ax.set_title(f"Type d'anomalie ({c['selected']}), % par ligne")
    fig.tight_layout()
    fig.savefig(OUT / "confusion_type_anomalie.png", dpi=150)

    # 4. risque : comparaison des modèles
    M = m["maintenance"]
    fig, ax = plt.subplots(figsize=(6, 3.4))
    names = list(M["models"]) + ["age_seul"]
    aucs = [M["models"][k]["test"]["roc_auc"] for k in M["models"]] + [M["baseline_age_only_test_auc"]]
    b = ax.barh(names, aucs, color=[BLUE, TURQ, DEEP, "#CBD5E1"])
    ax.bar_label(b, fmt="%.3f")
    ax.set_xlim(0.5, 1)
    ax.set_xlabel("ROC-AUC (test, casses synthétiques)")
    ax.set_title("Vulnérabilité des conduites — horizon 1 an")
    fig.tight_layout()
    fig.savefig(OUT / "risque_auc.png", dpi=150)
    print("Figures écrites dans", OUT)


if __name__ == "__main__":
    main()
