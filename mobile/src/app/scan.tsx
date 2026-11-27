import { CameraView, useCameraPermissions } from 'expo-camera';
import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';
import { useRef, useState } from 'react';
import { Text, View } from 'react-native';

import { api } from '../lib/api';
import { Bouton, Erreur, s } from '../lib/ui';

export default function Scan() {
  const [permission, demanderPermission] = useCameraPermissions();
  const [message, setMessage] = useState<string | null>(null);
  const [charge, setCharge] = useState(false);
  const enCours = useRef(false);

  async function codeLu({ data }: { data: string }) {
    if (enCours.current) return;
    enCours.current = true;
    try {
      const m = await api(`/scan/code/${encodeURIComponent(data)}`);
      router.replace(`/medicament/${m.id}`);
    } catch (e: any) {
      setMessage(`${e.message} (code ${data})`);
      setTimeout(() => (enCours.current = false), 2500);
    }
  }

  async function photo() {
    const r = await ImagePicker.launchCameraAsync({ quality: 0.6, mediaTypes: ['images'] });
    if (r.canceled) return;
    const image = r.assets[0];
    const formulaire = new FormData();
    formulaire.append('image', { uri: image.uri, name: 'boite.jpg', type: image.mimeType ?? 'image/jpeg' } as any);
    setCharge(true);
    try {
      const res = await api('/scan/photo', { method: 'POST', body: formulaire });
      if (res.medicament) router.replace(`/medicament/${res.medicament.id}`);
      else setMessage(`Produit lu (${res.lu?.nom ?? 'illisible'}) mais absent du catalogue : rapprochez-vous d'une officine.`);
    } catch (e: any) {
      setMessage(e.message);
    } finally {
      setCharge(false);
    }
  }

  if (!permission) return null;
  if (!permission.granted) {
    return (
      <View style={[s.ecran, s.contenu]}>
        <Text style={s.texte}>PharmIA a besoin de la caméra pour scanner le code-barres de la boîte.</Text>
        <Bouton titre="Autoriser la caméra" onPress={demanderPermission} />
      </View>
    );
  }

  return (
    <View style={s.ecran}>
      <CameraView
        style={{ flex: 1 }}
        facing="back"
        barcodeScannerSettings={{ barcodeTypes: ['ean13', 'ean8', 'qr', 'datamatrix', 'code128'] }}
        onBarcodeScanned={codeLu}
      />
      <View style={s.contenu}>
        <Text style={s.petit}>Visez le code-barres de la boîte, ou prenez la boîte en photo.</Text>
        <Erreur message={message} />
        <Bouton secondaire titre="Photographier la boîte" onPress={photo} charge={charge} />
      </View>
    </View>
  );
}
