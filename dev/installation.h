#import <Foundation/Foundation.h>

NSURL *locateGame(NSURL *selection);
NSURL *resolveGame(NSURL *game, NSURL *runtime, NSURL *state, BOOL checkOnly, NSString **issue);
