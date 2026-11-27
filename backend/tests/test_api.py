"""Parcours de bout en bout sur l'API, avec l'IA locale."""

from tests.conftest import connecter

FICHE = {
    "nom_commercial": "Efferalgan", "dci": "Paracétamol", "dosage": "1 g", "forme": "Comprimé effervescent",
    "rubriques": {
        "usages": "Douleurs et fièvre de l'adulte.",
        "posologie": "1 comprimé par prise, 4 heures minimum entre deux prises, 3 par jour au maximum.",
        "effets_secondaires": "Rares réactions allergiques cutanées.",
        "contre_indications": "Maladie grave du foie, allergie au paracétamol.",
    },
}


def test_parcours_usager(client):
    r = client.post("/auth/inscription", json={"telephone": "699111222", "nom": "Awa", "mot_de_passe": "secret1"})
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['jeton']}"}

    meds = client.get("/medicaments", params={"q": "doli"}).json()
    assert meds and meds[0]["nom_commercial"] == "Doliprane"
    mid = meds[0]["id"]

    q = client.post("/questions", json={"question": "Combien de Doliprane par jour ?"}, headers=h).json()
    assert q["statut"] == "SOURCEE" and q["sources"]

    q = client.post("/questions", json={"question": "Quelle dose de Zorglub ?"}, headers=h).json()
    assert q["statut"] == "SANS_SOURCE"

    v = client.post("/verifications", json={"medicament_id": mid, "numero_lot": "FALS2026"}, headers=h).json()
    assert v["verdict"] == "DEPRECIE"

    assert client.get("/scan/code/3400930000014", headers=h).json()["id"] == mid
    assert len(client.get("/historique", headers=h).json()) >= 4


def test_circuit_de_validation_et_evaluation(client):
    auteur = connecter(client, "691000001", "pro123")
    p = client.post("/pro/propositions", json=FICHE, headers=auteur)
    assert p.status_code == 200, p.text
    pid = p.json()["id"]

    assert client.post(f"/pro/propositions/{pid}/avis", json={"sens": "FAVORABLE", "motif": "Conforme"}, headers=auteur).status_code == 403
    for i in (2, 3, 4):
        r = client.post(f"/pro/propositions/{pid}/avis", json={"sens": "FAVORABLE", "motif": "Conforme"},
                        headers=connecter(client, f"69100000{i}", "pro123")).json()
    assert r["decision"] == "PUBLIER"
    assert client.get("/medicaments", params={"q": "efferalgan"}).json()

    e = client.post("/pro/evaluations", json={"source": "BENCHMARK"}, headers=auteur).json()
    r = client.put(f"/pro/evaluations/{e['id']}", json={"correctes": [True] * len(e["items"])}, headers=auteur).json()
    assert 0 <= r["resultats"]["f_score"] <= 1


def test_admin_valide_un_professionnel(client):
    r = client.post("/auth/inscription", json={"telephone": "699333444", "nom": "Dr Mbarga", "mot_de_passe": "secret1"})
    h = {"Authorization": f"Bearer {r.json()['jeton']}"}
    client.post("/auth/demande-pro", json={"profession": "MEDECIN", "numero_ordre": "ONMC-123"}, headers=h)
    admin = connecter(client, "690000000", "admin123")
    uid = r.json()["utilisateur"]["id"]
    assert client.post(f"/admin/demandes-pro/{uid}", json={"accepter": True}, headers=admin).json()["role"] == "PRO"
    assert client.get("/admin/tableau-de-bord", headers=admin).json()["professionnels"] >= 6
