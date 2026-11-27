import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, FlatList, Pressable, ScrollView, Text, View } from 'react-native';

import { api, post } from '../lib/api';
import { useSession } from '../lib/session';
import { Badge, Bouton, Carte, Champ, Erreur, s } from '../lib/ui';

function Connexion() {
  const { ouvrir } = useSession();
  const [inscription, setInscription] = useState(false);
  const [telephone, setTelephone] = useState('');
  const [nom, setNom] = useState('');
  const [motDePasse, setMotDePasse] = useState('');
  const [erreur, setErreur] = useState<string | null>(null);
  const [charge, setCharge] = useState(false);

  async function valider() {
    setCharge(true);
    setErreur(null);
    try {
      const r = inscription
        ? await post('/auth/inscription', { telephone, nom, mot_de_passe: motDePasse })
        : await post('/auth/connexion', { telephone, mot_de_passe: motDePasse });
      await ouvrir(r.jeton, r.utilisateur);
    } catch (e: any) {
      setErreur(e.message);
    } finally {
      setCharge(false);
    }
  }

  return (
    <ScrollView style={s.ecran} contentContainerStyle={s.contenu}>
      <Text style={s.titre}>{inscription ? 'Créer un compte' : 'Connexion'}</Text>
      <Text style={s.petit}>L'information sur vos médicaments, validée par des professionnels de santé.</Text>
      <Champ placeholder="Téléphone (6XXXXXXXX)" keyboardType="phone-pad" value={telephone} onChangeText={setTelephone} />
      {inscription && <Champ placeholder="Nom" value={nom} onChangeText={setNom} />}
      <Champ placeholder="Mot de passe" secureTextEntry value={motDePasse} onChangeText={setMotDePasse} />
      <Erreur message={erreur} />
      <Bouton titre={inscription ? "S'inscrire" : 'Se connecter'} onPress={valider} charge={charge} />
      <Bouton secondaire titre={inscription ? "J'ai déjà un compte" : 'Créer un compte'} onPress={() => setInscription(!inscription)} />
    </ScrollView>
  );
}

function Accueil() {
  const { utilisateur, fermer } = useSession();
  const [q, setQ] = useState('');
  const [resultats, setResultats] = useState<any[]>([]);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [charge, setCharge] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    api('/notifications').then((n) => setNotifications(n.filter((x: any) => !x.lue))).catch(() => {});
  }, []);

  useEffect(() => {
    const minuterie = setTimeout(async () => {
      setCharge(true);
      try {
        setResultats(await api(`/medicaments?q=${encodeURIComponent(q)}`));
        setErreur(null);
      } catch (e: any) {
        setErreur(e.message);
      } finally {
        setCharge(false);
      }
    }, 300);
    return () => clearTimeout(minuterie);
  }, [q]);

  return (
    <View style={s.ecran}>
      <View style={s.contenu}>
        <Text style={s.sousTitre}>Bonjour {utilisateur?.nom}</Text>
        {notifications.map((n) => (
          <Carte key={n.id}><Text style={s.texte}>🔔 {n.message}</Text></Carte>
        ))}
        <Champ placeholder="Rechercher un médicament (nom ou DCI)" value={q} onChangeText={setQ} />
        <View style={s.ligne}>
          <View style={{ flex: 1 }}><Bouton titre="📷 Scanner" onPress={() => router.push('/scan')} /></View>
          <View style={{ flex: 1 }}><Bouton secondaire titre="Historique" onPress={() => router.push('/historique')} /></View>
        </View>
        <Erreur message={erreur} />
        {charge && <ActivityIndicator />}
      </View>
      <FlatList
        data={resultats}
        keyExtractor={(m) => String(m.id)}
        contentContainerStyle={{ paddingHorizontal: 16, gap: 8 }}
        ListEmptyComponent={!charge ? <Text style={s.petit}>Aucun médicament trouvé.</Text> : undefined}
        renderItem={({ item }) => (
          <Pressable onPress={() => router.push(`/medicament/${item.id}`)}>
            <Carte>
              <Text style={s.sousTitre}>{item.nom_commercial}</Text>
              <Text style={s.petit}>{item.dci} · {item.dosage} · {item.forme}</Text>
              {item.etat === 'DEPRECIEE' && <Badge valeur="DEPRECIE" />}
            </Carte>
          </Pressable>
        )}
        ListFooterComponent={
          <View style={{ gap: 8, paddingVertical: 16 }}>
            <Bouton secondaire titre={utilisateur?.role === 'USAGER' ? 'Je suis professionnel de santé' : 'Espace professionnel'} onPress={() => router.push('/pro')} />
            <Bouton secondaire titre="Se déconnecter" onPress={fermer} />
          </View>
        }
      />
    </View>
  );
}

export default function Index() {
  const { utilisateur, pret } = useSession();
  if (!pret) return <ActivityIndicator style={{ marginTop: 40 }} />;
  return utilisateur ? <Accueil /> : <Connexion />;
}
