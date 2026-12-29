#import <AppKit/AppKit.h>
#import <Security/Security.h>
#import "installation.h"
#include <dlfcn.h>
#include <sys/file.h>
#include <unistd.h>

static NSString *const gameName = @"TransOcean - The Shipping Company";

#import "languages.inc"

static const LauncherText *strings;

static int fail(NSString *message) {
    NSLog(@"%@", message);
    if ([NSProcessInfo.processInfo.arguments containsObject:@"--play"] ||
        [NSProcessInfo.processInfo.arguments containsObject:@"--check"]) return 2;
    NSAlert *alert = [NSAlert new];
    alert.messageText = gameName;
    alert.informativeText = message;
    [alert runModal];
    return 2;
}

static BOOL validSteamLibrary(NSString *path) {
    SecStaticCodeRef code = NULL;
    SecRequirementRef requirement = NULL;
    NSURL *url = [NSURL fileURLWithPath:path];
    if (SecStaticCodeCreateWithPath((__bridge CFURLRef)url, kSecCSDefaultFlags, &code) != errSecSuccess)
        return NO;
    OSStatus result = SecRequirementCreateWithString(
        CFSTR("anchor apple generic and identifier \"libsteam_api\" and certificate leaf[subject.OU] = \"MXGJJ98X76\""),
        kSecCSDefaultFlags, &requirement);
    if (result == errSecSuccess) {
        result = SecStaticCodeCheckValidity(code, kSecCSDefaultFlags, requirement);
        CFRelease(requirement);
    }
    CFRelease(code);
    return result == errSecSuccess;
}

static NSURL *chooseSource(void) {
    NSOpenPanel *panel = [NSOpenPanel openPanel];
    panel.title = gameName;
    panel.message = strings->pick;
    panel.prompt = strings->choose;
    panel.canChooseDirectories = YES;
    panel.canChooseFiles = YES;
    panel.allowsMultipleSelection = NO;
    return [panel runModal] == NSModalResponseOK ? panel.URL : nil;
}

static BOOL steamOnline(NSString *path) {
    // Use Valve's local Steam client. The game's own license check runs in the host.
    void *api = dlopen(path.fileSystemRepresentation, RTLD_NOW | RTLD_LOCAL);
    if (!api) return NO;
    int (*initialize)(char *) = dlsym(api, "SteamAPI_InitFlat");
    void (*shutdown)(void) = dlsym(api, "SteamAPI_Shutdown");
    bool (*loggedOn)(void *) = dlsym(api, "SteamAPI_ISteamUser_BLoggedOn");
    void *(*user)(void) = dlsym(api, "SteamAPI_SteamUser_v024");
    if (!user) user = dlsym(api, "SteamAPI_SteamUser_v023");
    if (!user) user = dlsym(api, "SteamAPI_SteamUser_v022");
    BOOL online = NO;
    char error[1024] = {0};
    if (initialize && shutdown && loggedOn && user && initialize(error) == 0) {
        void *session = user();
        online = session && loggedOn(session);
        shutdown();
    }
    dlclose(api);
    return online;
}

@interface Preferences : NSObject
@property(nonatomic, strong) NSAlert *panel;
@property(nonatomic, strong) NSTextField *label;
@property(nonatomic, strong) NSTextField *status;
@end

@implementation Preferences
- (void)updateLanguage:(NSPopUpButton *)menu {
    strings = &translations[menu.indexOfSelectedItem];
    NSBundle *bundle = NSBundle.mainBundle;
    self.panel.informativeText = [NSString stringWithFormat:@"%@ %@\n%@ %@",
        strings->gameVersion, [bundle objectForInfoDictionaryKey:@"PCNativeGameVersion"],
        strings->appVersion, [bundle objectForInfoDictionaryKey:@"CFBundleShortVersionString"]];
    self.panel.buttons[0].title = strings->play;
    self.panel.buttons[1].title = strings->cancel;
    self.panel.buttons[2].title = strings->saves;
    self.label.stringValue = strings->language;
    self.status.stringValue = strings->steam;
    [self.panel layout];
}
@end

