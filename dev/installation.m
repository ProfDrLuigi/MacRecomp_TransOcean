#import "installation.h"
#import <CommonCrypto/CommonDigest.h>
#include <sys/stat.h>
#include <stdio.h>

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
    NSURL *steam = [selection URLByAppendingPathComponent:@"TransOcean.app/Contents"];
    if ([selection.pathExtension.lowercaseString isEqualToString:@"app"])
        steam = [selection URLByAppendingPathComponent:@"Contents"];
    if ([fm fileExistsAtPath:[steam URLByAppendingPathComponent:@"Data/mainData"].path])
        return steam;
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

NSURL *locateGame(NSURL *selection) {
    if (selection) return gameFolder(selection);
    for (NSURL *candidate in steamGames()) {
        NSURL *folder = gameFolder(candidate);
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

NSURL *resolveGame(NSURL *game, NSURL *state, BOOL checkOnly, NSString **issue) {
    NSBundle *bundle = NSBundle.mainBundle;
    NSURL *url = [bundle URLForResource:@"inputs" withExtension:@"json"];
    NSData *data = [NSData dataWithContentsOfURL:url];
    NSDictionary *manifest = data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:nil] : nil;
    NSDictionary *files = manifest[@"steam"], *modules = manifest[@"player"];
    NSArray *shaders = manifest[@"shader_files"];
    if (!files.count || !modules.count || !shaders.count) {
        *issue = @"inputs.json";
        return nil;
    }

    NSURL *player = [bundle.resourceURL URLByAppendingPathComponent:@"Player" isDirectory:YES];
    *issue = verify(player, modules);
    if (*issue) return nil;

    NSMutableDictionary<NSString *, NSURL *> *paths = [NSMutableDictionary dictionary];
    for (NSString *module in modules) paths[module] = [player URLByAppendingPathComponent:module];
    paths[@"TransOcean_Data/Mono/mono.dll"] = paths[@"mono.dll"];
    paths[@"TransOcean_Data/Plugins/CSteamworks.dll"] = paths[@"CSteamworks.dll"];

    // The Mac build places the managed runtime configuration under Data/Managed.
    // The bundled player reads it under TransOcean_Data/Mono.
    for (NSString *relative in files) {
        NSURL *source = [game URLByAppendingPathComponent:relative];
        struct stat st;
        BOOL verifyHash = checkOnly || [relative hasPrefix:@"Data/Managed/"] ||
            [relative isEqualToString:@"Data/mainData"] || [relative isEqualToString:@"Data/level0"] ||
            [shaders containsObject:relative];
        if (lstat(source.fileSystemRepresentation, &st) || !S_ISREG(st.st_mode) ||
            (verifyHash && ![sha256(source) isEqualToString:files[relative]])) {
            *issue = relative;
            return nil;
        }
        NSString *local = [relative hasPrefix:@"Data/"] ? [relative substringFromIndex:5] : relative;
        NSString *target = [@"TransOcean_Data/" stringByAppendingString:local];
        paths[target] = source;
        if ([local hasPrefix:@"Managed/etc/"])
            paths[[@"TransOcean_Data/Mono/" stringByAppendingString:[local substringFromIndex:8]]] = source;
    }

    // Steam supplies the selected language independently of the player version.
    NSURL *languages = [game URLByAppendingPathComponent:@"Languages" isDirectory:YES];
    NSArray *entries = [NSFileManager.defaultManager contentsOfDirectoryAtURL:languages
        includingPropertiesForKeys:nil options:NSDirectoryEnumerationSkipsHiddenFiles error:nil];
    NSUInteger count = 0;
    for (NSURL *entry in entries) {
        struct stat st;
        if (![entry.pathExtension.lowercaseString isEqualToString:@"loca"] ||
            lstat(entry.fileSystemRepresentation, &st) || !S_ISREG(st.st_mode) || !st.st_size) continue;
        paths[[@"TransOcean_Data/Languages/" stringByAppendingString:entry.lastPathComponent]] = entry;
        count++;
    }
    if (!count) { *issue = @"Languages"; return nil; }
    return checkOnly ? game : linkPaths(state, paths, issue);
}
