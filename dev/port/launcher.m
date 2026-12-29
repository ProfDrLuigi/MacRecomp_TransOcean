#import <AppKit/AppKit.h>
#import <Security/Security.h>
#include <sys/file.h>
#include <unistd.h>

static NSString *const gameName = @"TransOcean - The Shipping Company";

static NSString *text(NSString *german, NSString *english) {
    return [NSLocale.preferredLanguages.firstObject hasPrefix:@"de"] ? german : english;
}

static int fail(NSString *message) {
    NSLog(@"%@", message);
    NSAlert *alert = [NSAlert new];
    alert.messageText = gameName;
    alert.informativeText = message;
    [alert runModal];
    return 1;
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

static BOOL chooseSettings(NSMutableDictionary *settings, NSURL *saves) {
    NSAlert *panel = [NSAlert new];
    panel.icon = NSApp.applicationIconImage;
    panel.messageText = gameName;
    NSBundle *bundle = NSBundle.mainBundle;
    panel.informativeText = [NSString stringWithFormat:@"%@ %@\n%@ %@",
        text(@"Spielversion", @"Game version"), [bundle objectForInfoDictionaryKey:@"PCNativeGameVersion"],
        text(@"App-Version", @"App version"), [bundle objectForInfoDictionaryKey:@"CFBundleShortVersionString"]];
    [panel addButtonWithTitle:text(@"Spielen", @"Play")];
    [panel addButtonWithTitle:text(@"Abbrechen", @"Cancel")];
    [panel addButtonWithTitle:text(@"Spielstände", @"Saves")];
    NSView *body = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, 282, 88)];
    NSPopUpButton *mode = [[NSPopUpButton alloc] initWithFrame:NSMakeRect(0, 54, 282, 26)];
    [mode addItemsWithTitles:@[text(@"Fenster · 1400 × 900", @"Window · 1400 × 900"), text(@"Vollbild", @"Fullscreen")]];
    [mode selectItemAtIndex:[settings[@"fullscreen"] boolValue] ? 1 : 0];
    [body addSubview:mode];
    NSButton *hud = [NSButton checkboxWithTitle:@"Metal HUD" target:nil action:nil];
    hud.frame = NSMakeRect(0, 29, 282, 20);
    hud.state = [settings[@"hud"] boolValue];
    [body addSubview:hud];
    NSButton *audio = [NSButton checkboxWithTitle:text(@"Ton aktivieren", @"Enable audio") target:nil action:nil];
    audio.frame = NSMakeRect(0, 3, 282, 20);
    audio.state = ![settings[@"mute"] boolValue];
    [body addSubview:audio];
    panel.accessoryView = body;
    for (;;) {
        NSModalResponse response = [panel runModal];
        if (response == NSAlertThirdButtonReturn) {
            [NSWorkspace.sharedWorkspace openURL:saves];
            continue;
        }
        if (response != NSAlertFirstButtonReturn) return NO;
        settings[@"fullscreen"] = @(mode.indexOfSelectedItem == 1);
        settings[@"hud"] = @(hud.state == NSControlStateValueOn);
        settings[@"mute"] = @(audio.state == NSControlStateValueOff);
        return YES;
    }
}

