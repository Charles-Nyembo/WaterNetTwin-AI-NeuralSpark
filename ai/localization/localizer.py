"""Module B — localisation des fuites par simulation des conduites candidates.

Indépendant de la détection : il ne reçoit qu'une fenêtre d'observations (et en option une
heure d'alarme) et le jumeau.

1. Conduites candidates : toutes les conduites du réseau (53), ou celles d'une zone si demandé.
2. Pour chaque candidate j, le jumeau simule une fuite de référence Q_REF au milieu de la
   conduite (WNTR) : signature s_j(t) = ŷ_fuite_j(t) - ŷ(t) sur les capteurs (cache disque).
3. Comparaison observations / prédictions : dans l'espace blanchi par Σ (pondération w_k =
   inverse de l'incertitude des capteurs, corrélations comprises), on ajuste l'amplitude
   α_j ≥ 0 et l'heure de début, puis
       Score(j) = Σ_t || L⁻¹ (e(t) - μ_t - α_j s_j(t)) ||²   ( = Σ_k w_k (y_k - ŷ_k,j)² )
4. Classement par score croissant ; probabilité P(j) ∝ exp(-(Score_j - Score_min) / 2τ),
   τ calibré sur des fuites de validation pour que l'ensemble crédible à 90 % soit honnête.
5. Incertitude : ensemble crédible à 90 %, entropie, et signalement explicite des candidates
   indiscernables (signatures quasi colinéaires : cos > 0,98 avec la première).
Débit estimé ≈ α_j · Q_REF (approximation linéaire de la réponse à la fuite).
"""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from simulation.services import simulator as simsvc
from simulation.services.observations import true_values
from ai.detection.residuals import compute_residuals

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "ai" / "models" / "leak_signatures.npz"
Q_REF = 4.0  # L/s


def _signature_for(pipe_id: str, duration_h: int = 24):
    wn = simsvc.twin_network(duration_h)
    pn = simsvc.pipe_nominal_pressure(wn, pipe_id)
    simsvc.add_pipe_leak(wn, pipe_id, Q_REF, 0.0, pn)
    res = simsvc.simulate(wn)
    return true_values(res)


def compute_signatures(duration_h: int = 24, workers: int = 4):
    wn = simsvc.twin_network(duration_h)
    pipes = list(wn.pipe_name_list)
    twin_vals = true_values(simsvc.simulate(wn))
    with ProcessPoolExecutor(workers) as ex:
        outs = list(ex.map(_signature_for, pipes))
    S = []
    for df in outs:
        E, _ = compute_residuals(df, twin_vals)
        S.append(E)
    S = np.stack(S)  # (J, T, m)
    np.savez_compressed(CACHE, S=S, pipes=np.array(pipes))
    return pipes, S


def load_signatures():
    if not CACHE.exists():
        return compute_signatures()
    d = np.load(CACHE, allow_pickle=False)
    return [str(p) for p in d["pipes"]], d["S"]


