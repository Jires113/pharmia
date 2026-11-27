import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, ReactNode, useContext, useEffect, useState } from 'react';

import { api, definirJeton } from './api';

export type Utilisateur = { id: number; nom: string; telephone: string; role: 'USAGER' | 'PRO' | 'ADMIN'; demande_pro: string | null };

type Session = {
  utilisateur: Utilisateur | null;
  pret: boolean;
  ouvrir: (jeton: string, u: Utilisateur) => Promise<void>;
  fermer: () => Promise<void>;
};

const Contexte = createContext<Session>(null as unknown as Session);

export function FournisseurSession({ children }: { children: ReactNode }) {
  const [utilisateur, setUtilisateur] = useState<Utilisateur | null>(null);
  const [pret, setPret] = useState(false);

  useEffect(() => {
    (async () => {
      const jeton = await AsyncStorage.getItem('jeton');
      if (jeton) {
        definirJeton(jeton);
        try {
          setUtilisateur(await api('/auth/moi'));
        } catch {
          const cache = await AsyncStorage.getItem('utilisateur'); // hors ligne : on garde la session
          if (cache) setUtilisateur(JSON.parse(cache));
        }
      }
      setPret(true);
    })();
  }, []);

  async function ouvrir(jeton: string, u: Utilisateur) {
    definirJeton(jeton);
    await AsyncStorage.multiSet([['jeton', jeton], ['utilisateur', JSON.stringify(u)]]);
    setUtilisateur(u);
  }

  async function fermer() {
    definirJeton(null);
    await AsyncStorage.multiRemove(['jeton', 'utilisateur']);
    setUtilisateur(null);
  }

  return <Contexte.Provider value={{ utilisateur, pret, ouvrir, fermer }}>{children}</Contexte.Provider>;
}

export const useSession = () => useContext(Contexte);