static BOOL chooseSettings(NSMutableDictionary *settings, NSURL *saves) {
    Preferences *preferences = [Preferences new];
    NSAlert *panel = [NSAlert new];
    preferences.panel = panel;
    panel.icon = NSApp.applicationIconImage;
    panel.messageText = gameName;
    [panel addButtonWithTitle:strings->play];
    [panel addButtonWithTitle:strings->cancel];
    [panel addButtonWithTitle:strings->saves];
    NSView *body = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 282, 102)];
    preferences.status = [NSTextField labelWithString:strings->steam];
    preferences.status.textColor = NSColor.secondaryLabelColor;
    preferences.status.frame = NSMakeRect(0, 80, 282, 20);
    [body addSubview:preferences.status];
    preferences.label = [NSTextField labelWithString:strings->language];
    preferences.label.frame = NSMakeRect(0, 46, 104, 20);
    [body addSubview:preferences.label];
    NSPopUpButton *menu = [[NSPopUpButton alloc] initWithFrame:NSMakeRect(103, 42, 179, 28)];
    for (NSUInteger i = 0; i < languageCount; ++i) [menu addItemWithTitle:translations[i].name];
    [menu selectItemAtIndex:strings - translations];
    menu.target = preferences;
    menu.action = @selector(updateLanguage:);
    [body addSubview:menu];
    NSButton *hud = [NSButton checkboxWithTitle:@"Metal HUD" target:nil action:nil];
    hud.frame = NSMakeRect(0, 7, 282, 20);
    hud.state = [settings[@"hud"] boolValue];
    [body addSubview:hud];
    panel.accessoryView = body;
    [preferences updateLanguage:menu];
    for (;;) {
        NSModalResponse response = [panel runModal];
        if (response == NSAlertThirdButtonReturn) {
            [NSWorkspace.sharedWorkspace openURL:saves];
            continue;
        }
        if (response != NSAlertFirstButtonReturn) return NO;
        [settings removeObjectForKey:@"fullscreen"];
        [settings removeObjectForKey:@"mute"];
        settings[@"language"] = strings->code;
        settings[@"hud"] = @(hud.state == NSControlStateValueOn);
        return YES;
    }
}