class LeakLocalizer:
    def __init__(self, detector, pipes=None, S=None, tau: float = 1.0):
        if pipes is None:
            pipes, S = load_signatures()
        self.detector = detector
        self.pipes = list(pipes)
        self.S = S
        self.tau = tau
        # signatures blanchies (sans recentrage)
        self.Ws = np.einsum("jtm,km->jtk", S, detector.Linv)

    def costs(self, E, t0, t1, onsets, offset=0, candidates=None):
        Z = self.detector.whiten(E, offset)[t0:t1]
        idx = np.arange(len(self.pipes)) if candidates is None else np.array(
            [self.pipes.index(c) for c in candidates])
        Sf = self.Ws[idx][:, (np.arange(t0, t1) + offset) % self.Ws.shape[1], :]
        best = None
        for on in onsets:
            S = Sf.copy()
            S[:, : max(0, on - t0), :] = 0.0
            num = np.einsum("jtm,tm->j", S, Z)
            den = np.einsum("jtm,jtm->j", S, S) + 1e-12
            alpha = np.clip(num / den, 0, None)
            R = Z[None] - alpha[:, None, None] * S
            J = np.einsum("jtm,jtm->j", R, R)
            if best is None:
                best = [J, alpha, np.full(len(J), on)]
            else:
                b = J < best[0]
                best = [np.where(b, J, best[0]), np.where(b, alpha, best[1]), np.where(b, on, best[2])]
        return idx, best

    def posterior(self, J, tau=None):
        tau = self.tau if tau is None else tau
        a = -(J - J.min()) / (2 * tau)
        p = np.exp(a - a.max())
        return p / p.sum()

    def localize(self, E, alarm_idx: int | None = None, t_end: int | None = None, offset: int = 0,
                 candidates=None, level: float = 0.9, top: int = 10):
        T = len(E)
        t_end = T if t_end is None else t_end
        if alarm_idx is None:
            alarm_idx = max(0, t_end - 12)
        t0 = max(0, alarm_idx - 12)  # 6 h avant l'alarme pour situer le début
        onsets = list(range(t0, alarm_idx + 1))
        idx, (J, alpha, on) = self.costs(E, t0, t_end, onsets, offset, candidates)
        post = self.posterior(J)
        order = np.argsort(-post)
        acc, cred = 0.0, []
        for i in order:
            cred.append(self.pipes[idx[i]])
            acc += post[i]
            if acc >= level:
                break
        best = order[0]
        # candidates indiscernables : signatures colinéaires avec la meilleure
        b = self.Ws[idx[best]].ravel()
        indist = []
        for i in order[1:top]:
            v = self.Ws[idx[i]].ravel()
            cos = float(b @ v / (np.linalg.norm(b) * np.linalg.norm(v) + 1e-12))
            if cos > 0.98:
                indist.append(self.pipes[idx[i]])
        entropy = float(-(post * np.log(post + 1e-15)).sum() / np.log(len(post)))
        ranking = [{"rank": r + 1, "pipe_id": self.pipes[idx[i]], "probability": float(post[i]),
                    "score": float(J[i]), "delta_score": float(J[i] - J[best]),
                    "estimated_leak_lps": float(alpha[i] * Q_REF), "estimated_start_idx": int(on[i])}
                   for r, i in enumerate(order[:top])]
        return {
            "ranking": ranking,
            "credible_set_90": cred,
            "credible_set_size": len(cred),
            "normalized_entropy": entropy,
            "indistinguishable_with_top1": indist,
            "window": [int(t0), int(t_end)],
            "tau": self.tau,
            "uncertainty_note": _note(len(cred), indist, post[best]),
        }


def _note(n_cred, indist, p1):
    if indist:
        return ("Plusieurs conduites produisent des signatures quasi identiques sur les capteurs : "
                "elles ne sont pas discernables avec l'instrumentation actuelle. Inspecter l'ensemble.")
    if n_cred > 5:
        return "Localisation peu précise : la zone candidate couvre plus de 5 conduites (couverture capteurs insuffisante)."
    if p1 < 0.5:
        return "Localisation probable mais non certaine : vérifier les premières candidates sur le terrain."
    return "Candidate principale nettement favorisée, à confirmer par inspection (écoute, corrélateur)."


def calibrate_tau(localizer, cases, level=0.9, grid=None):
    """cases : liste de (E, alarm_idx, vrai_tuyau). Plus petit τ donnant une couverture ≥ level."""
    grid = grid if grid is not None else np.geomspace(0.3, 300, 50)
    pre = []
    for E, a, true in cases:
        t0 = max(0, a - 12)
        idx, (J, *_rest) = localizer.costs(E, t0, len(E), list(range(t0, a + 1)))
        pre.append((J, true))
    for tau in grid:
        cov = 0
        for J, true in pre:
            post = localizer.posterior(J, tau)
            order = np.argsort(-post)
            acc, mem = 0.0, []
            for i in order:
                mem.append(localizer.pipes[i])
                acc += post[i]
                if acc >= level:
                    break
            cov += true in mem
        if cov / max(1, len(pre)) >= level:
            return float(tau)
    return float(grid[-1])
