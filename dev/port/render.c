// Make the D3D9 programs available to the 4.6 player through read-only
// views of the six Steam files. Nothing is written to the installation.
#include <arpa/inet.h>
#include <fcntl.h>
#include <limits.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define ARRAY_COUNT(a) (sizeof(a) / sizeof((a)[0]))
typedef struct {
    size_t start, end, size;
    const char *code;
} Program;

typedef struct {
    size_t row, offset, size, text, length, count;
    const Program *programs;
} Shader;

typedef struct {
    const char *path;
    size_t size, header, count;
    const Shader *shaders;
} File;

#include "renderer.inc"

typedef struct {
    dev_t device;
    ino_t inode;
    char *header, *extra;
    size_t length;
} View;

static View views[ARRAY_COUNT(files)];
static pthread_once_t once = PTHREAD_ONCE_INIT;

static size_t aligned(size_t value, size_t multiple) {
    return (value + multiple - 1) & ~(multiple - 1);
}

static void store(char *data, uint32_t value) {
    memcpy(data, &value, sizeof(value));
}

static int prepare(int fd, const File *file, View *view) {
    struct stat st;
    if (fstat(fd, &st) || st.st_size != (off_t)file->size) return 0;
    size_t capacity = 0;
    for (size_t i = 0; i < file->count; i++) {
        const Shader *s = &file->shaders[i];
        capacity += s->size + 8;
        for (size_t j = 0; j < s->count; j++) capacity += s->programs[j].size;
    }
    view->header = malloc(file->header);
    view->extra = calloc(1, capacity);
    if (!view->header || !view->extra ||
        pread(fd, view->header, file->header, 0) != (ssize_t)file->header) return 0;
    size_t used = 0;
    for (size_t i = 0; i < file->count; i++) {
        const Shader *s = &file->shaders[i];
        char *source = malloc(s->size);
        if (!source) return 0;
        if (pread(fd, source, s->size, s->offset) != (ssize_t)s->size) {
            free(source);
            return 0;
        }
        used = aligned(file->size + used, 8) - file->size;
        char *object = view->extra + used;
        size_t text = s->text - s->offset;
        memcpy(object, source, text);
        char *script = object + text + 4;
        const char *input = source + text + 4;
        size_t written = 0, cursor = 0;
        for (size_t j = 0; j < s->count; j++) {
            const Program *p = &s->programs[j];
            memcpy(script + written, input + cursor, p->start - cursor);
            written += p->start - cursor;
            memcpy(script + written, p->code, p->size);
            written += p->size;
            cursor = p->end;
        }
        memcpy(script + written, input + cursor, s->length - cursor);
        written += s->length - cursor;
        store(object + text, (uint32_t)written);
        size_t tail = text + 4 + aligned(s->length, 4);
        size_t end = text + 4 + aligned(written, 4);
        memcpy(object + end, source + tail, s->size - tail);
        free(source);
        size_t size = end + s->size - tail;
        store(view->header + s->row + 4, (uint32_t)(file->size + used - file->header));
        store(view->header + s->row + 8, (uint32_t)size);
        used += size;
    }
    view->device = st.st_dev;
    view->inode = st.st_ino;
    view->length = file->size + used;
    store(view->header + 4, htonl((uint32_t)view->length));
    return 1;
}

static void initialize(void) {
    const char *root = getenv("WINTOMAC_ROOT");
    if (!root) return;
    for (size_t i = 0; i < ARRAY_COUNT(files); i++) {
        char path[PATH_MAX];
        int n = snprintf(path, sizeof(path), "%s/TransOcean_Data/%s", root, files[i].path);
        if (n < 0 || (size_t)n >= sizeof(path)) continue;
        int fd = open(path, O_RDONLY | O_CLOEXEC);
        if (fd < 0) continue;
        if (!prepare(fd, &files[i], &views[i])) {
            free(views[i].header);
            free(views[i].extra);
            views[i] = (View){0};
        }
        close(fd);
    }
}

static int lookup(int fd) {
    pthread_once(&once, initialize);
    struct stat st;
    if (fstat(fd, &st)) return -1;
    for (size_t i = 0; i < ARRAY_COUNT(files); i++) {
        if (views[i].length && st.st_dev == views[i].device && st.st_ino == views[i].inode)
            return (int)i;
    }
    return -1;
}

off_t transocean_size(int fd, off_t original) {
    int index = lookup(fd);
    return index < 0 ? original : (off_t)views[index].length;
}

ssize_t transocean_read(int fd, void *memory, size_t count, off_t offset) {
    int index = lookup(fd);
    if (index < 0) return offset < 0 ? read(fd, memory, count) : pread(fd, memory, count, offset);
    const File *file = &files[index];
    const View *view = &views[index];
    int sequential = offset < 0;
    if (sequential) offset = lseek(fd, 0, SEEK_CUR);
    if (offset < 0) return -1;
    size_t pos = (size_t)offset;
    if (pos >= view->length) return 0;
    if (count > view->length - pos) count = view->length - pos;
    size_t from_disk = pos < file->size ? file->size - pos : 0;
    if (from_disk > count) from_disk = count;
    if (from_disk) {
        ssize_t n = pread(fd, memory, from_disk, offset);
        if (n != (ssize_t)from_disk) return n;
        if (pos < file->header) {
            size_t length = file->header - pos;
            memcpy(memory, view->header + pos, length < from_disk ? length : from_disk);
        }
    }
    if (count > from_disk)
        memcpy((char *)memory + from_disk, view->extra + (pos + from_disk - file->size), count - from_disk);
    if (sequential && lseek(fd, offset + (off_t)count, SEEK_SET) < 0) return -1;
    return (ssize_t)count;
}
