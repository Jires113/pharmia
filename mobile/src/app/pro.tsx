import { useEffect, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';

import { api, post } from '../lib/api';
import { useSession } from '../lib/session';
import { Bouton, Carte, Champ, Erreur, s } from '../lib/ui';

// Version minimale : demande de statut (UC-03) et validation des fiches par les pairs (UC-11).
// Le reste de l'espace pro (ajout de fiche, dépréciation, évaluation) est exposé par l'API (/docs).

function DemandeStatut() {
  const [profession, setProfession] = useState('PHARMACIEN');
  const [numero, setNumero] = useState('');
  const [message, setMessage] = useState<string | null>(null);

  async function envoyer() {
    try {
      await post('/auth/demande-pro', { profession, numero_ordre: numero });
      setMessage("Demande envoyée. L'administrateur l'examinera.");
    } catch (e: any) {
      setMessage(e.message);
    }
  }

  return (
    <ScrollView style={s.ecran} contentContainerStyle={s.contenu}>
      <Text style={s.titre}>Faire reconnaître mon statut</Text>
      <View style={s.ligne}>
        {['PHARMACIEN', 'MEDECIN', 'INFIRMIER'].map((p) => (
          <View key={p} style={{ flex: 1 }}><Bouton titre={p.toLowerCase()} secondaire={profession !== p} onPress={() => setProfession(p)} /></View>
        ))}
      </View>
      <Champ placeholder="Numéro d'inscription à l'Ordre" value={numero} onChangeText={setNumero} />
      <Bouton titre="Envoyer la demande" onPress={envoyer} />
      <Erreur message={message} />
    </ScrollView>
  );
}

function Validation() {
  const [propositions, setPropositions] = useState<any[]>([]);
  const [motifs, setMotifs] = useState<Record<number, string>>({});
  const [message, setMessage] = useState<string | null>(null);

  const charger = () => api('/pro/propositions').then(setPropositions).catch((e) => setMessage(e.message));
  useEffect(() => { charger(); }, []);

  async function avis(id: number, sens: string) {
    try {
      const r = await post(`/pro/propositions/${id}/avis`, { sens, motif: motifs[id] || 'Avis rendu depuis l’app' });
      setMessage(`Avis enregistré (${r.decision}).`);
      charger();
    } catch (e: any) {
      setMessage(e.message);
    }
  }

  return (
    <ScrollView style={s.ecran} contentContainerStyle={s.contenu}>
      <Text style={s.titre}>Fiches à valider</Text>
      <Erreur message={message} />
      {propositions.length === 0 && <Text style={s.texte}>Aucune fiche en attente.</Text>}
      {propositions.map((p) => (
        <Carte key={p.id}>
          <Text style={s.sousTitre}>{p.contenu.nom_commercial} — {p.contenu.dci} {p.contenu.dosage}</Text>
          <Text style={s.petit}>{p.medicament_id ? 'Correction' : 'Nouvelle fiche'} · {p.favorables}/{p.quorum} avis favorables</Text>
          {Object.entries(p.contenu.rubriques).map(([k, v]) => (
            <Text key={k} style={s.texte}><Text style={{ fontWeight: '600' }}>{k} : </Text>{String(v)}</Text>
          ))}
          {p.avis_ia.length > 0 && <Text style={{ color: '#b54708' }}>Contrôle IA : {p.avis_ia.join(' · ')}</Text>}
          <Champ placeholder="Motif de votre avis" value={motifs[p.id] ?? ''} onChangeText={(t) => setMotifs({ ...motifs, [p.id]: t })} />
          <View style={s.ligne}>
            <View style={{ flex: 1 }}><Bouton titre="Valider" onPress={() => avis(p.id, 'FAVORABLE')} /></View>
            <View style={{ flex: 1 }}><Bouton secondaire titre="Amender" onPress={() => avis(p.id, 'AMENDEMENT')} /></View>
            <View style={{ flex: 1 }}><Bouton secondaire titre="Rejeter" onPress={() => avis(p.id, 'DEFAVORABLE')} /></View>
          </View>
        </Carte>
      ))}
    </ScrollView>
  );
}

export default function Pro() {
  const { utilisateur } = useSession();
  return utilisateur?.role === 'USAGER' ? <DemandeStatut /> : <Validation />;
}
