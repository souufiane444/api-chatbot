
const zoneMessages = document.getElementById("messages");
const form = document.getElementById("chat-form");
const champTexte = document.getElementById("champ-texte");
const bouton = document.getElementById("btn-envoyer");
const templateBulle = document.getElementById("tpl-bulle");

const API_URL = "http://127.0.0.1:8000/chat";

function ajouterBulle(texte, classSpecifique) {
    const fragment = templateBulle.content.cloneNode(true);
    const bulle = fragment.querySelector(".bulle");
    bulle.classList.add(classSpecifique);
    bulle.textContent = texte;
    zoneMessages.appendChild(bulle);
    zoneMessages.scrollTop = zoneMessages.scrollHeight;
    return bulle;
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const question = champTexte.value.trim();
    if (!question) {
        return;
    }
    ajouterBulle(question, "bulle-user");
    champTexte.value = "";
    champTexte.focus();

    bouton.disabled = true;
    const bulleAttente = ajouterBulle("...", "bulle-bot");

    try {
        const res = await fetch(API_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: question }),
        });

        if (!res.ok) {
            bulleAttente.textContent = "Erreur : impossible d'obtenir une reponse du serveur.";
            return;
        }
        const data = await res.json();
        bulleAttente.textContent = data.reponse || "Aucune reponse recue.";
    } catch (err) {
        bulleAttente.textContent = "Le serveur est inaccessible ou eteint. Reessaie plus tard.";
    } finally {
        bouton.disabled = false;
        champTexte.focus();
    }
});