int main(int argc, char **argv) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        [NSApp activate];
        NSBundle *bundle = NSBundle.mainBundle;
        NSFileManager *fm = NSFileManager.defaultManager;
        NSDictionary *env = NSProcessInfo.processInfo.environment;
        NSArray *arguments = NSProcessInfo.processInfo.arguments;
        BOOL diagnostic = [arguments containsObject:@"--diagnostics"];
        NSString *steam = [NSHomeDirectory() stringByAppendingPathComponent:
            @"Library/Application Support/Steam/Steam.AppBundle/Steam/Contents/MacOS/Frameworks/Steam Helper.app/Contents/MacOS/libsteam_api.dylib"];
        if (!validSteamLibrary(steam) || ![NSRunningApplication runningApplicationsWithBundleIdentifier:@"com.valvesoftware.steam"].count)
            return fail(text(@"Starte Steam für macOS mit deinem TransOcean-Konto. Der Offlinemodus wird unterstützt.",
                             @"Start Steam for macOS with the account that owns TransOcean. Offline Mode is supported."));
        NSURL *state = [[fm URLsForDirectory:NSApplicationSupportDirectory inDomains:NSUserDomainMask].firstObject
            URLByAppendingPathComponent:@"PCNative/TransOcean - The Shipping Company" isDirectory:YES];
        if (diagnostic && [env[@"PCNATIVE_STATE_DIR"] isAbsolutePath])
            state = [NSURL fileURLWithPath:env[@"PCNATIVE_STATE_DIR"] isDirectory:YES];
        NSURL *saves = [state URLByAppendingPathComponent:@"users/wintomac/Documents/TransOcean/Savegames" isDirectory:YES];
        NSURL *cache = [state URLByAppendingPathComponent:@"ShaderCache/DXVK" isDirectory:YES];
        NSError *error = nil;
        for (NSURL *dir in @[saves, cache]) {
            if (![fm createDirectoryAtURL:dir withIntermediateDirectories:YES attributes:nil error:&error])
                return fail(error.localizedDescription);
        }
        int lock = open([state URLByAppendingPathComponent:@"game.lock"].fileSystemRepresentation, O_CREAT | O_RDWR, 0600);
        if (lock < 0 || flock(lock, LOCK_EX | LOCK_NB)) return fail(text(@"TransOcean läuft bereits.", @"TransOcean is already running."));
        NSURL *registry = [state URLByAppendingPathComponent:@"user.reg"];
        if (![fm fileExistsAtPath:registry.path] &&
            ![fm copyItemAtURL:[bundle URLForResource:@"Defaults" withExtension:@"reg"] toURL:registry error:&error])
            return fail(error.localizedDescription);
        NSURL *config = [state URLByAppendingPathComponent:@"Launcher.plist"];
        NSMutableDictionary *settings = [NSMutableDictionary dictionaryWithContentsOfURL:config] ?: [NSMutableDictionary dictionary];
        if (![arguments containsObject:@"--play"]) {
            if (!chooseSettings(settings, saves)) return 0;
            if (![settings writeToURL:config error:&error]) return fail(error.localizedDescription);
        }
        NSURL *host = [bundle.executableURL.URLByDeletingLastPathComponent URLByAppendingPathComponent:@"transocean-arm64"];
        NSURL *game = [bundle.resourceURL URLByAppendingPathComponent:@"GameData" isDirectory:YES];
        NSURL *exe = [game URLByAppendingPathComponent:@"TransOcean.exe"];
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
        BOOL fullscreen = [settings[@"fullscreen"] boolValue] && !diagnostic;
        BOOL muted = [settings[@"mute"] boolValue] || diagnostic || [env[@"PCNATIVE_TEST_MUTED"] boolValue];
        NSString *size = fullscreen ? [NSString stringWithFormat:@"%.0fx%.0f", NSScreen.mainScreen.frame.size.width,
                                                                    NSScreen.mainScreen.frame.size.height] : @"1400x900";
        NSArray *dimensions = [size componentsSeparatedByString:@"x"];
        NSMutableDictionary *options = [@{
            @"WINTOMAC_ROOT":game.path, @"WINTOMAC_DLLPATH":game.path, @"WINTOMAC_APPNAME":gameName,
            @"WINTOMAC_DATA_DIR":state.path, @"WINTOMAC_BUNDLED_ONLY":@"1", @"WINTOMAC_PROFILE_TEMP":@"1",
            @"WINTOMAC_REGISTRY":[state URLByAppendingPathComponent:@"user.reg"].path,
            @"WINTOMAC_JIT":@"interp-control", @"WINTOMAC_JIT_THRESHOLD":@"6",
            @"WINTOMAC_IMAGE_MAP_RETRIES":@"3", @"MONO_DEBUG":@"explicit-null-checks",
            @"WINTOMAC_DESKTOP_SIZE":size, @"WINTOMAC_FORCE_WINDOWED":fullscreen ? @"0" : @"1",
            @"WINTOMAC_SCALE_WINDOW":@"1", @"WINTOMAC_WAIT_BACKEND":@"dispatch",
            @"SteamAppId":@"289930", @"SteamGameId":@"289930", @"WINTOMAC_STEAM_API":steam,
            @"DXVK_CONFIG":@"d3d9.maxFrameRate = 60", @"VK_DRIVER_FILES":icd.path, @"DXVK_LOG_PATH":state.path, @"DXVK_SHADER_CACHE_PATH":cache.path,
            @"MVK_CONFIG_PIPELINE_CACHE_PATH":cache.path,
            @"MTL_HUD_ENABLED":diagnostic || [settings[@"hud"] boolValue] ? @"1" : @"0"
        } mutableCopy];
        if (diagnostic) options[@"WINTOMAC_FRAME_LOG"] = [state URLByAppendingPathComponent:@"frames.tsv"].path;
        if (muted) {
            options[@"SDL_AUDIO_DRIVER"] = @"dummy";
            options[@"SDL_AUDIODRIVER"] = @"dummy";
            options[@"WINTOMAC_AUDIO_NULL"] = @"1";
        }
        for (NSString *key in options) setenv(key.UTF8String, [options[key] UTF8String], 1);
        if (chdir(state.fileSystemRepresentation) ||
            !freopen([state URLByAppendingPathComponent:@"Player.log"].fileSystemRepresentation, "w", stdout) ||
            dup2(STDOUT_FILENO, STDERR_FILENO) < 0) return fail(@(strerror(errno)));
        NSMutableArray *args = [@[(host.path), exe.path, @"-force-d3d9", @"-force-gfx-mt", @"-screen-fullscreen", fullscreen ? @"1" : @"0",
            @"-screen-width", dimensions[0], @"-screen-height", dimensions[1], @"-logFile", @"-"] mutableCopy];
        if (muted) [args addObject:@"-noaudio"];
        char **execArgs = calloc(args.count + 1, sizeof(*execArgs));
        for (NSUInteger i = 0; i < args.count; i++) execArgs[i] = (char *)[args[i] UTF8String];
        execv(execArgs[0], execArgs);
        return fail(@(strerror(errno)));
    }
}