int main(void) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        [NSApp activate];
        strings = &translations[languageFor(NSLocale.preferredLanguages.firstObject)];
        NSBundle *bundle = NSBundle.mainBundle;
        NSFileManager *fm = NSFileManager.defaultManager;
        NSDictionary *env = NSProcessInfo.processInfo.environment;
        NSArray *arguments = NSProcessInfo.processInfo.arguments;
        BOOL diagnostic = [arguments containsObject:@"--diagnostics"];
        NSString *steam = [NSHomeDirectory() stringByAppendingPathComponent:
            @"Library/Application Support/Steam/Steam.AppBundle/Steam/Contents/MacOS/Frameworks/Steam Helper.app/Contents/MacOS/libsteam_api.dylib"];
        BOOL checkOnly = [arguments containsObject:@"--check"];
        BOOL interactive = !checkOnly && ![arguments containsObject:@"--play"];
        NSURL *selection = nil;
        NSURL *runtime = nil;
        NSURL *state = [[fm URLsForDirectory:NSApplicationSupportDirectory inDomains:NSUserDomainMask].firstObject
            URLByAppendingPathComponent:@"PCNative/TransOcean - The Shipping Company" isDirectory:YES];
        if (diagnostic && [env[@"PCNATIVE_STATE_DIR"] isAbsolutePath])
            state = [NSURL fileURLWithPath:env[@"PCNATIVE_STATE_DIR"] isDirectory:YES];
        for (NSUInteger i = 1; i < arguments.count; ++i) {
            NSString *arg = arguments[i];
            if ([arg isEqualToString:@"--play"] || [arg isEqualToString:@"--check"] ||
                [arg isEqualToString:@"--diagnostics"] || [arg hasPrefix:@"-psn_"]) continue;
            if ([arg isEqualToString:@"-AppleLanguages"]) { ++i; continue; }
            if (![arg isEqualToString:@"--state"] && ![arg isEqualToString:@"--game"] &&
                ![arg isEqualToString:@"--runtime"])
                return fail(strings->badOption);
            if ([arg isEqualToString:@"--game"] &&
                (i + 1 == arguments.count || [arguments[i + 1] hasPrefix:@"--"])) continue;
            if ([arg isEqualToString:@"--game"] && ![arguments[i + 1] length]) { ++i; continue; }
            if (++i >= arguments.count || ![arguments[i] isAbsolutePath])
                return fail(strings->badPath);
            NSURL *url = [NSURL fileURLWithPath:arguments[i]];
            if ([arg isEqualToString:@"--state"]) state = url;
            else if ([arg isEqualToString:@"--runtime"]) runtime = url;
            else selection = url;
        }
        NSURL *config = [state URLByAppendingPathComponent:@"Launcher.plist"];
        NSMutableDictionary *settings = [NSMutableDictionary dictionaryWithContentsOfURL:config] ?: [NSMutableDictionary dictionary];
        if ([settings[@"language"] isKindOfClass:NSString.class])
            strings = &translations[languageFor(settings[@"language"])];
        NSURL *saves = [state URLByAppendingPathComponent:@"users/wintomac/Documents/TransOcean/Savegames" isDirectory:YES];
        NSURL *cache = [state URLByAppendingPathComponent:@"ShaderCache/DXVK" isDirectory:YES];
        NSError *error = nil;
        for (NSURL *dir in @[saves, cache]) {
            if (![fm createDirectoryAtURL:dir withIntermediateDirectories:YES attributes:nil error:&error])
                return fail(error.localizedDescription);
        }
        int lock = open([state URLByAppendingPathComponent:@"game.lock"].fileSystemRepresentation, O_CREAT | O_RDWR, 0600);
        if (lock < 0 || flock(lock, LOCK_EX | LOCK_NB)) return fail(strings->busy);
        NSURL *game = locateGame(selection);
        if (!game && interactive && !selection) {
            selection = chooseSource();
            if (!selection) return 0;
            game = locateGame(selection);
        }
        if (!game) return fail(strings->noGame);
        NSString *issue = nil;
        NSURL *root = resolveGame(game, runtime, state, checkOnly, &issue);
        if (!root) return fail([NSString stringWithFormat:@"%@\n%@",
            strings->invalid, issue]);
        if (checkOnly) {
            printf("Verified %s\n", game.fileSystemRepresentation);
            return 0;
        }
        if (!validSteamLibrary(steam) || ![NSRunningApplication runningApplicationsWithBundleIdentifier:@"com.valvesoftware.steam"].count)
            return fail(strings->signIn);
        setenv("SteamAppId", "289930", 1);
        setenv("SteamGameId", "289930", 1);
        if (!steamOnline(steam))
            return fail(strings->online);
        NSURL *registry = [state URLByAppendingPathComponent:@"user.reg"];
        if (![fm fileExistsAtPath:registry.path] &&
            ![fm copyItemAtURL:[bundle URLForResource:@"Defaults" withExtension:@"reg"] toURL:registry error:&error])
            return fail(error.localizedDescription);
        if (interactive) {
            if (!chooseSettings(settings, saves)) return 0;
            if (![settings writeToURL:config error:&error]) return fail(error.localizedDescription);
        }
        NSURL *host = [bundle.executableURL.URLByDeletingLastPathComponent URLByAppendingPathComponent:@"transocean-arm64"];
        NSURL *exe = [root URLByAppendingPathComponent:@"TransOcean.exe"];
        NSURL *driver = [bundle.privateFrameworksURL URLByAppendingPathComponent:@"libMoltenVK.dylib"];
        NSURL *icd = [state URLByAppendingPathComponent:@"MoltenVK_icd.json"];
        NSDictionary *manifest = @{@"file_format_version":@"1.0.0",
            @"ICD":@{@"library_path":driver.path, @"api_version":@"1.3.0", @"is_portability_driver":@YES}};
        NSData *data = [NSJSONSerialization dataWithJSONObject:manifest options:0 error:&error];
        if (!data || ![data writeToURL:icd options:NSDataWritingAtomic error:&error]) return fail(error.localizedDescription);
        for (NSString *name in env) {
            for (NSString *prefix in @[@"WINTOMAC_", @"Steam", @"STEAM_", @"DYLD_", @"MONO_", @"DXVK_", @"VK_", @"MVK_"]) {
                if ([name hasPrefix:prefix]) {
                    unsetenv(name.UTF8String);
                    break;
                }
            }
        }
        BOOL muted = diagnostic || [env[@"PCNATIVE_TEST_MUTED"] boolValue];
        NSMutableDictionary *options = [@{
            @"WINTOMAC_ROOT":root.path, @"WINTOMAC_DLLPATH":root.path, @"WINTOMAC_APPNAME":gameName,
            @"WINTOMAC_DATA_DIR":state.path, @"WINTOMAC_BUNDLED_ONLY":@"1", @"WINTOMAC_PROFILE_TEMP":@"1",
            @"WINTOMAC_REGISTRY":[state URLByAppendingPathComponent:@"user.reg"].path,
            @"WINTOMAC_JIT":@"interp-control", @"WINTOMAC_JIT_THRESHOLD":@"6",
            @"WINTOMAC_IMAGE_MAP_RETRIES":@"3", @"MONO_DEBUG":@"explicit-null-checks",
            @"WINTOMAC_SCALE_WINDOW":@"1", @"WINTOMAC_WAIT_BACKEND":@"dispatch",
            @"SteamAppId":@"289930", @"SteamGameId":@"289930", @"WINTOMAC_STEAM_API":steam,
            @"DXVK_CONFIG":@"d3d9.maxFrameRate = 60", @"VK_DRIVER_FILES":icd.path, @"DXVK_LOG_PATH":state.path, @"DXVK_SHADER_CACHE_PATH":cache.path,
            @"MVK_CONFIG_PIPELINE_CACHE_PATH":cache.path,
            @"MTL_HUD_ENABLED":diagnostic || [settings[@"hud"] boolValue] || [env[@"MTL_HUD_ENABLED"] boolValue] ? @"1" : @"0"
        } mutableCopy];
        if (diagnostic) {
            options[@"WINTOMAC_DESKTOP_SIZE"] = @"1400x900";
            options[@"WINTOMAC_FORCE_WINDOWED"] = @"1";
            options[@"WINTOMAC_FRAME_LOG"] = [state URLByAppendingPathComponent:@"frames.tsv"].path;
        }
        if (muted) {
            options[@"SDL_AUDIO_DRIVER"] = @"dummy";
            options[@"SDL_AUDIODRIVER"] = @"dummy";
            options[@"WINTOMAC_AUDIO_NULL"] = @"1";
        }
        for (NSString *key in options) setenv(key.UTF8String, [options[key] UTF8String], 1);
        if (chdir(state.fileSystemRepresentation) ||
            !freopen([state URLByAppendingPathComponent:@"Player.log"].fileSystemRepresentation, "w", stdout) ||
            dup2(STDOUT_FILENO, STDERR_FILENO) < 0) return fail(@(strerror(errno)));
        NSMutableArray *args = [@[host.path, exe.path, @"-force-d3d9", @"-force-gfx-mt",
                                  @"-logFile", @"-"] mutableCopy];
        if (diagnostic) [args addObjectsFromArray:@[@"-screen-fullscreen", @"0",
            @"-screen-width", @"1400", @"-screen-height", @"900"]];
        if (muted) [args addObject:@"-noaudio"];
        char **execArgs = calloc(args.count + 1, sizeof(*execArgs));
        for (NSUInteger i = 0; i < args.count; i++) execArgs[i] = (char *)[args[i] UTF8String];
        execv(execArgs[0], execArgs);
        return fail(@(strerror(errno)));
    }
}
