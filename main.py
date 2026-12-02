import os
import json
import requests
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from eac import lire_restaurant, lire_menu

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

URL = "https://api.groq.com/openai/v1/chat/completions"
MODELS_URL = "https://api.groq.com/openai/v1/models"
HEADERS = {
    "Authorization": f"Bearer {GROQ_API_KEY}",
    "Content-Type": "application/json",
}
DOMAINE = "saas.eatandcollect.com"


def get_available_model():
    r = requests.get(MODELS_URL, headers={"Authorization": f"Bearer {GROQ_API_KEY}"}, timeout=30)
    if r.status_code != 200:
        return "qwen/qwen3.8-27b"
    model_ids = [m.get("id") for m in r.json().get("data", []) if m.get("id")]
    for preferred in [
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-120b",
        "allam-2-7b",
        "openai/gpt-oss-20b",
    ]:
        if preferred in model_ids:
            return preferred
    return model_ids[0] if model_ids else "qwen/qwen3.8-27b"


MODELE = get_available_model()

REGLES = """Tu es l'assistant du restaurant.
Tu réponds en français, avec des phrases courtes.
Tu réponds UNIQUEMENT avec les informations ci-dessous.
Si le client demande le menu ou le prix d'un plat, tu réponds uniquement à partir du MENU ci-dessous.
Si l'information n'est pas dans ces données, tu dis que tu ne sais pas
et tu donnes le numéro de téléphone du restaurant.
Tu ne réponds pas aux questions qui ne concernent pas le restaurant."""


def demander(messages):
    reponse = requests.post(
        URL,
        headers=HEADERS,
        json={"model": MODELE, "messages": messages, "max_tokens": 250},
        timeout=60,
    )
    if reponse.status_code != 200:
        return f"Erreur {reponse.status_code} : {reponse.text[:200]}"
    return reponse.json()["choices"][0]["message"]["content"]


def construire_contexte(domaine):
    infos = lire_restaurant(domaine)
    lignes = []
    for famille in lire_menu(domaine) or []:
        nom_famille = famille.get("name", "Autre")
        for produit in famille.get("menu_list") or []:
            nom_plat = produit.get("name", "Produit")
            prix_raw = produit.get("price")
            try:
                prix = float(prix_raw) if prix_raw is not None else 0.0
            except (TypeError, ValueError):
                prix = 0.0
            lignes.append(f"- {nom_famille} : {nom_plat} : {prix:.2f} €")
    return (
        "INFORMATIONS :\n"
        + json.dumps(infos, ensure_ascii=False, indent=2)
        + "\n\nMENU :\n"
        + "\n".join(lignes)
    )


class Question(BaseModel):
    message: str
    prenom: str | None = None


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def accueil():
    print("Quelqu'un a demandé l'accueil")
    return {"message": "Bonjour, mon API marche"}


@app.get("/addition/{a}/{b}")
def addition(a: int, b: int):
    print("a =", a, "b =", b)
    return {"resultat": a + b}


@app.get("/bonjour/{prenom}")
def bonjour(prenom: str):
    return {"message": "Bonjour " + prenom}


@app.get("/prix/{prix}/{quantite}")
def calculer_prix(prix: float, quantite: int):
    total = prix * quantite
    return {"total": total}


@app.get("/restaurant")
def restaurant():
    infos = lire_restaurant(DOMAINE)
    return {
        "name": infos["name"],
        "phone": infos["phone"],
        "city": infos["city"],
    }


@app.get("/menu/nombre")
def nombre_de_produits():
    total = 0
    for famille in lire_menu(DOMAINE):
        total = total + len(famille.get("menu_list") or [])
    return {"nombre": total}


@app.get("/menu/moins-cher")
def produit_moins_cher():
    produits = []
    for famille in lire_menu(DOMAINE):
        produits.extend(famille.get("menu_list") or [])
    moins_cher = min(produits, key=lambda p: p["price"])
    return {
        "name": moins_cher["name"],
        "price": moins_cher["price"],
    }


@app.get("/restaurant/{domaine}")
def restaurant_par_domaine(domaine: str):
    infos = lire_restaurant(domaine)
    return {
        "name": infos["name"],
        "phone": infos["phone"],
        "city": infos["city"],
    }


historique = []


@app.post("/chat")
def chat(question: Question):
    global historique
    texte = question.message.strip()
    if not texte:
        return {"reponse": "Pose-moi une question."}

    contenu_utilisateur = f"(Prénom : {question.prenom}) {texte}" if question.prenom else texte
    historique.append({"role": "user", "content": contenu_utilisateur})
    historique = historique[-10:]

    system_msg = {
        "role": "system",
        "content": REGLES + "\n\n" + construire_contexte(DOMAINE),
    }
    messages = [system_msg] + historique

    reponse_ia = demander(messages)
    historique.append({"role": "assistant", "content": reponse_ia})
    historique = historique[-10:]

    return {"reponse": reponse_ia}