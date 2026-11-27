import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { FlatList, Pressable, Text } from 'react-native';

import { api } from '../lib/api';
import { Badge, Carte, Erreur, s } from '../lib/ui';

const LIBELLES: Record<string, string> = { RECHERCHE: 'Fiche consultée', SCAN: 'Scan', QUESTION: 'Question', VERIFICATION: 'Vérification' };

export default function Historique() {
  const [lignes, setLignes] = useState<any[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    api('/historique').then(setLignes).catch((e) => setErreur(e.message));
  }, []);

  async function masquer(id: number) {
    await api(`/historique/${id}`, { method: 'DELETE' }).catch(() => {});
    setLignes(lignes.filter((l) => l.id !== id));
  }

  return (
    <FlatList
      style={s.ecran}
      contentContainerStyle={s.contenu}
      data={lignes}
      keyExtractor={(l) => String(l.id)}
      ListHeaderComponent={<Erreur message={erreur} />}
      ListEmptyComponent={<Text style={s.texte}>Aucune consultation pour l'instant. Commencez par une recherche.</Text>}
      renderItem={({ item }) => (
        <Pressable onPress={() => item.medicament && router.push(`/medicament/${item.medicament.id}`)} onLongPress={() => masquer(item.id)}>
          <Carte>
            <Text style={s.petit}>{LIBELLES[item.type]} · {new Date(item.date).toLocaleString()}</Text>
            {item.medicament && <Text style={s.sousTitre}>{item.medicament.nom}</Text>}
            {item.alerte && <Text style={{ color: '#b42318', fontWeight: '600' }}>⚠️ {item.alerte}</Text>}
            {item.question && <Text style={s.texte}>❓ {item.question}</Text>}
            {item.statut && <Badge valeur={item.statut} />}
            {item.reponse && <Text style={s.texte} numberOfLines={3}>{item.reponse}</Text>}
          </Carte>
        </Pressable>
      )}
    />
  );
}
