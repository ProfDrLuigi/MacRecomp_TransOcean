#import <AppKit/AppKit.h>

typedef struct {
    NSString *code;
    NSString *name;
    NSString *gameVersion;
    NSString *appVersion;
    NSString *language;
    NSString *play;
    NSString *cancel;
    NSString *saves;
    NSString *steam;
    NSString *choose;
    NSString *pick;
    NSString *noGame;
    NSString *invalid;
    NSString *busy;
    NSString *signIn;
    NSString *online;
    NSString *badOption;
    NSString *badPath;
} LauncherText;

static const LauncherText translations[] = {
    {@"en", @"English", @"Game version", @"App version", @"Language",
     @"Play", @"Cancel", @"Saves", @"Steam online",
     @"Choose", @"Choose the TransOcean installation folder or app.",
     @"A compatible TransOcean installation was not found.",
     @"Check the game version and the local PCNative player.", @"TransOcean is already running.",
     @"Open Steam for macOS and sign in with your TransOcean account.",
     @"Go online in Steam and start TransOcean again.", @"Unknown option.", @"An absolute path is required."},
    {@"de", @"Deutsch", @"Spielversion", @"App-Version", @"Sprache",
     @"Spielen", @"Abbrechen", @"Spielstände", @"Steam online",
     @"Auswählen", @"Wähle den TransOcean-Installationsordner oder die App.",
     @"Keine passende TransOcean-Installation gefunden.",
     @"Prüfe die Spielversion und den lokalen PCNative-Player.", @"TransOcean läuft bereits.",
     @"Öffne Steam für macOS und melde dich mit deinem TransOcean-Konto an.",
     @"Wähle in Steam unter Account „Online gehen“ und starte TransOcean erneut.", @"Unbekannte Option.", @"Gib einen absoluten Pfad an."},
    {@"fr", @"Français", @"Version du jeu", @"Version de l’app", @"Langue",
     @"Jouer", @"Annuler", @"Sauvegardes", @"Steam en ligne",
     @"Choisir", @"Sélectionnez le dossier d’installation ou l’app TransOcean.",
     @"Aucune installation compatible de TransOcean trouvée.",
     @"Vérifiez la version du jeu et le lecteur PCNative local.", @"TransOcean est déjà en cours d’exécution.",
     @"Ouvrez Steam pour macOS et connectez-vous avec votre compte TransOcean.",
     @"Passez en mode en ligne dans Steam et relancez TransOcean.", @"Option inconnue.", @"Indiquez un chemin absolu."},
    {@"it", @"Italiano", @"Versione del gioco", @"Versione dell’app", @"Lingua",
     @"Gioca", @"Annulla", @"Salvataggi", @"Steam online",
     @"Scegli", @"Seleziona la cartella di installazione o l’app TransOcean.",
     @"Nessuna installazione compatibile di TransOcean trovata.",
     @"Controlla la versione del gioco e il lettore PCNative locale.", @"TransOcean è già in esecuzione.",
     @"Apri Steam per macOS e accedi con il tuo account TransOcean.",
     @"Passa alla modalità online in Steam e riavvia TransOcean.", @"Opzione sconosciuta.", @"Specifica un percorso assoluto."},
    {@"es", @"Español", @"Versión del juego", @"Versión de la app", @"Idioma",
     @"Jugar", @"Cancelar", @"Partidas", @"Steam en línea",
     @"Elegir", @"Selecciona la carpeta de instalación o la app de TransOcean.",
     @"No se ha encontrado una instalación compatible de TransOcean.",
     @"Comprueba la versión del juego y el reproductor local de PCNative.", @"TransOcean ya está en ejecución.",
     @"Abre Steam para macOS e inicia sesión con tu cuenta de TransOcean.",
     @"Pasa al modo en línea en Steam y vuelve a iniciar TransOcean.", @"Opción desconocida.", @"Indica una ruta absoluta."},
    {@"hu", @"Magyar", @"Játékverzió", @"Alkalmazásverzió", @"Nyelv",
     @"Játék", @"Mégse", @"Mentések", @"Steam online",
     @"Kiválasztás", @"Válaszd ki a TransOcean telepítési mappáját vagy az alkalmazást.",
     @"Nem található kompatibilis TransOcean-telepítés.",
     @"Ellenőrizd a játék verzióját és a helyi PCNative lejátszót.", @"A TransOcean már fut.",
     @"Nyisd meg a Steam macOS-verzióját, és jelentkezz be a TransOcean-fiókoddal.",
     @"Válts online módra a Steamben, majd indítsd újra a TransOceant.", @"Ismeretlen beállítás.", @"Adj meg abszolút elérési utat."},
    {@"cs", @"Čeština", @"Verze hry", @"Verze aplikace", @"Jazyk",
     @"Hrát", @"Zrušit", @"Uložené hry", @"Steam online",
     @"Vybrat", @"Vyberte instalační složku nebo aplikaci TransOcean.",
     @"Nebyla nalezena kompatibilní instalace hry TransOcean.",
     @"Zkontrolujte verzi hry a místní přehrávač PCNative.", @"TransOcean už běží.",
     @"Otevřete Steam pro macOS a přihlaste se k účtu s hrou TransOcean.",
     @"Ve službě Steam přejděte do režimu online a spusťte TransOcean znovu.", @"Neznámá volba.", @"Zadejte absolutní cestu."},
    {@"pl", @"Polski", @"Wersja gry", @"Wersja aplikacji", @"Język",
     @"Graj", @"Anuluj", @"Zapisy", @"Steam online",
     @"Wybierz", @"Wybierz folder instalacyjny lub aplikację TransOcean.",
     @"Nie znaleziono zgodnej instalacji gry TransOcean.",
     @"Sprawdź wersję gry i lokalny odtwarzacz PCNative.", @"TransOcean jest już uruchomiony.",
     @"Otwórz Steam dla macOS i zaloguj się na konto z grą TransOcean.",
     @"Włącz tryb online w Steam i uruchom TransOcean ponownie.", @"Nieznana opcja.", @"Podaj ścieżkę bezwzględną."},
    {@"ru", @"Русский", @"Версия игры", @"Версия приложения", @"Язык",
     @"Играть", @"Отмена", @"Сохранения", @"Steam в сети",
     @"Выбрать", @"Выберите папку установки или приложение TransOcean.",
     @"Совместимая версия TransOcean не найдена.",
     @"Проверьте версию игры и установленный проигрыватель PCNative.", @"TransOcean уже запущена.",
     @"Откройте Steam для macOS и войдите в аккаунт с игрой TransOcean.",
     @"Включите сетевой режим в Steam и снова запустите TransOcean.", @"Неизвестный параметр.", @"Укажите абсолютный путь."},
    {@"zh-Hant", @"繁體中文", @"遊戲版本", @"應用程式版本", @"語言",
     @"開始遊戲", @"取消", @"存檔", @"Steam 已連線",
     @"選擇", @"請選擇 TransOcean 安裝資料夾或應用程式。",
     @"找不到相容的 TransOcean 安裝版本。",
     @"請檢查遊戲版本及本機的 PCNative 播放器。", @"TransOcean 已在執行中。",
     @"請開啟 macOS 版 Steam，並登入擁有 TransOcean 的帳號。",
     @"請在 Steam 中切換至線上模式，然後重新啟動 TransOcean。", @"未知選項。", @"請指定絕對路徑。"}
};

static const NSUInteger languageCount = sizeof(translations) / sizeof(translations[0]);

static NSUInteger languageFor(NSString *code) {
    NSString *language = [NSLocale componentsFromLocaleIdentifier:code][NSLocaleLanguageCode];
    for (NSUInteger i = 0; i < languageCount; ++i) {
        if ([translations[i].code isEqualToString:code] || [translations[i].code isEqualToString:language])
            return i;
    }
    if ([language isEqualToString:@"zh"] &&
        ([code containsString:@"Hant"] || [code containsString:@"TW"] || [code containsString:@"HK"]))
        return languageCount - 1;
    return 0;
}