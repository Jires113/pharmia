import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';

import { FournisseurSession } from '../lib/session';
import { couleurs } from '../lib/ui';

export default function Layout() {
  return (
    <FournisseurSession>
      <StatusBar style="light" />
      <Stack screenOptions={{ headerStyle: { backgroundColor: couleurs.primaire }, headerTintColor: '#fff' }}>
        <Stack.Screen name="index" options={{ title: 'PharmIA' }} />
        <Stack.Screen name="medicament/[id]" options={{ title: 'Fiche médicament' }} />
        <Stack.Screen name="scan" options={{ title: 'Scanner' }} />
        <Stack.Screen name="historique" options={{ title: 'Mon historique' }} />
        <Stack.Screen name="pro" options={{ title: 'Espace professionnel' }} />
      </Stack>
    </FournisseurSession>
  );
}
