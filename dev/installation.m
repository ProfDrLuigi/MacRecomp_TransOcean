#import "installation.h"
#import <CommonCrypto/CommonDigest.h>
#include <sys/stat.h>
#include <stdio.h>

static NSString *const appName = @"TransOcean - The Shipping Company.app";

static NSString *sha256(NSURL *url) {
    NSFileHandle *handle = [NSFileHandle fileHandleForReadingFromURL:url error:nil];
    if (!handle) return nil;
    CC_SHA256_CTX hash;
    CC_SHA256_Init(&hash);
    for (;;) {
        @autoreleasepool {
            NSData *part = [handle readDataUpToLength:1024 * 1024 error:nil];
            if (!part) { [handle closeFile]; return nil; }
            if (!part.length) break;
            CC_SHA256_Update(&hash, part.bytes, (CC_LONG)part.length);
        }
    }
    [handle closeFile];
    unsigned char result[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256_Final(result, &hash);
    NSMutableString *hex = [NSMutableString stringWithCapacity:64];
    for (unsigned i = 0; i < sizeof(result); ++i) [hex appendFormat:@"%02x", result[i]];
    return hex;
}

static NSURL *gameFolder(NSURL *selection) {
    if (!selection) return nil;
    NSFileManager *fm = NSFileManager.defaultManager;
    if ([selection.pathExtension.lowercaseString isEqualToString:@"exe"])
        selection = selection.URLByDeletingLastPathComponent;
    NSURL *steam = [selection URLByAppendingPathComponent:@"TransOcean.app/Contents"];
    if ([selection.pathExtension.lowercaseString isEqualToString:@"app"])
        steam = [selection URLByAppendingPathComponent:@"Contents"];
    if ([fm fileExistsAtPath:[steam URLByAppendingPathComponent:@"Data/mainData"].path])
        return steam;
    if ([selection.pathExtension.lowercaseString isEqualToString:@"app"]) {
        NSURL *resources = [selection URLByAppendingPathComponent:@"Contents/Resources"];
        NSURL *game = [resources URLByAppendingPathComponent:@"GameData"];
        if ([fm fileExistsAtPath:game.path]) selection = game;
        else selection = [resources URLByAppendingPathComponent:
            @"drive_c/Program Files/Deck 13/TransOcean - The Shipping Company"];
    }
    if ([fm fileExistsAtPath:[selection URLByAppendingPathComponent:@"TransOcean.exe"].path] &&
        [fm fileExistsAtPath:[selection URLByAppendingPathComponent:@"TransOcean_Data"].path])
        return selection;
    if ([fm fileExistsAtPath:[selection URLByAppendingPathComponent:@"Data/mainData"].path])
        return selection;
    return nil;
}

static NSArray<NSString *> *values(NSURL *file, NSString *key) {
    NSString *contents = [NSString stringWithContentsOfURL:file encoding:NSUTF8StringEncoding error:nil];
    if (!contents) return @[];
    NSString *pattern = [NSString stringWithFormat:@"(?m)^\\s*\"%@\"\\s*\"([^\"\\r\\n]+)\"", key];
    NSRegularExpression *regex = [NSRegularExpression regularExpressionWithPattern:pattern options:0 error:nil];
    NSMutableArray *result = [NSMutableArray array];
    for (NSTextCheckingResult *match in [regex matchesInString:contents options:0 range:NSMakeRange(0, contents.length)])
        [result addObject:[contents substringWithRange:[match rangeAtIndex:1]]];
    return result;
}

static NSArray<NSURL *> *steamGames(void) {
    NSURL *steam = [NSURL fileURLWithPath:[NSHomeDirectory() stringByAppendingPathComponent:
        @"Library/Application Support/Steam"] isDirectory:YES];
    NSURL *libraries = [steam URLByAppendingPathComponent:@"steamapps/libraryfolders.vdf"];
    NSMutableOrderedSet *roots = [NSMutableOrderedSet orderedSetWithObject:steam.path];
    [roots addObjectsFromArray:values(libraries, @"path")];
    NSMutableArray *candidates = [NSMutableArray array];
    for (NSString *path in roots) {
        if (!path.isAbsolutePath) continue;
        NSURL *apps = [[NSURL fileURLWithPath:path isDirectory:YES] URLByAppendingPathComponent:@"steamapps"];
        NSURL *manifest = [apps URLByAppendingPathComponent:@"appmanifest_289930.acf"];
        NSString *folder = values(manifest, @"installdir").firstObject;
        if (!folder.length || ![folder isEqualToString:folder.lastPathComponent] ||
            [folder isEqualToString:@"."] || [folder isEqualToString:@".."]) continue;
        NSURL *common = [apps URLByAppendingPathComponent:@"common"];
        [candidates addObject:[common URLByAppendingPathComponent:folder]];
    }
    return candidates;
}

static NSArray<NSURL *> *playerLocations(void) {
    NSMutableArray *locations = [NSMutableArray arrayWithObject:NSBundle.mainBundle.bundleURL];
    for (NSString *path in @[[NSHomeDirectory() stringByAppendingPathComponent:@"Applications"],
                             @"/Applications", @"/Volumes/Swap", @"/Volumes/Recomps2/NX2Apple",
                             @"/Volumes/Recomps3/NX2Apple", @"/Volumes/Recomps/NX2Apple"]) {
        [locations addObject:[[NSURL fileURLWithPath:path isDirectory:YES] URLByAppendingPathComponent:appName]];
    }
    return locations;
}

NSURL *locateGame(NSURL *selection) {
    if (selection) return gameFolder(selection);
    for (NSURL *candidate in steamGames()) {
        NSURL *folder = gameFolder(candidate);
        if (folder) return folder;
    }
    NSURL *desktop = [NSURL fileURLWithPath:[NSHomeDirectory() stringByAppendingPathComponent:
        @"Desktop/TransOcean - The Shipping Company - German.app"]];
    NSURL *folder = gameFolder(desktop);
    if (folder) return folder;
    for (NSURL *candidate in playerLocations()) {
        folder = gameFolder(candidate);
        if (folder) return folder;
    }
    return nil;
}

static NSString *verify(NSURL *root, NSDictionary *files) {
    for (NSString *relative in files) {
        NSURL *file = [root URLByAppendingPathComponent:relative];
        struct stat st;
        if (lstat(file.fileSystemRepresentation, &st) || !S_ISREG(st.st_mode)) return relative;
        if (![sha256(file) isEqualToString:files[relative]]) return relative;
    }
    return nil;
}

static NSURL *findPlayer(NSURL *runtime, NSDictionary *files) {
    for (NSURL *candidate in runtime ? @[runtime] : playerLocations()) {
        NSURL *folder = gameFolder(candidate);
        if (folder && !verify(folder, files)) return folder;
    }
    return nil;
}

static NSURL *linkPaths(NSURL *state, NSDictionary<NSString *, NSURL *> *paths, NSString **issue) {
    // The game reads the installed files through a profile-specific path map.
    NSFileManager *fm = NSFileManager.defaultManager;
    NSURL *root = [state URLByAppendingPathComponent:@"PlayerPaths" isDirectory:YES];
    NSURL *stage = [state URLByAppendingPathComponent:NSUUID.UUID.UUIDString isDirectory:YES];
    NSURL *marker = [root URLByAppendingPathComponent:@".transocean-links"];
    BOOL existing = [fm fileExistsAtPath:root.path];
    struct stat status;
    if (existing && (lstat(root.fileSystemRepresentation, &status) || !S_ISDIR(status.st_mode) ||
                     ![fm fileExistsAtPath:marker.path])) {
        *issue = @"PlayerPaths";
        return nil;
    }
    NSError *error = nil;
    if (![fm createDirectoryAtURL:stage withIntermediateDirectories:NO attributes:nil error:&error]) {
        *issue = error.localizedDescription;
        return nil;
    }
    for (NSString *relative in paths) {
        NSURL *original = paths[relative];
        NSURL *alias = [stage URLByAppendingPathComponent:relative];
        if (![fm createDirectoryAtURL:alias.URLByDeletingLastPathComponent
          withIntermediateDirectories:YES attributes:nil error:&error] ||
            ![fm createSymbolicLinkAtURL:alias withDestinationURL:original error:&error]) break;
    }
    if (!error) [@"1" writeToURL:[stage URLByAppendingPathComponent:marker.lastPathComponent]
        atomically:YES encoding:NSUTF8StringEncoding error:&error];
    if (!error && renamex_np(stage.fileSystemRepresentation, root.fileSystemRepresentation,
                            existing ? RENAME_SWAP : RENAME_EXCL))
        error = [NSError errorWithDomain:NSPOSIXErrorDomain code:errno userInfo:nil];
    if (existing || error) [fm removeItemAtURL:stage error:nil];
    if (error) { *issue = error.localizedDescription; return nil; }
    return root;
}

NSURL *resolveGame(NSURL *game, NSURL *runtime, NSURL *state, BOOL checkOnly, NSString **issue) {
    NSURL *url = [NSBundle.mainBundle URLForResource:@"inputs" withExtension:@"json"];
    NSData *data = [NSData dataWithContentsOfURL:url];
    NSDictionary *manifest = data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:nil] : nil;
    NSDictionary *files = manifest[@"files"], *modules = manifest[@"player"];
    if (!files.count || !modules.count || ![manifest[@"original"] count]) {
        *issue = @"inputs.json";
        return nil;
    }
    NSFileManager *fm = NSFileManager.defaultManager;
    BOOL steamMac = [fm fileExistsAtPath:[game URLByAppendingPathComponent:@"Data/mainData"].path];
    BOOL prepared = !steamMac && [sha256([game URLByAppendingPathComponent:@"TransOcean.exe"])
        isEqualToString:modules[@"TransOcean.exe"]];
    if (prepared) {
        *issue = verify(game, checkOnly ? files : modules);
        if (!*issue && !checkOnly) {
            NSMutableDictionary *core = [files mutableCopy];
            [core removeObjectsForKeys:modules.allKeys];
            for (NSString *relative in core.allKeys)
                if (!manifest[@"original"][relative]) [core removeObjectForKey:relative];
            *issue = verify(game, core);
        }
        return *issue ? nil : game;
    }
    *issue = verify(game, steamMac ? manifest[@"steam_mac"] : manifest[@"original"]);
    if (*issue) return nil;
    NSURL *player = findPlayer(runtime, modules);
    if (!player) { *issue = @"PCNative GameData (--runtime)"; return nil; }
    NSMutableDictionary<NSString *, NSURL *> *paths = [NSMutableDictionary dictionary];
    for (NSString *relative in files) {
        NSURL *source = [(modules[relative] || steamMac ? player : game) URLByAppendingPathComponent:relative];
        if (steamMac && [relative hasPrefix:@"TransOcean_Data/"]) {
            NSString *local = [relative substringFromIndex:@"TransOcean_Data/".length];
            // The Mac edition stores its port bundles and XML files beside Data.
            // Its engine-specific scenes and assemblies require the matching PCNative player.
            NSString *category = local.pathComponents.firstObject;
            if ([@[@"HarbourDistances", @"SceneData", @"Xml", @"Languages"] containsObject:category])
                source = [game URLByAppendingPathComponent:local];
            else if ([category isEqualToString:@"Managed"] && !modules[relative]) {
                NSURL *managed = [game URLByAppendingPathComponent:[@"Data/" stringByAppendingString:local]];
                if ([sha256(managed) isEqualToString:files[relative]]) source = managed;
            }
        }
        struct stat st;
        if (lstat(source.fileSystemRepresentation, &st) || !S_ISREG(st.st_mode) ||
            (checkOnly && ![sha256(source) isEqualToString:files[relative]])) {
            *issue = relative;
            return nil;
        }
        paths[relative] = source;
    }
    return linkPaths(state, paths, issue);
}
