"""1.0.2: gezielte ASO-Korrekturen und mehrsprachiger Werbetext für alle 50 Store-Locales.

Nur Name/Untertitel/Keywords/Promo/Beschreibung; Name und bestehende Beschreibungen
bleiben unverändert. IAP-Texte und Neuerungen sind ausdrücklich nicht Teil dieses Schritts.
Einträge in SEO ersetzen ausschließlich die genannten Felder; der Rest bleibt im Bestand.
"""

SEO = {
    # Suchwörter nicht doppelt ausspielen; generische Speicher-/Editor-Begriffe
    # dort durch präzisere, tatsächlich vorhandene Funktionen ersetzen.
    "en-US": {
        "subtitle": "Swipe, sort, keep or revisit",
        "keywords": "storage,duplicates,delete,organize,album,camera roll,private,hide,collage,compress,screenshots",
    },
    "en-GB": {
        "subtitle": "Swipe through your gallery",
        "keywords": "cleanup,declutter,large files,duplicate,memory,screenshots,videos,secret,lock,folder,organiser,tidy",
    },
    "en-AU": {
        "subtitle": "Swipe to sort your camera roll",
        "keywords": "cleanup,storage,space,duplicate,gallery,large files,screenshots,secret,lock,folder,organiser,tidy",
    },
    "en-CA": {
        "subtitle": "Swipe to sort your library",
        "keywords": "cleanup,declutter,gallery,duplicate,large files,screenshots,videos,secret,lock,folder,organizer",
    },
    "de-DE": {"keywords": "tresor,duplikate,löschen,galerie,album,bilder,video,verstecken,collage,bearbeiten,große dateien"},
    "es-ES": {"keywords": "caja fuerte,duplicados,borrar,galería,álbum,almacenamiento,privado,ocultar,archivos grandes"},
    "fr-FR": {"keywords": "coffre-fort,doublons,supprimer,galerie,album,stockage,privé,cacher,collage,gros fichiers,compresser"},
    "ja": {"keywords": "削除,重複,動画,アルバム,カメラロール,非表示,プライバシー,編集,大容量"},
    "pt-BR": {"keywords": "cofre,duplicadas,apagar,galeria,álbum,armazenamento,privado,ocultar,colagem,editor,arquivos grandes"},
    "zh-Hant": {"keywords": "相簿,刪除,重複,容量,隱藏,加密,拼貼,編輯,壓縮,影片,截圖,圖庫,大檔案"},
    "pl": {"keywords": "sejf,duplikaty,usuwanie,galeria,album,duże pliki,prywatne,ukryj,kolaż,kompresja,wideo,zrzuty"},
}

