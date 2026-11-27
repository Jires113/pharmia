import AsyncStorage from '@react-native-async-storage/async-storage';

export const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

let jeton: string | null = null;

export function definirJeton(valeur: string | null) {
  jeton = valeur;
}

export class ErreurApi extends Error {
  constructor(message: string, public statut: number) {
    super(message);
  }
}

export async function api<T = any>(chemin: string, options: RequestInit = {}): Promise<T> {
  const estFormulaire = options.body instanceof FormData;
  let reponse: Response;
  try {
    reponse = await fetch(API_URL + chemin, {
      ...options,
      headers: {
        ...(estFormulaire ? {} : { 'Content-Type': 'application/json' }),
        ...(jeton ? { Authorization: `Bearer ${jeton}` } : {}),
        ...options.headers,
      },
    });
  } catch {
    throw new ErreurApi('Pas de connexion réseau.', 0);
  }
  const corps = await reponse.json().catch(() => ({}));
  if (!reponse.ok) {
    const detail = typeof corps.detail === 'string' ? corps.detail : 'Données invalides.';
    throw new ErreurApi(detail, reponse.status);
  }
  return corps as T;
}

export const post = <T = any>(chemin: string, donnees: unknown) =>
  api<T>(chemin, { method: 'POST', body: JSON.stringify(donnees) });

// Cache hors ligne des fiches consultées (UC-09 A3).
export async function ficheEnCache(id: string) {
  const brut = await AsyncStorage.getItem(`fiche:${id}`);
  return brut ? JSON.parse(brut) : null;
}

export async function mettreEnCache(id: string, fiche: unknown) {
  await AsyncStorage.setItem(`fiche:${id}`, JSON.stringify({ ...(fiche as object), enregistre_le: new Date().toISOString() }));
}
