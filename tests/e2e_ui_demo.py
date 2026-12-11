"""Démonstration complète pilotée par l'INTERFACE (Playwright + Chrome/Chromium).

Prérequis : backend (port 8000) et frontend (port 5173) lancés, base vide ou non.
Usage : python tests/e2e_ui_demo.py [--base http://localhost:5173] [--shots /tmp/shots]
Le script clique comme un opérateur : journée normale -> fuite -> détection -> localisation ->
inspection acceptée/exécutée -> réparation acceptée/exécutée -> vérification. Il échoue si une étape
ne produit pas le résultat attendu dans l'interface.
"""
import argparse
import asyncio
import os
import re

from playwright.async_api import async_playwright, expect


async def main(base, shots, chrome):
    os.makedirs(shots, exist_ok=True)
    async with async_playwright() as p:
        kw = {"args": ["--no-sandbox"]}
        if chrome:
            kw["executable_path"] = chrome
        b = await p.chromium.launch(**kw)
        pg = await b.new_page(viewport={"width": 1500, "height": 1000})
        errors = []
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

        async def shot(name):
            await pg.wait_for_timeout(800)
            await pg.screenshot(path=f"{shots}/{name}.png", full_page=True)

        # 1. journée normale
        await pg.goto(f"{base}/simulation")
        await pg.get_by_role("row", name=re.compile("Journée normale")).get_by_role("button", name="Lancer").click()
        await expect(pg.get_by_text("Aucune alarme")).to_be_visible(timeout=60000)
        await shot("01_normal_day")
        # 2. fuite moyenne zone B
        await pg.get_by_role("row", name=re.compile("Fuite moyenne.*zone B")).get_by_role("button", name="Lancer").click()
        await expect(pg.get_by_text("voir l'anomalie")).to_be_visible(timeout=90000)
        await shot("02_leak_simulated")
        # 3-4. détection et localisation
        await pg.get_by_text("voir l'anomalie").click()
        await expect(pg.get_by_text("Mesures justificatives")).to_be_visible()
        await shot("03_detection")
        await pg.goto(f"{base}/leaks")
        await expect(pg.get_by_text("Classement des conduites candidates")).to_be_visible()
        await shot("04_localization")
        # 5. décisions
        await pg.goto(f"{base}/interventions")
        await pg.get_by_role("button", name="Accepter (planifier)").click()
        await pg.get_by_role("button", name="Déclarer l'intervention exécutée").click()
        await expect(pg.get_by_text("Compte rendu d'inspection")).to_be_visible(timeout=30000)
        await shot("05_inspection_done")
        await pg.get_by_text("Voir la réparation proposée").click()
        await pg.get_by_role("button", name="Accepter (planifier)").click()
        await pg.get_by_role("button", name="Déclarer l'intervention exécutée").click()
        await pg.get_by_role("button", name=re.compile("Lancer la vérification")).click()
        await expect(pg.get_by_text("résultat confirmé par les observations")).to_be_visible(timeout=90000)
        await shot("06_verified")
        await pg.goto(f"{base}/")
        await shot("07_dashboard_after")
        await pg.goto(f"{base}/history")
        await shot("08_history")
        await b.close()
        if errors:
            raise SystemExit(f"Erreurs console : {errors[:5]}")
        print("Démonstration UI complète : OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:5173")
    ap.add_argument("--shots", default="/tmp/shots")
    ap.add_argument("--chrome", default=os.getenv("CHROME_PATH"))
    a = ap.parse_args()
    asyncio.run(main(a.base, a.shots, a.chrome))
