import { ReactNode } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, TextInputProps, View } from 'react-native';

export const couleurs = { primaire: '#0b7a53', danger: '#b42318', attention: '#b54708', texte: '#1d2939', gris: '#667085', fond: '#f6f7f9' };

export function Bouton({ titre, onPress, secondaire, charge }: { titre: string; onPress: () => void; secondaire?: boolean; charge?: boolean }) {
  return (
    <Pressable onPress={onPress} disabled={charge} style={[s.bouton, secondaire && s.boutonSecondaire]}>
      {charge ? <ActivityIndicator color="#fff" /> : <Text style={[s.boutonTexte, secondaire && { color: couleurs.primaire }]}>{titre}</Text>}
    </Pressable>
  );
}

export function Champ(props: TextInputProps) {
  return <TextInput placeholderTextColor={couleurs.gris} {...props} style={[s.champ, props.style]} />;
}

export function Carte({ children }: { children: ReactNode }) {
  return <View style={s.carte}>{children}</View>;
}

export function Erreur({ message }: { message?: string | null }) {
  return message ? <Text style={{ color: couleurs.danger, marginVertical: 6 }}>{message}</Text> : null;
}

const COULEUR_VERDICT: Record<string, string> = {
  CONFORME: couleurs.primaire, SOURCEE: couleurs.primaire,
  DOUTEUX: couleurs.attention, INDETERMINE: couleurs.attention, SANS_SOURCE: couleurs.attention, ORIENTATION: couleurs.attention,
  DEPRECIE: couleurs.danger, DEPRECIEE: couleurs.danger,
};

export function Badge({ valeur }: { valeur: string }) {
  return <Text style={[s.badge, { backgroundColor: COULEUR_VERDICT[valeur] ?? couleurs.gris }]}>{valeur.replace('_', ' ')}</Text>;
}

export const s = StyleSheet.create({
  ecran: { flex: 1, backgroundColor: couleurs.fond },
  contenu: { padding: 16, gap: 10 },
  titre: { fontSize: 22, fontWeight: '700', color: couleurs.texte },
  sousTitre: { fontSize: 16, fontWeight: '600', color: couleurs.texte, marginTop: 6 },
  texte: { fontSize: 15, color: couleurs.texte, lineHeight: 21 },
  petit: { fontSize: 12, color: couleurs.gris },
  champ: { backgroundColor: '#fff', borderWidth: 1, borderColor: '#d0d5dd', borderRadius: 8, padding: 12, fontSize: 15, color: couleurs.texte },
  bouton: { backgroundColor: couleurs.primaire, borderRadius: 8, padding: 14, alignItems: 'center' },
  boutonSecondaire: { backgroundColor: '#fff', borderWidth: 1, borderColor: couleurs.primaire },
  boutonTexte: { color: '#fff', fontWeight: '600', fontSize: 15 },
  carte: { backgroundColor: '#fff', borderRadius: 10, padding: 14, gap: 6, borderWidth: 1, borderColor: '#eaecf0' },
  badge: { alignSelf: 'flex-start', color: '#fff', fontWeight: '700', fontSize: 12, paddingHorizontal: 8, paddingVertical: 3, borderRadius: 6, overflow: 'hidden' },
  ligne: { flexDirection: 'row', gap: 8 },
});