# Jede Variante nennt ausdrücklich die Sprachverfügbarkeit und den Nutzen.
# Keine Pauschalbehauptung, dass Fotos das Gerät nie verlassen: die App lädt
# keine Fotos hoch, in der werbefinanzierten Variante läuft jedoch ein SDK.
PROMO = {
    "ar-SA": "يتوفر GaleriQ بلغات كثيرة. رتّب صورك بالسحب؛ لا حذف إلا بعد تأكيد iOS. لا حساب ولا رفع للصور.",
    "bn-BD": "GaleriQ অনেক ভাষায় উপলব্ধ। সোয়াইপ করে ছবি সাজান; iOS-এ নিশ্চিত না করলে কিছু মোছা হয় না। অ্যাকাউন্ট বা ছবি আপলোডের দরকার নেই।",
    "ca": "GaleriQ està disponible en molts idiomes. Endreça les fotos lliscant; només s'esborren amb la confirmació d'iOS. Sense compte ni pujada de fotos.",
    "zh-Hans": "GaleriQ 支持多种语言。滑动整理照片，删除前还需在 iOS 中确认。无需账户，GaleriQ 也不会上传你的照片。",
    "zh-Hant": "GaleriQ 支援多種語言。滑動整理照片，刪除前還須在 iOS 中確認。無須帳號，GaleriQ 也不會上傳你的照片。",
    "hr": "GaleriQ je dostupan na mnogim jezicima. Povuci za sređivanje fotografija; brisanje traži potvrdu u iOS-u. Bez računa i prijenosa fotografija.",
    "cs": "GaleriQ je dostupný v mnoha jazycích. Fotky roztřídíte přejetím; smazání vyžaduje potvrzení v iOS. Bez účtu a nahrávání fotek.",
    "da": "GaleriQ fås på mange sprog. Sortér fotos med et swipe; sletning kræver bekræftelse i iOS. Ingen konto eller upload af dine fotos.",
    "nl-NL": "GaleriQ is beschikbaar in veel talen. Sorteer foto's met een swipe; verwijderen vereist bevestiging in iOS. Geen account of upload van je foto's.",
    "en-AU": "GaleriQ is available in many languages. Sort your camera roll with a swipe; deletion needs iOS confirmation. No account or photo uploads.",
    "en-CA": "GaleriQ is available in many languages. Swipe to sort your library; deletion needs iOS confirmation. No account or photo uploads.",
    "en-GB": "GaleriQ is available in many languages. Swipe through your gallery; deletion needs iOS confirmation. No account or photo uploads.",
    "en-US": "GaleriQ is available in many languages. Swipe to sort photos; deletion needs iOS confirmation. No account or photo uploads.",
    "fi": "GaleriQ on saatavilla monilla kielillä. Järjestä kuvat pyyhkäisemällä; poistaminen edellyttää iOS-vahvistusta. Ei tiliä eikä kuvien latausta palveluun.",
    "fr-FR": "GaleriQ est disponible dans de nombreuses langues. Triez vos photos d’un geste ; suppression uniquement après confirmation iOS. Sans compte ni envoi de photos.",
    "fr-CA": "GaleriQ est disponible en plusieurs langues. Triez vos photos d’un glissement ; suppression seulement après confirmation iOS. Sans compte ni téléversement de photos.",
    "de-DE": "GaleriQ gibt es in vielen Sprachen. Sortiere Fotos per Wisch; gelöscht wird erst nach Bestätigung durch iOS. Kein Konto, kein Foto-Upload.",
    "el": "Το GaleriQ διατίθεται σε πολλές γλώσσες. Ταξινόμησε φωτογραφίες με σύρσιμο· η διαγραφή απαιτεί επιβεβαίωση από το iOS. Χωρίς λογαριασμό ή αποστολή φωτογραφιών.",
    "gu-IN": "GaleriQ ઘણી ભાષાઓમાં ઉપલબ્ધ છે. સ્વાઇપ કરીને ફોટા ગોઠવો; iOSમાં પુષ્ટિ વિના કંઈ ડિલીટ થતું નથી. એકાઉન્ટ કે ફોટા અપલોડ કરવાની જરૂર નથી.",
    "he": "GaleriQ זמין בשפות רבות. ממיינים תמונות בהחלקה; מחיקה דורשת אישור ב-iOS. בלי חשבון ובלי העלאה של התמונות שלך.",
    "hi": "GaleriQ कई भाषाओं में उपलब्ध है। स्वाइप करके फ़ोटो छाँटें; iOS की पुष्टि के बाद ही डिलीट होती हैं। खाता या फ़ोटो अपलोड नहीं चाहिए।",
    "hu": "A GaleriQ sok nyelven elérhető. Rendezd a fotóidat húzással; a törléshez iOS-megerősítés kell. Nincs szükség fiókra, a fotóidat nem tölti fel.",
    "id": "GaleriQ tersedia dalam banyak bahasa. Rapikan foto dengan geser; penghapusan perlu konfirmasi iOS. Tanpa akun atau unggahan foto.",
    "it": "GaleriQ è disponibile in molte lingue. Riordina le foto scorrendo; l'eliminazione richiede la conferma di iOS. Niente account né caricamento delle foto.",
    "ja": "GaleriQは多くの言語に対応。写真をスワイプで整理し、削除にはiOSの確認が必要です。アカウントも写真のアップロードも不要です。",
    "kn-IN": "GaleriQ ಹಲವು ಭಾಷೆಗಳಲ್ಲಿ ಲಭ್ಯವಿದೆ. ಸ್ವೈಪ್ ಮಾಡಿ ಫೋಟೋಗಳನ್ನು ವಿಂಗಡಿಸಿ; iOS ದೃಢೀಕರಣವಿಲ್ಲದೆ ಅಳಿಸಲಾಗುವುದಿಲ್ಲ. ಖಾತೆ ಅಥವಾ ಫೋಟೋ ಅಪ್‌ಲೋಡ್ ಅಗತ್ಯವಿಲ್ಲ.",
    "ko": "GaleriQ는 여러 언어로 제공됩니다. 스와이프로 사진을 정리하세요. 삭제하려면 iOS 확인이 필요해요. 계정도 사진 업로드도 필요 없어요.",
    "ms": "GaleriQ tersedia dalam banyak bahasa. Susun foto dengan leretan; pemadaman memerlukan pengesahan iOS. Tiada akaun atau muat naik foto.",
    "ml-IN": "GaleriQ പല ഭാഷകളിൽ ലഭ്യമാണ്. സ്വൈപ്പ് ചെയ്ത് ഫോട്ടോകൾ ക്രമീകരിക്കൂ; ഇല്ലാതാക്കാൻ iOS സ്ഥിരീകരണം വേണം. അക്കൗണ്ടോ ഫോട്ടോ അപ്‌ലോഡോ വേണ്ട.",
    "mr-IN": "GaleriQ अनेक भाषांमध्ये उपलब्ध आहे. स्वाइप करून फोटो लावा; डिलीट करण्यासाठी iOS ची पुष्टी हवी. खाते किंवा फोटो अपलोड करण्याची गरज नाही.",
    "no": "GaleriQ finnes på mange språk. Sorter bilder med et sveip; sletting krever bekreftelse i iOS. Ingen konto eller opplasting av bildene dine.",
    "or-IN": "GaleriQ ଅନେକ ଭାଷାରେ ଉପଲବ୍ଧ। ସ୍ୱାଇପ କରି ଫଟୋ ସଜାନ୍ତୁ; iOS ନିଶ୍ଚିତକରଣ ବିନା ଡିଲିଟ ହେବ ନାହିଁ। ଆକାଉଣ୍ଟ କିମ୍ବା ଫଟୋ ଅପଲୋଡ ଦରକାର ନାହିଁ।",
    "pl": "GaleriQ jest dostępny w wielu językach. Porządkuj zdjęcia przesunięciem; usunięcie wymaga potwierdzenia w iOS. Bez konta i wysyłania zdjęć.",
    "pt-BR": "O GaleriQ está disponível em vários idiomas. Organize fotos deslizando; apagar exige confirmação no iOS. Sem conta ou envio das suas fotos.",
    "pt-PT": "O GaleriQ está disponível em vários idiomas. Organize fotos com um gesto; apagar exige confirmação no iOS. Sem conta nem envio das suas fotos.",
    "pa-IN": "GaleriQ ਕਈ ਭਾਸ਼ਾਵਾਂ ਵਿੱਚ ਉਪਲਬਧ ਹੈ। ਸਵਾਈਪ ਕਰਕੇ ਫ਼ੋਟੋਆਂ ਸਜਾਓ; iOS ਦੀ ਪੁਸ਼ਟੀ ਤੋਂ ਬਿਨਾਂ ਨਹੀਂ ਮਿਟਦੀਆਂ। ਖਾਤਾ ਜਾਂ ਫ਼ੋਟੋਆਂ ਅੱਪਲੋਡ ਕਰਨ ਦੀ ਲੋੜ ਨਹੀਂ।",
    "ro": "GaleriQ este disponibil în multe limbi. Ordonează pozele prin glisare; ștergerea cere confirmare în iOS. Fără cont și fără încărcarea pozelor.",
    "ru": "GaleriQ доступен на многих языках. Сортируйте фото свайпом; удаление требует подтверждения в iOS. Без аккаунта и загрузки ваших фото.",
    "sk": "GaleriQ je dostupný v mnohých jazykoch. Fotky roztriedite potiahnutím; vymazanie vyžaduje potvrdenie v iOS. Bez účtu a nahrávania fotiek.",
    "sl-SI": "GaleriQ je na voljo v številnih jezikih. Fotografije urediš s potegom; brisanje zahteva potrditev v iOS. Brez računa in nalaganja fotografij.",
    "es-MX": "GaleriQ está disponible en muchos idiomas. Ordena tus fotos deslizando; borrar requiere confirmación en iOS. Sin cuenta ni subida de fotos.",
    "es-ES": "GaleriQ está disponible en muchos idiomas. Ordena tus fotos deslizando; borrar requiere confirmación en iOS. Sin cuenta ni subida de fotos.",
    "sv": "GaleriQ finns på många språk. Sortera bilder med ett svep; radering kräver bekräftelse i iOS. Inget konto eller uppladdning av dina bilder.",
    "ta-IN": "GaleriQ பல மொழிகளில் கிடைக்கிறது. ஸ்வைப் செய்து புகைப்படங்களை ஒழுங்குபடுத்துங்கள்; நீக்க iOS உறுதிப்படுத்தல் தேவை. கணக்கோ புகைப்படப் பதிவேற்றமோ தேவையில்லை.",
    "te-IN": "GaleriQ అనేక భాషల్లో అందుబాటులో ఉంది. స్వైప్ చేసి ఫోటోలు సర్దండి; తొలగించడానికి iOS నిర్ధారణ కావాలి. ఖాతా లేదా ఫోటో అప్‌లోడ్ అవసరం లేదు.",
    "th": "GaleriQ มีให้ใช้หลายภาษา ปัดจัดรูปภาพได้ง่าย ๆ การลบต้องยืนยันผ่าน iOS ไม่ต้องมีบัญชี และ GaleriQ ไม่อัปโหลดรูปของคุณ",
    "tr": "GaleriQ birçok dilde mevcut. Fotoğraflarını kaydırarak düzenle; silmek için iOS onayı gerekir. Hesap gerekmez, GaleriQ fotoğraflarını yüklemez.",
    "uk": "GaleriQ доступний багатьма мовами. Сортуйте фото свайпом; видалення потребує підтвердження в iOS. Без акаунта й завантаження ваших фото.",
    "ur-PK": "GaleriQ کئی زبانوں میں دستیاب ہے۔ سوائپ کر کے تصاویر ترتیب دیں؛ حذف کرنے کے لیے iOS کی تصدیق ضروری ہے۔ اکاؤنٹ یا تصاویر اپ لوڈ کرنے کی ضرورت نہیں۔",
    "vi": "GaleriQ có nhiều ngôn ngữ. Vuốt để sắp xếp ảnh; chỉ xóa sau khi xác nhận trên iOS. Không cần tài khoản, GaleriQ không tải ảnh lên.",
}
