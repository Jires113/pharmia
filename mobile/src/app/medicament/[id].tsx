import { useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, ScrollView, Text, View } from 'react-native';

import { api, ficheEnCache, mettreEnCache, post } from '../../lib/api';
import { Badge, Bouton, Carte, Champ, Erreur, s } from '../../lib/ui';

const RUBRIQUES: Record<string, string> = {
  usages: 'Usages', posologie: 'Posologie', effets_secondaires: 'Effets secondaires',
  contre_indications: 'Contre-indications', interactions: 'Interactions',
};

function Question({ medicamentId }: { medicamentId: number }) {
  const [question, setQuestion] = useState('');
  const [echanges, setEchanges] = useState<any[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [charge, setCharge] = useState(false);

  async function envoyer() {
    if (!question.trim()) return;
    setCharge(true);
    setErreur(null);
    try {
      const contexte = echanges.slice(-3).map((e) => ({ question: e.question, reponse: e.reponse }));
      const r = await post('/questions', { question, medicament_id: medicamentId, contexte });
      setEchanges([...echanges, { question, ...r }]);
      setQuestion('');
    } catch (e: any) {
      setErreur(e.statut === 0 ? "L'assistant nécessite une connexion. La fiche reste consultable." : e.message);
    } finally {
      setCharge(false);
    }
  }

  async function signaler(consultationId: number) {
    await post('/signalements', { type: 'REPONSE_FAUSSE', consultation_id: consultationId, medicament_id: medicamentId, message: 'Réponse contestée depuis l’app' }).catch(() => {});
    setErreur('Merci, votre signalement a été transmis.');
  }

  return (
    <Carte>
      <Text style={s.sousTitre}>Poser une question</Text>
      {echanges.map((e, i) => (
        <View key={i} style={{ gap: 4, marginBottom: 8 }}>
          <Text style={[s.texte, { fontWeight: '600' }]}>❓ {e.question}</Text>
          <Badge valeur={e.statut} />
          <Text style={s.texte}>{e.reponse}</Text>
          <Text style={s.petit}>{e.avertissement}</Text>
          {e.questions_restantes != null && <Text style={s.petit}>Questions restantes ce mois : {e.questions_restantes}</Text>}
          <Text style={[s.petit, { textDecorationLine: 'underline' }]} onPress={() => signaler(e.consultation_id)}>Signaler une réponse erronée</Text>
        </View>
      ))}
      <Champ placeholder="Ex. : combien de comprimés par jour ?" value={question} onChangeText={setQuestion} multiline />
      <Erreur message={erreur} />
      <Bouton titre="Demander" onPress={envoyer} charge={charge} />
    </Carte>
  );
}

function Verification({ medicamentId }: { medicamentId: number }) {
  const [lot, setLot] = useState('');
  const [peremption, setPeremption] = useState('');
  const [resultat, setResultat] = useState<any>(null);
  const [erreur, setErreur] = useState<string | null>(null);

  async function verifier() {
    setErreur(null);
    const date = peremption.match(/^(\d{2})\/(\d{4})$/); // MM/AAAA
    const iso = date ? new Date(Number(date[2]), Number(date[1]), 0).toISOString().slice(0, 10) : undefined;
    try {
      setResultat(await post('/verifications', { medicament_id: medicamentId, numero_lot: lot || undefined, date_peremption: iso }));
    } catch (e: any) {
      setErreur(e.statut === 0 ? 'La vérification nécessite une connexion.' : e.message);
    }
  }

  return (
    <Carte>
      <Text style={s.sousTitre}>Vérifier ma boîte</Text>
      <Champ placeholder="Numéro de lot" value={lot} onChangeText={setLot} autoCapitalize="characters" />
      <Champ placeholder="Péremption (MM/AAAA)" value={peremption} onChangeText={setPeremption} />
      <Bouton secondaire titre="Vérifier" onPress={verifier} />
      <Erreur message={erreur} />
      {resultat && (
        <View style={{ gap: 4 }}>
          <Badge valeur={resultat.verdict} />
          <Text style={[s.texte, { fontWeight: '600' }]}>{resultat.conduite}</Text>
          {resultat.controles.map((c: any) => (
            <Text key={c.intitule} style={s.texte}>{c.ok === true ? '✅' : c.ok === false ? '❌' : '❔'} {c.intitule} : {c.detail}</Text>
          ))}
          {resultat.reference_retrait && <Text style={s.petit}>Référence : {resultat.reference_retrait}</Text>}
          <Text style={s.petit}>{resultat.portee}</Text>
        </View>
      )}
    </Carte>
  );
}

export default function Fiche() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [fiche, setFiche] = useState<any>(null);
  const [horsLigne, setHorsLigne] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    api(`/medicaments/${id}`)
      .then((f) => { setFiche(f); mettreEnCache(id, f); })
      .catch(async (e) => {
        const cache = await ficheEnCache(id);
        if (cache) { setFiche(cache); setHorsLigne(true); } else setErreur(e.message);
      });
  }, [id]);

  if (erreur) return <Erreur message={erreur} />;
  if (!fiche) return <ActivityIndicator style={{ marginTop: 40 }} />;

  return (
    <ScrollView style={s.ecran} contentContainerStyle={s.contenu}>
      <Text style={s.titre}>{fiche.nom_commercial}</Text>
      <Text style={s.petit}>{fiche.dci} · {fiche.dosage} · {fiche.forme} · version {fiche.version}</Text>
      {horsLigne && <Text style={s.petit}>Hors ligne : version enregistrée le {new Date(fiche.enregistre_le).toLocaleDateString()}</Text>}
      {fiche.etat === 'DEPRECIEE' && (
        <Carte>
          <Badge valeur="DEPRECIEE" />
          <Text style={s.texte}>Ce médicament est déprécié : ne le consommez pas. {fiche.motif_depreciation}</Text>
        </Carte>
      )}
      {fiche.sur_ordonnance && <Text style={[s.texte, { fontWeight: '600' }]}>⚠️ Médicament sur ordonnance : demandez l'avis d'un médecin.</Text>}
      <Carte>
        {Object.entries(RUBRIQUES).map(([cle, libelle]) =>
          fiche.rubriques?.[cle] && fiche.etat !== 'DEPRECIEE' ? (
            <View key={cle}>
              <Text style={s.sousTitre}>{libelle}</Text>
              <Text style={s.texte}>{fiche.rubriques[cle]}</Text>
            </View>
          ) : null
        )}
      </Carte>
      <Verification medicamentId={fiche.id} />
      <Question medicamentId={fiche.id} />
    </ScrollView>
  );
}
